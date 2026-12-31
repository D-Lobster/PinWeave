"""Bound H00 to H04/H09 integration tests. All inputs are synthetic."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / 'skills'
sys.path.insert(0, str(S / 'pinweave-verify' / 'tools'))
import verify
import delta
import enet


class VerifyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        data = (S / 'pinweave-review' / 'tools' / 'demo.enet').read_text('utf-8')
        netlist = json.loads(data)
        self.goal = dict(project='p', board='b', capture='run2', pages=[])
        self.snapshots = []
        for comp in netlist['components'].values():
            ref = comp['props']['Designator']
            page = 'page-' + ref
            part = dict(ref=ref, pins=[dict(number=k, nc=not v['net'], net=v['net'])
                                       for k, v in comp['pinInfoMap'].items()])
            self.goal['pages'].append(dict(page=page, parts=[part]))
            part = copy.deepcopy(part)
            for pin in part['pins']:
                pin.pop('net')
            part['locked'] = False
            self.snapshots.append(dict(project='p', board='b', stage='reopened',
                                       page=page, parts=[part], enet=netlist, capture='run2'))
        self.net = netlist['components']['logic-1']['pinInfoMap']
        self.first = self.snapshots[0]

    def test_wrong_board_export(self):
        self.first['enet']['projectId'] = 'other'
        self.assertIn('project ID', self.check(2))

    def file(self, filename, obj):
        path = self.dir / filename
        path.write_text(json.dumps(obj), encoding='utf-8')
        return str(path)

    def run_cli(self, status, *args, module=verify):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = module.main(args)
        self.assertEqual(rc, status, buf.getvalue())
        return buf.getvalue()

    def check(self, status, before=None, more=()):
        def paths(items, prefix):
            return [self.file(f'{prefix}{i}.json', dict(s, revision=s.get('revision') or verify.revision(s)))
                    for i, s in enumerate(items)]
        args = [self.file('goal.json', self.goal), *paths(self.snapshots, 'after'), *more]
        if before:
            args += ['--before', *paths(before, 'before')]
        return self.run_cli(status, *args)

    def test_full(self):
        self.assertIn('5 target pins', self.check(0))
        self.assertIn('No DRC', self.check(0))

    def test_wrong_capture(self):
        self.check(2, more=['--capture', 'old'])
        self.first['capture'] = 'old'
        self.check(2)

    def test_capture_required(self):
        del self.goal['capture']
        self.check(2)
        self.check(0, more=['--capture', 'run2'])

    def test_edit_after_snapshot(self):
        self.first['revision'] = verify.revision(self.first)
        self.first['parts'][0]['pins'][0]['x'] = 90
        self.assertIn('invalid snapshot digest', self.check(2))

    def test_cross_board(self):
        self.first['board'] = 'another'
        self.assertIn('BOARD_MISMATCH', self.check(1))

    def test_live_or_partial(self):
        self.first['stage'] = 'live'
        self.check(2)
        self.first['stage'] = 'reopened'
        for obj in (self.first, self.first['enet'], self.goal, self.goal['pages'][0]):
            obj['scope'] = 'partial'
            self.check(2)
            del obj['scope']

    def test_stale_enet_on_second_page(self):
        self.snapshots[1]['enet'] = copy.deepcopy(self.first['enet'])
        self.net['1']['net'] = 'VDD'
        self.assertIn('inconsistent board netlist', self.check(2))

    def test_nc_connected_even_when_local_flags_match(self):
        self.net['3']['net'] = 'VDD'
        self.assertIn('U1.3: NC_CONNECTED', self.check(1))

    def test_pin_missing_in_netlist(self):
        del self.net['3']
        self.assertIn('U1.3', self.check(1))

    def test_missing_page(self):
        self.snapshots.pop()
        self.assertIn('MISSING_PAGE', self.check(1))

    def test_incomplete_goal(self):
        pins = self.goal['pages'][0]['parts'][0]['pins']
        pins[0]['net'] = ''
        self.check(1)
        for unknown in ('?', 'unknown', 'OPEN', 'NC'):
            pins[0]['net'] = unknown
            self.check(2)
        pins[0]['net'] = 'GND'
        del pins[2]['net']
        self.check(2)

    def test_open_is_not_nc(self):
        pin = self.goal['pages'][0]['parts'][0]['pins'][2]
        pin['nc'] = False
        self.assertIn('NC_DIFF', self.check(1))
        self.first['parts'][0]['pins'][2]['nc'] = False
        self.assertIn('U1.3: OPEN', self.check(3))
        before = self.baseline()
        self.assertIn('U1.3: OPEN', self.check(3, before))
        before[0]['parts'][0]['pins'][2]['nc'] = True
        self.assertIn('NC_DIFF', self.check(1, before))

    def baseline(self):
        old = copy.deepcopy(self.snapshots)
        for s in old:
            s.update(stage='live', capture='run1')
        return old

    def changes(self, status, old, pins=(), parts=(), identity=None):
        def files(batch, prefix):
            return [self.file(f'{prefix}{i}.json', dict(s, revision=verify.revision(s)))
                    for i, s in enumerate(batch)]
        info = dict(project='p', board='b', pages=['page-U1', 'page-C1'])
        plan = dict(before=dict(info, capture='run1'), after=identity or dict(info, capture='run2'),
                    pins=pins, parts=parts)
        return self.run_cli(status, self.file('delta.json', plan), '--before', *files(old, 'old'),
                            '--after', *files(self.snapshots, 'new'), module=delta)

    def test_exact_pin_changes(self):
        old = self.baseline()
        self.net['2']['net'] = 'IO'
        pin = dict(ref='U1', pin='2', before=['VDD', False], after=['IO', False])
        self.changes(0, old, [pin])
        self.changes(1, old, [dict(pin, before=['VCC', False])])
        self.changes(1, old, [dict(pin, after=None)])
        self.changes(2, old, [pin, pin])
        self.changes(2, old, [dict(pin, after=['?', False])])
        self.changes(2, old, [dict(pin, after=['IO', True])])
        self.changes(2, old, [dict(pin, after=['IO', 0])])
        self.changes(2, old, [dict(pin, ignore=True)])
        self.net['1']['net'] = 'IO'
        self.assertIn('unlisted', self.changes(1, old, [pin]))

    def test_approve_nc_removal(self):
        old = self.baseline()
        self.first['parts'][0]['pins'][2]['nc'] = False
        self.changes(1, old)
        pin = dict(ref='U1', pin='3', before=['', True], after=['', False])
        self.assertIn('U1.3: OPEN', self.changes(3, old, [pin]))
        self.net['3']['net'] = 'VDD'
        self.changes(0, old, [dict(pin, after=['VDD', False])])

    def test_new_part_requires_all_its_pins(self):
        old = self.baseline()
        self.first['parts'].append(dict(ref='J1', value='Header',
                                        pins=[dict(number='A', nc=False), dict(number='B', nc=True)]))
        self.first['enet']['components']['new'] = dict(props={'Designator':'J1','Footprint':'F'},
                                                      pinInfoMap={'A':dict(net='GND'), 'B':dict(net='')})
        pins = [dict(ref='J1', pin='A', before=None, after=['GND', False]),
                dict(ref='J1', pin='B', before=None, after=['', True])]
        part = dict(ref='J1', before=None, after=dict(page='page-U1',
                                                      attrs={'part.value':'Header','props.Footprint':'F'}))
        self.changes(0, old, pins, [part])
        self.changes(1, old, pins[:1], [part])
        self.changes(1, old, pins)
        self.changes(2, old, pins, [dict(part, after=dict(page='page-U1', attrs={}))])
        del part['after']['attrs']['props.Footprint']
        self.assertIn('unchecked attributes', self.changes(3, old, pins, [part]))
        self.first['parts'][-1]['value'] = 'Different'
        self.changes(1, old, pins, [part])

    def test_removed_part_requires_explicit_values(self):
        old = self.baseline()
        old[0]['parts'].append(dict(ref='J1', value='Header', pins=[dict(number='A', nc=False)]))
        old[0]['enet']['components']['old'] = dict(props={'Designator':'J1'}, pinInfoMap={'A':dict(net='GND')})
        pin = dict(ref='J1', pin='A', before=['GND', False], after=None)
        part = dict(ref='J1', before=dict(page='page-U1', attrs={'part.value':'Header'}), after=None)
        self.changes(0, old, [pin], [part])
        self.changes(1, old, [pin])
        self.changes(1, old, parts=[part])

    def test_only_enumerated_attributes_can_change(self):
        props = self.first['enet']['components']['logic-1']['props']
        props.update(Value='X', DNP=False)
        old = self.baseline()
        props['Value'] = 'Y'
        part = dict(ref='U1', before=dict(page='page-U1', attrs={'props.Value':'X'}),
                    after=dict(page='page-U1', attrs={'props.Value':'Y'}))
        self.changes(0, old, parts=[part])
        self.changes(1, old)
        props['DNP'] = 0
        self.assertIn('DNP', self.changes(1, old, parts=[part]))

    def test_delta_capture_is_complete_and_independent(self):
        old = self.baseline()
        self.changes(0, old)
        self.changes(2, old, identity=dict(project='p', board='b', capture='run2', pages=['page-C1']))
        for s in self.snapshots:
            s['capture'] = 'run1'
        identity = dict(project='p', board='b', capture='run1', pages=['page-U1', 'page-C1'])
        self.assertIn('independent', self.changes(2, old, identity=identity))
        for s in self.snapshots:
            s['project'] = 'variant'
        self.changes(0, old, identity=dict(identity, project='variant'))
        self.snapshots.pop()
        self.changes(2, old, identity=dict(identity, project='variant'))

    def test_only_layout(self):
        before = copy.deepcopy(self.snapshots)
        for s in before:
            s.update(stage='live', capture='run1')
        self.first['parts'][0]['pins'][0]['x'] = 42
        self.check(0, before)
        props = self.first['enet']['components']['logic-1']['props']
        for field in ('Footprint', 'Value', 'DNP', 'Manufacturer Part'):
            props[field] = 'new'
            self.assertIn(field, self.check(1, before))
            del props[field]
        self.first['parts'][0]['locked'] = True
        self.assertIn('locked', self.check(1, before))
        self.first['parts'][0]['locked'] = False
        self.first['parts'][0]['model'] = 'different'
        self.assertIn('part.model', self.check(1, before))

    def test_self_compare(self):
        self.assertIn('independent capture', self.check(2, self.snapshots))

    def test_auto_net(self):
        initial = self.first['enet']
        for comp in initial['components'].values():
            for pin in comp['pinInfoMap'].values():
                if pin['net'] == 'GND':
                    pin['net'] = '$001'
        base = self.file('base.enet', initial)
        self.net['1']['net'] = '$002'
        self.run_cli(1, base, '--compare', self.file('split.enet', initial), module=enet)
        initial['components']['cap-1']['pinInfoMap']['2']['net'] = '$002'
        self.run_cli(3, base, '--compare', self.file('auto.enet', initial), module=enet)
        for page in self.goal['pages']:
            for pin in page['parts'][0]['pins']:
                if pin['net'] == 'GND':
                    pin['net'] = '$001'
        self.check(3)
        self.net['2']['net'] = 'OTHER'
        self.check(1)


if __name__ == '__main__':
    unittest.main()
