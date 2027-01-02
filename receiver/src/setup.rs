use anyhow::{ensure,Result};
use std::{path::{Path,PathBuf},process::{Command,Stdio},fs};
use serde_json::{json,Value};
const SERVICE:&str="pocketbridge-camera.service";
const EXE:&str="/usr/lib/pocketbridge/PocketBridge";
fn camera()->bool{
    fs::read_dir("/sys/devices/virtual/video4linux").into_iter().flatten().flatten()
        .filter(|e|fs::read_to_string(e.path().join("name")).unwrap_or_default().trim()=="PocketBridge").count()==1
}
fn fixed(tool:&str,args:&[&str])->bool{
    Command::new(tool).args(args).current_dir("/").env_clear().env("PATH","/usr/sbin:/usr/bin:/sbin:/bin")
        .env("HOME","/root").env("DEBIAN_FRONTEND","noninteractive").env("LC_ALL","C")
        .stdin(Stdio::null()).stdout(Stdio::null()).status().is_ok_and(|s|s.success())
}
pub fn admin(action:&str)->Result<()>{
    ensure!(unsafe{libc::geteuid()}==0 && std::env::current_exe()?==Path::new(EXE));
    ensure!(matches!(action,"install"|"install-boot"|"disable-boot"));
    unsafe{libc::umask(0o022);}
    let distro=fs::read_to_string("/etc/os-release")?;
    ensure!(distro.lines().any(|l|matches!(l,"ID=debian"|"ID=ubuntu"|"ID=\"debian\""|"ID=\"ubuntu\"")));
    if action=="disable-boot"{ensure!(fixed("/usr/bin/systemctl",&["disable",SERVICE]));return Ok(())}
    let loaded=Path::new("/sys/module/v4l2loopback");
    if !loaded.exists(){
        if !fixed("/sbin/modinfo",&["v4l2loopback"]){
            let raw=fs::read_to_string("/proc/sys/kernel/osrelease")?;
            let kernel=raw.trim();
            ensure!(!kernel.is_empty()&&kernel.bytes().all(|b|b.is_ascii_alphanumeric()||b".+-_".contains(&b)));
            let headers=format!("linux-headers-{kernel}");
            let mut args=vec!["--no-remove","--no-install-recommends","-y","install","v4l2loopback-dkms"];
            if !Path::new("/lib/modules").join(kernel).join("build/Makefile").is_file(){args.push(&headers);}
            ensure!(fixed("/usr/bin/apt-get",&args));
        }
        ensure!(fixed("/sbin/modprobe",&["--first-time","v4l2loopback","devices=1","card_label=PocketBridge","exclusive_caps=1"]));
    }
    ensure!(camera());
    if action=="install-boot"{ensure!(fixed("/usr/bin/systemctl",&["enable",SERVICE]));}
    Ok(())
}
fn login()->Result<PathBuf>{
    Ok(PathBuf::from(std::env::var("HOME")?).join(".config/autostart/pocketbridge.desktop"))
}
fn toggle()->Result<()>{
    let dest=login()?;
    if dest.exists(){
        let data=fs::read_to_string(&dest)?;
        ensure!(data.lines().any(|l|l=="Exec=pocketbridge-desktop"));
        fs::remove_file(dest)?;
    }else{
        fs::create_dir_all(dest.parent().unwrap())?;
        let mut temp=tempfile::NamedTempFile::new_in(dest.parent().unwrap())?;
        std::io::Write::write_all(&mut temp,b"[Desktop Entry]\nType=Application\nName=PocketBridge\nExec=pocketbridge-desktop\n")?;
        temp.persist_noclobber(dest)?;
    }
    Ok(())
}
#[derive(Default)]
pub struct Settings{
    job:Option<std::process::Child>,notice:String,
}
impl Settings{
    pub fn view(&mut self,v:&mut Value){
        if let Some(job)=&mut self.job{
            if let Ok(Some(status))=job.try_wait(){
                self.job=None;
                self.notice=if status.success(){"Device setup completed."}else{"Setup cancelled or failed. Check kernel headers, Secure Boot and existing loopback devices."}.into();
            }
        }
        if !self.notice.is_empty(){v["notice"]=json!(self.notice);}
        if v["pending"]==true{return}
        v["buttons"]["autostart"]=json!(if login().is_ok_and(|p|p.exists()){"Disable launch at login"}else{"Launch at login"});
        if self.job.is_none() && !v["disconnect"].as_bool().unwrap_or(false){
            if !camera(){v["buttons"]["install"]=json!("Install virtual camera");}
            v["buttons"]["install-boot"]=json!("Set up camera at boot");
            v["buttons"]["disable-boot"]=json!("Disable camera at boot");
        }
    }
    pub fn action(&mut self,key:&str){
        if key=="autostart"{
            self.notice=if toggle().is_ok(){"Login preference updated."}else{"Could not change login preference."}.into();
        }
        if self.job.is_none()&&matches!(key,"install"|"install-boot"|"disable-boot"){
            self.job=Command::new("/usr/bin/pkexec").args(["--disable-internal-agent",EXE,"--setup",key]).stdin(Stdio::null()).stdout(Stdio::null()).spawn().ok();
            self.notice=if self.job.is_some(){"Waiting for system setup…"}else{"System setup is unavailable."}.into();
        }
    }
}
