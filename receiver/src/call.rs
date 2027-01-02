use anyhow::{ensure,bail,Result};
use serde_json::Value;
use tokio::{io::{AsyncReadExt,AsyncWriteExt},net::TcpListener,process::Command,time::{Duration,timeout}};
use std::{process::Stdio,path::Path};

async fn measure()->Result<String>{
    let chrome=["/usr/bin/google-chrome","/usr/bin/chromium","/usr/bin/chromium-browser"].into_iter()
        .find(|p|Path::new(p).is_file()).ok_or_else(||anyhow::anyhow!("missing"))?;
    let listener=TcpListener::bind("127.0.0.1:0").await?;
    let host=listener.local_addr()?.to_string();
    let path=format!("/{}",crate::network::secret::<24>());
    let profile=tempfile::tempdir()?;
    let mut child=Command::new(chrome).args(["--headless=new","--no-first-run","--disable-background-networking",
        "--disable-sync","--disable-extensions","--disable-component-update","--disable-default-apps","--no-proxy-server",
        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1","--autoplay-policy=no-user-gesture-required",
        "--use-fake-ui-for-media-stream",&format!("--user-data-dir={}",profile.path().display()),
        &format!("http://{host}{path}")]).kill_on_drop(true).stdin(Stdio::null()).stderr(Stdio::null()).stdout(Stdio::null()).spawn()?;
    let mut served=false;
    loop{
        let (mut socket,_)=listener.accept().await?;
        let mut buf=[0u8;8192];
        let mut count=0;
        let Some(end)=(loop{
            let Ok(Ok(n))=timeout(Duration::from_secs(1),socket.read(&mut buf[count..])).await else{break None};
            if n==0{break None}
            count+=n;
            if let Some(i)=buf[..count].windows(4).position(|p|p==b"\r\n\r\n"){break Some(i+4)}
        }) else{continue};
        let header=String::from_utf8_lossy(&buf[..end]);
        if !header.lines().any(|l|l.eq_ignore_ascii_case(&format!("Host: {host}"))){continue}
        if !served&&header.starts_with(&format!("GET {path} HTTP/1.1\r\n")){
            served=true;
            let body=format!("<!doctype html><title>Call check</title><link rel=icon href=data:,><script>{}</script>",include_str!("call.js"));
            let response=format!("HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nCache-Control: no-store\r\nContent-Security-Policy: default-src 'none'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:\r\nConnection: close\r\nContent-Length: {}\r\n\r\n{body}",body.len());
            socket.write_all(response.as_bytes()).await?;
        }else if served && header.starts_with(&format!("POST {path}/result HTTP/1.1\r\n")) &&
            header.lines().any(|l|l.eq_ignore_ascii_case(&format!("Origin: http://{host}"))){
            let size=header.lines().find_map(|l|l.to_ascii_lowercase().strip_prefix("content-length: ")?.parse::<usize>().ok()).unwrap_or(0);
            ensure!((1..=2048).contains(&size)&&end+size<=buf.len()&&count<=end+size);
            socket.read_exact(&mut buf[count..end+size]).await?;
            let result:Value=serde_json::from_slice(&buf[end..end+size])?;
            let _=child.kill().await;
            if result["error"]==true{bail!("capture")}
            let fps=result["browserFps"].as_f64().unwrap_or_default();
            let changed=result["changedPreviewFps"].as_f64().unwrap_or_default();
            let gap=result["p95FrameGapMs"].as_f64().unwrap_or_default();
            let signal=if result["aboveMinus50dB"].as_u64().unwrap_or(0)>0{"Audio detected"}else{"No audible signal"};
            return Ok(format!("Browser {fps:.1} fps · {changed:.1} changed fps · 95% of frame gaps ≤ {gap:.0} ms · {signal}"))
        }
    }
}
#[derive(Default)]
pub struct Call{
    job:Option<tokio::task::JoinHandle<std::result::Result<Result<String>,tokio::time::error::Elapsed>>>,result:String,
}
impl Call{
    pub fn toggle(&mut self){
        if let Some(task)=self.job.take(){task.abort();self.result="Call check cancelled.".into();return}
        self.result="Checking Chrome or Chromium. Speak and move for five seconds…".into();
        self.job=Some(tokio::spawn(timeout(Duration::from_secs(22),measure())));
    }
    pub async fn poll(&mut self){
        if self.job.as_ref().is_some_and(|j|j.is_finished()){
            self.result=match self.job.take().unwrap().await{
                Ok(Ok(Ok(summary)))=>summary,
                Ok(Ok(Err(e))) if e.to_string()=="missing"=>"Install Chrome or Chromium to test the browser.".into(),
                _=>"Browser check failed. Check both PocketBridge devices, permissions and browser availability.".into()
            };
        }
    }
    pub fn show(&self,v:&mut Value){
        v["buttons"]["call_button"]=serde_json::json!(if self.job.is_some(){"Cancel test"}else{"Test my call"});
        v["health"]=serde_json::json!(self.result);
    }
}
impl Drop for Call{fn drop(&mut self){if let Some(job)=self.job.take(){job.abort();}}}
