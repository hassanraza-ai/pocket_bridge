use crate::{network::Socket,send,ui::{Ui,screen}};
use anyhow::{ensure,bail,Result};
use serde_json::{json,Value};
use std::{collections::BTreeMap,process::Stdio};
use tokio::{time::Instant,io::AsyncWriteExt,sync::mpsc};
use base64::{Engine,engine::general_purpose::STANDARD};

struct Stream {
    tx:mpsc::Sender<Vec<u8>>, job:tokio::task::JoinHandle<()>,
    last:Option<Instant>, start:Instant, count:u32, rate:u32, drops:u32,
}
impl Drop for Stream {fn drop(&mut self){self.job.abort()}}
impl Stream {
    fn new(video:bool,route:Option<String>)->Self{
        let (tx,rx)=mpsc::channel(if video{2}else{6});
        let job=tokio::spawn(async move{let _=output(video,rx,route).await;});
        Self{tx,job,last:None,start:Instant::now(),count:0,rate:0,drops:0}
    }
    fn push(&mut self,bytes:&[u8]){
        self.last=Some(Instant::now());
        if self.tx.try_send(bytes.to_owned()).is_err(){self.drops+=1}else{self.count+=1}
        let secs=self.start.elapsed().as_secs_f32();
        if secs>=1.{self.rate=(self.count as f32/secs).round() as u32;self.start=Instant::now();self.count=0;}
    }
    fn status(&self)->Value{
        json!({"on":1,"age":self.last.map(|t|t.elapsed().as_millis() as u64).unwrap_or(u32::MAX as u64),
            "failed":self.job.is_finished() as u8,"rate":self.rate,"drops":self.drops})
    }
}
async fn output(video:bool,mut rx:mpsc::Receiver<Vec<u8>>,route:Option<String>)->Result<()>{
    let Some(id)=route else{
        while rx.recv().await.is_some(){}
        return Ok(())
    };
    let mut child=crate::adapter::command()?.arg(if video{"--studio-camera"}else{"--studio-audio"})
        .arg(id).stdin(Stdio::piped()).stdout(Stdio::null()).kill_on_drop(true).spawn()?;
    let mut input=child.stdin.take().unwrap();
    loop{
        tokio::select!{
            _=child.wait()=>bail!("output closed"),
            packet=rx.recv()=>{
                let Some(b)=packet else{break};
                input.write_u32(b.len() as u32).await?;
                input.write_all(&b).await?;
            }
        }
    }
    Ok(())
}
#[derive(Default)]
pub struct Devices {
    parcel:Option<crate::parcel::Parcel>,radio:Option<crate::radio::Radio>,
    pub camera:Option<String>, pub cable:Option<String>,
    audio:Option<Stream>,video:Option<Stream>,level:f64,photo:Option<(Instant,String)>,
    readings:BTreeMap<String,(Instant,String)>,
}
impl Devices {
    
    pub fn reset(&mut self){*self=Self{camera:self.camera.take(),cable:self.cable.take(),..Default::default()};}
    pub fn screen(&mut self)->Value{
        let mut view=screen("live","Connected","Share only the devices you need.");
        self.readings.retain(|k,(when,_)|when.elapsed().as_secs()<match k.as_str(){"battery"=>35,"location"=>20,"motion"=>2,_=>12});
        view["readings"]=json!(self.readings.values().map(|(_,s)|s.as_str()).collect::<Vec<_>>().join("\n"));
        if let Some(a)=&self.audio{view["audio"]=a.status();view["level"]=json!(self.level);}
        if let Some(v)=&self.video{view["video"]=v.status();}
        if let Some((at,image))=&self.photo{if at.elapsed().as_secs()<2{view["preview"]=json!(image);}}
        view["detail"]=json!(format!("Camera · {}   Microphone · {}",self.camera.as_deref().unwrap_or("Preview only"),self.cable.as_deref().unwrap_or("Meter only")));
        for (stream,message) in [(&self.audio,"Audio output unavailable. Verify the selected cable and reconnect."),(&self.video,"Camera output unavailable. Close other producers and check the installed driver.")]{
            if stream.as_ref().is_some_and(|s|s.job.is_finished()){view["notice"]=json!(message);}
        }
        if let Some(r)=&self.radio{r.render(&mut view);}
        if let Some(p)=&self.parcel{p.view(&mut view);}
        view
    }
    pub async fn command(&mut self,action:&str,ws:&mut Socket)->Result<()>{
        
        let (key,arg)=action.split_once('/').unwrap_or((action,""));
        if let Some(r)=self.radio.as_mut(){r.command(key,arg,ws).await?;}
        if let Some(p)=self.parcel.as_mut(){p.command(key,arg,ws).await?;}
        Ok(())
    }
    pub async fn message(&mut self,msg:&str,ws:&mut Socket,_ui:&mut Ui)->Result<()>{
        if let Some(p)=self.parcel.as_mut(){
            let data=msg.strip_prefix("parcel:").ok_or_else(||anyhow::anyhow!("bad transfer"))?;
            p.receive(data,None,ws).await?;_ui.rotate();return Ok(())
        }
        if let Some(r)=self.radio.as_mut(){
            r.receive(msg.strip_prefix("radios:").ok_or_else(||anyhow::anyhow!("bad radio"))?)?;
            _ui.rotate();return Ok(())
        }
        match msg{
            "parcel:open"=>{self.parcel=Some(crate::parcel::Parcel::new());_ui.rotate();send(ws,"parcel:ready").await?;}
            "radios:start"=>{self.radio=Some(crate::radio::Radio::default());_ui.rotate();}
            "call:audio"|"call:video"|"call:video,audio"=>{
                if msg.contains("video"){self.video.get_or_insert_with(||Stream::new(true,self.camera.clone()));}
                if msg.contains("audio"){self.audio.get_or_insert_with(||Stream::new(false,self.cable.clone()));}
            }
            "desk:check"=>{
                let rate=|s:&Option<Stream>|s.as_ref().map(|s|if s.job.is_finished(){-2}else{s.rate as i32}).unwrap_or(-1);
                send(ws,&format!("desk:{},{}",rate(&self.video),rate(&self.audio))).await?;
            }
            "document:live"|"document:frozen"=>{},
            _=>bail!("unsupported device")
        }
        Ok(())
    }
    pub async fn packet(&mut self,b:&[u8],_ws:&mut Socket)->Result<()>{
        let (&kind,data)=b.split_first().ok_or_else(||anyhow::anyhow!("empty packet"))?;
        if let Some(p)=self.parcel.as_mut(){ensure!(kind==13);return p.receive("",Some(data),_ws).await}
        match kind{
            1 if data.len()<=524288=>{
                let reader=image::ImageReader::with_format(std::io::Cursor::new(data),image::ImageFormat::Jpeg);
                let (w,h)=reader.into_dimensions()?;
                ensure!(w>0&&h>0&&w<=1920&&h<=1920&&w*h<=2073600);
                self.video.get_or_insert_with(||Stream::new(true,self.camera.clone())).push(data);
                if self.photo.as_ref().is_none_or(|(t,_)|t.elapsed().as_millis()>=200){
                    self.photo=Some((Instant::now(),STANDARD.encode(data)));
                }
            }
            2 if data.len()==1920=>{
                self.level=data.chunks_exact(2).map(|v|i16::from_le_bytes([v[0],v[1]]).unsigned_abs()).max().unwrap_or(0) as f64/32768.;
                self.audio.get_or_insert_with(||Stream::new(false,self.cable.clone())).push(data);
            }
            6 if data.len()==2&&data[0]<=100&&data[1]<=1=>{
                self.readings.insert("battery".into(),(Instant::now(),format!("Battery {}% · {}",data[0],if data[1]==1{"Charging"}else{"Unplugged"})));
            }
            3|5|10 if data.len()<=512=>{
                let value:Value=serde_json::from_slice(data)?;
                let (key,val)=match kind{
                    3=>("motion",&value),5=>("location",&value),
                    _=>(value[0].as_str().unwrap_or(""),&value[2])
                };
                ensure!(matches!(key,"motion"|"location"|"battery"|"light"|"proximity"|"orientation"));
                if val.is_null(){self.readings.remove(key);if key=="motion"{self.readings.remove("orientation");}}else{
                    ensure!(val.is_number()||val.as_array().is_some_and(|a|a.len()<=12 && a.iter().all(|n|n.is_number()||n.is_null())));
                    self.readings.insert(key.into(),(Instant::now(),format!("{key} · {val}")));
                }
            }
            _=>bail!("invalid device packet"),
        }
        Ok(())
    }
}
