use anyhow::{ensure,Result,bail};
use evdev::{AbsoluteAxisType as Axis,AbsInfo,AttributeSet,Key,InputEvent,EventType,UinputAbsSetup,uinput::VirtualDeviceBuilder};
use std::io::{Read,Write};
pub fn valid(kind:&str,p:&[u8])->bool{
    match (kind,p){
        ("game",[7,_,x,y])=>*x!=128&&*y!=128,
        ("tablet",[9,d,x,_,y,_,a,b])=>*d<=1&&*x<128&&*y<128&&*a<4&&(*d==1||(*a==0&&*b==0)),
        _=>false,
    }
}
pub fn run(kind:&str)->Result<()>{
    let uid=unsafe{libc::getuid()};
    let target=if uid==0{std::env::var("PKEXEC_UID")?.parse::<u32>()?}else{uid};
    ensure!(target>0);
    let game=match kind{"game"=>true,"tablet"=>false,_=>bail!("invalid kind")};
    let buttons=[Key::BTN_SOUTH,Key::BTN_EAST,Key::BTN_WEST,Key::BTN_NORTH,Key::BTN_TL,Key::BTN_TR,Key::BTN_TL2,Key::BTN_TR2];
    let keys:AttributeSet<Key>=if game{buttons.to_vec()}else{vec![Key::BTN_TOUCH,Key::BTN_TOOL_PEN]}.into_iter().collect();
    let bounds=if game{(-127,127)}else{(0,32767)};
    let axis=|t,min,max|UinputAbsSetup::new(t,AbsInfo::new(0,min,max,0,0,0));
    let mut builder=VirtualDeviceBuilder::new()?.name(if game{"PocketBridge Gamepad"}else{"PocketBridge Tablet"})
        .with_keys(&keys)?.with_absolute_axis(&axis(Axis::ABS_X,bounds.0,bounds.1))?
        .with_absolute_axis(&axis(Axis::ABS_Y,bounds.0,bounds.1))?;
    if !game{builder=builder.with_absolute_axis(&axis(Axis::ABS_PRESSURE,0,1023))?;}
    let mut device=builder.build()?;
    if uid==0{
        unsafe{
            let entry=libc::getpwuid(target);
            ensure!(!entry.is_null());
            let gid=(*entry).pw_gid;
            ensure!(libc::setgroups(0,std::ptr::null())==0 && libc::setresgid(gid,gid,gid)==0);
            ensure!(libc::setresuid(target,target,target)==0 && libc::geteuid()==target);
        }
    }
    println!("READY");
    std::io::stdout().flush()?;
    let mut frame=vec![0u8;if game{4}else{8}];
    let mut input=std::io::stdin().lock();
    while input.read_exact(&mut frame).is_ok(){
        ensure!(valid(kind,&frame));
        let mut events=vec![];
        let mut emit=|t,k,v|events.push(InputEvent::new(t,k,v));
        if game{
            for (bit,k) in buttons.iter().enumerate(){emit(EventType::KEY,k.code(),((frame[1]>>bit)&1) as i32);}
            emit(EventType::ABSOLUTE,0,frame[2] as i8 as i32);
            emit(EventType::ABSOLUTE,1,frame[3] as i8 as i32);
        }else{
            for key in [Key::BTN_TOUCH,Key::BTN_TOOL_PEN]{emit(EventType::KEY,key.code(),frame[1] as i32);}
            for (n,axis) in [0,1,24].into_iter().enumerate(){emit(EventType::ABSOLUTE,axis,u16::from_be_bytes([frame[2+n*2],frame[3+n*2]]) as i32);}
        }
        device.emit(&events)?;
    }
    Ok(())
}
