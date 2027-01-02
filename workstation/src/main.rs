mod adapter;
mod devices;
mod input;
mod network;
mod parcel;
#[path="../../receiver/src/radio.rs"]
mod radio;
mod ui;


use anyhow::{Result,ensure,bail};
use network::{Endpoint,Route,Socket,secret};
use adapter::Outputs;
use ui::{Ui,screen,qr};
use serde_json::json;
use tokio::{net::TcpListener,time::{interval,Instant,Duration,timeout}};
use tokio_tungstenite::tungstenite::Message;
use futures_util::{SinkExt,StreamExt};
use subtle::ConstantTimeEq;
use pocket_core::pb_link;
use rand::{Rng,rngs::OsRng};

fn eq(a:&str,b:&str)->bool{a.as_bytes().ct_eq(b.as_bytes()).into()}
async fn send(ws:&mut Socket,text:&str)->Result<()>{
    timeout(Duration::from_secs(3),ws.send(Message::Text(text.into()))).await??;
    Ok(())
}
async fn live(mut ws:Socket,ui:&mut Ui,outputs:&Outputs,route:&Route)->Result<()>{
    let mut phase=pb_link(0,1,0,0);

    let mut tools=outputs.devices();
    let mut input=input::Input::default();
    let result:Result<()> = async {
    let mut entered=Instant::now();
    let mut last=entered;
    let mut checked=entered;
    let mut tick=interval(Duration::from_millis(200));
    tick.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
    ui.rotate();
    send(&mut ws,"ready").await?;
    loop {
        tokio::select!{
            _=tick.tick()=>{
                if checked.elapsed().as_secs()>=2{
                    let current=route.clone();
                    ensure!(tokio::task::spawn_blocking(move||current.current()).await?);
                    checked=Instant::now();
                }
                ensure!(last.elapsed().as_secs()<18,"phone lost");
                if pb_link(phase,7,entered.elapsed().as_secs() as u32,1800)==4 {
                    let _=ws.close(Some(tokio_tungstenite::tungstenite::protocol::CloseFrame{
                        code:4002.into(),reason:"idle".into()})).await;
                    break
                }
                if input.poll(&mut ws).await?{ui.rotate();}

                let mut view=if phase==3{screen("standby","Still connected","Choose another device on the phone.")}else{tools.screen()};
                view["lan"]=json!(!route.local.is_loopback());
                input.present(&mut view);
                if phase==3 && input.remembered(){view["buttons"]["clear_inputs"]=json!("Forget control approvals");}
                view["disconnect"]=json!(true);
                view["buttons"]["stop"]=json!("Disconnect");
                ui.show(view);
            }
            action=ui.command()=>match action.as_str(){
                "quit"=>bail!("quit"),
                "stop"=>break,
                _=>{ui.rotate();input.action(&action,&mut ws).await?;tools.command(&action,&mut ws).await?;}
            },
            msg=ws.next()=>{
                let Some(msg)=msg else{break};
                last=Instant::now();
                match msg?{
                    Message::Close(_)=>break,
                    Message::Ping(_)|Message::Pong(_)=>{},
                    Message::Text(s) if s=="ping"=>send(&mut ws,"pong").await?,
                    Message::Text(s) if s=="session:idle"=>{
                        ensure!(pb_link(phase,3,0,0)==2);
                        input.reset().await;tools.reset();
                        phase=pb_link(2,4,0,10);
                        entered=Instant::now();ui.rotate();
                        send(&mut ws,"session:idle").await?;
                    }
                    Message::Text(s) if s=="start"=>{
                        phase=pb_link(phase,5,entered.elapsed().as_secs() as u32,1800);
                        ensure!(phase==1);entered=Instant::now();ui.rotate();
                    }
                    Message::Text(s) if phase==1 && s=="input:check"=>input.action(&s,&mut ws).await?,
                    Message::Text(s) if phase==1 && matches!(s.as_str(),"touch:request"|"remote:request"|"keys:request"|"game:request"|"tablet:request"|"slides:request"|"media:request")=>{
                        ui.rotate();input.request(s.trim_end_matches(":request"),&mut ws).await?;
                    }
                    Message::Binary(b) if phase==1 && matches!(b.first(),Some(4|7|9|11|14))=>input.packet(&b,&mut ws).await?,
                    Message::Text(s) if phase==1=>tools.message(&s,&mut ws,ui).await?,
                    Message::Binary(b) if phase==1=>tools.packet(&b,&mut ws).await?,
                    _=>bail!("invalid transition")
                }
            }
        }
    }
    Ok(())
    }.await;
    input.reset().await;
    result
}


async fn listen(route:&Route,ui:&mut Ui,outputs:&Outputs,test:bool)->Result<()> {
    let ep=Endpoint::new(route)?;
    let listener=TcpListener::bind((route.local,8443)).await?;
    let mut manual=test;
    let mut tick=interval(Duration::from_secs(2));
    let opened=Instant::now();
    'pair:loop{
        ui.rotate();
        let token=if manual{secret::<8>()}else{secret::<16>()};
        let payload=if manual{ep.url.clone()}else{format!("PBSCAN1\n{token}\n{}",ep.url)};
        let mut view=screen("pair","Pair your phone",&format!("{} · {} · Invitation valid for five minutes",route.interface,route.local));
        view["lan"]=json!(!test);
        view["qr"]=json!(qr(&payload)?);
        if manual{view["manual"]=json!(token);}
        if test{view["address"]=json!(ep.url);}
        view["buttons"]=json!({"back":"Choose another network","switch_pair":if manual{"Use one scan"}else{"Use manual code"}});
        ui.show(view);
        loop{
            tokio::select!{
                _=tick.tick()=>if !route.current()||opened.elapsed().as_secs()>=300{return Ok(())},
                action=ui.command()=>match action.as_str(){
                    "quit"=>bail!("quit"),
                    "switch_pair"=>{manual=!manual;continue 'pair}
                    _=>return Ok(())
                },
                incoming=listener.accept()=>{
                    let (stream,from)=incoming?;
                    if !route.permits(from.ip()){continue}
                    let Ok(Ok(Some(mut ws)))=timeout(Duration::from_secs(4),ep.open(stream)).await else{continue};
                    let Ok(Some(Ok(Message::Text(cred))))=timeout(Duration::from_secs(8),ws.next()).await else{continue};
                    let proof=if manual{token.clone()}else{format!("scan:{token}")};
                    if !eq(&cred,&proof)||opened.elapsed().as_secs()>=300{
                        let _=ws.close(Some(tokio_tungstenite::tungstenite::protocol::CloseFrame{code:1008.into(),reason:"pair again".into()})).await;
                        tokio::time::sleep(Duration::from_millis(400)).await;
                        continue 'pair
                    }
                    if !manual{
                        let number=format!("{:06}",OsRng.gen_range(0..1000000));
                        send(&mut ws,&format!("compare:{number}")).await?;
                        ui.rotate();
                        let mut review=screen("pair","Pair this phone?","Approve only when the numbers match.");
                        review["pending"]=json!(true);
                        review["lan"]=json!(!test);
                        review["compare"]=json!(number);
                        review["buttons"]=json!({"accept_pair":"Numbers match","decline_pair":"Decline"});
                        ui.show(review);
                        tokio::select!{
                            _=ws.next()=>continue 'pair,
                            answer=timeout(Duration::from_secs(30),ui.command())=>match answer.as_deref(){
                                Ok("accept_pair")=>{},
                                Ok("quit")=>bail!("quit"),
                                _=>continue 'pair,
                            }
                        }
                    }
                    ensure!(route.current());
                    if live(ws,ui,outputs,route).await.is_err_and(|e|e.to_string()=="quit"){bail!("quit")}
                    if !test{return Ok(())}
                    continue 'pair
                }
            }
        }
    }
}

#[tokio::main]
async fn main()->Result<()>{
    let mut ui=Ui::new();
    if std::env::args().nth(1).as_deref()==Some("--emulator"){
        let route=Route{local:[127,0,0,1].into(),interface:"Loopback".into(),mask:0xff000000};
        return match listen(&route,&mut ui,&Outputs::default(),true).await{
            Err(e) if e.to_string()=="quit"=>Ok(()),other=>other
        }
    }
    let mut outputs=Outputs::default();
    let mut notice="Preview works without drivers. Use Find devices for installed virtual outputs.";
    loop{
        let routes=network::available();
        ui.rotate();
        let mut view=screen("waiting","Choose a trusted connection","Enable USB tethering or join the same private Wi-Fi network. Choose the computer address on that interface.");
        view["notice"]=json!(notice);
        view["buttons"]=json!({"refresh":"Refresh networks","scan":"Find devices"});
        for (i,route) in routes.iter().enumerate(){
            view["buttons"][format!("route_{i}")]=json!(format!("{} · {}",route.local,route.interface));
        }
        outputs.present(&mut view);
        ui.show(view);
        let action=ui.command().await;
        match action.as_str(){
            "quit"=>return Ok(()),
            "scan"=>{
                ui.rotate();
                ui.show(screen("waiting","Checking installed devices","Looking for virtual cameras and supported audio cables…"));
                match Outputs::scan().await{
                    Ok(result)=>{outputs=result;notice="Choose an optional output, then select a network. Leave the defaults for preview only.";}
                    Err(_)=>notice="Device discovery unavailable. Preview is still available."
                }
            }
            "refresh"=>notice="Networks refreshed.",
            _=>{
                if let Some(route)=action.strip_prefix("route_").and_then(|s|s.parse::<usize>().ok()).and_then(|i|routes.get(i)){
                    if !route.current(){notice="Network changed. Select an active interface.";continue}
                    match listen(route,&mut ui,&outputs,false).await{
                        Err(e) if e.to_string()=="quit"=>return Ok(()),
                        Err(_)=>notice="Cannot open the listener. Check port 8443 and network access.",
                        _=>notice="Listener closed. Choose a network for a new invitation."
                    }
                    outputs=Outputs::default();
                }else{outputs.change(&action);}
            }
        }
    }
}
