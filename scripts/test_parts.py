"""Synthetic, in-memory EDA Pro project records."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills' / 'pinweave-verify' / 'tools'))
import parts


class PartsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'sample.epro2'
        self.defaults = {'Symbol': 's', 'Footprint': 'f', 'Convert to PCB': 'yes', 'Add into BOM': 'yes'}
        self.local = {'Designator': 'C1', 'Value': '100nF', 'LCSC Part Name': '0.1µF ±10% 25V'}
        self.hints = {'DeviceName': json.dumps({'uuid': 'd'})}

    def project(self, pads=('1', '2'), units=1):
        lines = []

        def add(kind, **data):
            head = dict(type=kind, id=str(len(lines)))
            lines.append(json.dumps(head) + '||' + json.dumps(data) + '|')
            return head['id']

        add('DOCHEAD', docType='SYMBOL', uuid='s')
        for _ in range(units):
            add('PART')
        for pin in ('1', '2'):
            add('ATTR', parentId=add('PIN'), key='Pin Number', value=pin)
        add('DOCHEAD', docType='FOOTPRINT', uuid='f')
        for n in pads:
            add('PAD', num=n)
        add('DOCHEAD', docType='DEVICE', uuid='d')
        add('META', attributes=self.defaults)
        add('DOCHEAD', docType='SCH_PAGE', uuid='page')
        component = add('COMPONENT', attrs=self.hints)
        for key, value in self.local.items():
            add('ATTR', parentId=component, key=key, value=value)
        with zipfile.ZipFile(self.path, 'w') as out:
            out.writestr('sample.epru', '\n'.join(lines))

    def scoped(self, other=''):
        def meta(**kw):
            return [({'type': 'META'}, kw)]
        return {'BOARD': {'b': []}, 'SCH': {'s': meta(board='b'), 'old': meta(board=other)},
                'SCH_PAGE': {'z': meta(schematic='s'), 'a': meta(schematic='s'),
                             'history': meta(schematic='old')}}

    def test_active_board_keeps_sibling_pages(self):
        self.assertEqual(parts.select_pages(self.scoped()), ('board:b', ['z', 'a']))

    def test_explicit_history(self):
        self.assertEqual(parts.select_pages(self.scoped(), page='history')[1], ['history'])
        self.assertEqual(len(parts.select_pages(self.scoped(), all_pages=True)[1]), 3)

    def test_multiple_boards(self):
        docs = self.scoped('second')
        docs['BOARD']['second'] = []
        with self.assertRaises(ValueError):
            parts.select_pages(docs)
        self.assertEqual(parts.select_pages(docs, board='second')[1], ['history'])

    def test_bad_scope(self):
        for opts in (dict(page='missing'), dict(board='missing'), dict(board='b', page='a')):
            with self.assertRaises(ValueError):
                parts.select_pages(self.scoped(), **opts)
        with self.assertRaises(ValueError):
            parts.select_pages(self.scoped('broken'))

    def test_unscoped_archive(self):
        self.project()
        self.assertEqual(parts.audit(self.path)['scope'], 'unscoped')
        self.assertEqual(parts.audit(self.path, page='page')['counts']['parts'], 1)

    def check(self, expected):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = parts.main([str(self.path), '--json'])
        self.assertEqual(rc, expected, buf.getvalue())
        if expected != 2:
            result = json.loads(buf.getvalue())
            return {i['code']: i['detail'] for i in result['issues']}

    def test_repeated_pads_and_units(self):
        self.project(('1', '1', '2'))
        before = self.path.read_bytes()
        self.assertEqual(self.check(0), {})
        self.assertEqual(parts.audit(self.path)['counts'], dict(parts=1, values_checked=1, values_unavailable=0, pad_sets_checked=1))
        self.assertEqual(before, self.path.read_bytes())

    def test_missing_extra_and_opaque_numbers(self):
        self.project(('01', '2', 'A'))
        self.assertEqual(self.check(1), {'PIN_WITHOUT_PAD': ['1'], 'PAD_WITHOUT_PIN': ['01', 'A']})
        self.project(('1', '2', 'EP'))
        self.assertEqual(self.check(3), {'PAD_WITHOUT_PIN': ['EP']})

    def test_incomplete_coverage(self):
        self.project(('1', ''))
        self.assertIn('UNRESOLVED_PIN_PAD', self.check(3))
        self.project(units=2)
        self.assertIn('MULTI_UNIT', self.check(3))
        self.local.update(Designator='?', Device='unknown', Symbol='unknown')
        self.project()
        self.assertTrue({'UNRESOLVED_SYMBOL', 'UNRESOLVED_DEVICE', 'UNRESOLVED_DESIGNATOR'} <= self.check(3).keys())

    def test_local_value_takes_precedence(self):
        self.defaults['Value'] = '100nF'
        self.local['Value'] = '10nF'
        self.project()
        self.assertEqual(self.check(1).keys(), {'INSTANCE_OVERRIDE', 'BOM_VALUE_MISMATCH'})
        self.local['Value'] = '10nF or 20nF'
        self.project()
        self.assertIn('VALUE_AMBIGUOUS', self.check(3))

    def test_pending_and_missing_independent(self):
        self.local = {'Designator': 'U2', 'Name': 'IC_TBD'}
        del self.defaults['Footprint']
        self.project()
        self.assertEqual(self.check(1).keys(), {'PENDING_PART', 'MISSING_FOOTPRINT'})
        self.local.pop('Name')
        self.hints['FootprintName'] = json.dumps({'name': 'package'})
        self.project()
        self.assertEqual(self.check(3).keys(), {'UNRESOLVED_FOOTPRINT'})

    def test_flags(self):
        self.defaults['Add into BOM'] = 'no'
        self.local['Value'] = '1nF'
        self.project(('1',))
        self.assertEqual(self.check(1).keys(), {'EXCLUDED', 'PIN_WITHOUT_PAD'})
        self.defaults['Convert to PCB'] = 'no'
        self.project(('1',))
        self.assertEqual(self.check(0), {'EXCLUDED': 'PCB=no BOM=no'})
        del self.defaults['Convert to PCB']
        self.project()
        self.assertIn('UNKNOWN_FLAGS', self.check(3))

    def test_name_only_and_alternative_supplier(self):
        del self.defaults['Footprint']
        self.local.update(FootprintName='SAMPLE-2',采购规格='1uF 20V')
        self.project()
        self.assertEqual(self.check(3),{'UNRESOLVED_FOOTPRINT':'SAMPLE-2'})
        result = parts.audit(self.path,'采购规格')
        self.assertIn('BOM_VALUE_MISMATCH',[i['code'] for i in result['issues']])
        with self.assertRaises(ValueError):
            parts.audit(self.path,'Value')

    def test_value_coverage(self):
        for value in ('DNP', 'NC', None):
            self.local['Value'] = value
            self.project()
            result = parts.audit(self.path)
            self.assertEqual(result['counts']['values_unavailable'], 1)
            self.assertEqual(result['counts']['values_checked'], 0)
            self.assertEqual(result['issues'], [])

    def test_explicit_units(self):
        for kind, a, b in [('R', '4K7', '4700Ω'), ('R', '1MΩ', '1000kOhm'), ('R', '2R2', '2200mΩ'),
                           ('L', '0.33 mH', '330μH'), ('C', '470pF', '0.47nF')]:
            self.assertIsNotNone(parts.nominal(a, kind))
            self.assertEqual(parts.nominal(a, kind), parts.nominal(b, kind))
        self.assertNotEqual(parts.nominal('1mΩ', 'R'), parts.nominal('1MΩ', 'R'))
        for value in ('10kHz', 'IC10K', '330', '10k or 20k'):
            self.assertIsNone(parts.nominal(value, 'R'))

    def test_empty_line_record(self):
        self.project()
        with zipfile.ZipFile(self.path) as z:
            original = z.read('sample.epru')
        for suffix, code in [(b'{"type":"LINE","id":"x"}|||', 0),
                             (b'{"type":"PAD","id":"x"}|||', 2),
                             (b'{"type":"LINE","id":"x"}||bad|', 2),
                             (b'{"type":"LINE"}|||', 2)]:
            with zipfile.ZipFile(self.path, 'w') as z:
                z.writestr('sample.epru', original + b'\n' + suffix)
            self.check(code)

    def test_bad_or_ambiguous_archive(self):
        self.path.write_bytes(b'bad')
        self.check(2)
        self.project()
        with zipfile.ZipFile(self.path, 'a') as out:
            out.writestr('more.epru', 'invalid')
        self.check(2)
        with zipfile.ZipFile(self.path, 'w') as out:
            out.writestr('only.epru', 'invalid')
        self.check(2)


if __name__ == '__main__':
    unittest.main()
