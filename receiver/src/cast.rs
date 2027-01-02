//! Explicitly approved outbound streams. Never capture an existing display or default audio.
use crate::{network::Socket,send,devices::Modules};
use anyhow::{ensure,Result};
use serde_json::{json,Value};
use tokio::{process::Command,sync::mpsc,time::{timeout,Instant,Duration},io::AsyncReadExt};
use tokio_tungstenite::tungstenite::Message;
use futures_util::SinkExt;
use std::{collections::BTreeSet,process::Stdio};

async fn run(exe:&str,args:&[&str])->Result<Vec<u8>>{
    let result=timeout(Duration::from_secs(3),Command::new(exe).args(args).kill_on_drop(true).output()).await??;
    ensure!(result.status.success());
    Ok(result.stdout)
}
async fn outputs()->Result<BTreeSet<String>>{
    let raw=run("/usr/bin/swaymsg",&["-r","-t","get_outputs"]).await?;
    let items:Vec<Value>=serde_json::from_slice(&raw)?;
    Ok(items.iter().filter_map(|v|v["name"].as_str().map(String::from)).collect())
}
struct Display(String);
impl Drop for Display{
    fn drop(&mut self){
        let _=std::process::Command::new("/usr/bin/swaymsg").args(["output",&self.0,"unplug"]).stdout(Stdio::null()).status();
    }
}
fn headless(name:&str)->bool{
    name.strip_prefix("HEADLESS-").is_some_and(|s|!s.is_empty()&&s.bytes().all(|x|x.is_ascii_digit()))
}
async fn display(index:usize,tx:mpsc::Sender<Message>,mut ack:mpsc::Receiver<u32>)->Result<()>{
    let (w,h)=[(1280u32,720u32),(960,540),(720,1280)][index];
    let before=outputs().await?;
    run("/usr/bin/swaymsg",&["create_output"]).await?;
    let after=outputs().await?;
    let diff=after.difference(&before).collect::<Vec<_>>();
    ensure!(diff.len()==1&&headless(diff[0]));
    let screen=Display(diff[0].clone());
    run("/usr/bin/swaymsg",&["output",&screen.0,"mode","--custom",&format!("{w}x{h}"),"scale","1","transform","normal"]).await?;
    tokio::time::sleep(Duration::from_millis(400)).await;
    for seq in 1u32.. {
        let raw=run("/usr/bin/grim",&["-s","1","-o",&screen.0,"-t","ppm","-"]).await?;
        ensure!(raw.len()<3_000_000);
        let frame=tokio::task::spawn_blocking(move||->Result<Vec<u8>>{
            let img=image::load_from_memory_with_format(&raw,image::ImageFormat::Pnm)?;
            ensure!((img.width(),img.height())==(w,h));
            let mut packet=vec![];
            for quality in [75,55,35]{
                packet.clear();packet.push(12);packet.extend(seq.to_be_bytes());
                image::codecs::jpeg::JpegEncoder::new_with_quality(&mut packet,quality).encode_image(&img)?;
                if packet.len()<=524293{break}
            }
            ensure!(packet.len()<=524293);
            Ok(packet)
        }).await??;
        tx.send(Message::Binary(frame)).await?;
        ensure!(timeout(Duration::from_secs(4),ack.recv()).await?==Some(seq));
        tokio::time::sleep(Duration::from_millis(66)).await;
    }
    Ok(())
}
async fn speaker(tx:mpsc::Sender<Message>)->Result<()>{
    let name=format!("pb_phone_{}",crate::network::secret::<8>());
    let mut modules=Modules::default();
    let old=run("pactl",&["get-default-sink"]).await?;
    ensure!(!old.is_empty());
    modules.load(&["module-null-sink",&format!("sink_name={name}"),"channels=2","rate=48000","sink_properties=device.description=PocketBridge_Phone"]).await?;
    ensure!(run("pactl",&["get-default-sink"]).await?==old);
    let mut child=Command::new("parec").args(["--raw","--format=s16le","--channels=2","--rate=48000","--latency-msec=40","--device",&format!("{name}.monitor")]).stdout(Stdio::piped()).kill_on_drop(true).spawn()?;
    let mut audio=child.stdout.take().unwrap();
    tx.send(Message::Text("speaker:on".into())).await?;
    loop{
        let mut b=vec![8;3841];
        audio.read_exact(&mut b[1..]).await?;
        if let Err(mpsc::error::TrySendError::Closed(_))=tx.try_send(Message::Binary(b)){break}
    }
    Ok(())
}
#[derive(Default)]
pub struct Cast{
    kind:String,index:usize,pending:Option<Instant>,job:Option<tokio::task::JoinHandle<()>>,
    rx:Option<mpsc::Receiver<Message>>,ack:Option<mpsc::Sender<u32>>
}
impl Drop for Cast{fn drop(&mut self){if let Some(job)=self.job.take(){job.abort()}}}
impl Cast{
    pub fn view(&self,v:&mut Value){
        let display=self.kind=="screen";
        if self.pending.is_some(){
            v["pending"]=json!(true);
            v["buttons"]["decline"]=json!("Decline");
            if display{
                v["options"]["screen_size"]=json!({"values":["Wide · 1280 × 720","Compact · 960 × 540","Portrait · 720 × 1280"],"index":self.index});
                v["buttons"]["extend"]=json!("Share a new Sway display");
            }else{v["buttons"]["grant"]=json!("Create phone speaker");}
        }else if self.job.is_some(){
            v["extra"]=json!(if display{"Move a window to the new display to share it."}else{"Route audio to PocketBridge Phone in Sound settings."});
        }
    }
    pub fn request(&mut self,msg:&str)->Result<()>{
        if let Some(id)=msg.strip_prefix("screen:ack:"){
            self.ack.as_ref().ok_or_else(||anyhow::anyhow!("no display"))?.try_send(id.parse()?)?;
        }else{
            ensure!(self.kind.is_empty());
            self.kind=msg.trim_end_matches(":request").into();
            self.pending=Some(Instant::now());
        }
        Ok(())
    }
    pub async fn next(&mut self)->Message{
        if let Some(rx)=self.rx.as_mut(){
            if let Some(msg)=rx.recv().await{return msg}
            self.rx=None;
            self.job=None;
            return Message::Text(format!("{}:off",self.kind))
        }
        std::future::pending().await
    }
    pub async fn action(&mut self,key:&str,ws:&mut Socket)->Result<()>{
        let Some(at)=self.pending else{return Ok(())};
        let screen=self.kind=="screen";
        if key=="decline"||at.elapsed().as_secs()>=45{
            self.pending=None;send(ws,&format!("{}:off",self.kind)).await?;
        }else if let Some(s)=key.strip_prefix("screen_size/"){
            self.index=s.parse::<usize>()?.min(2);
        }else if (screen&&key=="extend")||(!screen&&key=="grant"){
            self.pending=None;
            let (tx,rx)=mpsc::channel(3);
            let (feedback,ack)=mpsc::channel(1);
            self.rx=Some(rx);self.ack=Some(feedback);
            let index=self.index;
            self.job=Some(tokio::spawn(async move{
                if screen{let _=display(index,tx,ack).await;}else{let _=speaker(tx).await;}
            }));
        }
        Ok(())
    }
    pub async fn transmit(ws:&mut Socket,msg:Message)->Result<()>{
        timeout(Duration::from_secs(3),ws.send(msg)).await??;
        Ok(())
    }
}
#[test]
fn new_output_names_only(){
    assert!(headless("HEADLESS-13"));
    for name in ["","HDMI-A-1","HEADLESS-","HEADLESS-1;command"]{assert!(!headless(name))}
}
