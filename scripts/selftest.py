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
                self.assertTrue((S/name/file.split('#')[0]).is_file(), file)

    def test_placement_assets(self):
        ref = ROOT/'scripts/atlas-source/pinweave-placement'/'references'
        for i in range(63,67):
            name = f'p{i}.svg'
            self.assertIn(name, (ref/'atlas.md').read_text('utf8'))
            self.assertTrue(ET.parse(ref/name).getroot().tag.endswith('}svg'))

    def test_placement_links(self):
        import re
        folder = S/'pinweave-placement'
        guide = folder/'references/decisions.md'
        self.assertIn('(references/decisions.md)', (folder/'SKILL.md').read_text('utf8'))
        for page in [folder/'SKILL.md', guide]:
            for target in re.findall(r'\]\(([^)]+)\)', page.read_text('utf8')):
                if not target.startswith('https://'):
                    self.assertTrue((page.parent/target.split('#')[0]).is_file(), target)

    def test_placement_gallery(self):
        import re
        base = S/'pinweave-placement'
        gallery = ROOT/'scripts/atlas-source/pinweave-placement/references/gallery'
        index = gallery/'index.md'
        self.assertIn('(../pinweave-pcb/references/PinWeave_Atlas.html#67)', (base/'SKILL.md').read_text('utf8'))
        docs = set(gallery.glob('*.md')) - {index}
        links = re.findall(r'\]\(([^)]+[.]md)\)', index.read_text('utf8'))
        self.assertEqual({gallery/x for x in links}, docs)
        images = []
        for doc in docs:
            page = doc.read_text('utf8')
            self.assertIn('https://', page)
            self.assertIn('(index.md)', page)
            images.extend(re.findall(r'\]\((p[0-9]+[.]svg)\)', page))
        self.assertCountEqual(images, [f'p{i}.svg' for i in range(67,127)])
        for name in images:
            svg = ET.parse(gallery/name).getroot()
            self.assertEqual(len(svg.findall('{*}g')), 2, name)
            self.assertTrue(svg.findtext('{*}desc'), name)
            for panel in svg.findall('{*}g'):
                self.assertGreater(len(panel.findall('{*}text')), 1, name)

    def test_offline_atlas(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('atlas', ROOT/'scripts/atlas.py')
        atlas = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(atlas)
        self.assertTrue(atlas.DEST.read_bytes() == atlas.render().encode(), 'Run python scripts/atlas.py')
        self.assertEqual(len(atlas.collect()), 126)

    def test_atlas_runtime(self):
        import re
        files = (ROOT/'scripts/runtime-files.txt').read_text('utf8').splitlines()
        self.assertEqual([x for x in files if x.endswith('PinWeave_Atlas.html')],
                         ['skills/pinweave-pcb/references/PinWeave_Atlas.html'])
        self.assertFalse(any(x.startswith('skills/') and x.endswith('.svg') for x in files))
        for key in ('pcb', 'rf-pcb', 'placement'):
            for page in (S/('pinweave-'+key)).rglob('*.md'):
                for link in re.findall(r'\]\(([^)]+)\)', page.read_text('utf8')):
                    if link.startswith('https://'):
                        continue
                    path, _, fragment = link.partition('#')
                    self.assertIn((page.parent/path).resolve().relative_to(ROOT).as_posix(), files)
                    if path.endswith('.html') and fragment:
                        self.assertIn(int(fragment), range(1, 127))

    def test_h08_views(self):
        folder = ROOT/'scripts/atlas-source/pinweave-placement/references/gallery'
        for n in range(67,127):
            svg = ET.parse(folder/f'p{n}.svg').getroot()
            self.assertEqual(svg.get('viewBox'), '0 0 1040 346')
            left, right = svg.findall('{*}g')
            self.assertNotEqual(ET.tostring(left.find('{*}g')), ET.tostring(right.find('{*}g')))
            for side in [left, right]:
                self.assertEqual(len(side.find('{*}g').findall('{*}g')), 6)

    def test_atlas_query(self):
        import runpy
        env=runpy.run_path(str(S/'pinweave-pcb/references/atlas_query.py'))
        search=env['search']
        self.assertEqual([r['id'] for r in search('TI-ESD')],[18,78,91])
        self.assertEqual([r['id'] for r in search('#067')],[67])
        self.assertTrue(list(search('Nordic',True)))
        rows=list(search(''))
        self.assertEqual(len(rows),126)
        for row in rows:
            self.assertTrue(ET.fromstring(env['extract'](row)).tag.endswith('}svg'))

    def test_rf_atlas(self):
        ref = ROOT/'scripts/atlas-source/pinweave-rf-pcb'/'references'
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
