use anyhow::{ensure, Result};
use rand::{rngs::OsRng, RngCore};
use sha2::{Sha256,Digest};
use std::{net::Ipv4Addr, sync::Arc};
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
    pub local: Ipv4Addr, pub interface:String, pub mask:u32
}


impl Route {
    pub fn current(&self)->bool{
        self.local.is_loopback() || available().contains(self)
    }
    pub fn permits(&self,ip:std::net::IpAddr)->bool{
        let std::net::IpAddr::V4(peer)=ip else{return false};
        if self.local.is_loopback(){return peer==self.local}
        let net=u32::from(self.local)&self.mask;
        let addr=u32::from(peer);
        peer.is_private() && peer!=self.local && (addr&self.mask)==net &&
            addr!=net && addr!=(net|!self.mask)
    }
}
pub fn available()->Vec<Route>{
    let mut result=Vec::new();
    for interface in if_addrs::get_if_addrs().unwrap_or_default(){
        let if_addrs::IfAddr::V4(addr)=interface.addr else{continue};
        let mask=u32::from(addr.netmask);
        if !addr.ip.is_private() || !(8..=30).contains(&mask.leading_ones()) ||
            mask!=u32::MAX<<(32-mask.leading_ones()){continue}
        let net=u32::from(addr.ip)&mask;
        if Ipv4Addr::from(net).is_private() && Ipv4Addr::from(net|!mask).is_private(){
            result.push(Route{local:addr.ip,interface:interface.name,mask});
        }
    }
    result.sort_by_key(|r|r.local);
    result
}
#[test]
fn local_only(){
    let route=Route{local:[192,168,42,4].into(),interface:"test".into(),mask:0xffffff00};
    assert!(route.permits("192.168.42.1".parse().unwrap()));
    for ip in ["192.168.42.4","192.168.42.255","192.168.43.2","::1","8.8.8.8"]{assert!(!route.permits(ip.parse().unwrap()));}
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
        let scheme=if route.local.is_loopback() {"usb1"} else {"pb1"};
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
            for feature in ["session","sensors","call","document","desk","input","approval","buttons","parcel","hotspot","radios"] {
                res.headers_mut().insert(format!("x-pocketbridge-{feature}").parse::<tokio_tungstenite::tungstenite::http::HeaderName>().unwrap(),"1".parse().unwrap());
            }
            Ok(res)
        },Some(options)).await?;
        ensure!(ws.get_ref().get_ref().get_ref().0.peer_addr()?.ip().is_ipv4());
        Ok(Some(ws))
    }
}

