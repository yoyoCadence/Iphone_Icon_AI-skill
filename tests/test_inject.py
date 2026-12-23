"""Tests for scripts/inject.py. Standard library only: python3 -m unittest discover -s tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

INJECT = Path(__file__).resolve().parent.parent / "scripts" / "inject.py"


def run(cwd, *args):
    return subprocess.run([sys.executable, str(INJECT), *args], cwd=cwd, capture_output=True, text=True)


class InjectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, html, name="index.html"):
        p = self.dir / name
        p.write_text(html, encoding="utf-8")
        return p

    def test_inserts_block_after_charset_and_writes_manifest(self):
        p = self.page('<!doctype html>\n<html>\n<head>\n  <meta charset="utf-8">\n  <title>Tide</title>\n</head>\n<body></body>\n</html>\n')
        r = run(self.dir, "index.html", "--name", "Tide", "--theme", "#0b3d91")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = p.read_text(encoding="utf-8")
        head = out[out.index("<head>"):out.index("</head>")]
        self.assertLess(head.index('charset="utf-8"'), head.index("<!-- iphone-icon:start -->"))
        self.assertIn('rel="apple-touch-icon" sizes="180x180" href="icons/apple-touch-icon.png?v=1"', head)
        man = json.loads((self.dir / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(man["short_name"], "Tide")
        self.assertEqual(man["theme_color"], "#0b3d91")
        self.assertEqual([i["purpose"] for i in man["icons"]], ["any", "any", "maskable"])

    def test_rerun_keeps_one_block(self):
        p = self.page("<!doctype html>\n<html><head><title>A</title></head><body></body></html>\n")
        # the first run also adds a viewport meta outside the block, so compare runs two and three
        for _ in range(2):
            self.assertEqual(run(self.dir, "index.html", "--name", "A").returncode, 0)
        second = p.read_text(encoding="utf-8")
        self.assertEqual(run(self.dir, "index.html", "--name", "A").returncode, 0)
        third = p.read_text(encoding="utf-8")
        self.assertEqual(third.count("<!-- iphone-icon:start -->"), 1)
        self.assertEqual(third.count('name="viewport"'), 1)
        self.assertEqual(second, third)

    def test_header_element_is_not_taken_for_head(self):
        p = self.page('<!doctype html>\n<html lang="en"><header class="top"><h1>x</h1></header><body>hi</body></html>\n')
        self.assertEqual(run(self.dir, "index.html", "--name", "X").returncode, 0)
        out = p.read_text(encoding="utf-8")
        self.assertTrue(out.startswith("<!doctype html>"), out[:40])
        self.assertLess(out.index("<!-- iphone-icon:end -->"), out.index("</head>"))
        self.assertLess(out.index("</head>"), out.index("<header"))

    def test_no_head_goes_after_doctype_and_html(self):
        p = self.page("<!doctype html>\n<html><body>hi</body></html>\n")
        self.assertEqual(run(self.dir, "index.html", "--name", "X").returncode, 0)
        out = p.read_text(encoding="utf-8")
        self.assertTrue(out.startswith("<!doctype html>\n<html>\n<head>"), out[:60])

    def test_quoted_gt_in_html_attribute(self):
        p = self.page('<!doctype html><html data-condition="width > 600"><body>Hello</body></html>\n')
        self.assertEqual(run(self.dir, "index.html", "--name", "X").returncode, 0)
        out = p.read_text(encoding="utf-8")
        self.assertIn('<html data-condition="width > 600">\n<head>', out)

    def test_charset_in_body_is_ignored(self):
        p = self.page('<!doctype html>\n<html><head><title>X</title></head><body><meta charset="utf-8"></body></html>\n')
        self.assertEqual(run(self.dir, "index.html", "--name", "X").returncode, 0)
        out = p.read_text(encoding="utf-8")
        self.assertLess(out.index("<!-- iphone-icon:end -->"), out.index("</head>"))

    def test_existing_wiring_is_reported_not_changed(self):
        html = '<!doctype html>\n<html><head><link rel="apple-touch-icon" href="a.png"></head><body></body></html>\n'
        p = self.page(html)
        r = run(self.dir, "index.html", "--name", "X")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(p.read_text(encoding="utf-8"), html)

    def test_force_with_manifest_link_without_href(self):
        p = self.page('<!doctype html>\n<html><head><link rel="manifest"></head><body></body></html>\n')
        r = run(self.dir, "index.html", "--force", "--name", "X")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('<link rel="manifest" href="manifest.webmanifest">', p.read_text(encoding="utf-8"))
        self.assertTrue((self.dir / "manifest.webmanifest").exists())

    def test_existing_manifest_fields_are_kept(self):
        (self.dir / "manifest.webmanifest").write_text(json.dumps({"name": "Keep", "lang": "zh-Hant", "icons": [{"src": "old.png"}]}), encoding="utf-8")
        self.page('<!doctype html>\n<html><head><title>X</title></head><body></body></html>\n')
        self.assertEqual(run(self.dir, "index.html", "--theme", "#112233").returncode, 0)
        man = json.loads((self.dir / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(man["name"], "Keep")
        self.assertEqual(man["lang"], "zh-Hant")
        self.assertEqual(man["theme_color"], "#112233")
        self.assertNotIn("old.png", json.dumps(man["icons"]))

    def test_print_mode_writes_snippet_and_manifest(self):
        out = self.dir / "public"
        r = run(self.dir, "--print", "--out", str(out), "--name", "P", "--theme", "#000000")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.dir / "head-snippet.html").exists())
        self.assertTrue((out / "manifest.webmanifest").exists())
        self.assertFalse((out / "head-snippet.html").exists())

    def test_warns_when_the_home_screen_name_is_too_long(self):
        self.page('<!doctype html>\n<html><head><title>Tidewatch — tide charts for sailors</title></head><body></body></html>\n')
        r = run(self.dir, "index.html")                 # name falls back to the page title
        self.assertEqual(r.returncode, 0, r.stderr)    # still writes the page: a warning, not an error
        self.assertIn("is 35 characters", r.stderr)
        self.assertIn("the page <title>", r.stderr)
        r = run(self.dir, "index.html", "--name", "Tidewatch Pro")
        self.assertIn("(from --name) is 13 characters", r.stderr)
        r = run(self.dir, "index.html", "--name", "Tidewatch")
        self.assertNotIn("home screen name", r.stderr)
        r = run(self.dir, "--print", "--out", str(self.dir / "public"), "--name", "潮汐觀測站專業版潮汐觀測站")
        self.assertIn("is 13 characters", r.stderr)

    def test_no_name_warning_when_the_page_keeps_its_own_title_meta(self):
        self.page('<!doctype html>\n<html><head><meta name="apple-mobile-web-app-title" content="A very long app title">'
                  '<title>T</title></head><body></body></html>\n')
        r = run(self.dir, "index.html")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("home screen name", r.stderr)   # the page chose it; this run does not write it


if __name__ == "__main__":
    unittest.main()
