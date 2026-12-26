use std::{env,fs,io::{Read,Write},net::{TcpListener,TcpStream},path::PathBuf,process::Command,os::unix::process::CommandExt,thread,time::Duration};
unsafe extern "C" { fn setgroups(n:usize,g:*const u32)->i32; fn setgid(g:u32)->i32; fn setuid(u:u32)->i32; fn geteuid()->u32; }
fn flag(s:&str)->bool{ std::path::Path::new(s).exists() }
fn mark(s:&str){let _=fs::write(s,b"yes\n");}
fn read_request(t:&mut TcpStream)->Option<(String,String,String)> {
 t.set_read_timeout(Some(Duration::from_secs(2))).ok()?;
 let mut v=Vec::new(); let mut b=[0;4096]; let (h,n)=loop {
    if v.len()>65536{return None}
    if let Some(i)=v.windows(4).position(|x|x==b"\r\n\r\n"){
      let h=String::from_utf8_lossy(&v[..i]).into_owned();
      let n=h.lines().find_map(|l|{ let (k,v)=l.split_once(':')?; if k.eq_ignore_ascii_case("content-length"){v.trim().parse::<usize>().ok()}else{None} }).unwrap_or(0);
      if n>65536{return None} break(h,i+4+n)
    }
    let n=t.read(&mut b).ok()?;if n==0{return None} v.extend_from_slice(&b[..n]);
 };
 while v.len()<n{let k=t.read(&mut b).ok()?;if k==0{return None} v.extend_from_slice(&b[..k]);}
 let path=h.split_whitespace().nth(1)?.to_owned();
 let from=h.len()+4; Some((path,h,String::from_utf8_lossy(&v[from..n]).into_owned()))
}
fn respond(t:&mut TcpStream,status:u16,extra:&str,body:&str){
 let r=format!("HTTP/1.1 {status} {}\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: {}\r\n{extra}\r\n{body}",if status==200{"OK"}else{"Fixture Error"},body.len());let _=t.write_all(r.as_bytes());
}
fn reply(t:&mut TcpStream,result:&str){respond(t,200,"",&format!(r#"{{"ok":true,"result":{result}}}"#));}
fn message(id:i32,text:&str)->String{format!(r#"{{"update_id":{id},"message":{{"message_id":{id},"from":{{"id":42,"is_bot":false,"first_name":"Test"}},"date":1700000000,"chat":{{"id":42,"type":"private"}},"text":"{text}"}}}}"#)}
fn handle(mut t:TcpStream,camera:bool) {
 let Some((path,h,body))=read_request(&mut t) else{return};
 if camera {
   if path!="/onvif/ptz_service" {respond(&mut t,404,"","");return}
   if flag("cam-down"){mark("cam-fault-seen");respond(&mut t,503,"","");return}
   if !h.lines().any(|l|l.to_lowercase().starts_with("authorization: digest ")){
     mark("cam-challenge");respond(&mut t,401,"WWW-Authenticate: Digest realm=\"test\", nonce=\"lab\", algorithm=MD5, qop=\"auth\"\r\n","");return
   }
   if body.contains("GotoPreset"){mark("cam-preset");respond(&mut t,200,"","<GotoPresetResponse/>")}
   else if body.contains("GetStatus"){mark("cam-status");respond(&mut t,200,"","<GetStatusResponse/>")}
   else{respond(&mut t,400,"","")}
   return
 }
 if !path.starts_with("/bot123:test/"){respond(&mut t,404,"","");return}
 let method=path.rsplit('/').next().unwrap_or("").to_lowercase();
 if flag("bot-down"){mark("bot-fault-seen");respond(&mut t,503,"",r#"{"ok":false}"#);return}
 match method.as_str(){
  "getme"=>{mark("bot-identity");if flag("recovering"){mark("bot-reidentified");}reply(&mut t,r#"{"id":123,"is_bot":true}"#)}
  "getwebhookinfo"=>reply(&mut t,r#"{"url":""}"#),
  "deletemycommands"|"setmycommands"=>reply(&mut t,"true"),
  "getupdates"=>{
    if body.contains("\"timeout\":30") {
      mark("bot-poll");
      if flag("recovering")&&flag("bot-reidentified"){mark("bot-live-after-recovery");}
      for _ in 0..5 {if flag("bot-down"){mark("bot-fault-seen");respond(&mut t,503,"",r#"{"ok":false}"#);return}thread::sleep(Duration::from_millis(40));}
      if flag("fresh-command")&&!flag("fresh-delivered"){mark("fresh-delivered");reply(&mut t,&format!("[{}]",message(10001,"/start")));return}
    }
    reply(&mut t,"[]")
  },
  "sendmessage"=>{if flag("fresh-delivered"){mark("bot-fresh-response");}reply(&mut t,&message(10002,"mock").split_once("\"message\":").unwrap().1[..message(10002,"mock").split_once("\"message\":").unwrap().1.len()-1]);},
  _=>reply(&mut t,"true"),
 }
}
fn main(){
 let args:Vec<String>=env::args().collect();
 if args.get(1).map(String::as_str)==Some("--drop"){
   if unsafe{setgroups(0,std::ptr::null())!=0||setgid(1000)!=0||setuid(1000)!=0||geteuid()==0}{std::process::exit(90)}
   let e=Command::new(&args[2]).args(&args[3..]).exec();eprintln!("{e}");std::process::exit(91)
 }
 assert_ne!(unsafe{geteuid()},0);
 let w=PathBuf::from(&args[1]);env::set_current_dir(w).unwrap();
 let bot=TcpListener::bind("127.0.0.1:38080").unwrap();let cam=TcpListener::bind("10.23.41.5:38080").unwrap();mark("mock-ready");
 thread::spawn(move||{for t in bot.incoming().flatten(){thread::spawn(move||handle(t,false));}});
 for t in cam.incoming().flatten(){thread::spawn(move||handle(t,true));}
}
