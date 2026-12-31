"""Synthetic tests, no EDA client or live board required."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import enet


BASE = Path(__file__).resolve().parent
DEMO = BASE / "demo.enet"


class NetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.other = Path(temp.name) / "other.enet"
        self.csv = self.other.with_suffix(".csv")
        self.board = json.loads(DEMO.read_text(encoding="utf-8"))
        self.parts = self.board["components"]
        self.pins = self.parts["logic-1"]["pinInfoMap"]

    def check(self, expected, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            result = enet.main(list(map(str, args)))
        self.assertEqual(result, expected, out.getvalue())
        return out.getvalue()

    def board_check(self, code):
        self.other.write_text(json.dumps(self.board), encoding="utf-8-sig")
        return self.check(code, DEMO, "--compare", self.other)

    def test_demo(self):
        self.check(0, DEMO, "--claims", BASE / "claims.csv")
        self.assertIn("self-check", self.check(0, DEMO, "--compare", DEMO))

    def test_evidence_wrong_known_net_uid_pin_and_ref(self):
        for line in ["logic-1,U1,1,VDD", "cap-1,U1,1,GND", "logic-1,U1,01,GND",
                     "logic-1,C1,2,GND", "logic-1,U1,3,GND"]:
            self.csv.write_text("uid,ref,pin,net\n" + line, encoding="utf-8-sig")
            self.check(1, DEMO, "--claims", self.csv)

    def test_invalid_csv(self):
        for data in ["", "u,r,p,n", "uid,ref,pin,net", "uid,ref,pin,net\nu,r,1,",
                     "uid,ref,pin,net\nu,r,1,n\nu,r,1,n"]:
            self.csv.write_text(data, encoding="utf-8")
            self.check(2, DEMO, "--claims", self.csv)

    def test_ref_comparison_allows_different_uid(self):
        self.parts["board-U1"] = self.parts.pop("logic-1")
        self.board_check(0)

    def test_rewire(self):
        self.pins["1"]["net"] = "VDD"
        self.assertIn("U1.1", self.board_check(1))

    def test_removed_empty_pin(self):
        del self.pins["3"]
        self.assertIn("U1.3", self.board_check(1))

    def test_added_pin(self):
        self.pins["EP"] = {"net": "GND"}
        self.assertIn("U1.EP", self.board_check(1))

    def test_missing_board_file(self):
        self.check(2, DEMO, "--compare", self.other)

    def test_invalid_json_and_empty_board(self):
        for raw in ["", "{", "[]", "{}", '{"components":{}}', '{"components":[]}',
                    '{"components":{},"components":{}}', '{"a": NaN}']:
            self.other.write_text(raw, encoding="utf-8")
            self.check(2, DEMO, "--compare", self.other)

    def test_duplicate_json_pin(self):
        raw = DEMO.read_text(encoding="utf-8").replace('"3":', '"1":')
        self.other.write_text(raw, encoding="utf-8")
        self.check(2, DEMO, "--compare", self.other)

    def test_duplicated_ref(self):
        self.parts["copy"] = self.parts["logic-1"]
        self.board_check(2)

    def test_missing_net(self):
        del self.pins["2"]["net"]
        self.board_check(2)

    def test_no_wired_pins(self):
        for comp in self.parts.values():
            for pin in comp["pinInfoMap"].values():
                pin["net"] = ""
        self.board_check(2)


if __name__ == "__main__":
    unittest.main()
