use anyhow::{Result,ensure,bail};
use crate::{send,network::Socket};
use sha2::{Sha256,Digest};
use tokio_tungstenite::tungstenite::Message;
use futures_util::SinkExt;
use serde_json::{Value,json};
use base64::{Engine,engine::general_purpose::STANDARD};

const LIMIT:usize=32*1024*1024;
const CHUNK:usize=65536;
pub struct Parcel{
    phase:&'static str,name:String,text:bool,size:usize,data:Vec<u8>,offset:usize,paused:bool,owed:bool,
    destination:Option<std::path::PathBuf>,
}
fn safe(s:&str)->bool{
    !s.is_empty()&&s.len()<=180&&!s.starts_with('.')&&
    !s.chars().any(|c|c.is_control()||matches!(c,'/'|'\\'|':'|'\u{202a}'..='\u{202e}'|'\u{2066}'..='\u{2069}'))
}
impl Parcel{
    pub fn new()->Self{Self{phase:"idle",text:false,name:String::new(),size:0,data:vec![],offset:0,paused:false,owed:false,destination:None}}
    pub fn view(&self,v:&mut Value){
        v["headline"]=json!("Files and text");
        v["transfer"]=json!(format!("{} · {} / {} bytes · {}",self.name,self.offset,self.size,self.phase));
        v["progress"]=json!(self.offset as f64/self.size.max(1) as f64);
        match self.phase{
            "idle"=>{v["buttons"]["file_send"]=json!("Choose file");v["buttons"]["text_send"]=json!("Send text");}
            "review"=>{v["pending"]=json!(true);v["buttons"]["receive"]=json!(if self.text{"Receive text"}else{"Choose destination"});v["buttons"]["decline"]=json!("Decline");}
            "sending"|"receiving"=>v["buttons"]["pause_transfer"]=json!(if self.paused{"Resume"}else{"Pause"}),
            "done" if self.text&&self.destination.is_none()=>v["receivedText"]=json!(String::from_utf8_lossy(&self.data)),
            _=>{}
        }
        v["textOffer"]=json!(self.text);
    }
    async fn next(&mut self,ws:&mut Socket)->Result<()>{
        if self.paused{self.owed=true;return Ok(())}
        self.owed=false;
        if self.phase=="receiving"{send(ws,"parcel:next").await?;}
        else if self.offset==self.size{
            self.phase="verifying";
            send(ws,&format!("parcel:digest:{:x}",Sha256::digest(&self.data))).await?;
        }else{
            self.phase="sending";
            let end=(self.offset+CHUNK).min(self.size);
            let mut block=vec![13];block.extend_from_slice(&self.data[self.offset..end]);
            ws.send(Message::Binary(block)).await?;
            self.offset=end;
        }
        Ok(())
    }
    pub async fn command(&mut self,key:&str,arg:&str,ws:&mut Socket)->Result<()>{
        match (self.phase,key){
            ("idle","file_send"|"text_send")=>{
                let selection=STANDARD.decode(arg)?;
                self.text=key=="text_send";
                if self.text{
                    ensure!((1..=4096).contains(&selection.len())&&!selection.contains(&0));
                    std::str::from_utf8(&selection)?;
                    self.data=selection;self.name="Text".into();
                }else{
                    let path=std::path::PathBuf::from(String::from_utf8(selection)?);
                    ensure!(path.is_absolute());
                    let name=path.file_name().and_then(|v|v.to_str()).unwrap_or("");
                    ensure!(safe(name));
                    self.name=name.to_string();
                    use tokio::io::AsyncReadExt;
                    ensure!(tokio::fs::symlink_metadata(&path).await?.is_file());
                    let mut options=tokio::fs::OpenOptions::new();
                    options.read(true);
                    #[cfg(unix)] options.custom_flags(libc::O_NOFOLLOW|libc::O_NONBLOCK);
                    #[cfg(windows)] options.custom_flags(0x00200000);
                    let file=options.open(path).await?;
                    ensure!(file.metadata().await?.is_file());
                    file.take((LIMIT+1) as u64).read_to_end(&mut self.data).await?;
                    ensure!(self.data.len()<=LIMIT);
                }
                self.size=self.data.len();self.phase="offered";
                let meta=json!({"kind":if self.text{"text"}else{"file"},"name":self.name,"size":self.size});
                send(ws,&format!("parcel:offer:{meta}")).await?;
            }
            ("review","decline")=>{self.phase="declined";send(ws,"parcel:declined").await?;}
            ("review","receive")=>{
                if !self.text{
                    let path=std::path::PathBuf::from(String::from_utf8(STANDARD.decode(arg)?)?);
                    ensure!(path.is_absolute()&&!path.exists());
                    self.destination=Some(path);
                }
                self.phase="receiving";self.next(ws).await?;
            }
            ("sending"|"receiving","pause_transfer")=>{
                self.paused=!self.paused;
                if !self.paused&&self.owed{self.next(ws).await?;}
            }
            _=>{}
        }
        Ok(())
    }
    pub async fn receive(&mut self,text:&str,block:Option<&[u8]>,ws:&mut Socket)->Result<()>{
        match (self.phase,text){
            ("idle",s) if s.starts_with("offer:")&&s.len()<2048=>{
                let meta:Value=serde_json::from_str(&s[6..])?;
                self.size=meta["size"].as_u64().unwrap_or(u64::MAX) as usize;
                self.text=meta["kind"]=="text";
                self.name=meta["name"].as_str().unwrap_or("").into();
                ensure!(self.size<=LIMIT && safe(&self.name) && (meta["kind"]=="file"||
                    (self.text&&self.name=="Text"&&(1..=4096).contains(&self.size))));
                self.phase="review";
            }
            ("offered","declined")=>self.phase="declined",
            ("offered"|"sending","next") if !self.owed=>self.next(ws).await?,
            ("verifying","done")=>self.phase="done",
            ("receiving","") if !self.owed&&self.offset<self.size=>{
                let b=block.ok_or_else(||anyhow::anyhow!("missing data"))?;
                ensure!(b.len()==(self.size-self.offset).min(CHUNK));
                self.data.extend_from_slice(b);self.offset+=b.len();self.next(ws).await?;
            }
            ("receiving",s) if !self.owed&&self.offset==self.size&&s==format!("digest:{:x}",Sha256::digest(&self.data))=>{
                if self.text{std::str::from_utf8(&self.data)?;ensure!(!self.data.contains(&0));}
                else{
                    let dest=self.destination.take().unwrap();
                    let data=std::mem::take(&mut self.data);
                    tokio::task::spawn_blocking(move||->Result<()>{
                        use std::io::Write;
                        let mut temp=tempfile::NamedTempFile::new_in(dest.parent().unwrap())?;
                        temp.write_all(&data)?;temp.as_file().sync_all()?;
                        temp.persist_noclobber(dest)?;Ok(())
                    }).await??;
                }
                self.phase="done";send(ws,"parcel:done").await?;
            }
            _=>bail!("invalid transfer sequence"),
        }
        Ok(())
    }
}
#[test]
fn remote_filename_never_selects_destination(){
    for path in ["../home",".hidden","a/b","x\\y","a\nb"]{assert!(!safe(path));}
    assert!(safe("Photo 1.png"));
}
