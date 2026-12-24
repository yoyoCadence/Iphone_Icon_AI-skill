"""normalizeSvg in scripts/render.js (needs Node; skipped without it): python3 -m unittest discover -s tests"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

RENDER = Path(__file__).resolve().parent.parent / "scripts" / "render.js"
NODE = shutil.which("node")


def root_of(svg):
    script = (
        f"const {{ normalizeSvg }} = require({json.dumps(str(RENDER))});"
        "let s = ''; process.stdin.on('data', (d) => (s += d));"
        "process.stdin.on('end', () => process.stdout.write(normalizeSvg(s).match(/<svg[^>]*>/)[0]));"
    )
    r = subprocess.run([NODE, "-e", script], input=svg, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


@unittest.skipIf(NODE is None, "node not installed")
class NormalizeSvgTest(unittest.TestCase):
    def test_double_quoted_attributes(self):
        code, root, _ = root_of('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="512" height="512"><rect/></svg>')
        self.assertEqual(code, 0)
        self.assertIn('viewBox="0 0 1024 1024"', root)
        self.assertNotIn("width", root)

    def test_single_quoted_attributes(self):
        # valid XML that some editors write; it used to be refused as having no viewBox
        code, root, err = root_of("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1024 1024' width='512' height='512'><rect/></svg>")
        self.assertEqual(code, 0, err)
        self.assertIn("viewBox='0 0 1024 1024'", root)
        self.assertNotIn("width", root)
        self.assertEqual(root.count("viewBox"), 1)

    def test_size_from_width_and_height_when_there_is_no_viewbox(self):
        code, root, _ = root_of('<svg width="100px" height="100px"><rect/></svg>')
        self.assertEqual(code, 0)
        self.assertIn('viewBox="0 0 100 100"', root)

    def test_a_broken_viewbox_is_replaced_not_duplicated(self):
        code, root, _ = root_of("<svg viewBox='bad' width='64' height='64'><rect/></svg>")
        self.assertEqual(code, 0)
        self.assertEqual(root.count("viewBox"), 1)
        self.assertIn('viewBox="0 0 64 64"', root)

    def test_no_size_at_all_is_refused(self):
        code, _, err = root_of("<svg><rect/></svg>")
        self.assertEqual(code, 1)
        self.assertIn("needs a viewBox", err)


if __name__ == "__main__":
    unittest.main()
