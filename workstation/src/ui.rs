use serde_json::{json,Value};
use anyhow::Result;
use base64::{Engine,engine::general_purpose::STANDARD};
use tokio::{io::{AsyncBufReadExt,BufReader,AsyncWriteExt},sync::{mpsc,watch}};

pub struct Ui{
    revision:u64,
    tx:watch::Sender<Value>,
    rx:mpsc::Receiver<String>,
}
impl Ui {
    pub fn new()->Self{
        let (tx,mut changes)=watch::channel(Value::Null);
        let (commands,rx)=mpsc::channel(16);
        tokio::spawn(async move{
            let mut reader=BufReader::new(tokio::io::stdin()).lines();
            while let Ok(Some(s))=reader.next_line().await{
                if s.len()<8192 && s.starts_with("PB1:") && commands.send(s).await.is_err(){break}
            }
        });
        tokio::spawn(async move{
            let mut out=tokio::io::stdout();
            while changes.changed().await.is_ok(){
                let data=format!("{}\n",*changes.borrow_and_update());
                if out.write_all(data.as_bytes()).await.is_err() || out.flush().await.is_err(){break}
            }
        });
        Self{revision:0,tx,rx}
    }
    pub fn rotate(&mut self){self.revision+=1;}
    pub fn show(&self,mut v:Value){
        v["revision"]=json!(self.revision);
        v["desktop"]=json!(true);
        self.tx.send_replace(v);
    }
    pub async fn command(&mut self)->String{
        while let Some(line)=self.rx.recv().await{
            if line=="PB1:quit"{break}
            let Some(command)=line.strip_prefix(&format!("PB1:ui/{}/",self.revision)) else{continue};
            let Some((key,arg))=command.split_once('/') else{continue};
            let state=self.tx.borrow();
            if state["revision"]!=self.revision || !(state["buttons"][key].is_string()||state["options"][key].is_object()){continue}
            return if arg=="0" && !state["options"][key].is_object(){key.into()}else{command.into()}
        }
        "quit".into()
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
