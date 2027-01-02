use crate::{network::Socket,send,ui::{Ui,screen}};
use anyhow::{ensure,bail,Result};
use serde_json::{json,Value};
use std::{collections::BTreeMap,process::Stdio};
use tokio::{process::Command,time::Instant,io::AsyncWriteExt,sync::mpsc};
use base64::{Engine,engine::general_purpose::STANDARD};

struct Stream {
    tx:mpsc::Sender<Vec<u8>>, job:tokio::task::JoinHandle<()>,
    last:Option<Instant>, start:Instant, count:u32, rate:u32, drops:u32,
}
impl Drop for Stream {fn drop(&mut self){self.job.abort()}}
impl Stream {
    fn new(video:bool)->Self{
        let (tx,rx)=mpsc::channel(if video{2}else{6});
        let job=tokio::spawn(async move{let _=output(video,rx).await;});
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
#[derive(Default)]
pub(crate) struct Modules(Vec<u32>);
impl Modules{
    pub(crate) async fn load(&mut self,args:&[&str])->Result<()>{
        let result=Command::new("pactl").arg("load-module").args(args).kill_on_drop(true).output().await?;
        ensure!(result.status.success());
        self.0.push(std::str::from_utf8(&result.stdout)?.trim().parse()?);
        Ok(())
    }
}
impl Drop for Modules{
    fn drop(&mut self){
        for id in self.0.drain(..).rev(){
            let _=std::process::Command::new("pactl").args(["unload-module",&id.to_string()]).status();
        }
    }
}
async fn output(video:bool,mut rx:mpsc::Receiver<Vec<u8>>)->Result<()>{
    let mut modules=Modules::default();
    let mut cmd=if video{
        let mut nodes=vec![];
        for e in std::fs::read_dir("/sys/devices/virtual/video4linux")?.flatten(){
            if std::fs::read_to_string(e.path().join("name")).unwrap_or_default().trim()=="PocketBridge" {
                nodes.push(std::path::Path::new("/dev").join(e.file_name()));
            }
        }
        ensure!(nodes.len()==1);
        let mut c=Command::new("ffmpeg");
        c.args(["-nostdin","-loglevel","error","-f","mjpeg","-framerate","30","-probesize","32","-analyzeduration","0","-i","pipe:0","-pix_fmt","yuyv422","-f","v4l2"]).arg(&nodes[0]);c
    }else{
        let name=format!("pb_{}",std::process::id());
        let sink=format!("sink_name={name}");
        let args=["module-null-sink",&sink,"channels=1","channel_map=mono","rate=48000","norewinds=true"];
        if modules.load(&args).await.is_err(){modules.load(&args[..5]).await?;}
        modules.load(&["module-remap-source",&format!("master={name}.monitor"),&format!("source_name={name}_mic"),"source_properties=device.description=PocketBridge"]).await?;
        let mut c=Command::new("pacat");
        c.args(["--playback","--raw","--format=s16le","--rate=48000","--channels=1","--latency-msec=40","--process-time-msec=10","--device",&name]);c
    };
    let mut child=cmd.kill_on_drop(true).stdin(Stdio::piped()).stdout(Stdio::null()).spawn()?;
    let mut input=child.stdin.take().unwrap();
    while let Some(b)=rx.recv().await{input.write_all(&b).await?;}
    Ok(())
}
#[derive(Default)]
pub struct Devices {
    parcel:Option<crate::parcel::Parcel>,radio:Option<crate::radio::Radio>,
    call:crate::call::Call,
    audio:Option<Stream>,video:Option<Stream>,level:f64,photo:Option<(Instant,String)>,
    readings:BTreeMap<String,(Instant,String)>,
}
impl Devices {
    pub async fn poll(&mut self){self.call.poll().await;}
    pub fn reset(&mut self){*self=Self::default();}
    pub fn screen(&mut self)->Value{
        let mut view=screen("live","Connected","Share only the devices you need.");
        self.readings.retain(|k,(when,_)|when.elapsed().as_secs()<match k.as_str(){"battery"=>35,"location"=>20,"motion"=>2,_=>12});
        view["readings"]=json!(self.readings.values().map(|(_,s)|s.as_str()).collect::<Vec<_>>().join("\n"));
        if let Some(a)=&self.audio{view["audio"]=a.status();view["level"]=json!(self.level);}
        if let Some(v)=&self.video{view["video"]=v.status();}
        if let Some((at,image))=&self.photo{if at.elapsed().as_secs()<2{view["preview"]=json!(image);}}
        if self.audio.is_some()&&self.video.is_some(){self.call.show(&mut view);}
        for (stream,message) in [(&self.audio,"Check PulseAudio or PipeWire and restart sharing."),(&self.video,"Stop sharing and install the virtual camera in settings.")]{
            if stream.as_ref().is_some_and(|s|s.job.is_finished()){view["notice"]=json!(message);}
        }
        if let Some(r)=&self.radio{r.render(&mut view);}
        if let Some(p)=&self.parcel{p.view(&mut view);}
        view
    }
    pub async fn command(&mut self,action:&str,ws:&mut Socket)->Result<()>{
        if action=="call_button"&&self.audio.is_some()&&self.video.is_some(){self.call.toggle();}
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
                if msg.contains("video"){self.video.get_or_insert_with(||Stream::new(true));}
                if msg.contains("audio"){self.audio.get_or_insert_with(||Stream::new(false));}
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
                self.video.get_or_insert_with(||Stream::new(true)).push(data);
                if self.photo.as_ref().is_none_or(|(t,_)|t.elapsed().as_millis()>=200){
                    self.photo=Some((Instant::now(),STANDARD.encode(data)));
                }
            }
            2 if data.len()==1920=>{
                self.level=data.chunks_exact(2).map(|v|i16::from_le_bytes([v[0],v[1]]).unsigned_abs()).max().unwrap_or(0) as f64/32768.;
                self.audio.get_or_insert_with(||Stream::new(false)).push(data);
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
