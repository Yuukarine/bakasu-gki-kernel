#!/usr/bin/env python3
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
from gki_profiles import ROOT, profile
from render_universal_ak3 import render, installer_for_artifact


class PageGuard(unittest.TestCase):
    def test_runtime_pages_before_core(self):
        p = profile(ROOT / 'profiles/gki/android14-6.1.yaml')
        text = render((ROOT / 'anykernel/gki/anykernel.sh').read_text(), p)
        self.assertLess(text.index('Page-size guard v2'), text.index('. tools/ak3-core.sh;'))
        (ROOT / '.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / '.tmp', prefix='page-guard-') as name:
            d=pathlib.Path(name);(d/'bin').mkdir();(d/'tools').mkdir()
            (d/'anykernel.sh').write_text(text)
            (d/'tools/ak3-core.sh').write_text('echo CORE_TOUCHED\nsplit_boot() { :; }\nflash_boot() { echo FLASH; }\n')
            scripts={'getprop':'echo Google', 'uname':f'echo {p["release"]}', 'getconf':'printf "%s\\n" "$TEST_PAGE"'}
            for name, body in scripts.items():
                f=d/'bin'/name;f.write_text('#!/bin/sh\n'+body+'\n');f.chmod(0o755)
            for pages, code in [('4096',0),('16384',1),('65536',1)]:
                r=subprocess.run(['sh','anykernel.sh'],cwd=d,env=dict(os.environ,PATH=str(d/'bin')+':'+os.environ['PATH'],TEST_PAGE=pages),capture_output=True,text=True)
                self.assertEqual(r.returncode,code,(r.stdout,r.stderr))
                self.assertEqual('CORE_TOUCHED' in r.stdout,code==0)
                self.assertEqual('FLASH' in r.stdout,code==0)
                if code:self.assertIn('page-size kernel cannot install this 4K package',r.stderr)

    def test_only_exact_historical_zip_can_use_legacy(self):
        p=profile(ROOT/'profiles/gki/android14-6.1.yaml');template=(ROOT/'anykernel/gki/anykernel.sh').read_text()
        old=json.loads((ROOT/'profiles/pixel/qualified/panther-cp1a-4k.json').read_text())['parent_zip_sha256']
        self.assertNotIn('Page-size guard v2',installer_for_artifact(template,p,old))
        self.assertIn('Page-size guard v2',installer_for_artifact(template,p,'0'*64))
        self.assertIn('Page-size guard v2',render(template,p))


if __name__=='__main__':unittest.main()
