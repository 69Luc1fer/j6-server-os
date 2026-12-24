#!/usr/bin/env python3
"""Adapted v0.1 historical RAM packer; QEMU-only source release.
Supply a reviewed, clean, offline AArch64 base rootfs and supervisor. No device I/O.
Fresh local disposable keys; never publish generated outputs.
"""
from pathlib import Path, PurePosixPath
import argparse, hashlib, os, re, secrets, stat, subprocess as sp, tarfile
REPO=Path(__file__).resolve().parents[1]
S=REPO/'src'
MAX_PAYLOAD=512*1024*1024
MODES=('normal','hold','panic','sshfail','prearm','secondary')
ENV={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','LANG':'C.UTF-8'}
def need(c,msg):
 if not c:raise ValueError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(p,h):
 need(p.is_file() and not p.is_symlink() and re.fullmatch('[0-9a-f]{64}',h) and sha(p)==h,'input path/hash mismatch')
def load(p):
 rows={};total=0;z=sp.Popen(['zstd','-qdc',str(p)],stdout=sp.PIPE,env=ENV)
 try:
  with tarfile.open(fileobj=z.stdout,mode='r|') as t:
   for m in t:
    n=m.name.removeprefix('./').rstrip('/')
    if n in ('','.'):continue
    path=PurePosixPath(n)
    need(not path.is_absolute() and '..' not in path.parts and 'TRAILER!!!' not in path.parts and '\x00' not in n and str(path)==n and n not in rows,'unsafe/duplicate rootfs archive entry')
    need(0<=m.uid<=0xffffffff and 0<=m.gid<=0xffffffff and 0<=m.mode<=0o7777,'invalid archive metadata')
    need(len(n.encode('utf-8'))+1<=0xffffffff,'invalid archive name length')
    # Base must be clean; no host keys, shell history, authorized keys, network secrets, machine identity.
    need(not any(x in ('authorized_keys','authorized_keys2','.bash_history','.zsh_history','.ssh','id_rsa','id_ed25519','aria_host_key','aria_authorized_keys') or x.startswith('ssh_host_') for x in path.parts),'base has credentials/history')
    need(not n.startswith(('root/','home/','var/log/','var/lib/tailscale/','etc/wpa_supplicant/','etc/NetworkManager/system-connections/')),'base has local data/config')
    if m.isdir():kind=stat.S_IFDIR;b=b''
    elif m.issym():kind=stat.S_IFLNK;b=m.linkname.encode()
    elif m.isfile():
     need(m.size>=0 and total+m.size<=MAX_PAYLOAD,'rootfs payload exceeds bounded input size');kind=stat.S_IFREG;b=t.extractfile(m).read();need(len(b)==m.size,'truncated rootfs input');total+=len(b)
    elif m.islnk():
     target=m.linkname.removeprefix('./');need(target in rows and stat.S_ISREG(rows[target][1]),'unresolved hardlink');kind=stat.S_IFREG;b=rows[target][0];need(total+len(b)<=MAX_PAYLOAD,'expanded hardlink payload exceeds bounded input size');total+=len(b)
    else:raise ValueError('special rootfs archive member')
    rows[n]=(b,kind|m.mode,m.uid,m.gid);need(len(rows)<=100000,'rootfs member count exceeded')
   # Tar iteration stops at EOF marker, while zstd may still be writing.
   # Drain bounded standard zero padding through tar's buffered stream.
   tail=0
   while True:
    chunk=t.fileobj.read(65536)
    if not chunk:break
    tail+=len(chunk);need(tail<=1024*1024 and not any(chunk),'unexpected trailing tar data')
  need(z.wait(timeout=10)==0,'rootfs decompress failed')
 finally:
  z.stdout.close()
  if z.poll() is None:z.terminate();z.wait()
 return rows
def node(i,n,b,m,u,g):
 name=n.encode()+b'\0';vals=(i,m,u,g,1,0,len(b),0,0,0,0,len(name),0);need(all(type(x) is int and 0<=x<=0xffffffff for x in vals),'CPIO field out of range');h=b'070701'+b''.join(f'{x:08x}'.encode() for x in vals)+name
 return h+b'\0'*(-len(h)%4)+b+b'\0'*(-len(b)%4)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--rootfs',type=Path,required=True);ap.add_argument('--rootfs-sha256',required=True);ap.add_argument('--supervisor',type=Path,required=True);ap.add_argument('--supervisor-sha256',required=True);ap.add_argument('--new-workdir',type=Path,required=True);ap.add_argument('--mode',choices=MODES,default='normal');a=ap.parse_args();os.umask(0o077)
 pin(a.rootfs,a.rootfs_sha256);pin(a.supervisor,a.supervisor_sha256);rows=load(a.rootfs);pin(a.rootfs,a.rootfs_sha256)
 def add(n,b,mode=0o755,uid=0,gid=0):rows[n]=(b.encode() if isinstance(b,str) else b,mode|stat.S_IFREG,uid,gid)
 def read(n):need(n in rows and stat.S_ISREG(rows[n][1]),'missing base file');return rows[n][0]
 for n in ('bin/busybox','usr/lib/systemd/systemd','usr/sbin/sshd','etc/passwd','etc/group','etc/shadow'):read(n)
 need('etc/initrd-release' not in rows and ('etc/machine-id' not in rows or not read('etc/machine-id').strip()),'not clean standalone RAM base')
 # Expect all packaged accounts locked, including root.
 for line in read('etc/shadow').splitlines():
  f=line.split(b':');need(len(f)>=2 and f[1].startswith((b'!',b'*')),'base password account not locked')
 for n in ('etc/passwd','etc/group'):need(not any(x.startswith(b'rescue:') or x.split(b':')[2:3]==[b'1000'] for x in read(n).splitlines()),'base account conflict')
 # Prevent a symlink ancestor from redirecting a controlled file in generated archive.
 for n in ('dev','sys','proc','run','tmp','aria-bin','etc/systemd/system-generators','etc/ssh','etc/systemd/system','bin'):
  rows.setdefault(n,(b'',stat.S_IFDIR|0o755,0,0));need(stat.S_ISDIR(rows[n][1]),'controlled directory not real')
 for n in rows:
  for parent in PurePosixPath(n).parents:
   parent=str(parent)
   if parent in rows:need(stat.S_ISDIR(rows[parent][1]),'non-directory archive ancestor')
 D=a.new_workdir.absolute();need(D==D.resolve() and not D.is_relative_to(REPO) and not REPO.is_relative_to(D),'workdir must be a fresh non-symlink path outside source tree');D.mkdir(mode=0o700);keys=D/'keys';keys.mkdir(mode=0o700);(D/'artifacts').mkdir(mode=0o700);(D/'lab').mkdir(mode=0o700)
 for n in ('client','host'):sp.run(['ssh-keygen','-q','-t','ed25519','-N','','-C','aria-disposable-qemu','-f',str(keys/n)],check=True,env=ENV)
 for n in 'awk cat chmod chown grep head id ip ln mkdir mount reboot seq sleep tr uname wc'.split():rows['aria-bin/'+n]=(b'/bin/busybox',stat.S_IFLNK|0o777,0,0)
 for n in list(rows):
  if '/system-generators/' in n:rows['etc/systemd/system-generators/'+n.rsplit('/',1)[1]]=(b'/dev/null',stat.S_IFLNK|0o777,0,0)
 for n in ('etc/fstab','etc/crypttab'):add(n,'# RAM only\n',0o644)
 add('etc/passwd',read('etc/passwd')+b'rescue:x:1000:1000:RAM rescue:/tmp:/bin/sh\n',0o644);add('etc/group',read('etc/group')+b'rescue:x:1000:\n',0o644)
 pw=sp.check_output(['openssl','passwd','-6','-stdin'],input=secrets.token_hex(48).encode()+b'\n',env=ENV).strip();add('etc/shadow',read('etc/shadow')+b'rescue:'+pw+b':20000:0:99999:7:::\n',0o640)
 add('etc/ssh/aria_host_key',(keys/'host').read_bytes(),0o600);add('etc/ssh/aria_authorized_keys',b'restrict '+(keys/'client.pub').read_bytes(),0o644);add('etc/ssh/sshd_config.aria',(S/'sshd_config.aria').read_bytes(),0o600)
 add('bin/aria-status',(S/'status').read_bytes());sup=a.supervisor.read_bytes();need(hashlib.sha256(sup).hexdigest()==a.supervisor_sha256,'supervisor changed during read');add('bin/return-supervisor',sup)
 for n in ('aria-ram.target','aria-sshd.service','aria-ready.service'):add('etc/systemd/system/'+n,(S/n).read_bytes(),0o644)
 mode=a.mode;s=(S/'init.template').read_text()
 # No physical identifiers/defaults. Every output refuses any non-QEMU board.
 s=s.replace('case "$compat" in','[ "$compat" = linux,dummy-virt ] || hold lab_only\ncase "$compat" in',1)
 for key in ('USB_DEVICE_MAC','USB_HOST_MAC','USB_SERIAL','USB_GUEST_IP','USB_PEER_IP'):s=s.replace('@'+key+'@','UNAVAILABLE_QEMU_ONLY')
 need('@USB_' not in s,'unrendered template')
 if mode=='prearm':s=s.replace('mount -t sysfs','hold synthetic_prearm_failure\nmount -t sysfs',1)
 if mode=='secondary':
  s=s.replace('sleep "$secondary"; /bin/busybox reboot','sleep "$secondary"; say "SECONDARY_TIMEOUT"; /bin/busybox reboot');s=s.replace('say "RETURN_ARM_CONFIRMED_$profile"','say "RETURN_ARM_CONFIRMED_$profile"\nkill -9 "$(cat /aria-control/supervisor.pid)"\nsay "SYNTHETIC_PRIMARY_KILLED"')
 if mode=='hold':s=s.replace('say "SYSTEMD_HANDOFF"','hold synthetic_pre_systemd')
 if mode=='sshfail':add('etc/systemd/system/aria-sshd.service',(S/'aria-sshd.service').read_text().replace('ExecStart=/usr/sbin/sshd -D -e -f /etc/ssh/sshd_config.aria','ExecStart=/bin/busybox false'),0o644)
 if mode=='panic':s=s.replace('say "SYSTEMD_HANDOFF"','exec /bin/busybox false')
 add('init',s)
 for n in rows:
  for parent in PurePosixPath(n).parents:
   parent=str(parent)
   if parent in rows:need(stat.S_ISDIR(rows[parent][1]),'generated non-directory archive ancestor')
 out=D/'artifacts'/f'initramfs-{mode}-QEMU.zst'
 with out.open('xb') as f:
  z=sp.Popen(['zstd','-q','-5','-T1','-c'],stdin=sp.PIPE,stdout=f,env=ENV)
  try:
   for i,(n,(b,m,u,g)) in enumerate(sorted(rows.items()),1):z.stdin.write(node(i,n,b,m,u,g))
   z.stdin.write(node(len(rows)+1,'TRAILER!!!',b'',0,0,0));z.stdin.close();need(z.wait()==0,'compress failed')
  finally:
   if z.poll() is None:z.terminate();z.wait()
 print('QEMU-only artifact, private local outputs; sha256',sha(out))
if __name__=='__main__':main()
