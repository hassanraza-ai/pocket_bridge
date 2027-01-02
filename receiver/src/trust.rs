use anyhow::{Result,ensure};
use hmac::{Hmac,Mac};
use sha2::Sha256;
use std::{path::PathBuf,os::unix::fs::{MetadataExt,OpenOptionsExt,DirBuilderExt},fs,io::Write,process::{Command,Stdio}};
use crate::network::secret;

#[derive(Default)]
pub struct Trust {pub key:Option<String>,pub item:Option<String>}
fn path()->Result<PathBuf>{
    Ok(PathBuf::from(std::env::var("HOME")?).join(".config/pocketbridge/tether.key"))
}
fn valid(s:&str,len:usize)->bool{s.len()==len && s.bytes().all(|b|b.is_ascii_hexdigit()&&!b.is_ascii_uppercase())}
fn keyring(op:&str,id:&str,data:&str)->Result<String>{
    let mut cmd=Command::new("/usr/bin/secret-tool");
    cmd.arg(op);
    if op=="store"{cmd.arg("--label=PocketBridge USB phone");}
    let mut p=cmd.args(["application","ai.hassanraza.PocketBridge","pairing",id])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn()?;
    p.stdin.take().unwrap().write_all(data.as_bytes())?;
    let out=p.wait_with_output()?;
    ensure!(out.status.success(),"keyring unavailable");
    Ok(String::from_utf8(out.stdout)?.trim_end().to_owned())
}
impl Trust {
    pub fn load()->Result<Self>{
        let path=path()?;
        let meta=match path.symlink_metadata(){Err(e) if e.kind()==std::io::ErrorKind::NotFound=>return Ok(Self::default()),value=>value?};
        ensure!(meta.is_file() && meta.uid()==unsafe{libc::getuid()} && meta.mode()&0o077==0 && meta.len()<=128);
        let data=fs::read_to_string(path)?;
        let (key,item)=if let Some(id)=data.strip_prefix("secret-service:v1:"){
            ensure!(valid(id,32));
            (keyring("lookup",id,"")?,Some(id.to_owned()))
        }else{(data,None)};
        ensure!(valid(&key,64));
        Ok(Self{key:Some(key),item})
    }
    pub fn save(&mut self,key:String,protect:bool)->Result<()>{
        ensure!(valid(&key,64));
        let dest=path()?;
        fs::DirBuilder::new().recursive(true).mode(0o700).create(dest.parent().unwrap())?;
        let temp=dest.with_extension(secret::<12>());
        let mut f=fs::OpenOptions::new().write(true).create_new(true).mode(0o600).open(&temp)?;
        let id=if protect{Some(secret::<16>())}else{None};
        let result=(||->Result<()>{
            if let Some(i)=&id{
                keyring("store",i,&key)?;
                write!(f,"secret-service:v1:{i}")?;
            }else{f.write_all(key.as_bytes())?;}
            f.sync_all()?;
            fs::rename(&temp,&dest)?;
            Ok(())
        })();
        if result.is_err(){let _=fs::remove_file(temp);if let Some(i)=&id{let _=keyring("clear",i,"");}}
        result?;
        if let Some(old)=self.item.take(){let _=keyring("clear",&old,"");}
        self.key=Some(key);self.item=id;
        Ok(())
    }
    pub fn forget(&mut self)->Result<()>{
        fs::remove_file(path()?)?;
        self.key=None;
        if let Some(id)=self.item.take(){keyring("clear",&id,"")?;}
        Ok(())
    }
    pub fn tag(&self,text:&str)->Option<String>{
        let mut mac=Hmac::<Sha256>::new_from_slice(self.key.as_ref()?.as_bytes()).ok()?;
        mac.update(text.as_bytes());Some(hex::encode(mac.finalize().into_bytes()))
    }
}
