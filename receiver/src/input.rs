use crate::{controller,desktop::{Desktop,decode},send,network::Socket};
use anyhow::{ensure,Result};
use serde_json::{Value,json};
use std::{collections::HashMap,process::Stdio};
use tokio::{process::{Command,Child},time::{Instant,timeout,Duration},io::{AsyncWriteExt,AsyncBufReadExt,BufReader},task::JoinHandle};

enum Backend {Desktop(Desktop),Controller(Child)}
impl Backend {
    async fn open(mode:String)->Result<Self>{
        if !matches!(mode.as_str(),"game"|"tablet"){return Ok(Self::Desktop(Desktop::open(&mode).await?))}
        let exe=std::env::current_exe()?;
        let mut cmd=if std::fs::OpenOptions::new().write(true).open("/dev/uinput").is_ok(){Command::new(exe)}
        else{
            ensure!(exe==std::path::Path::new("/usr/lib/pocketbridge/PocketBridge"));
            let mut c=Command::new("/usr/bin/pkexec");
            c.arg("--disable-internal-agent").arg(exe);c
        };
        let mut child=cmd.args(["--controller",&mode]).kill_on_drop(true).stdin(Stdio::piped()).stdout(Stdio::piped()).spawn()?;
        let mut line=String::new();
        BufReader::new(child.stdout.take().unwrap()).read_line(&mut line).await?;
        ensure!(line=="READY\n");
        Ok(Self::Controller(child))
    }
    async fn apply(&mut self,mode:&str,packet:&[u8])->Result<()>{
        match self{
            Self::Desktop(d)=>{
                for event in decode(mode,packet)?{d.emit(event).await?;}
            }
            Self::Controller(c)=>{
                ensure!(controller::valid(mode,packet));
                c.stdin.as_mut().unwrap().write_all(packet).await?;
            }
        }
        Ok(())
    }
}
#[derive(Default)]
pub struct Input{
    kind:String,state:&'static str,opened:HashMap<String,Backend>,job:Option<JoinHandle<Result<Backend>>>,
    requested:Option<Instant>,held:Option<Instant>,button:Option<Instant>,
}
impl Drop for Input{fn drop(&mut self){if let Some(task)=self.job.take(){task.abort();}}}
impl Input{
    pub fn present(&self,view:&mut Value){
        if self.kind.is_empty(){return}
        let name=match self.kind.as_str(){"touch"=>"touchpad","remote"=>"mouse and keyboard","keys"=>"keyboard","game"=>"gamepad","tablet"=>"drawing tablet","slides"=>"slide remote",_=>"media remote"};
        view["input"]=json!(format!("{name} · {}",self.state));
        if self.state=="pending"{
            view["pending"]=json!(true);
            view["buttons"]["allow_input"]=json!(format!("Allow {name}"));
            view["buttons"]["decline_input"]=json!("Decline");
        }
        if self.state=="active"{view["buttons"]["revoke"]=json!("Revoke control");}
        if self.state=="opening"{view["detail"]=json!("Confirm the system permission dialog.");}
    }
    async fn reply(&self,ws:&mut Socket)->Result<()>{send(ws,&format!("input:{}",self.state)).await}
    pub async fn request(&mut self,kind:&str,ws:&mut Socket)->Result<()>{
        ensure!(self.kind.is_empty()&&matches!(kind,"touch"|"remote"|"keys"|"game"|"tablet"|"media"|"slides"));
        self.kind=kind.into();self.requested=Some(Instant::now());
        self.state=if self.opened.contains_key(kind){"active"}else{"pending"};
        self.reply(ws).await
    }
    pub async fn action(&mut self,key:&str,ws:&mut Socket)->Result<()>{
        match key{
            "allow_input" if self.state=="pending"=>{
                self.state="opening";
                let mode=self.kind.clone();
                self.job=Some(tokio::spawn(async move{Backend::open(mode).await}));
            }
            "decline_input" if self.state=="pending"=>self.state="declined",
            "revoke" if self.state=="active"=>{self.neutral().await;self.opened.remove(&self.kind);self.state="revoked";}
            "clear_inputs"=>{self.opened.clear();return Ok(())}
            "input:check" if !self.kind.is_empty()=>{},
            _=>return Ok(())
        }
        self.reply(ws).await
    }
    pub async fn poll(&mut self,ws:&mut Socket)->Result<bool>{
        if self.held.is_some_and(|time|time.elapsed()>Duration::from_millis(800)){self.neutral().await;}
        if matches!(self.state,"pending"|"opening")&&self.requested.is_some_and(|t|t.elapsed().as_secs()>=if matches!(self.kind.as_str(),"game"|"tablet"){90}else{45}){
            if let Some(t)=self.job.take(){t.abort();}
            self.state="expired";
        }else if self.job.as_ref().is_some_and(|t|t.is_finished()){
            if let Ok(Ok(backend))=self.job.take().unwrap().await{
                self.opened.insert(self.kind.clone(),backend);self.state="active";
            }else{self.state="unavailable";}
        }else{return Ok(false)}
        self.reply(ws).await?;
        Ok(true)
    }
    pub fn remembered(&self)->bool{!self.opened.is_empty()}
    pub async fn packet(&mut self,p:&[u8],ws:&mut Socket)->Result<()>{
        ensure!(self.state=="active");
        if p[0]==14 && self.button.is_some_and(|at|at.elapsed()<Duration::from_millis(100)){return Ok(())}
        let backend=self.opened.get_mut(&self.kind).unwrap();
        timeout(Duration::from_secs(2),backend.apply(&self.kind,p)).await??;
        match p{
            [4,4,..]|[7,..]|[9,..]=>self.held=Some(Instant::now()),
            [4,6,..] if self.held.is_some()=>self.held=Some(Instant::now()),
            [4,5,..]=>self.held=None,
            [11,..]=>send(ws,"keys:sent").await?,
            [14,..]=>{self.button=Some(Instant::now());send(ws,"buttons:sent").await?;}
            _=>{}
        }
        Ok(())
    }
    async fn neutral(&mut self){
        if self.held.take().is_none(){return}
        if let Some(backend)=self.opened.get_mut(&self.kind){
            let zero:&[u8]=match self.kind.as_str(){"game"=>&[7,0,0,0],"tablet"=>&[9,0,0,0,0,0,0,0],_=>&[4,5,0,0]};
            let _=timeout(Duration::from_secs(1),backend.apply(&self.kind,zero)).await;
        }
    }
    pub async fn reset(&mut self){
        self.neutral().await;
        let saved=std::mem::take(&mut self.opened);
        *self=Self::default();self.opened=saved;
    }
}
