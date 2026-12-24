#!/usr/bin/env python3
"""Clean-base adjustments only, on a new disposable rootfs; never a host installer."""
import argparse,contextlib,os,pathlib,secrets,stat

def need(c,m):
 if not c:raise ValueError(m)

DIR=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC

def main():
 p=argparse.ArgumentParser();p.add_argument('--disposable-root',type=pathlib.Path,required=True);p.add_argument('--confirm-disposable',action='store_true');a=p.parse_args()
 root=a.disposable_root.absolute();need(a.confirm_disposable and root.name=='rootfs' and root==root.resolve() and root!=pathlib.Path('/rootfs'),'fresh explicitly disposable rootfs required')
 rfd=os.open(root,DIR)
 try:
  rootdev=os.fstat(rfd).st_dev
  def mount_id(fd):
   with open(f'/proc/self/fdinfo/{fd}') as stream:
    ids=[line.split()[1] for line in stream if line.startswith('mnt_id:')]
   need(len(ids)==1 and ids[0].isdigit(),'mount identity unavailable');return ids[0]
  rootmount=mount_id(rfd)
  @contextlib.contextmanager
  def parent(path,create=False):
   parts=pathlib.PurePosixPath(path).parts;need(parts and all(x not in ('/','..','.') for x in parts),'invalid controlled path')
   fd=os.dup(rfd)
   try:
    for part in parts[:-1]:
     try:nfd=os.open(part,DIR,dir_fd=fd)
     except FileNotFoundError:
      if not create:yield None,parts[-1];return
      os.mkdir(part,0o755,dir_fd=fd);nfd=os.open(part,DIR,dir_fd=fd)
     need(os.fstat(nfd).st_dev==rootdev and mount_id(nfd)==rootmount,'cross-mount controlled directory');os.close(fd);fd=nfd
    yield fd,parts[-1]
   finally:os.close(fd)
  def inspect(path,kind):
   with parent(path) as (fd,n):
    if fd is None:return None
    try:st=os.stat(n,dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError:return None
    need(st.st_dev==rootdev and st.st_nlink==1,'hardlinked or cross-device controlled path')
    need((kind=='file' and stat.S_ISREG(st.st_mode)) or (kind=='link' and stat.S_ISLNK(st.st_mode)),'unsafe controlled target')
    return st
  def read_shadow():
   with parent('etc/shadow') as (fd,n):
    need(fd is not None,'missing shadow parent')
    f=os.open(n,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=fd)
    with os.fdopen(f,'r') as stream:
     st=os.fstat(stream.fileno());need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_dev==rootdev and mount_id(stream.fileno())==rootmount and st.st_size<=4*1024*1024,'unsafe shadow')
     lines=stream.read().splitlines()
     need(lines,'missing shadow entries')
     locked=[]
     for line in lines:
      fields=line.split(':');need(len(fields)>=2,'bad passwd field');fields[1]='!';locked.append(':'.join(fields))
     return '\n'.join(locked)+'\n'
  files={'etc/shadow':(None,0o600),'etc/machine-id':('',0o444),'etc/hostname':('aria-j6-v01-base\n',0o644),'etc/hosts':('127.0.0.1 localhost\n::1 localhost\n',0o644),'etc/fstab':('# No automatic mounts.\n',0o644),'etc/apk/repositories':('# Offline cache only.\n',0o644),'etc/systemd/system/ldconfig.service.d/10-musl.conf':('[Unit]\nConditionPathExists=/lib/ld-linux-aarch64.so.1\n',0o644)}
  links={'etc/systemd/system/default.target':'/usr/lib/systemd/system/multi-user.target','usr/sbin/agetty':'../../sbin/agetty','etc/systemd/system-generators/systemd-imds-generator':'/dev/null'}
  # All controlled path and credential checks happen before any mutation.
  for n in files:inspect(n,'file')
  for n in links:inspect(n,'link')
  for n in ('usr/local/bin/.placeholder','etc/ssh/.placeholder'):
   with parent(n):pass
  def walk_error(exc):raise exc
  for directory,dirs,names in os.walk(root,followlinks=False,onerror=walk_error):
   for n in dirs:
    st=(pathlib.Path(directory)/n).lstat();need(st.st_dev==rootdev,'cross-device base subtree')
   for n in dirs+names:
    need(n not in ('authorized_keys','authorized_keys2','.ssh','aria_host_key','aria_authorized_keys') and not n.startswith('ssh_host_'),'base contains SSH keys')
  files['etc/shadow']=(read_shadow(),0o600)
  def replace(path,data,mode=None):
   with parent(path,create=True) as (fd,n):
    temp='.aria-prep-'+secrets.token_hex(16);created=False
    try:
     if mode is None:
      os.symlink(data,temp,dir_fd=fd);created=True
     else:
      f=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,mode,dir_fd=fd);created=True
      with os.fdopen(f,'w') as stream:
       stream.write(data);stream.flush();os.fchmod(stream.fileno(),mode);os.fsync(stream.fileno())
     # Recheck target at write time. Atomic replace never writes through a hardlink.
     try:old=os.stat(n,dir_fd=fd,follow_symlinks=False)
     except FileNotFoundError:old=None
     if old is not None:
      need(old.st_nlink==1 and old.st_dev==rootdev and ((mode is None and stat.S_ISLNK(old.st_mode)) or (mode is not None and stat.S_ISREG(old.st_mode))),'changed controlled target')
     os.replace(temp,n,src_dir_fd=fd,dst_dir_fd=fd);created=False;os.fsync(fd)
    finally:
     if created:os.unlink(temp,dir_fd=fd)
  for n,(value,mode) in files.items():replace(n,value,mode)
  for n,target in links.items():replace(n,target)
  with parent('usr/local/bin/.placeholder',create=True):pass
 finally:os.close(rfd)
 print('Disposable clean base prepared; package ownership/metadata must be independently normalized before packing.')
if __name__=='__main__':main()
