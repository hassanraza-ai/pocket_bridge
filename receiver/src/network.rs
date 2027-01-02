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
    pub local: Ipv4Addr, pub peer: Ipv4Addr, pub interface: String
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
                found.push(Route{local,peer,interface:name.into()});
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
        let scheme=if route.local.is_loopback() {"usb1"} else if route.interface.starts_with("lan:") {"pb1"} else {"pbt1"};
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
