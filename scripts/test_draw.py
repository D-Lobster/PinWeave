"""Offline regression tests for routing, target pins and Protel2 input."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


DRAW = Path(__file__).resolve().parents[1] / 'skills' / 'pinweave-draw'
ASSETS = DRAW / 'assets'
PINS = (ASSETS / 'pins.csv').read_text('utf-8-sig')
NET = (ASSETS / 'good.net').read_text('utf-8-sig')
RECIPE = (ASSETS / 'routes.json').read_text('utf-8-sig')


class DrawTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name)
        self.out = self.w / 'candidate.json'
        self.pins = self.w / 'pins.csv'
        self.pins.write_text(PINS, encoding='utf-8')

    def cli(self, status, script, *args):
        result = subprocess.run([sys.executable, '-B', '-X', 'utf8',
                                 DRAW / 'scripts' / script, self.pins, *args],
                                cwd=self.w, capture_output=True, encoding='utf-8', timeout=10)
        log = result.stdout + result.stderr
        self.assertEqual(result.returncode, status, log)
        self.assertNotIn('Traceback', log)
        return log

    def route(self, status, *args, recipe=RECIPE):
        source = self.w / 'routes.json'
        source.write_text(recipe, encoding='utf-8')
        log = self.cli(status, 'route.py', source, self.out, *args)
        self.assertEqual(self.out.exists(), status == 0, log)
        return log

    def reject_table(self, table):
        self.pins.write_text(table, encoding='utf-8')
        self.assertIn('STOP', self.cli(2, 'check_net.py', ASSETS / 'good.net'))
        self.assertIn('STOP', self.route(1))

    def test_duplicate_headers_and_wrong_width(self):
        # A last-value-wins reader would silently discard the conflicting first net.
        self.reject_table('核对用网络,' + PINS.rstrip().replace('\n', '\nGND,'))
        for old, new in [('依据', ' 核对用网络 '), ('依据', ''),
                         ('VDD,教学图', 'VDD'), ('VDD,教学图', 'VDD,教学图,extra')]:
            with self.subTest(new=new):
                self.reject_table(PINS.replace(old, new, 1))

    def test_invalid_or_ambiguous_endpoint(self):
        for row in [',1,VDD', 'R10, ,VDD', 'R-10,1,VDD', 'R10,A-1,VDD',
                    'R10,?,VDD', 'R10,1,', 'R10,1,待确认', 'U1,1,VDD']:
            with self.subTest(row=row):
                self.reject_table(PINS.replace('R10,1,VDD', row))

    def test_invalid_export_endpoint(self):
        path = self.w / 'invalid.net'
        for invalid in ('R10-', '-1', 'R10-A-1', 'R10-?', 'U1-1'):
            with self.subTest(invalid=invalid):
                path.write_text(NET.replace('R10-1', invalid), encoding='utf-8')
                self.cli(2, 'check_net.py', path)

    def test_auto_name_review_requires_same_members(self):
        path = self.w / 'actual.net'
        self.pins.write_text(PINS.replace('RESET', '$5N01'), encoding='utf-8')
        for status, name in [(3, '$5N02'), (1, '$6N02'), (1, '$5N02\nU1-4')]:
            with self.subTest(name=name):
                path.write_text(NET.replace('RESET', name), encoding='utf-8')
                log = self.cli(status, 'check_net.py', path)
                self.assertEqual('REVIEW' in log, status == 3)

    def test_duplicate_json_keys(self):
        for key in ('pins', 'U1-3', 'RESET'):
            with self.subTest(key=key):
                recipe = RECIPE.replace(f'"{key}"', f'"{key}": null, "{key}"', 1)
                self.assertIn('重复 JSON 键', self.route(1, recipe=recipe))

    def geometry(self, **shapes):
        page = dict(id='A', bodies=[], texts=[], wires=[])
        page.update(shapes)
        path = self.w / 'layout.json'
        path.write_text(json.dumps(dict(expected_pages=['A'], pages=[page])), encoding='utf-8')
        return path

    def test_geometry_in_api_coordinates(self):
        path = self.geometry(bodies=[dict(id='U1', box=[220, 45, 259, 216]),
                                     dict(id='C1', box=[150, -135, 170, -125])])
        original = path.read_bytes()
        self.assertIn('预检通过', self.route(0, '--geometry', path, '--page', 'A'))
        rows = json.loads(self.out.read_text('utf-8'))
        self.assertTrue(any(b.get('startY') == b.get('endY') == -130 for _, b in rows))
        self.assertEqual(path.read_bytes(), original)

    def test_geometry_blocks_collision(self):
        box = dict(id='obstacle', box=[150, 125.5, 170, 135])
        for code, shapes in [('WIRE_IN_BODY', dict(bodies=[box])),
                             ('WIRE_IN_TEXT', dict(texts=[box])),
                             ('WIRE_OVERLAP', dict(wires=[dict(id='old', line=[150, 130, 180, 130])]))]:
            with self.subTest(code=code):
                self.assertIn(code, self.route(1, '--geometry', self.geometry(**shapes), '--page', 'A'))

    def test_native_wire_plan_splits_at_t(self):
        self.route(0, '--native')
        ops = json.loads(self.out.read_text('utf-8'))
        self.assertEqual(len(ops), 5)
        for op in ops:
            self.assertEqual(set(op), {'op', 'net', 'line'})
            self.assertEqual(op['op'], 'wire')
        self.assertCountEqual([op['line'] for op in ops if op['net'] == 'RESET'],
                              [[100, 100, 100, 130], [100, 130, 100, 160], [100, 130, 220, 130]])

    def test_native_join_bends_and_preflight(self):
        recipe = json.loads(RECIPE)
        recipe['paths']['VDD'] = [['R10-1', [100, 215]], ['U1-1', [220, 215], [100, 215]]]
        args = ('--native', '--geometry', self.geometry(bodies=[dict(id='X', box=[150, 210, 170, 220])]),
                '--page', 'A')
        self.assertIn('WIRE_IN_BODY', self.route(1, *args, recipe=json.dumps(recipe)))
        self.geometry(bodies=[dict(id='X', box=[150, 221, 170, 230])])
        self.route(0, *args, recipe=json.dumps(recipe))
        ops = json.loads(self.out.read_text('utf-8'))
        self.assertEqual([op['line'] for op in ops if op['net'] == 'VDD'],
                         [[100, 200, 100, 215, 220, 215, 220, 200]])

    def test_native_closed_loop_keeps_every_edge_once(self):
        recipe = json.loads(RECIPE)
        recipe['paths']['VDD'].append(['R10-1', [100, 215], [220, 215], 'U1-1'])
        self.route(0, '--native', recipe=json.dumps(recipe))
        ops = json.loads(self.out.read_text('utf-8'))
        self.assertEqual([op['line'] for op in ops if op['net'] == 'VDD'],
                         [[100, 200, 100, 215, 220, 215, 220, 200, 100, 200]])

    def test_missing_page_or_pair(self):
        path = self.geometry()
        for args in [('--page', 'A'), ('--geometry', path), ('--geometry', path, '--page', 'B'),
                     ('--geometry', path, '--page', 'A')]:
            with self.subTest(args=args):
                self.assertIn('STOP', self.route(1, *args))


if __name__ == '__main__':
    unittest.main()
