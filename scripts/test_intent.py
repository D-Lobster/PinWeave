"""Only synthetic function, firmware and board declarations."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'skills' / 'pinweave-review' / 'tools'
sys.path.insert(0, str(TOOLS))
import intent


class IntentTests(unittest.TestCase):
    def setUp(self):
        self.sig = dict(net='EVENT', pins=[['U1', '06'], ['J1', '3']],
                        source='Package table 1', io=['U1', '06'], gpio='P2',
                        active='low', firmware=dict(gpio='P2', active='low', source='build A, io.h 5'))
        self.plan = dict(requirements={'event': ['sense']}, signals={'sense': self.sig})
        self.board = {('U1', '06'): 'EVENT', ('J1', '3'): 'EVENT'}

    def check_plan(self, errors=0, reviews=0):
        diff, pending = intent.audit(self.plan, self.board)
        self.assertEqual((len(diff), len(pending)), (errors, reviews), (diff, pending))

    def test_example_and_plan_only(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(intent.main([str(TOOLS/'intent.json')]), 0)
            self.assertIn('plan only', output.getvalue())
            self.assertEqual(intent.main([str(TOOLS/'intent.json'), str(TOOLS/'demo.enet')]), 0)
            self.assertIn('declared endpoints', output.getvalue())

    def test_unassigned_function_and_missing_signal(self):
        self.plan['requirements'].update(extra=[], another=['missing'])
        self.check_plan(2)

    def test_absent_pin_and_open_pin(self):
        self.check_plan()
        self.board['J1', '3'] = ''
        self.check_plan(1)
        del self.board['U1', '06']
        self.check_plan(2)

    def test_missing_plan_endpoints(self):
        self.sig['pins'] = []
        self.check_plan(2)

    def test_unresolved(self):
        self.plan['signals']['sense'] = None
        self.check_plan(reviews=1)
        self.plan['signals']['sense'] = self.sig
        self.sig['firmware'] = None
        self.sig['source'] = '?'
        self.check_plan(reviews=2)

    def test_firmware_and_polarity(self):
        self.sig['firmware'].update(gpio='P7', active='high')
        self.check_plan(2)
        self.sig['firmware'].pop('active')
        self.check_plan(1, 1)

    def second(self):
        self.plan['requirements']['clock'] = ['line']
        other = self.plan['signals']['line'] = copy.deepcopy(self.sig)
        return other

    def test_shared_or_separate_modes(self):
        other = self.second()
        self.check_plan(1)
        other['mode'] = 'run'
        self.check_plan(1)
        self.sig['mode'] = '?'
        self.check_plan(1, 1)
        self.sig['mode'] = '*'
        self.check_plan(1)
        self.sig['mode'] = 'boot'
        self.check_plan()
        self.sig['mode'] = 'run'
        self.sig['share'] = other['share'] = 'bus'
        self.check_plan()
        other['share'] = 'other bus'
        self.check_plan(1)

    def test_a_physical_net_cannot_change_with_mode(self):
        self.sig['mode'] = 'boot'
        other = self.second()
        other.update(mode='run', net='OTHER')
        self.assertTrue(intent.audit(self.plan)[0])

    def test_same_gpio_two_distinct_physical_pins(self):
        other = self.second()
        other['io'] = other['pins'][0] = ['U1', '6']
        self.board['U1', '6'] = 'EVENT'
        self.check_plan(1)

    def test_invalid_input_is_not_a_pass(self):
        for invalid in ({'gpoi': 'P2'}, {'io': ['U1', 6]}, {'pins': [['U1', '06']] * 2}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                intent.audit(dict(requirements=self.plan['requirements'],
                                  signals={'sense': dict(self.sig, **invalid)}))

    def test_portable_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'pins.csv'
            good = 'ref,pin,net\nU1,06,EVENT\nJ1,3,EVENT\nU1,6,\n'
            path.write_text(good,encoding='utf-8-sig')
            self.assertEqual(intent.audit(self.plan,intent.read_board(path)),([],[]))
            for raw in ('ref,pin,net\n',good+'U1,06,OTHER\n',good+'invalid',good.replace('ref','name')):
                path.write_text(raw,encoding='utf-8')
                with self.assertRaises(ValueError):
                    intent.read_board(path)

    def test_cli_outcomes(self):
        with tempfile.TemporaryDirectory() as temp, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            path = Path(temp) / 'goal.json'
            path.write_text('{"signals": {}, "signals": {}}', encoding='utf-8')
            self.assertEqual(intent.main([str(path)]), 2)
            self.sig.pop('firmware')
            path.write_text(json.dumps(self.plan), encoding='utf-8')
            self.assertEqual(intent.main([str(path)]), 3)
            self.assertEqual(intent.main([str(path), str(TOOLS/'demo.enet')]), 1)


if __name__ == '__main__':
    unittest.main()
