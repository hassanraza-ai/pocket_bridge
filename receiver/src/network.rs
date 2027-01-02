use anyhow::{ensure, Result};
use rand::{rngs::OsRng, RngCore};
use sha2::{Sha256,Digest};
use std::{net::Ipv4Addr, path::Path, process::Command, sync::Arc};
use tokio::{net::TcpStream, io::{BufReader,AsyncBufReadExt,AsyncWriteExt}};
use tokio_rustls::{rustls::{ServerConfig,pki_types::PrivatePkcs8KeyDer},TlsAcceptor,server::TlsStream};
use tokio_tungstenite::{WebSocketStream,accept_hdr_async_with_config,tungstenite::{
    handshake::server::{Request,Response}, protocol::WebSocketConfig}};

pub type Socket = WebSocketStream<BufReader<TlsStream<TcpStream>>>;
pub fn secret<const N: usize>() -> String {
    let mut bytes = [0;N];
    OsRng.fill_bytes(&mut bytes);
    hex::encode(bytes)
}

#[derive(PartialEq,Eq,Clone,Debug)]
pub struct Route {
    pub local: Ipv4Addr, pub peer: Ipv4Addr, pub interface: String, pub lan: Option<(u32,u64,String)>
}

pub fn tether() -> Option<Route> {
    let routes = std::fs::read_to_string("/proc/net/route").ok()?;
    let mut found = vec![];
    for row in routes.lines().skip(1) {
        let f: Vec<_> = row.split_whitespace().collect();
        if f.len()<8 || f[1]!="00000000" || u32::from_str_radix(f[3],16).unwrap_or(0)&3!=3 {continue}
        let name = f[0];
        let Some(driver) = Path::new("/sys/class/net").join(name).join("device/driver").canonicalize().ok() else {continue};
        if !matches!(driver.file_name()?.to_str()?, "rndis_host"|"cdc_ncm"|"cdc_ether") {continue}
        let peer = Ipv4Addr::from(u32::from_le(u32::from_str_radix(f[2],16).ok()?));
        let info = Command::new("ip").args(["-j","-4","addr","show","dev",name,"up"]).output().ok()?;
        let data: serde_json::Value = serde_json::from_slice(&info.stdout).ok()?;
        for addr in data[0]["addr_info"].as_array()? {
            let local:Ipv4Addr = addr["local"].as_str()?.parse().ok()?;
            let prefix=addr["prefixlen"].as_u64()?;
            if !(8..=30).contains(&prefix) {continue}
            let mask = u32::MAX << (32-prefix);
            if peer.is_private() && local.is_private() && local!=peer && (u32::from(local)^u32::from(peer))&mask==0 {
                found.push(Route{local,peer,interface:name.into(),lan:None});
            }
        }
    }
    if found.len()==1 {found.pop()} else {None}
}

pub struct Endpoint {
    pub tls: TlsAcceptor, pub origin:String, pub url:String,
}
impl Endpoint {
    pub fn new(route:&Route) -> Result<Self> {
        let rcgen::CertifiedKey {cert,key_pair}=rcgen::generate_simple_self_signed(vec![route.local.to_string()])?;
        let fingerprint=hex::encode(Sha256::digest(cert.der()));
        let config=ServerConfig::builder_with_provider(Arc::new(tokio_rustls::rustls::crypto::ring::default_provider())).with_safe_default_protocol_versions()?.with_no_client_auth()
            .with_single_cert(vec![cert.der().clone()],PrivatePkcs8KeyDer::from(key_pair.serialize_der()).into())?;
        let origin=format!("https://{}:8443",route.local);
        let scheme=if route.local.is_loopback() {"usb1"} else if route.lan.is_some() {"pb1"} else {"pbt1"};
        Ok(Self {tls:TlsAcceptor::from(Arc::new(config)), url:format!("{origin}/#{scheme}={fingerprint}"), origin})
    }
    pub async fn open(&self, stream:TcpStream)->Result<Option<Socket>> {
        stream.set_nodelay(true)?;
        let mut tls=BufReader::new(self.tls.accept(stream).await?);
        if tls.fill_buf().await?.starts_with(b"HEAD / HTTP/1.") {
            tls.write_all(b"HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: 0\r\n\r\n").await?;
            tls.shutdown().await?;
            return Ok(None)
        }
        let options=WebSocketConfig{max_message_size:Some(524290),max_frame_size:Some(524290),..Default::default()};
        let ws=accept_hdr_async_with_config(tls,|req:&Request,mut res:Response|{
            if req.uri().to_string()!="/ws" ||
                req.headers().get("origin").and_then(|x|x.to_str().ok())!=Some(self.origin.as_str()) ||
                req.headers().get("host").and_then(|x|x.to_str().ok())!=Some(&self.origin[8..]) {
                return Err(tokio_tungstenite::tungstenite::http::Response::builder().status(403).body(None).unwrap());
            }
            for feature in ["screen","speaker","session","sensors","call","document","desk","input","controllers","approval","buttons","parcel","hotspot","radios"] {
                res.headers_mut().insert(format!("x-pocketbridge-{feature}").parse::<tokio_tungstenite::tungstenite::http::HeaderName>().unwrap(),"1".parse().unwrap());
            }
            Ok(res)
        },Some(options)).await?;
        ensure!(ws.get_ref().get_ref().get_ref().0.peer_addr()?.ip().is_ipv4());
        Ok(Some(ws))
    }
}

impl Route{
    pub fn permits(&self,from:std::net::IpAddr)->bool{
        let std::net::IpAddr::V4(ip)=from else{return false};
        if let Some((mask,_,_))=&self.lan{
            let network=u32::from(self.local)&mask;
            let addr=u32::from(ip);
            return ip!=self.local && addr&mask==network && addr!=network && addr!=network|!mask
        }
        self.peer==ip
    }
    pub fn current(&self)->bool{
        if self.local.is_loopback(){true}
        else if self.lan.is_some(){available().contains(self)}
        else{tether().as_ref()==Some(self)}
    }
    pub async fn bind(&self)->Result<tokio::net::TcpListener>{
        let socket=tokio::net::TcpSocket::new_v4()?;
        socket.set_reuseaddr(true)?;
        use std::os::fd::AsRawFd;
        let name=std::ffi::CString::new(self.interface.as_bytes())?;
        // Bind incoming traffic to exactly the selected OS interface.
        let status=unsafe{libc::setsockopt(socket.as_raw_fd(),libc::SOL_SOCKET,libc::SO_BINDTODEVICE,
            name.as_ptr().cast(),name.as_bytes_with_nul().len() as libc::socklen_t)};
        ensure!(status==0,"interface binding failed");
        socket.bind((self.local,8443).into())?;
        Ok(socket.listen(8)?)
    }
}
pub fn available()->Vec<Route>{
    let Ok(output)=Command::new("ip").args(["-j","-4","address","show","up"]).output() else{return vec![]};
    let Ok(rows)=serde_json::from_slice::<Vec<serde_json::Value>>(&output.stdout) else{return vec![]};
    let mut occupied=Vec::new();
    let mut result=Vec::new();
    for r in rows{
        let Some(name)=r["ifname"].as_str() else{continue};
        let Some(flags)=r["flags"].as_array() else{continue};
        let Some(addresses)=r["addr_info"].as_array() else{continue};
        for a in addresses{
            let Some(ip)=a["local"].as_str().and_then(|s|s.parse::<Ipv4Addr>().ok()) else{continue};
            let prefix=a["prefixlen"].as_u64().unwrap_or(0);
            if prefix>32{continue}
            let mask=u32::MAX.checked_shl(32-prefix as u32).unwrap_or(0);
            let net=u32::from(ip)&mask;
            occupied.push((net,net|!mask));
            if addresses.len()!=1||prefix>30||a["scope"]!="global"||!Ipv4Addr::from(net).is_private()||
                !Ipv4Addr::from(net|!mask).is_private()||net==ip.into_bits()||net|!mask==ip.into_bits()||
                !["UP","LOWER_UP","BROADCAST"].iter().all(|f|flags.iter().any(|v|v==*f))||
                !(1..=15).contains(&name.len())||!name.bytes().all(|b|b.is_ascii_alphanumeric()||b"._-".contains(&b)){continue}
            let carrier=std::fs::read_to_string(format!("/sys/class/net/{name}/carrier_changes")).unwrap_or_default();
            result.push(Route{local:ip,peer:ip,interface:name.into(),lan:Some((mask,r["ifindex"].as_u64().unwrap_or(0),carrier))});
        }
    }
    result.retain(|route|{
        let mask=route.lan.as_ref().unwrap().0;
        let net=u32::from(route.local)&mask;
        occupied.iter().filter(|(start,end)|*end>=net&&*start<=net|!mask).count()==1
    });
    result
}
#[test]
fn private_subnet_boundaries(){
    let route=Route{local:[192,168,1,27].into(),peer:Ipv4Addr::UNSPECIFIED,interface:"test".into(),lan:Some((0xffffff00,2,String::new()))};
    for ip in ["192.168.1.0","192.168.1.255","192.168.1.27","192.168.2.1","::1"]{assert!(!route.permits(ip.parse().unwrap()))}
    assert!(route.permits("192.168.1.28".parse().unwrap()));
}
