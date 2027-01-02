//! Only the active, approved tool can generate local input.
use crate::{network::Socket,send};
use anyhow::{ensure,Result,bail};
use enigo::{Enigo,Settings,Button,Direction,Axis,Coordinate,Mouse,Keyboard,Key};
use serde_json::{json,Value};
use std::{collections::HashSet,time::Instant};

#[derive(Default)]
pub struct Input {
    accepted:HashSet<String>, mode:String, state:&'static str,
    pending:Option<Instant>, drag:Option<Instant>, device:Option<Enigo>,
}
impl Drop for Input {fn drop(&mut self){self.release();}}
impl Input {
    fn release(&mut self){
        if self.drag.take().is_some(){
            if let Some(d)=self.device.as_mut(){let _=d.button(Button::Left,Direction::Release);}
        }
    }
    pub async fn reset(&mut self){
        self.release();
        self.pending=None;self.state="";self.mode.clear();self.device=None;
    }
    pub fn remembered(&self)->bool{!self.accepted.is_empty()}
    pub fn present(&self,v:&mut Value){
        if self.mode.is_empty(){return}
        let label=match self.mode.as_str(){"remote"=>"mouse and keyboard","keys"=>"keyboard","touch"=>"touchpad","slides"=>"slide remote",_=>"media keys"};
        v["input"]=json!(format!("{label} · {}",self.state));
        if self.pending.is_some(){
            v["pending"]=json!(true);
            v["buttons"]["allow_input"]=json!(format!("Allow {label}"));
            v["buttons"]["decline_input"]=json!("Decline");
        }
        if self.state=="active"{v["buttons"]["revoke"]=json!("Revoke control");}
        if self.state=="unavailable"{v["notice"]=json!("Check desktop accessibility permissions and retry.");}
    }
    async fn reply(&self,ws:&mut Socket)->Result<()>{send(ws,&format!("input:{}",self.state)).await}
    fn approve(&mut self){
        self.pending=None;
        self.device=Enigo::new(&Settings::default()).ok();
        if self.device.is_some(){self.accepted.insert(self.mode.clone());self.state="active";}
        else{self.state="unavailable";self.accepted.remove(&self.mode);}
    }
    pub async fn request(&mut self,kind:&str,ws:&mut Socket)->Result<()>{
        ensure!(self.mode.is_empty());
        if !matches!(kind,"remote"|"keys"|"touch"|"slides"|"media"){return send(ws,"input:unavailable").await}
        self.mode=kind.into();
        if self.accepted.contains(kind){self.approve();}
        else{self.pending=Some(Instant::now());self.state="pending";}
        self.reply(ws).await
    }
    pub async fn action(&mut self,key:&str,ws:&mut Socket)->Result<()>{
        match key {
            "allow_input" if self.pending.is_some()=>self.approve(),
            "decline_input" if self.pending.is_some()=>{self.pending=None;self.state="declined";}
            "clear_inputs"=>{self.accepted.clear();return Ok(())}
            "revoke"=>{self.release();self.device=None;self.accepted.remove(&self.mode);self.state="revoked";}
            "input:check" if !self.mode.is_empty()=>{},
            _=>return Ok(()),
        }
        self.reply(ws).await
    }
    pub async fn poll(&mut self,ws:&mut Socket)->Result<bool>{
        if self.drag.is_some_and(|t|t.elapsed().as_millis()>=800){self.release();}
        if self.pending.is_some_and(|t|t.elapsed().as_secs()>=45){
            self.pending=None;self.state="expired";self.reply(ws).await?;return Ok(true)
        }
        Ok(false)
    }
    pub async fn packet(&mut self,p:&[u8],ws:&mut Socket)->Result<()>{
        ensure!(self.state=="active");
        let d=self.device.as_mut().ok_or_else(||anyhow::anyhow!("no device"))?;
        use Direction::{Click,Press,Release};
        match p{
            [4,op,x,y] if matches!(self.mode.as_str(),"touch"|"remote")=>{
                let (x,y)=(*x as i8,*y as i8);
                match op{
                    0 if x.unsigned_abs()<=80&&y.unsigned_abs()<=80=>d.move_mouse(x as i32,y as i32,Coordinate::Rel)?,
                    1 if x==0&&y.unsigned_abs()==1=>d.scroll(-(y as i32),Axis::Vertical)?,
                    2..=6 if (x,y)==(0,0)=>match op{
                        2=>d.button(Button::Left,Click)?,
                        3=>d.button(Button::Right,Click)?,
                        4=>{d.button(Button::Left,Press)?;self.drag=Some(Instant::now());}
                        5=>self.release(),
                        _=>if self.drag.is_some(){self.drag=Some(Instant::now())}
                    },
                    _=>bail!("invalid motion")
                }
            }
            [11,op,tail @ ..] if matches!(self.mode.as_str(),"keys"|"remote")=>{
                match op{
                    0 if (1..=96).contains(&tail.len())&&tail.iter().all(|b|(32..=126).contains(b))=>d.text(std::str::from_utf8(tail)?)?,
                    1..=13 if tail.is_empty()=>d.key([Key::Return,Key::Backspace,Key::Tab,Key::Escape,Key::LeftArrow,Key::RightArrow,Key::UpArrow,Key::DownArrow,Key::Delete,Key::Home,Key::End,Key::PageUp,Key::PageDown][*op as usize-1],Click)?,
                    32..=37 if tail.is_empty()=>{
                        let modifier=if cfg!(target_os="macos"){Key::Meta}else{Key::Control};
                        d.key(modifier,Press)?;
                        let res=d.key(Key::Unicode(b"acvxzf"[*op as usize-32] as char),Click);
                        d.key(modifier,Release)?;res?;
                    }
                    _=>bail!("invalid key")
                }
                send(ws,"keys:sent").await?;
            }
            [14,id] if self.mode=="slides"&&*id<4=>{
                d.key([Key::PageDown,Key::PageUp,Key::Unicode('b'),Key::Escape][*id as usize],Click)?;
                send(ws,"buttons:sent").await?;
            }
            [14,id] if self.mode=="media"&&(16..=19).contains(id)=>{
                d.key([Key::MediaPlayPause,Key::MediaPrevTrack,Key::MediaNextTrack,Key::VolumeMute][*id as usize-16],Click)?;
                send(ws,"buttons:sent").await?;
            }
            _=>bail!("out of scope")
        }
        Ok(())
    }
}
