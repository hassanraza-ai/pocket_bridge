mod call;
mod setup;
mod cast;
mod parcel;
mod radio;
mod controller;
mod desktop;
mod input;
mod network;
mod ui;
mod trust;
mod devices;

use anyhow::{Result,ensure,bail};
use network::{Endpoint,Route,Socket,secret};
use trust::Trust;
use ui::{Ui,screen,qr};
use serde_json::json;
use tokio::{net::{UdpSocket},time::{interval,Instant,Duration,timeout}};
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
async fn live(mut ws:Socket,ui:&mut Ui,auto:bool,route:&Route)->Result<()>{
    let mut phase=pb_link(0,if auto{2}else{1},0,0);
    let mut cast=cast::Cast::default();
    let mut tools=devices::Devices::default();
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
                tools.poll().await;
                let mut view=if phase==3{screen("standby","Still connected","Choose another device on the phone.")}else{tools.screen()};
                view["lan"]=json!(route.lan.is_some());
                input.present(&mut view);
                cast.action("",&mut ws).await?;
                cast.view(&mut view);
                if phase==3 && input.remembered(){view["buttons"]["clear_inputs"]=json!("Forget control approvals");}
                view["disconnect"]=json!(true);
                view["buttons"]["stop"]=json!("Disconnect");
                ui.show(view);
            }
            out=cast.next()=>cast::Cast::transmit(&mut ws,out).await?,
            action=ui.command()=>match action.as_str(){
                "quit"=>bail!("quit"),
                "stop"=>break,
                _=>{ui.rotate();cast.action(&action,&mut ws).await?;input.action(&action,&mut ws).await?;tools.command(&action,&mut ws).await?;}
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
                        input.reset().await;tools.reset();cast=cast::Cast::default();
                        phase=pb_link(2,4,0,10);
                        entered=Instant::now();ui.rotate();
                        send(&mut ws,"session:idle").await?;
                    }
                    Message::Text(s) if s=="start"=>{
                        phase=pb_link(phase,5,entered.elapsed().as_secs() as u32,1800);
                        ensure!(phase==1);entered=Instant::now();ui.rotate();
                    }
                    Message::Text(s) if phase==1 && (s=="screen:request"||s=="speaker:request"||s.starts_with("screen:ack:"))=>{
                        cast.request(&s)?;if s.ends_with(":request"){ui.rotate();}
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

async fn listen(route:&Route,ui:&mut Ui,trust:&mut Trust,test:bool)->Result<()> {
    let ep=Endpoint::new(route)?;
    let listener=route.bind().await?;
    let lan=route.lan.is_some();
    let opened=Instant::now();
    let udp=UdpSocket::bind((route.local,0)).await?;
    let mut manual=test;
    let mut retry=interval(Duration::from_secs(2));
    'pair:loop{
        ui.rotate();
        let nonce=secret::<16>();
        let token=if manual{secret::<8>()}else{secret::<16>()};
        let payload=if manual{ep.url.clone()}else{format!("PBSCAN1\n{token}\n{}",ep.url)};
        let mut view=screen("pair","Pair your phone","Scan in PocketBridge Studio and select devices.");
        view["qr"]=json!(qr(&payload)?);
        if manual{view["manual"]=json!(token);}
        if test{view["address"]=json!(ep.url);}
        view["buttons"]["switch_pair"]=json!(if manual{"Use one scan"}else{"Use manual code"});
        if lan{
            view["lan"]=json!(true);
            view["detail"]=json!("One session on the selected private network. Expires after five minutes without a connection.");
            view["buttons"]["network"]=json!("Return to USB");
        }
        if !lan && trust.key.is_some(){
            view["buttons"]["forget"]=json!("Forget phone");
            if trust.item.is_none(){view["buttons"]["protect"]=json!("Protect pairing");}
        }
        ui.show(view);
        let issued=Instant::now();
        loop{
            tokio::select!{
                _=retry.tick()=>{
                    ui.refresh();
                    if !route.current() || (lan&&opened.elapsed().as_secs()>=300){return Ok(())}
                    if issued.elapsed().as_secs()>=300{continue 'pair}
                    if !test&&!lan{
                        let notice=format!("pbt1|{}|{nonce}",ep.url);
                        if let Some(tag)=trust.tag(&notice){
                            let _=udp.send_to(format!("{notice}|{tag}").as_bytes(),(route.peer,38441)).await;
                        }
                    }
                }
                action=ui.command()=> {
                    match action.as_str(){
                        "quit"=>bail!("quit"),
                        "switch_pair" if !test=>manual=!manual,
                        "network" if lan=>return Ok(()),
                        "forget" if !test&&!lan=>trust.forget()?,
                        "protect" if !test&&!lan=>if let Some(key)=trust.key.clone(){trust.save(key,true)?},
                        _=>{}
                    }
                    continue 'pair
                }
                incoming=listener.accept()=>{
                    let (stream,from)=incoming?;
                    if !route.permits(from.ip()){continue}
                    let Ok(Ok(Some(mut ws)))=timeout(Duration::from_secs(4),ep.open(stream)).await else{continue};
                    let Ok(Some(Ok(Message::Text(cred))))=timeout(Duration::from_secs(8),ws.next()).await else{continue};
                    if lan && cred.starts_with("enroll:"){continue}
                    let enroll=cred.starts_with("enroll:")&&!test;
                    let proof=cred.strip_prefix("enroll:").unwrap_or(&cred);
                    let auto=!test&&!lan&&!enroll&&trust.tag(&format!("join|{}|{nonce}",ep.url))
                        .is_some_and(|mac|eq(proof,&format!("auto:{mac}")));
                    if issued.elapsed().as_secs()>=300 || (!auto && !eq(proof,&if manual{token.clone()}else{format!("scan:{token}")})){
                        let _=ws.close(Some(tokio_tungstenite::tungstenite::protocol::CloseFrame{code:1008.into(),reason:"pair again".into()})).await;
                        tokio::time::sleep(Duration::from_millis(400)).await;
                        continue 'pair
                    }
                    if !auto && (!manual || enroll){
                        let number=format!("{:06}",OsRng.gen_range(0..1000000));
                        if !manual{send(&mut ws,&format!("compare:{number}")).await?;}
                        ui.rotate();
                        let mut review=screen("pair",if enroll{"Remember this phone?"}else{"Pair this phone?"},if manual{"Save this manually paired phone for automatic reconnect?"}else{"Approve only when both numbers match."});
                        review["pending"]=json!(true);
                        if !manual{review["compare"]=json!(number);}
                        review["buttons"]=json!({"accept_pair":"Approve","decline_pair":"Decline"});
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
                    if enroll{
                        let key=secret::<32>();
                        trust.save(key.clone(),trust.item.is_some())?;
                        send(&mut ws,&format!("remembered:{key}")).await?;
                    }
                    if !route.current(){return Ok(())}
                    if live(ws,ui,auto,route).await.is_err_and(|e|e.to_string()=="quit"){bail!("quit")}
                    if lan{return Ok(())}
                    manual=test;
                    continue 'pair
                }
            }
        }
    }
}

fn main()->Result<()> {
    let args=std::env::args().collect::<Vec<_>>();
    if args.len()==3 && args[1]=="--setup" {return setup::admin(&args[2])}
    if args.len()==3 && args[1]=="--controller" {return controller::run(&args[2])}
    run()
}
#[tokio::main]
async fn run()->Result<()> {
    let test=std::env::args().nth(1).as_deref()==Some("--emulator");
    ensure!(unsafe{libc::geteuid()}!=0,"Run as a desktop user");
    let mut ui=Ui::new(test)?;
    let mut trust=loop{
        if test{break Trust::default()}
        if let Ok(t)=Trust::load(){break t}
        let mut v=screen("waiting","Unlock saved pairing","Unlock your keyring or check permissions on ~/.config/pocketbridge/tether.key.");
        v["buttons"]["retry"]=json!("Retry");
        ui.show(v);
        if ui.command().await=="quit"{return Ok(())}
    };
    loop {
        let route=if test{Some(Route{local:[127,0,0,1].into(),peer:[127,0,0,1].into(),interface:"lo".into(),lan:None})}else{network::tether()};
        let mut text="Enable USB tethering on Android.";
        if let Some(route)=route{
            if let Err(e)=listen(&route,&mut ui,&mut trust,test).await{
                if e.to_string()=="quit"{break}
                text="Receiver unavailable. Close any other receiver and retry.";
            }
        }
        ui.rotate();
        let routes=if test{vec![]}else{network::available()};
        let mut waiting=screen("waiting","Connect your phone",text);
        for (i,link) in routes.iter().enumerate(){
            waiting["buttons"][format!("lan_{i}")]=json!(format!("Use trusted network · {} ({})",link.interface,link.local));
        }
        ui.show(waiting);
        tokio::select!{
            _=tokio::time::sleep(Duration::from_secs(2))=>{},
            action=ui.command()=>{
                if action=="quit"{break}
                if let Some(route)=action.strip_prefix("lan_").and_then(|n|n.parse::<usize>().ok()).and_then(|n|routes.get(n)){
                    if route.current() && listen(route,&mut ui,&mut trust,false).await.is_err_and(|e|e.to_string()=="quit"){break}
                }
            },
        }
    }
    Ok(())
}
