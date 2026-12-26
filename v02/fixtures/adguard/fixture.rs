// Self-contained, test-only local DNS mock and real AdGuardHome exercise.
// No credentials, config, or addresses from the real J6 are used.
use std::{collections::HashMap,fs::{self,File,OpenOptions},io::{self,Read,Write},os::fd::AsRawFd,ffi::{c_int,c_ulong},net::{TcpStream,UdpSocket,Ipv4Addr},path::{Path,PathBuf},process::{Child,Command,Stdio},sync::{Arc,Mutex,atomic::{AtomicBool,Ordering}},thread,time::{Duration,Instant}};
type ErrBox=Box<dyn std::error::Error>;
type R<T>=Result<T,ErrBox>;
const ROOT:&str="/run/aria-v02-adguard";
const BIN:&str="/opt/j6-lab/bin/AdGuardHome";
const WEB:&str="127.0.0.1:3000";
const DNS:&str="127.0.0.1:5353";
const UP:&str="127.0.0.1:1053";
const AUTH:&str="YXJpYV9sYWI6YXJpYS12MDItc3ludGhldGljLW5vdC1hLXNlY3JldA==";
fn demand(ok:bool, why:&str)->R<()> { if ok {Ok(())} else {Err(why.into())} }
fn receipt(f:&mut File,s:&str)->R<()> {writeln!(f,"{s}")?;f.flush()?;Ok(())}
// Linux ifreq: IFNAMSIZ 16, 24-byte union on the two supported 64-bit ABIs.
#[repr(C,align(8))]
struct Ifreq {name:[u8;16], data:[u8;24]}
unsafe extern "C" {fn ioctl(fd:c_int,req:c_ulong,...)->c_int;}
fn sit_dormant()->R<()> {
 let socket=UdpSocket::bind("127.0.0.1:0")?;
 let mut arg=Ifreq{name:[0;16],data:[0;24]};
 arg.name[..4].copy_from_slice(b"sit0");
 let rc=unsafe{ioctl(socket.as_raw_fd(),0x8913,&mut arg)}; // SIOCGIFFLAGS
 demand(rc==0,"sit0 flags unavailable")?;
 let flags=u16::from_ne_bytes([arg.data[0],arg.data[1]]);
 // IFF_UP or IFF_RUNNING is not accepted.
 demand(flags & 0x0041 == 0,"sit0 is not dormant")?;
 arg.data.fill(0);
 let rc=unsafe{ioctl(socket.as_raw_fd(),0x8915,&mut arg)}; // SIOCGIFADDR
 demand(rc<0&&io::Error::last_os_error().raw_os_error()==Some(99),"sit0 IPv4 address present or query indeterminate")?;
 Ok(())
}
fn optional_proc(p:&str)->R<Option<String>>{
 match fs::read_to_string(p){Ok(s)=>Ok(Some(s)),Err(e) if e.kind()==io::ErrorKind::NotFound=>Ok(None),Err(e)=>Err(e.into())}
}
fn isolate()->R<()> {
 let d=fs::read_to_string("/proc/net/dev")?;
 let ifs:Vec<_>=d.lines().skip(2).filter_map(|l|l.split_once(':').map(|x|x.0.trim())).collect();
 demand(ifs.iter().filter(|x|**x=="lo").count()==1&&ifs.iter().all(|x|*x=="lo"||*x=="sit0")&&ifs.len()<=2,"network has unexpected interface")?;
 if ifs.contains(&"sit0"){sit_dormant()?;}
 let routes=fs::read_to_string("/proc/net/route")?;
 demand(routes.lines().count()==1,"IPv4 routes must be empty")?;
 // If IPv6 exists, only lo's ::1 is allowed, with no sit0 addresses.
 if let Some(s)=optional_proc("/proc/net/if_inet6")? {
  for l in s.lines(){let a:Vec<_>=l.split_whitespace().collect();
   demand(a.len()==6&&a[5]=="lo"&&a[0]=="00000000000000000000000000000001","unexpected IPv6 address")?;
  }
 }
 if let Some(s)=optional_proc("/proc/net/ipv6_route")? {
  for l in s.lines(){let a:Vec<_>=l.split_whitespace().collect();
   demand(a.len()==10&&a[9]=="lo","unexpected IPv6 interface route")?;
   let local=a[0]=="00000000000000000000000000000001"&&a[1]=="80";
   // Kernel's synthetic unreachable default on lo has RTF_REJECT (0x200).
   let rejected_default=a[0]=="00000000000000000000000000000000"&&a[1]=="00"&&u32::from_str_radix(a[8],16)?&0x200!=0;
   demand(local||rejected_default,"unexpected routable IPv6 destination")?;
  }
 }
 if fs::read_to_string("/proc/1/comm").map(|s|s.trim()=="systemd").unwrap_or(false){
  let ours=fs::read_link("/proc/self/ns/net")?;
  match fs::read_link("/proc/1/ns/net"){Ok(init)=>demand(ours!=init,"network namespace equals systemd PID1")?,Err(e) if e.kind()==io::ErrorKind::PermissionDenied=>(),Err(e)=>return Err(e.into())};
 }
 Ok(())
}
fn name_and_end(q:&[u8])->Option<(String,usize,u16)> {
 if q.len()<17||q[4..6]!=[0,1] {return None}
 let mut i=12;let mut labels=Vec::new();
 loop {let n=*q.get(i)? as usize;i+=1;if n==0 {break} if n>63 {return None} let l=q.get(i..i+n)?;labels.push(std::str::from_utf8(l).ok()?.to_ascii_lowercase());i+=n;}
 let b=q.get(i..i+4)?;Some((labels.join("."),i+4,u16::from_be_bytes([b[0],b[1]])))
}
fn mock_response(q:&[u8], counts:&Mutex<HashMap<String,usize>>)->Option<Vec<u8>> {
 let (name,end,kind)=name_and_end(q)?; *counts.lock().ok()?.entry(name).or_insert(0)+=1;
 let mut r=vec![q[0],q[1],0x81,0x80,0,1,0,(kind==1) as u8,0,0,0,0];r.extend(&q[12..end]);
 if kind==1 {r.extend([0xc0,0x0c,0,1,0,1,0,0,0,120,0,4,192,0,2,42]);}
 Some(r)
}
struct Mock {stop:Arc<AtomicBool>, handle:Option<thread::JoinHandle<()>>, counts:Arc<Mutex<HashMap<String,usize>>>}
impl Mock {
 fn start()->R<Self> {
  let s=UdpSocket::bind(UP)?;s.set_read_timeout(Some(Duration::from_millis(100)))?;
  let stop=Arc::new(AtomicBool::new(false));let counts=Arc::new(Mutex::new(HashMap::new()));
  let (st,c)=(stop.clone(),counts.clone());
  let handle=thread::spawn(move||{let mut b=[0u8;4096];while !st.load(Ordering::Relaxed){if let Ok((n,a))=s.recv_from(&mut b){if let Some(r)=mock_response(&b[..n],&c){let _=s.send_to(&r,a);}}}});
  Ok(Self{stop,counts,handle:Some(handle)})
 }
 fn count(&self,n:&str)->usize {*self.counts.lock().unwrap().get(n).unwrap_or(&0)}
}
impl Drop for Mock {fn drop(&mut self){self.stop.store(true,Ordering::Relaxed);if let Some(h)=self.handle.take(){let _=h.join();}}}
fn http(method:&str,path:&str,body:&str,authenticate:bool)->R<u16>{
 let mut s=TcpStream::connect_timeout(&WEB.parse()?,Duration::from_millis(800))?;
 s.set_read_timeout(Some(Duration::from_secs(3)))?;s.set_write_timeout(Some(Duration::from_secs(3)))?;
 let auth=if authenticate {format!("Authorization: Basic {AUTH}\r\n")} else {String::new()};
 write!(s,"{method} {path} HTTP/1.1\r\nHost: {WEB}\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: {}\r\n{auth}\r\n{body}",body.len())?;
 let mut buf=Vec::new();s.take(32768).read_to_end(&mut buf)?;
 let first=std::str::from_utf8(buf.split(|x|*x==b'\n').next().ok_or("missing response")?)?;
 let status=first.split_ascii_whitespace().nth(1).ok_or("missing HTTP status")?.parse()?;
 Ok(status)
}
fn api(path:&str,body:&str,auth:bool)->R<()>{
 let status=http("POST",path,body,auth)?;
 demand((200..300).contains(&status),&format!("{path}: HTTP {status}"))
}
fn query(n:&str,tcp:bool)->R<(u8,u16,Vec<u8>)> {
 let mut p=vec![0x42,0xaa,1,0,0,1,0,0,0,0,0,0];
 for l in n.split('.') {p.push(l.len() as u8);p.extend(l.as_bytes());}p.extend([0,0,1,0,1]);
 let timeout=Some(Duration::from_secs(4));
 let r=if tcp {
  let mut s=TcpStream::connect_timeout(&DNS.parse()?,Duration::from_secs(4))?;s.set_read_timeout(timeout)?;s.set_write_timeout(timeout)?;
  s.write_all(&(p.len() as u16).to_be_bytes())?;s.write_all(&p)?;
  let mut h=[0u8;2];s.read_exact(&mut h)?;let len=u16::from_be_bytes(h) as usize;demand((12..=4096).contains(&len),"bad TCP DNS length")?;
  let mut r=vec![0u8;len];s.read_exact(&mut r)?;r
 }else{
  let s=UdpSocket::bind("127.0.0.1:0")?;s.connect(DNS)?;s.set_read_timeout(timeout)?;s.send(&p)?;
  let mut r=vec![0u8;4096];let len=s.recv(&mut r)?;r.truncate(len);r
 };
 demand(r.len()>=12&&r[0..2]==[0x42,0xaa]&&(r[2]&128)!=0,"wrong DNS response")?;
 Ok((r[3]&15,u16::from_be_bytes([r[6],r[7]]),r))
}
fn contains_ip(r:&[u8],ip:Ipv4Addr)->bool {let b=ip.octets();r.windows(4).any(|v|v==b)}
fn allowed(n:&str,tcp:bool,m:&Mock)->R<()> {
 let before=m.count(n);let (rc,an,r)=query(n,tcp)?;
 demand(rc==0&&an>=1&&contains_ip(&r,Ipv4Addr::new(192,0,2,42)),"allowed result wrong")?;
 demand(m.count(n)>before,"test upstream not consulted")
}
fn blocked(n:&str,m:&Mock)->R<()> {
 let before=m.count(n);let (rc,_an,r)=query(n,false)?;
 demand((rc==3||(rc==0&&contains_ip(&r,Ipv4Addr::UNSPECIFIED)))&&!contains_ip(&r,Ipv4Addr::new(192,0,2,42)),"blocked result wrong")?;
 demand(m.count(n)==before,"blocked request leaked to mock upstream")
}
struct Proc(Child);
impl Proc {
 fn start(folder:&Path)->R<Self>{
  let log=OpenOptions::new().create(true).append(true).open(folder.join("process.log"))?;
  let p=Command::new(BIN).args(["--no-check-update","--web-addr",WEB,"--config"]).arg(folder.join("AdGuardHome.yaml")).arg("--work-dir").arg(folder)
    .env("GOMAXPROCS","2").env("GOMEMLIMIT","96MiB").env("HOME",folder).stdin(Stdio::null()).stdout(log.try_clone()?).stderr(log).spawn()?;
  let mut z=Self(p);let deadline=Instant::now()+Duration::from_secs(10);
  while Instant::now()<deadline {if z.0.try_wait()?.is_some(){return Err("AdGuard exited during startup".into())} if http("GET","/","",false).is_ok(){return Ok(z)} thread::sleep(Duration::from_millis(100))}
  Err("web readiness timed out".into())
 }
 fn fail(&mut self)->R<()> {self.0.kill()?;let status=self.0.wait()?;demand(!status.success(),"expected deliberate process failure")}
}
impl Drop for Proc {fn drop(&mut self){let _=self.0.kill();let _=self.0.wait();}}
fn run(f:&mut File)->R<()>{
 isolate()?;receipt(f,"PASS namespace: loopback only (+ optional verified dormant sit0), no routable external addresses or routes")?;
 demand(Path::new(ROOT).is_dir(),"runtime directory absent")?;
 let folder=PathBuf::from(ROOT).join("fixture-state");
 fs::create_dir(&folder)?; // refuse stale test state rather than reuse it
 let m=Mock::start()?;let mut p=Proc::start(&folder)?;
 api("/control/install/configure",r#"{"web":{"ip":"127.0.0.1","port":3000},"dns":{"ip":"127.0.0.1","port":5353},"username":"aria_lab","password":"aria-v02-synthetic-not-a-secret"}"#,false)?;
 thread::sleep(Duration::from_millis(800));
 api("/control/dns_config",r#"{"upstream_dns":["127.0.0.1:1053"],"bootstrap_dns":["127.0.0.1:1053"],"fallback_dns":[],"cache_size":0,"blocking_mode":"nxdomain","ratelimit":0}"#,true)?;
 api("/control/filtering/set_rules",r#"{"rules":["||blocked.lab.test^","||restartblocked.lab.test^"]}"#,true)?;
 api("/control/filtering/config",r#"{"enabled":true,"interval":0}"#,true)?;
 receipt(f,"PASS real AdGuardHome setup (synthetic state)")?;
 allowed("normal.lab.test",false,&m)?;receipt(f,"PASS UDP DNS allowed")?;
 allowed("tcp.lab.test",true,&m)?;receipt(f,"PASS TCP DNS allowed")?;
 blocked("blocked.lab.test",&m)?;receipt(f,"PASS DNS filter blocked without upstream")?;
 p.fail()?;drop(p);
 demand(query("unavailable.lab.test",true).is_err(),"DNS unexpectedly alive after kill")?;
 receipt(f,"PASS forced daemon failure and DNS unavailable")?;
 let mut restarted=Proc::start(&folder)?;
 thread::sleep(Duration::from_millis(800));
 allowed("afterrestart.lab.test",false,&m)?;
 blocked("restartblocked.lab.test",&m)?;
 receipt(f,"PASS restarted real daemon retained test filter and upstream")?;
 restarted.fail()?;drop(restarted);drop(m);isolate()?;
 fs::remove_dir_all(&folder)?;
 receipt(f,"PASS isolated DNS service and mock cleanup; test-only state deleted")?;
 receipt(f,"ARIA_ADGUARD_PASS")?;Ok(())
}
fn main(){
 let result_path=format!("{ROOT}/result.txt");
 let mut f=match OpenOptions::new().create_new(true).write(true).open(result_path){Ok(f)=>f,Err(e)=>{eprintln!("HOLD receipt: {e}");std::process::exit(1)}};
 if let Err(e)=run(&mut f){let _=receipt(&mut f,&format!("HOLD {e}"));eprintln!("HOLD {e}");let _=fs::remove_dir_all(format!("{ROOT}/fixture-state"));std::process::exit(1)}
}
