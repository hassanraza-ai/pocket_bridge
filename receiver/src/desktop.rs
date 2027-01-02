use std::collections::HashMap;
use anyhow::{Result,ensure,bail};
use futures_util::StreamExt;
use zbus::{Connection,Proxy,zvariant::{OwnedObjectPath,OwnedValue,Value}};
use x11rb::{connection::Connection as XConnection,protocol::{xproto::ConnectionExt,xtest::ConnectionExt as _},rust_connection::RustConnection};

const SERVICE:&str="org.freedesktop.portal.Desktop";
const ROOT:&str="/org/freedesktop/portal/desktop";
const REMOTE:&str="org.freedesktop.portal.RemoteDesktop";
type Args<'a>=HashMap<&'a str,Value<'a>>;

async fn request(bus:&Connection,remote:&Proxy<'_>,name:&str,session:Option<&OwnedObjectPath>,mut args:Args<'_>)->Result<HashMap<String,OwnedValue>>{
    let id=format!("p{}",crate::network::secret::<16>());
    let sender=bus.unique_name().unwrap().as_str().trim_start_matches(':').replace('.',"_");
    let path=format!("{ROOT}/request/{sender}/{id}");
    let portal=Proxy::new(bus,SERVICE,path.as_str(),"org.freedesktop.portal.Request").await?;
    let mut responses=portal.receive_signal("Response").await?;
    args.insert("handle_token",Value::from(id));
    let handle:OwnedObjectPath=match session{
        None=>remote.call(name,&(args,)).await?,
        Some(session) if name=="Start"=>remote.call(name,&(session,"",args)).await?,
        Some(session)=>remote.call(name,&(session,args)).await?,
    };
    ensure!(handle.as_str()==path);
    let msg=responses.next().await.ok_or_else(||anyhow::anyhow!("portal closed"))?;
    let (code,result):(u32,HashMap<String,OwnedValue>)=msg.body().deserialize()?;
    ensure!(code==0,"permission denied");
    Ok(result)
}

pub enum Desktop {
    Wayland(Connection,OwnedObjectPath),
    X(RustConnection,HashMap<u32,(u8,bool)>),
}
impl Desktop{
    pub async fn open(mode:&str)->Result<Self>{
        if std::env::var_os("WAYLAND_DISPLAY").is_some() || std::env::var_os("DISPLAY").is_none(){
            let bus=Connection::session().await?;
            let remote=Proxy::new(&bus,SERVICE,ROOT,REMOTE).await?;
            let mask:u32=match mode{"touch"=>2,"remote"=>3,_=>1};
            let caps:u32=remote.get_property("AvailableDeviceTypes").await?;
            ensure!(caps&mask==mask);
            let id=format!("s{}",crate::network::secret::<16>());
            let mut result=request(&bus,&remote,"CreateSession",None,Args::from([("session_handle_token",Value::from(id))])).await?;
            let handle=String::try_from(result.remove("session_handle").ok_or_else(||anyhow::anyhow!("missing handle"))?)?;
            ensure!(handle.starts_with("/org/freedesktop/portal/desktop/session/"));
            let path=OwnedObjectPath::try_from(handle)?;
            request(&bus,&remote,"SelectDevices",Some(&path),Args::from([("types",Value::from(mask))])).await?;
            let mut result=request(&bus,&remote,"Start",Some(&path),Args::new()).await?;
            ensure!(u32::try_from(result.remove("devices").ok_or_else(||anyhow::anyhow!("missing devices"))?)?==mask);
            drop(remote);
            Ok(Self::Wayland(bus,path))
        }else{
            let (conn,_)=x11rb::connect(None)?;
            conn.xtest_get_version(2,2)?.reply()?;
            let setup=conn.setup();
            let min=setup.min_keycode;
            let map=conn.get_keyboard_mapping(min,setup.max_keycode-min+1)?.reply()?;
            let mut table=HashMap::new();
            for (n,row) in map.keysyms.chunks(map.keysyms_per_keycode as usize).enumerate(){
                for (level,&key) in row.iter().take(2).enumerate(){if key!=0{table.entry(key).or_insert((min+n as u8,level==1));}}
            }
            Ok(Self::X(conn,table))
        }
    }
    pub async fn emit(&self,event:Event)->Result<()> {
        match self{
            Self::Wayland(bus,path)=>{
                let p=Proxy::new(bus,SERVICE,ROOT,REMOTE).await?;
                let a=Args::new();
                let _:()=match event{
                    Event::Move(x,y)=>p.call("NotifyPointerMotion",&(path,a,x as f64,y as f64)).await?,
                    Event::Scroll(y)=>p.call("NotifyPointerAxisDiscrete",&(path,a,0u32,-(y as i32))).await?,
                    Event::Mouse(code,down)=>p.call("NotifyPointerButton",&(path,a,code,down as u32)).await?,
                    Event::Key(code,down)=>p.call("NotifyKeyboardKeysym",&(path,a,code as i32,down as u32)).await?,
                };
            }
            Self::X(c,keys)=>{
                let fire=|kind,code,x,y|->Result<()>{c.xtest_fake_input(kind,code,0,0,x,y,0)?.check()?;Ok(())};
                match event{
                    Event::Move(x,y)=>fire(6,1,x as i16,y as i16)?,
                    Event::Scroll(y)=>{let k=if y>0{4}else{5};fire(4,k,0,0)?;fire(5,k,0,0)?;}
                    Event::Mouse(k,down)=>fire(if down{4}else{5},if k==272{1}else{3},0,0)?,
                    Event::Key(k,down)=>{
                        let Some(&(code,shift))=keys.get(&k) else{bail!("key absent from layout")};
                        let modifier=keys.get(&0xffe1).map(|e|e.0);
                        if shift&&down{fire(2,modifier.ok_or_else(||anyhow::anyhow!("no shift"))?,0,0)?;}
                        fire(if down{2}else{3},code,0,0)?;
                        if shift&&!down{fire(3,modifier.unwrap_or(0),0,0)?;}
                    }
                }
                c.flush()?;
            }
        }
        Ok(())
    }
}

#[derive(Clone,Copy,Debug,PartialEq)]
pub enum Event {Move(i8,i8),Scroll(i8),Mouse(i32,bool),Key(u32,bool)}

pub fn decode(mode:&str,p:&[u8])->Result<Vec<Event>>{
    use Event::*;
    let mut out=Vec::new();
    let mut key=|k|{out.push(Key(k,true));out.push(Key(k,false));};
    match p{
        [4,op,x,y] if matches!(mode,"touch"|"remote")=>{
            let (x,y)=(*x as i8,*y as i8);
            match op{
                0 if x.unsigned_abs()<=80 && y.unsigned_abs()<=80=>out.push(Move(x,y)),
                1 if x==0 && y.unsigned_abs()==1=>out.push(Scroll(y)),
                2..=6 if (x,y)==(0,0)=>{
                    let button=if *op==3{273}else{272};
                    if *op<=4{out.push(Mouse(button,true))}
                    if matches!(op,2|3|5){out.push(Mouse(button,false))}
                }
                _=>bail!("bad mouse")
            }
        }
        [11,op,tail @ ..] if matches!(mode,"keys"|"remote")=>{
            match op {
                0 if (1..=96).contains(&tail.len()) && tail.iter().all(|c|(32..=126).contains(c))=>for &c in tail{key(c as u32)},
                1..=13 if tail.is_empty()=>key([0xff0d,0xff08,0xff09,0xff1b,0xff51,0xff53,0xff52,0xff54,0xffff,0xff50,0xff57,0xff55,0xff56][*op as usize-1]),
                32..=37 if tail.is_empty()=>{
                    let c=b"acvxzf"[*op as usize-32] as u32;
                    out.extend([Key(0xffe3,true),Key(c,true),Key(c,false),Key(0xffe3,false)]);
                }
                _=>bail!("bad key"),
            }
        }
        [14,i @ 0..=3] if mode=="slides"=>key([0xff56,0xff55,98,0xff1b][*i as usize]),
        [14,i @ 16..=19] if mode=="media"=>key([0x1008ff14,0x1008ff16,0x1008ff17,0x1008ff15][*i as usize-16]),
        _=>bail!("unapproved input kind"),
    }
    Ok(out)
}

#[test]
fn least_privilege(){
    assert!(decode("touch",&[11,1]).is_err());
    assert!(decode("keys",&[4,4,0,0]).is_err());
    assert!(decode("media",&[14,0]).is_err());
    assert_eq!(decode("remote",&[11,0,65,98]).unwrap().len(),4);
    assert!(decode("remote",&[11,0,10]).is_err());
}
