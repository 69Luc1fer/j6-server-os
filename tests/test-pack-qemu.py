#!/usr/bin/env python3
"""Tiny synthetic tar/CPIO smoke checks only; no real rootfs, kernel or QEMU boot."""
import hashlib,io,pathlib,subprocess as s,tarfile,tempfile,unittest,os,importlib.util,uuid
D=pathlib.Path(__file__).resolve().parents[1];TOOL=D/'tools/pack-qemu.py'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cpio(b):
 out={};i=0
 while i<len(b):
  h=b[i:i+110];assert h[:6]==b'070701';v=[int(h[6+j*8:14+j*8],16) for j in range(13)];n=b[i+110:i+110+v[11]-1].decode();start=(i+110+v[11]+3)&~3;end=start+v[6];out[n]=(v[1],b[start:end]);i=(end+3)&~3
  if n=='TRAILER!!!':break
 return out
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir='/tmp');self.p=pathlib.Path(self.tmp.name);self.super=self.p/'supervisor';self.super.write_bytes(b'synthetic placeholder, not executable');self.base=self.p/'base.tar.zst';self.mkbase()
 def tearDown(self):self.tmp.cleanup()
 def mkbase(self,extra=None,shadow=b'root:!:0:0:99999:7:::\n'):
  buf=io.BytesIO()
  with tarfile.open(fileobj=buf,mode='w') as t:
   for n in ('bin','usr','usr/lib','usr/lib/systemd','usr/sbin','etc','etc/ssh','etc/systemd','etc/systemd/system'):
    m=tarfile.TarInfo(n);m.type=tarfile.DIRTYPE;m.mode=0o755;t.addfile(m)
   files={'bin/busybox':b'synthetic','usr/lib/systemd/systemd':b'synthetic','usr/sbin/sshd':b'synthetic','etc/passwd':b'root:x:0:0:root:/root:/bin/sh\n','etc/group':b'root:x:0:\n','etc/shadow':shadow,'etc/machine-id':b''}
   if extra:files.update(extra)
   for n,b in files.items():m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o644;t.addfile(m,io.BytesIO(b))
  self.base.write_bytes(s.check_output(['zstd','-q','-c'],input=buf.getvalue()))
 def call(self,mode='normal',digest=None):
  return s.run(['python3','-I','-B',str(TOOL),'--rootfs',str(self.base),'--rootfs-sha256',digest or sha(self.base),'--supervisor',str(self.super),'--supervisor-sha256',sha(self.super),'--new-workdir',str(self.p/mode),'--mode',mode],capture_output=True,timeout=10)
 def test_synthetic_normal(self):
  r=self.call();self.assertEqual(r.returncode,0,r.stderr);w=self.p/'normal';rows=cpio(s.check_output(['zstd','-qdc',str(w/'artifacts/initramfs-normal-QEMU.zst')]));init=rows['init'][1];self.assertIn(b'[ "$compat" = linux,dummy-virt ] || hold lab_only',init);self.assertNotIn(b'@USB_',init);self.assertIn(b'UNAVAILABLE_QEMU_ONLY',init);self.assertIn(b'rescue:x:1000:1000:',rows['etc/passwd'][1]);self.assertEqual(rows['etc/ssh/aria_host_key'][1],(w/'keys/host').read_bytes());self.assertNotIn((w/'keys/client').read_bytes(),b''.join(x[1] for x in rows.values()));self.assertEqual(rows['etc/ssh/aria_host_key'][0]&0o777,0o600);self.assertNotEqual(self.call().returncode,0)
 def test_synthetic_hold(self):
  r=self.call('hold');self.assertEqual(r.returncode,0,r.stderr);rows=cpio(s.check_output(['zstd','-qdc',str(self.p/'hold/artifacts/initramfs-hold-QEMU.zst')]));self.assertIn(b'hold synthetic_pre_systemd',rows['init'][1]);self.assertIn(b'|| hold lab_only',rows['init'][1])
 def test_wrong_hash(self):self.assertNotEqual(self.call(digest='0'*64).returncode,0);self.assertFalse((self.p/'normal').exists())
 def test_credential_path_rejected(self):self.mkbase({'etc/ssh/ssh_host_ed25519_key':b'fixture'});self.assertNotEqual(self.call().returncode,0);self.assertFalse((self.p/'normal').exists())
 def test_unlocked_base_rejected(self):self.mkbase(shadow=b'root::0:0:99999:7:::\n');self.assertNotEqual(self.call().returncode,0);self.assertFalse((self.p/'normal').exists())
 def test_expanded_hardlink_limit(self):
  buf=io.BytesIO()
  with tarfile.open(fileobj=buf,mode='w') as t:
   b=b'X'*64;m=tarfile.TarInfo('original');m.size=len(b);t.addfile(m,io.BytesIO(b))
   for i in range(2):
    m=tarfile.TarInfo('alias'+str(i));m.type=tarfile.LNKTYPE;m.linkname='original';t.addfile(m)
  self.base.write_bytes(s.check_output(['zstd','-q','-c'],input=buf.getvalue()))
  spec=importlib.util.spec_from_file_location('packer',TOOL);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  mod.MAX_PAYLOAD=128
  with self.assertRaisesRegex(ValueError,'expanded hardlink'):mod.load(self.base)
  mod.MAX_PAYLOAD=192;self.assertEqual(sum(len(b) for b,_,_,_ in mod.load(self.base).values()),192)
 def test_generated_containment(self):
  target=D/('refused-'+uuid.uuid4().hex);self.assertFalse(target.exists())
  r=s.run(['python3','-I','-B',str(TOOL),'--rootfs',str(self.base),'--rootfs-sha256',sha(self.base),'--supervisor',str(self.super),'--supervisor-sha256',sha(self.super),'--new-workdir',str(target)],capture_output=True)
  self.assertNotEqual(r.returncode,0);self.assertFalse(target.exists())
  alias=self.p/'alias';alias.symlink_to(self.p,target_is_directory=True)
  r=s.run(['python3','-I','-B',str(TOOL),'--rootfs',str(self.base),'--rootfs-sha256',sha(self.base),'--supervisor',str(self.super),'--supervisor-sha256',sha(self.super),'--new-workdir',str(alias/'outside')],capture_output=True)
  self.assertNotEqual(r.returncode,0);self.assertFalse((self.p/'outside').exists())
 def make_root(self):
  root=self.p/'rootfs';(root/'etc').mkdir(parents=True);(root/'etc/shadow').write_text('root:$synthetic:0:0:99999:7:::\n');return root
 def prepare(self,root):return s.run(['python3','-I','-B',str(D/'base/prepare-clean-root.py'),'--disposable-root',str(root),'--confirm-disposable'],capture_output=True)
 def test_prep_link_refusal(self):
  root=self.make_root();outer=self.p/'outside';os.link(root/'etc/shadow',outer);before=outer.read_bytes();self.assertNotEqual(self.prepare(root).returncode,0);self.assertEqual(outer.read_bytes(),before);self.assertFalse((root/'etc/machine-id').exists())
 def test_prep_credential_preflight(self):
  root=self.make_root();ssh=root/'etc/ssh';ssh.mkdir();(ssh/'ssh_host_fixture_key').write_text('synthetic placeholder');before=(root/'etc/shadow').read_bytes();self.assertNotEqual(self.prepare(root).returncode,0);self.assertEqual((root/'etc/shadow').read_bytes(),before);self.assertFalse((root/'etc/machine-id').exists())
 def test_prep_ancestor_and_late_target_preflight(self):
  root=self.make_root();outer=self.p/'outside-dir';outer.mkdir();(root/'etc/apk').symlink_to(outer,target_is_directory=True);before=(root/'etc/shadow').read_bytes();self.assertNotEqual(self.prepare(root).returncode,0);self.assertEqual((root/'etc/shadow').read_bytes(),before);self.assertFalse((outer/'repositories').exists())
 def test_prep_success(self):
  root=self.make_root();r=self.prepare(root);self.assertEqual(r.returncode,0,r.stderr);self.assertTrue((root/'etc/shadow').read_bytes().startswith(b'root:!:'));self.assertEqual((root/'etc/machine-id').read_bytes(),b'');self.assertEqual(os.readlink(root/'etc/systemd/system/default.target'),'/usr/lib/systemd/system/multi-user.target')
 def test_build_output_refusal(self):
  target=self.p/'not-created';alias=self.p/'dangling';alias.symlink_to(target);r=s.run(['/bin/sh',str(D/'tools/build-supervisor.sh'),str(self.p),str(alias)],capture_output=True);self.assertNotEqual(r.returncode,0);self.assertFalse(target.exists())
  inside=D/('refused-'+uuid.uuid4().hex);r=s.run(['/bin/sh',str(D/'tools/build-supervisor.sh'),str(self.p),str(inside)],capture_output=True);self.assertNotEqual(r.returncode,0);self.assertFalse(inside.exists())
 def test_qemu_private_input_refusal(self):
  self.assertEqual(self.call().returncode,0)
  work=self.p/'normal';keys=work/'keys';(keys/'client').chmod(0o644)
  tool=D/'tools/test-qemu.py';cmd=['python3','-I','-B',str(tool),'--kernel',str(self.super),'--kernel-sha256',sha(self.super),'--workdir',str(work)]
  r=s.run(cmd,capture_output=True);self.assertNotEqual(r.returncode,0);self.assertIn(b'private generated file missing',r.stderr);self.assertFalse((work/'lab/normal.log').exists())
  (keys/'client').chmod(0o600);move=self.p/'foreign-keys';keys.rename(move);keys.symlink_to(move,target_is_directory=True)
  r=s.run(cmd,capture_output=True);self.assertNotEqual(r.returncode,0);self.assertIn(b'private generated directory missing',r.stderr);self.assertFalse((work/'lab/normal.log').exists())
 def test_cpio_reserved_trailer(self):
  self.mkbase({'TRAILER!!!':b'fixture'})
  self.assertNotEqual(self.call().returncode,0);self.assertFalse((self.p/'normal').exists())
 def test_cpio_overlay_ancestor_collision(self):
  self.mkbase({'init/child':b'fixture'})
  self.assertNotEqual(self.call().returncode,0);self.assertFalse((self.p/'normal/artifacts/initramfs-normal-QEMU.zst').exists())
 def test_cpio_uid_range(self):
  for uid in (-1,2**32):
   buf=io.BytesIO()
   with tarfile.open(fileobj=buf,mode='w') as t:
    m=tarfile.TarInfo('fixture');m.uid=uid;m.size=1;t.addfile(m,io.BytesIO(b'x'))
   self.base.write_bytes(s.check_output(['zstd','-q','-c'],input=buf.getvalue()))
   self.assertNotEqual(self.call().returncode,0);self.assertFalse((self.p/'normal').exists())
 def test_trailing_tar_refusal(self):
  raw=s.check_output(['zstd','-qdc',str(self.base)])
  for tail in (b'X'*(1024*1024),b'\0'*(2*1024*1024)):
   self.base.write_bytes(s.check_output(['zstd','-q','-c'],input=raw+tail))
   self.assertNotEqual(self.call().returncode,0);self.assertFalse((self.p/'normal').exists())
 def test_truncated_zstd_refusal(self):
  data=self.base.read_bytes();self.base.write_bytes(data[:-4]);self.assertNotEqual(self.call().returncode,0);self.assertFalse((self.p/'normal').exists())
if __name__=='__main__':unittest.main()
