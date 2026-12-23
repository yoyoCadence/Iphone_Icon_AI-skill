"""Tests for scripts/ribbon.py. Standard library only: python3 -m unittest discover -s tests"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

RIBBON = Path(__file__).resolve().parent.parent / "scripts" / "ribbon.py"


def run(*args):
    return subprocess.run([sys.executable, str(RIBBON), *args], capture_output=True, text=True)


def polys(svg):
    return re.findall(r'<path d="M[^"]*Z" fill="(#[0-9a-f]{6})"/>', svg)


class RibbonTest(unittest.TestCase):
    def test_straight_path_makes_one_band_per_two_samples(self):
        r = run("--path", "M 100 500 L 900 500", "--samples", "20", "--width", "10:10")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('<g id="ribbon">', r.stdout)
        self.assertEqual(len(polys(r.stdout)), 10)
        self.assertIn("ribbon end at (900.0, 500.0)", r.stdout)

    def test_colour_runs_from_first_stop_to_last(self):
        r = run("--path", "M 0 0 L 1000 0", "--samples", "40", "--colors", "#000000@0,#ffffff@1")
        fills = polys(r.stdout)
        self.assertLess(int(fills[0][1:3], 16), 30)
        self.assertGreater(int(fills[-1][1:3], 16), 225)
        levels = [int(f[1:3], 16) for f in fills]
        self.assertEqual(levels, sorted(levels))

    def test_width_grows_from_start_to_end(self):
        r = run("--path", "M 0 0 L 1000 0", "--samples", "10", "--width", "4:40")
        ys = [abs(float(y)) for y in re.findall(r"M[\d.\-]+ ([\d.\-]+)", r.stdout)]
        self.assertLess(ys[0], ys[-1])

    def test_range_keeps_only_that_part(self):
        full = polys(run("--path", "M 0 0 L 1000 0", "--samples", "40").stdout)
        half = polys(run("--path", "M 0 0 L 1000 0", "--samples", "40", "--range", "0.5:1").stdout)
        self.assertEqual(len(half), len(full) // 2)

    def test_spiral_front_and_back_split_the_orbit(self):
        spec = "512,512,100,300,1.5,0.4,-20,90"
        allp = len(polys(run("--spiral", spec).stdout))
        front = len(polys(run("--spiral", spec, "--side", "front").stdout))
        back = len(polys(run("--spiral", spec, "--side", "back").stdout))
        self.assertGreater(front, 0)
        self.assertGreater(back, 0)
        self.assertEqual(front + back, allp)

    def test_round_cap_and_core(self):
        r = run("--path", "M 0 0 C 300 0 600 300 900 300", "--cap", "round", "--core", "#ffffff:3:0.5")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.count("<circle"), 2)
        self.assertIn('id="ribbon-core"', r.stdout)

    def test_bad_input_exits_2_with_a_message(self):
        cases = [
            ("--path", "m 0 0 l 10 10"),                       # relative commands
            ("--path", "M 0 0 C 10 10 20"),                    # C cut short
            ("--path", "M 0 0 L 10 10 M 50 50 L 60 60"),       # two strokes
            ("--path", "0 0 L 10 10"),                         # no M
            ("--path", "M 0 0 L 10 10", "--side", "front"),    # side is for spirals
            ("--path", "M 0 0 L 10 10", "--colors", "#12@0"),  # bad colour
            ("--spiral", "1,2,3"),                             # too few numbers
            ("--path", "M 0 0 L 9 9", "--spiral", "1,2,3,4,5"),
            ("--wat", "1"),
        ]
        for args in cases:
            with self.subTest(args=args):
                r = run(*args)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertTrue(r.stderr.startswith("ribbon.py: "), r.stderr)
                self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
