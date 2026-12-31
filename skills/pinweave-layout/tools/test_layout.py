"""Synthetic geometry regressions for PinWeave. No EDA connection."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import layout

HERE = Path(__file__).resolve().parent


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE / "layout.json").read_text(encoding="utf-8"))
        self.page = self.data["pages"][0]

    def codes(self):
        return {i["code"] for i in layout.audit(self.data)["issues"]}

    def test_t_junction_and_edge_endpoints(self):
        self.assertFalse(self.codes())

    def test_long_segment_at_start_and_end(self):
        for x, u in ((90, 9999), (9999, 90)):
            self.page["wires"][0]["line"] = [x, 60, u, 60]
            self.assertEqual(self.codes(), {"WIRE_IN_BODY"})

    def test_boundary_and_diagonal(self):
        box = [1, 1, 3, 3]
        for line in ([0, 0, 1, 1], [0, 2, 2, 0], [0, 1, 5, 1], [1, 1, 1, 3]):
            self.assertFalse(layout.enters(line, box))
        self.page["wires"][0]["line"] = [90, 35, 200, 89]
        self.assertEqual(self.codes(), {"DIAGONAL", "WIRE_IN_BODY"})

    def test_overlap_and_crossing(self):
        self.page["wires"].append({"id": "w3", "line": [50, 60, 15, 60]})
        self.assertEqual(self.codes(), {"WIRE_OVERLAP"})
        self.assertFalse(layout.shares_length([0, 1, 2, 1], [1, 0, 1, 2]))
        self.assertFalse(layout.shares_length([0, 0, 0, 1], [0, 1, 0, 2]))

    def test_text_and_body(self):
        self.page["texts"].append({"id": "v", "box": [110, 55, 120, 120]})
        self.assertEqual(self.codes(), {"TEXT_ON_BODY", "TEXT_OVERLAP"})
        self.page["bodies"].append({"id": "R1", "box": [101, 50, 112, 59]})
        self.assertIn("BODY_OVERLAP", self.codes())
        self.page["texts"][0]["box"] = [40, 59, 50, 61]
        self.assertIn("WIRE_IN_TEXT", self.codes())

    def test_coverage(self):
        self.data["expected_pages"] = ["SCH2"]
        self.assertEqual(self.codes(), {"MISSING_PAGE", "EXTRA_PAGE"})
        self.data["pages"] = []
        self.assertEqual(self.codes(), {"MISSING_PAGE"})

    def test_marker_ignores_its_own_wires(self):
        self.page["markers"] = [{"id":"dot","box":[39,59,41,61]}]
        self.assertFalse(self.codes())
        self.page["markers"][0]["box"] = self.page["texts"][0]["box"]
        self.assertEqual(self.codes(), {"TEXT_ON_MARKER"})

    def test_label_locator(self):
        data = dict(page="p", wires=[dict(id="w",net="X",line=[0,0,1,0,1,0,1,2,2,0,1,0]),
                    dict(id="y",net="Y",line=[0,1,2,1])],
                    attributes=[dict(id="a",parent="w",x=1,y=2,value="X"),
                                dict(id="b",parent="y",x=1,y=3,value="Y")])
        f = layout.focus(data, "X")
        self.assertEqual(f["branch_candidates"],[(1,0)])
        self.assertEqual(f["attributes"][0]["id"],"a")
        self.assertFalse(layout.focus(data,"Y")["branch_candidates"])
        self.assertEqual(len(f["attributes"]),1)
        with self.assertRaises(ValueError):
            layout.focus(data, "Z")

    def test_empty_page(self):
        self.page.update(bodies=[], texts=[], wires=[])
        self.assertEqual(self.codes(), {"EMPTY_PAGE"})

    def test_bad_coordinates(self):
        for line in ([True, 1, 2, 2], [1, 1, 1, 1], ["0", 1, 2, 2], [1, 2, 3]):
            self.page["wires"][0]["line"] = line
            with self.assertRaises(ValueError):
                self.codes()

    def test_duplicate_page(self):
        self.data["pages"].append(self.page)
        with self.assertRaises(ValueError):
            self.codes()

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            fn = Path(tmp) / "snapshot.json"
            self.page["wires"][0]["line"] = [10.01, 60, 100.001, 60]
            for raw, status in [(json.dumps(self.data), 1), ('{"x":2,"x":3}', 2),
                                ('{}', 2), ((HERE / "layout.json").read_text(), 0)]:
                fn.write_text(raw, encoding="utf-8")
                run = subprocess.run([sys.executable, "-B", str(HERE / "layout.py"), str(fn)],
                                     capture_output=True, text=True, check=False)
                self.assertEqual(run.returncode, status, run.stderr)
                self.assertIn("status", json.loads(run.stdout))


if __name__ == "__main__":
    unittest.main()
