"""Unit tests for wb.py (standard library only): python -m unittest discover -s tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import wb  # noqa: E402

EXAMPLE = ROOT / "examples" / "sky-blue" / "plan.json"


def plan_from(d):
    tmp = Path(tempfile.mkdtemp())
    p = tmp / "plan.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


class PlanTests(unittest.TestCase):
    def test_example_is_valid(self):
        plan = wb.load(EXAMPLE)
        errs, _ = wb.check(plan)
        self.assertEqual(errs, [])

    def test_board_grid_follows_aspect(self):
        self.assertEqual(wb.load(plan_from({"scenes": []}))["view"], [1000, 1778])
        self.assertEqual(wb.load(plan_from({"size": [1920, 1080], "scenes": []}))["view"], [1000, 562])

    def test_bad_path_is_an_error(self):
        plan = wb.load(plan_from({"scenes": [{"say": "hi", "items": [{"type": "path", "d": "<script>"}]}]}))
        errs, _ = wb.check(plan)
        self.assertTrue(any("SVG path" in e for e in errs))

    def test_long_dash_in_text_is_an_error(self):
        plan = wb.load(plan_from({"scenes": [{"say": "hi", "items": [{"type": "text", "text": "A \u2014 B", "x": 1, "y": 1}]}]}))
        errs, _ = wb.check(plan)
        self.assertTrue(any("dash" in e for e in errs))

    def test_timing_without_voice_is_sequential(self):
        plan = wb.load(plan_from({"scenes": [
            {"say": "one two three four five", "items": [{"d": "M 0 0 L 10 10"}]},
            {"say": "six seven", "dur": 3, "items": [{"d": "M 0 0 L 10 10"}]}]}))
        total = wb.schedule(plan, None)
        a, b = plan["scenes"]
        self.assertEqual(a["start"], 0)
        self.assertAlmostEqual(a["end"], b["start"])
        self.assertGreater(b["start"], 2.0)
        self.assertGreaterEqual(total, b["start"] + 3)

    def test_timing_follows_words(self):
        words = [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4} for i, w in enumerate("hello there big world again".split())]
        plan = wb.load(plan_from({"scenes": [
            {"say": "Hello there", "items": [{"d": "M 0 0 L 10 10"}]},
            {"say": "big world again", "items": [{"d": "M 0 0 L 10 10", "at": "world"}]}]}))
        wb.schedule(plan, words)
        b = plan["scenes"][1]
        self.assertAlmostEqual(b["start"], 1.0 - 0.12, places=3)
        self.assertAlmostEqual(b["items"][0]["_at"], 1.5 - b["start"] - 0.1, places=3)

    def test_build_writes_a_page(self):
        p = plan_from({"scenes": [{"say": "a b c", "items": [
            {"d": "M 100 100 L 900 100"}, {"type": "text", "text": "HI", "x": 500, "y": 500}]}]})
        out = wb.build(p)
        html = (out / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-composition-id="main"', html)
        self.assertIn('id="it-0-0"', html)
        self.assertIn('id="hand-0"', html)
        self.assertTrue((out / "assets" / "board.js").exists())
        self.assertTrue((out / "assets" / "hand.png").exists())

    def test_cli_help(self):
        with self.assertRaises(SystemExit) as cm:
            wb.main(["--help"])
        self.assertEqual(cm.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
