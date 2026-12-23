"""Tests for scripts/validate.py. Needs Pillow (skipped without it): python3 -m unittest discover -s tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VALIDATE = Path(__file__).resolve().parent.parent / "scripts" / "validate.py"

try:
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    Image = None


def run(*args):
    return subprocess.run([sys.executable, str(VALIDATE), *args], capture_output=True, text=True)


@unittest.skipIf(Image is None, "Pillow not installed")
class ValidateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def icon(self, name, size=(1024, 1024), bg=(24, 40, 90, 255), glyph=0.6, mode="RGBA"):
        im = Image.new(mode, size, bg)
        d = ImageDraw.Draw(im)
        w, h = size
        r = min(w, h) * glyph / 2
        d.ellipse([w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r], fill=(255, 210, 90, 255))
        p = self.dir / name
        im.save(p)
        return p

    def report(self, p):
        r = run(str(p), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)[str(p)]

    def levels(self, rep):
        return [f["level"] for f in rep["findings"]]

    def test_good_icon_has_no_failures(self):
        rep = self.report(self.icon("good.png"))
        self.assertNotIn("fail", self.levels(rep))
        self.assertEqual(rep["metrics"]["transparent_fraction"], 0)
        self.assertGreater(rep["metrics"]["glyph_contrast"], 3)
        self.assertAlmostEqual(rep["metrics"]["subject"]["cx"], 0.5, delta=0.03)

    def test_transparent_corners_fail(self):
        rep = self.report(self.icon("clear.png", bg=(0, 0, 0, 0)))
        fails = [f["text"] for f in rep["findings"] if f["level"] == "fail"]
        self.assertTrue(any("transparent (corners)" in t for t in fails), fails)

    def test_non_square_fails(self):
        rep = self.report(self.icon("wide.png", size=(1024, 800)))
        self.assertTrue(any("not square" in f["text"] for f in rep["findings"] if f["level"] == "fail"))

    def test_tiny_glyph_warns(self):
        rep = self.report(self.icon("tiny.png", glyph=0.2))
        self.assertTrue(any("timid" in f["text"] for f in rep["findings"] if f["level"] == "warn"))

    def test_flat_tile_warns(self):
        p = self.dir / "flat.png"
        Image.new("RGB", (1024, 1024), (40, 120, 200)).save(p)
        rep = self.report(p)
        self.assertTrue(any("flat tile" in f["text"] for f in rep["findings"]))

    def test_unreadable_or_missing_file_exits_2(self):
        bad = self.dir / "broken.png"
        bad.write_bytes(b"not a png at all")
        for p in (bad, self.dir / "missing.png"):
            with self.subTest(p=p.name):
                r = run(str(p))
                self.assertEqual(r.returncode, 2)
                self.assertIn("validate.py:", r.stderr)
                self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
