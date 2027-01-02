use anyhow::{ensure,Result};
use tokio::process::Command;
use serde_json::{json,Value};
pub fn command()->Result<Command>{
    let path=std::env::current_exe()?.parent().unwrap().join(if cfg!(target_os="macos"){"../Resources/Compatibility"}else{"Compatibility"})
        .join(if cfg!(windows){"PocketBridge.exe"}else{"PocketBridge"});
    ensure!(path.is_file());
    #[allow(unused_mut)]
    let mut cmd=Command::new(path);
    #[cfg(windows)] cmd.creation_flags(0x08000000);
    Ok(cmd)
}
#[derive(Default)]
pub struct Outputs{
    cameras:Vec<String>,cables:Vec<String>,camera:usize,audio:usize,confirmed:bool,
}
impl Outputs{
    pub async fn scan()->Result<Self>{
        let data=tokio::time::timeout(std::time::Duration::from_secs(35),command()?.arg("--studio-inventory").kill_on_drop(true).output()).await??;
        ensure!(data.status.success());
        let (cameras,cables)=serde_json::from_slice(&data.stdout)?;
        Ok(Self{cameras,cables,..Default::default()})
    }
    pub fn present(&self,v:&mut Value){
        for (key,items,index,default) in [("camera",&self.cameras,self.camera,"Camera · preview only"),("audio",&self.cables,self.audio,"Microphone · meter only")]{
            if items.is_empty(){continue}
            let mut labels=vec![default.to_string()];
            labels.extend(items.iter().cloned());
            v["options"][key]=json!({"values":labels,"index":index});
        }
        if self.audio>0 && !self.confirmed{
            v["buttons"]["confirm"]=json!("Confirm selected audio cable");
            v["notice"]=json!("Confirm the playback endpoint before routing microphone audio. No default speakers are used.");
        }
    }
    pub fn change(&mut self,action:&str){
        if action=="confirm"&&self.audio>0 {self.confirmed=true;}
        if let Some((name,index))=action.split_once('/'){
            if let Ok(n)=index.parse::<usize>(){
                match name{
                    "camera" if n<=self.cameras.len()=>self.camera=n,
                    "audio" if n<=self.cables.len()=>{self.audio=n;self.confirmed=false;}
                    _=>{}
                }
            }
        }
    }
    pub fn devices(&self)->crate::devices::Devices{
        let mut devices=crate::devices::Devices::default();
        devices.camera=self.cameras.get(self.camera.wrapping_sub(1)).cloned();
        if self.confirmed{devices.cable=self.cables.get(self.audio.wrapping_sub(1)).cloned();}
        devices
    }
}
#[test]
fn no_implicit_audio(){
    let mut d=Outputs{cables:vec!["one".into(),"two".into()],..Default::default()};
    d.change("audio/1");assert!(d.devices().cable.is_none());
    d.change("confirm");assert_eq!(d.devices().cable.as_deref(),Some("one"));
    d.change("audio/2");assert!(d.devices().cable.is_none());
}
