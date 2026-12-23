"""Tests for scripts/extract_brand.py colour parsing. Standard library only."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "extract_brand.py"


def colours_of(css):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "styles.css"
        p.write_text(css, encoding="utf-8")
        out = subprocess.run([sys.executable, str(SCRIPT), str(p)], capture_output=True, text=True, check=True).stdout
    block = out.split("== colours")[1].split("\n==")[0]
    return [line.split()[0] for line in block.splitlines()[1:] if line.strip().startswith("#")]


class ColourParsingTest(unittest.TestCase):
    def test_hex_lengths(self):
        found = colours_of(".a{color:#0b3d91cc} .b{color:#f80a} .c{color:#12ab34} .d{color:#c0f}")
        for hx in ("#0b3d91", "#ff8800", "#12ab34", "#cc00ff"):
            self.assertIn(hx, found)

    def test_rgb_comma_space_and_percent(self):
        found = colours_of(".a{color:rgb(255 128 0)} .b{color:rgba(10, 20, 30, .5)} .c{color:rgb(100%, 0%, 0%)}")
        for hx in ("#ff8000", "#0a141e", "#ff0000"):
            self.assertIn(hx, found)

    def test_hsl(self):
        found = colours_of(".a{color:hsl(210, 80%, 40%)} .b{color:hsl(120deg 100% 25% / .5)}")
        self.assertIn("#1466b8", found)
        self.assertIn("#008000", found)

    def test_anchor_links_are_not_colours(self):
        found = colours_of('<a href="#add">add</a> <div id="#bad"></div> <p style="color:#abcdef">x</p>')
        self.assertEqual(found, ["#abcdef"])


if __name__ == "__main__":
    unittest.main()
