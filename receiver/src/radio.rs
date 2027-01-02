use crate::{network::Socket,send};
use serde_json::{Value,json};
use anyhow::{Result,ensure,bail};
#[derive(Default)]
pub struct Radio{
    hotspot:String,report:String,stage:String,devices:Vec<(String,String)>,index:usize,
}
impl Radio{
    pub fn render(&self,v:&mut Value){
        v["headline"]=json!("Bluetooth and hotspot");
        v["extra"]=json!(format!("Hotspot {} · {}\nBluetooth {}",self.hotspot,self.report,self.stage));
        if !matches!(self.stage.as_str(),"confirm"|"reading"|"scanning"|"unsupported"){
            v["buttons"]["radio_scan"]=json!("Scan for accessories");
            if !self.devices.is_empty(){
                v["options"]["radio_list"]=json!({"index":self.index,"values":self.devices.iter().map(|p|&p.1).collect::<Vec<_>>()});
                v["buttons"]["radio_read"]=json!("Read accessory battery");
            }
        }
    }
    pub async fn command(&mut self,key:&str,arg:&str,ws:&mut Socket)->Result<()>{
        match key{
            "radio_scan"=>{self.index=0;self.devices.clear();self.stage="confirm".into();send(ws,"radios:scan").await?;}
            "radio_list"=>{let n=arg.parse::<usize>()?;ensure!(n<self.devices.len());self.index=n;}
            "radio_read"=>if let Some((id,_))=self.devices.get(self.index){self.stage="confirm".into();send(ws,&format!("radios:read:{id}")).await?;},
            _=>{}
        }
        Ok(())
    }
    pub fn receive(&mut self,data:&str)->Result<()>{
        ensure!(data.len()<96);
        match data{
            "report:legacy"|"report:unavailable"|"report:listening"=>self.report=data[7..].into(),
            "hotspot:on"|"hotspot:off"|"hotspot:unknown"=>self.hotspot=data[8..].into(),
            "denied"|"unavailable"|"unsupported"|"expired"|"off"|"failed"|"missing"=>self.stage=data.into(),
            "scanning"|"reading" if self.stage=="confirm"=>self.stage=data.into(),
            "done" if self.stage=="scanning"=>self.stage=data.into(),
            s if self.stage=="scanning"&&s.starts_with("device:")=>{
                let (id,name)=s[7..].split_once(':').ok_or_else(||anyhow::anyhow!("missing name"))?;
                ensure!(id.len()==16&&id.bytes().all(|b|b.is_ascii_hexdigit())&&self.devices.len()<8);
                ensure!((1..=32).contains(&name.len())&&name.bytes().all(|c|c.is_ascii_alphanumeric()||b" ._()-".contains(&c)));
                self.devices.push((id.into(),name.into()));
            }
            s if self.stage=="reading"&&s.starts_with("battery:")=>{
                let level=s[8..].parse::<u8>()?;ensure!(level<=100);self.stage=format!("battery {level}%");
            }
            _=>bail!("radio protocol")
        }
        Ok(())
    }
}