#!/usr/bin/env python3
"""Adapted historical isolated QEMU test; user supplies audited gated kernel.
This script has not been run against the sanitized source release's full inputs.
"""
import argparse,hashlib,pathlib,socket,subprocess as sp,time,os,re,stat
MODES=('normal','hold','panic','sshfail','prearm','secondary');ENV={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','LANG':'C.UTF-8'}
def need(c,msg):
 if not c:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--kernel',type=pathlib.Path,required=True);p.add_argument('--kernel-sha256',required=True);p.add_argument('--workdir',type=pathlib.Path,required=True);p.add_argument('--mode',choices=MODES,default='normal');a=p.parse_args();os.umask(0o077)
 need(a.kernel.is_file() and not a.kernel.is_symlink() and re.fullmatch('[0-9a-f]{64}',a.kernel_sha256) and sha(a.kernel)==a.kernel_sha256,'kernel pin mismatch')
 D=a.workdir.absolute();repo=pathlib.Path(__file__).resolve().parents[1];need(D==D.resolve() and not D.is_relative_to(repo) and not repo.is_relative_to(D),'workdir must be outside source tree without symlinks');L=D/'lab';K=a.kernel;image=D/'artifacts'/f'initramfs-{a.mode}-QEMU.zst';need(image.is_file() and not image.is_symlink(),'missing QEMU artifact')
 for folder in (D,D/'keys',D/'artifacts',L):
  st=folder.lstat();need(stat.S_ISDIR(st.st_mode) and not folder.is_symlink() and st.st_uid==os.getuid() and st.st_mode&0o077==0,'private generated directory missing')
 for file in (D/'keys/client',D/'keys/host.pub',image):
  st=file.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_uid==os.getuid() and st.st_mode&0o077==0,'private generated file missing')
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 kh=L/f'known-{a.mode}'
 with kh.open('x') as f:f.write(f'[127.0.0.1]:{port} '+' '.join((D/'keys/host.pub').read_text().split()[:2])+'\n')
 log=L/f'{a.mode}.log'
 cmd=['qemu-system-aarch64','-machine','virt','-cpu','cortex-a53','-smp','2','-m','768M','-nographic','-nodefaults','-serial','stdio','-monitor','none','-no-reboot','-kernel',str(K),'-initrd',str(image),'-netdev',f'user,id=n0,restrict=on,hostfwd=tcp:127.0.0.1:{port}-10.0.2.15:2222','-device','virtio-net-device,netdev=n0','-device','virtio-rng-device']
 with log.open('xb') as f:
  q=sp.Popen(cmd,stdin=sp.DEVNULL,stdout=f,stderr=sp.STDOUT,env=ENV)
  try:
   end=time.monotonic()+100;status=False
   ssh=['ssh','-F','/dev/null','-T','-p',str(port),'-i',str(D/'keys/client'),'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o',f'UserKnownHostsFile={kh}','-o','GlobalKnownHostsFile=/dev/null','-o','IdentitiesOnly=yes','-o','ConnectTimeout=2','rescue@127.0.0.1']
   while time.monotonic()<end and q.poll() is None:
    b=log.read_bytes()
    if a.mode=='normal' and b'Reached target' in b and not status:
     r=sp.run(ssh+['status'],capture_output=True,text=True,timeout=6,env=ENV)
     if r.returncode!=0:time.sleep(.5);continue
     need(all(x in r.stdout for x in ('pid1 systemd','gate waiting\nblock_count 0','target active','ARIA_STATUS_COMPLETE')),'status attestation incomplete')
     # No raw status or keys printed/exported; local synthetic receipt only.
     with (L/'normal-ssh.txt').open('x') as f:f.write(r.stdout)
     for bad in ('activate-storage','sh','cat /dev/mmcblk0'):need(sp.run(ssh+[bad],capture_output=True,timeout=6,env=ENV).returncode!=0,'unexpected command accepted')
     status=True
    time.sleep(.3)
   need(q.poll()==0,'QEMU failed/timeout; inspect local log privately');b=log.read_text(errors='replace')
   if a.mode=='normal':need(status and 'ARIA_RETURN TIMEOUT' in b,'normal proof missing')
   elif a.mode=='panic':need('Kernel panic' in b and 'Rebooting in 5 seconds' in b,'panic return missing')
   elif a.mode=='prearm':need('PREARM_FAILURE' in b and 'reboot: Restarting system' in b,'prearm return missing')
   elif a.mode=='secondary':need(all(x in b for x in ('SYNTHETIC_PRIMARY_KILLED','SECONDARY_TIMEOUT','reboot: Restarting system')) and 'ARIA_RETURN TIMEOUT' not in b,'secondary return missing')
   else:need('ARIA_RETURN TIMEOUT' in b,'primary return missing')
   print(a.mode,'QEMU-only PASS')
  finally:
   if q.poll() is None:
    q.terminate()
    try:q.wait(timeout=5)
    except sp.TimeoutExpired:q.kill();q.wait(timeout=5)
if __name__=='__main__':main()
