use std::{path::PathBuf, process::Stdio};
use tokio::{io::{AsyncRead,AsyncWrite,AsyncBufReadExt,BufReader,AsyncWriteExt},sync::{mpsc,watch},process::Command};
use serde_json::{Value,json};
use anyhow::Result;
use base64::{Engine,engine::general_purpose::STANDARD};

pub struct Ui {
    pub revision:u32,
    settings:crate::setup::Settings,previous:Value,test:bool,
    output:watch::Sender<Value>,
    events:mpsc::Receiver<String>,
}
impl Ui {
    pub fn new(test:bool) -> Result<Self> {
        if test {let mut ui=Self::connect(tokio::io::stdin(),tokio::io::stdout());ui.test=true;return Ok(ui)}
        let path:PathBuf=std::env::current_exe()?.with_file_name("pocketbridge");
        let mut child=Command::new(path).stdin(Stdio::piped()).stdout(Stdio::piped()).kill_on_drop(true).spawn()?;
        let ui=Self::connect(child.stdout.take().unwrap(),child.stdin.take().unwrap());
        tokio::spawn(async move {let _=child.wait().await;});
        Ok(ui)
    }
    fn connect(input:impl AsyncRead+Unpin+Send+'static,mut out:impl AsyncWrite+Unpin+Send+'static)->Self {
        let (output,mut changes)=watch::channel(Value::Null);
        let (tx,events)=mpsc::channel(16);
        tokio::spawn(async move {
            let mut lines=BufReader::new(input).lines();
            while let Ok(Some(line))=lines.next_line().await {
                if line.len()<8192 && line.starts_with("PB1:") && tx.send(line).await.is_err(){break}
            }
        });
        tokio::spawn(async move {
            while changes.changed().await.is_ok(){
                let line=format!("{}\n",*changes.borrow_and_update());
                if out.write_all(line.as_bytes()).await.is_err() || out.flush().await.is_err(){break}
            }
        });
        Self{revision:1,output,events,settings:Default::default(),previous:Value::Null,test:false}
    }
    pub fn rotate(&mut self){self.revision=self.revision.wrapping_add(1);}
    pub fn refresh(&mut self){if !self.previous.is_null(){self.show(self.previous.clone());}}
    pub fn show(&mut self, mut view:Value){
        if !self.test{
            self.previous=if view["phase"]=="pair"{view.clone()}else{Value::Null};
            self.settings.view(&mut view);
        }
        view["revision"]=json!(self.revision);
        self.output.send_replace(view);
    }
    pub async fn command(&mut self)->String {
        loop {
            let Some(line)=self.events.recv().await else {return "quit".into()};
            if line=="PB1:ready"{eprintln!("Studio dashboard ready");}
            if line=="PB1:synced"{eprintln!("Studio telemetry received");}
            if line=="PB1:quit" {return "quit".into()}
            if let Some(action)=line.strip_prefix(&format!("PB1:ui/{}/",self.revision)){
                if !self.test && action.ends_with("/0"){
                    let key=action.trim_end_matches("/0");
                    if self.output.borrow()["buttons"][key].is_string(){self.settings.action(key);}
                }
                if let Some((name,arg))=action.split_once('/') {return if arg=="0" && !matches!(name,"radio_list"|"screen_size"){name.into()}else{action.into()}}
            }
        }
    }
}

pub fn screen(phase:&str,title:&str,detail:&str)->Value{
    json!({"phase":phase,"headline":title,"detail":detail,"options":{},"buttons":{},"level":0,
           "pending":false,"disconnect":false,"lan":false,"video":{"on":0},"audio":{"on":0}})
}
pub fn qr(payload:&str)->Result<String>{
    let img=qrcode::QrCode::new(payload)?.render::<image::Luma<u8>>().min_dimensions(360,360).build();
    let mut output=std::io::Cursor::new(Vec::new());
    img.write_to(&mut output,image::ImageFormat::Png)?;
    Ok(STANDARD.encode(output.into_inner()))
}
