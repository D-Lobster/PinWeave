"""Offline product tests. Python 3.10+ standard library, Node 18+ for JS mocks."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / 'skills'
DRAW = S / 'pinweave-draw'
V = S / 'pinweave-verify' / 'tools'
for sub in ('pinweave-layout', 'pinweave-review'):
    sys.path.insert(0, str(S / sub / 'tools'))
from test_layout import LayoutTests
from test_enet import NetTests
from test_draw import DrawTests
from test_verify import VerifyTests
from test_editor import EditorTests
from test_parts import PartsTests
from test_intent import IntentTests


class PluginTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name)

    def cli(self, status, *args):
        r = subprocess.run([sys.executable, '-B', '-X', 'utf8', *map(str, args)],
                           capture_output=True, cwd=self.w, encoding='utf-8', timeout=10)
        self.assertEqual(r.returncode, status, r.stdout + r.stderr)
        return r.stdout

    def test_manifest(self):
        cfg = json.loads((ROOT/'plugin.json').read_text('utf-8'))
        self.assertEqual(cfg['name'], 'pinweave-plugin')
        self.assertEqual(cfg['$schema'], 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json')
        self.assertRegex(cfg['version'], r'^\d+\.\d+\.\d+$')
        ui = cfg['extensions']['com.openai']['interface']
        self.assertEqual(ui['displayName'], 'PinWeave')
        self.assertLessEqual(len(ui['shortDescription']), 30)
        for name in ('logo', 'composerIcon'):
            ET.parse(ROOT / ui[name])
        skills = {p.parent.name for p in S.glob('*/SKILL.md')}
        self.assertEqual(skills, {f'pinweave-{s}' for s in ('easyeda','draw','layout','pcb','rf-pcb','placement','review','verify')})
        for name in skills:
            md = (S/name/'SKILL.md').read_text('utf-8')
            lines = md.splitlines()
            self.assertEqual(lines[:2], ['---', 'name: ' + name])
            self.assertTrue(json.loads(lines[2].removeprefix('description: ')))
            self.assertEqual(lines[3], '---')
            for file in re.findall(r'\]\(([^)]+)\)', md):
                self.assertTrue((S/name/file).is_file(), file)

    def test_placement_assets(self):
        ref = S/'pinweave-placement'/'references'
        for i in range(63,67):
            name = f'p{i}.svg'
            self.assertIn(name, (ref/'atlas.md').read_text('utf8'))
            self.assertTrue(ET.parse(ref/name).getroot().tag.endswith('}svg'))

    def test_rf_atlas(self):
        ref = S/'pinweave-rf-pcb'/'references'
        atlas = (ref/'atlas.md').read_text('utf-8')
        for i in range(51, 63):
            name = f'images/rf-{i}.svg'
            self.assertEqual(atlas.count('(' + name + ')'), 1)
            self.assertTrue(ET.parse(ref/name).getroot().tag.endswith('}svg'))

    def test_runtime_inventory(self):
        listed = (ROOT/'scripts/runtime-files.txt').read_text('utf-8').splitlines()
        self.assertEqual(len(listed),len(set(listed)))
        self.assertTrue(all((ROOT/f).is_file() for f in listed))
        self.assertTrue(all(p.relative_to(ROOT).as_posix() in listed for p in S.rglob('*')
                            if p.is_file() and '__pycache__' not in p.parts))
        for name in listed:
            self.assertTrue(name in ('NOTICES.md','assets/pinweave.svg','plugin.json') or
                            name.startswith('skills/'), name)
            path = ROOT/name
            self.assertTrue(path.resolve().is_relative_to(ROOT) and not path.is_symlink(), name)
            self.assertNotIn(path.suffix.lower(), {'.epro2','.epru','.eprj3','.log','.zip'}, name)
            self.assertNotRegex(path.read_text('utf-8'), r'(?i)(?:\b[a-z]:[\\/]|/(?:Users|home)/)[\w.-]+[\\/]', name)

    def test_portable_example(self):
        tool = S/'pinweave-review'/'tools'
        self.cli(0,tool/'intent.py',tool/'intent.json')
        self.cli(0,tool/'intent.py',tool/'intent.json',tool/'demo.enet')

    def check_net(self, status, path):
        return self.cli(status, DRAW/'scripts/check_net.py', DRAW/'assets/pins.csv', path)

    def test_network(self):
        self.assertIn('PASS', self.check_net(0, DRAW/'assets/good.net'))

    def test_split(self):
        self.assertIn('U1-3', self.check_net(1, DRAW/'assets/bad.net'))

    def test_auto_review(self):
        raw = (DRAW/'assets/good.net').read_text('utf-8')
        temp = self.w/'auto.net'
        temp.write_text(raw.replace('RESET', '$AUTO'), encoding='utf-8')
        self.assertIn('REVIEW', self.check_net(3, temp))

    def test_incomplete(self):
        self.check_net(2, self.w/'missing.net')

    def test_route_and_no_overwrite(self):
        dest = self.w/'candidate.json'
        args = [DRAW/'scripts/route.py', DRAW/'assets/pins.csv', DRAW/'assets/routes.json', dest]
        self.assertIn('RESET 3', self.cli(0, *args))
        saved = dest.read_bytes()
        entries = json.loads(saved)
        self.assertEqual(sum(h['type']=='LINE' for h,_ in entries),5)
        self.cli(1,*args)
        self.assertEqual(saved, dest.read_bytes())

    def test_wrong_pin_placement(self):
        src = json.loads((DRAW/'assets/routes.json').read_text('utf-8'))
        src['pins']['U1-3'] = [215,135]
        route = self.w/'slant.json'
        route.write_text(json.dumps(src), encoding='utf-8')
        dest = self.w/'invalid.json'
        self.cli(1,DRAW/'scripts/route.py',DRAW/'assets/pins.csv',route,dest)
        self.assertFalse(dest.exists())

    def page(self, status, key=None, new=None, expected=None):
        raw = json.loads((V/'page.json').read_text('utf-8'))
        if key == 'nc':
            raw['parts'][0]['pins'][1]['nc'] = new
        elif key:
            raw[key] = new
        temp = self.w/'after.json'
        temp.write_text(json.dumps(raw),encoding='utf-8')
        return self.cli(status, V/'pages.py', expected or V/'expected.json',temp)

    def test_page(self):
        self.page(0)

    def test_nc_flip(self):
        self.assertIn('NC_DIFF', self.page(1,'nc',False))

    def test_nc_unknown(self):
        self.page(2,'nc',None)

    def test_changed_project(self):
        self.assertIn('PROJECT_MISMATCH',self.page(1,'project','elsewhere'))

    def test_missing_page(self):
        self.assertIn('MISSING_PAGE', self.page(1,'page','sch02'))

    def test_no_board(self):
        self.page(2,expected=self.w/'absent.json')

    def test_js_read_only(self):
        r = subprocess.run(['node',str(ROOT/'scripts/test_read_page.mjs')],cwd=self.w,
                           capture_output=True,encoding='utf-8',timeout=10)
        self.assertEqual(r.returncode,0,r.stderr)

if __name__ == '__main__':
    unittest.main(verbosity=2)
