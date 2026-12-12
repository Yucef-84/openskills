"""Regression checks for the portable storybook style catalog and editor."""
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/arabic-storybook"
SCRIPT = SKILL / "scripts/styles.py"
EXAMPLE = SKILL / "templates/style-options.json"
styles = runpy.run_path(str(SCRIPT))
DB = styles["DB"]
validate = styles["validate"]
select = styles["select"]


class StyleTest(unittest.TestCase):
    def setUp(self):
        self.plan = styles["read"](EXAMPLE)
        self.rows = validate(self.plan)

    def test_database_and_isolated_edits(self):
        self.assertEqual(list(DB), list("ABCDEFGHIJKL"))
        codes = set()
        for axis, group in DB.items():
            self.assertTrue(group["label"] and group["options"])
            for code, pair in group["options"].items():
                self.assertNotIn(code, codes)
                codes.add(code)
                self.assertEqual(styles["decode"](code, partial=True), {axis: code})
                self.assertEqual(len(pair), 2)
                self.assertTrue(all(s.strip() for s in pair))
                result = select(self.rows, "1", [f"{axis}={code}"])
                self.assertEqual(styles["decode"](result["codes"]), self.rows[0] | {axis: code})

    def test_three_to_five(self):
        for i in range(4, 6):
            self.plan["options"].append(dict(name=str(i), reason="장면 대비",
                codes=f"A0{i} B0{i} C0{i} D02 E08 F01 G08 H04 I05 J02 K06 L04"))
            self.assertEqual(len(validate(self.plan)), i)
        self.plan["options"].append(self.plan["options"][0])
        with self.assertRaisesRegex(ValueError, "3 to 5"):
            validate(self.plan)
        self.plan["options"] = self.plan["options"][:2]
        with self.assertRaisesRegex(ValueError, "3 to 5"):
            validate(self.plan)

    def test_reject_incomplete_similar_and_unlocked(self):
        option = self.plan["options"][1]
        initial = option["codes"]
        for codes in (initial[:-4], initial + " M02", initial.replace("L04", "L05"),
                      self.plan["options"][0]["codes"].replace("C23", "C04")):
            option["codes"] = codes
            with self.assertRaises(ValueError):
                validate(self.plan)
        for patch in (["C=G01"], ["B=M99"], ["C=@4"], ["C=C02", "C=C03"]):
            with self.assertRaises(ValueError):
                select(self.rows, "1", patch)

    def test_saved_mixture_survives_later_edits(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "선택 1.json"
            cmd = [sys.executable, str(SCRIPT), "select", str(EXAMPLE), "2",
                   "C=@1", "B=M02", "-o", str(path)]
            subprocess.run(cmd, check=True, capture_output=True)
            saved = path.read_bytes()
            result = select(self.rows, str(path), ["G=G03"])
            self.assertEqual(styles["decode"](result["codes"]),
                             self.rows[1] | {"C": "C23", "B": "M02", "G": "G03"})
            self.assertEqual(json.loads(saved)["elements"]["G"]["code"], "G09")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(saved, path.read_bytes())


if __name__ == "__main__":
    unittest.main()
