#!/usr/bin/env python3
import pathlib,sys,tempfile,unittest,json,os,shutil
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from enroll_oplus_local_ota import fields,protected_candidate,DEVICES
class OplusEnrollment(unittest.TestCase):
 def test_wire_reader(self): self.assertEqual(fields(b'\x08\x96\x01\x12\x01x')[1],[150]);self.assertEqual(fields(b'\x12\x01x')[2],[b'x'])
 def test_protected_only_proven(self):
  base='keep\nproven\nother\n'; c,a,u=protected_candidate(base,[('m','proven','0x1'),('m','keep','0x2')],[('m','proven','0x1')]);self.assertEqual(c,'keep\nother\n');self.assertEqual(len(a),1);self.assertEqual(len(u),1)
 def test_unproven_is_retained(self):
  c,a,u=protected_candidate('x\ny\n',[('m','x','0x1')],[('m','x','0x2')]);self.assertEqual(c,'x\ny\n');self.assertFalse(a);self.assertEqual(len(u),1)
 def test_device_allowlist(self): self.assertEqual(DEVICES,{'oneplus12':'sm8650','oneplus12r':'sm8550'})
 def test_path_policy(self):
  with tempfile.TemporaryDirectory() as t:
   p=pathlib.Path(t);self.assertRaises(ValueError, __import__('enroll_oplus_local_ota').enroll, 'oneplus12', p, p/'out')
 def test_dropin_requires_single_input(self):
  with tempfile.TemporaryDirectory(dir=pathlib.Path.cwd()/'.tmp') as t:
   p=pathlib.Path(t);d=pathlib.Path.cwd()/'.tmp/oplus-fw/oneplus12';d.mkdir(parents=True,exist_ok=True)
   try:
    self.assertRaises(ValueError, __import__('enroll_oplus_local_ota').enroll, 'oneplus12', d, p/'out')
   finally:
    shutil.rmtree(d,ignore_errors=True)
if __name__=='__main__':unittest.main()
