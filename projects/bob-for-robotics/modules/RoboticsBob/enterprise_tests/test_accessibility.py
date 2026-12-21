"""Static accessibility checks for every page template the package renders.

These checks cover the markup in each template. They do not replace a browser scan or a review
with assistive technology. Run IBM Equal Access on the rendered pages before each release.
"""

import ast
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = {
    "replay": ("rb/sim_replay.py", "_PAGE", "__FRAMES__"),
    "comparison": ("enterprise/assembly_replay.py", "PAGE", "__DATA__"),
    "teach": ("enterprise/assembly_teach.py", "TEMPLATE", "__SCENE__"),
    "warehouse": ("enterprise/warehouse_replay.py", "TEMPLATE", "__SHIFT__"),
}
LANDMARKS = {"header", "nav", "main", "aside", "footer"}
CONTROLS = {"input", "select", "textarea", "output"}


def constant(path, name):
    for node in ast.parse((ROOT / path).read_text()).body:
        if isinstance(node, ast.Assign) and any(
            getattr(t, "id", None) == name for t in node.targets
        ):
            return node.value.value
    raise LookupError(name)


def pages():
    for key, (path, name, slot) in TEMPLATES.items():
        yield key, constant(path, name).replace(slot, "null")
    yield "console", (ROOT / "enterprise/console.html").read_text().replace(
        "__RESULTS__", "null"
    ).replace("__ROOT__", "")
    yield "guide", (ROOT / "static/index.html").read_text()


class Outline(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang = self.title = None
        self.h1 = 0
        self.stack = []
        self.labels = set()
        self.wrapped = 0
        self.controls = []
        self.images = []
        self.landmarks = []
        self.loose = []
        self._title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self._title = True
        if tag == "h1":
            self.h1 += 1
            if not any(t in LANDMARKS or t == "section" for t, _ in self.stack):
                self.loose.append("h1")
        if tag == "label":
            if a.get("for"):
                self.labels.add(a["for"])
            self.wrapped += 1
        if tag in CONTROLS and a.get("type") != "hidden":
            named = a.get("aria-label") or a.get("aria-labelledby") or self.wrapped
            self.controls.append((tag, a.get("id"), bool(named)))
        if tag in ("svg", "canvas") and a.get("role") in ("img", "application"):
            self.images.append((tag, bool(a.get("aria-label") or a.get("aria-labelledby"))))
        if tag in LANDMARKS:
            self.landmarks.append((tag, a.get("aria-label") or a.get("aria-labelledby")))
        if tag not in ("br", "meta", "link", "input", "img", "hr", "path", "circle", "rect", "line", "polyline", "polygon", "stop"):
            self.stack.append((tag, a))

    def handle_endtag(self, tag):
        if tag == "title":
            self._title = False
        if tag == "label":
            self.wrapped -= 1
        if any(t == tag for t, _ in self.stack):
            while self.stack.pop()[0] != tag:
                pass

    def handle_data(self, data):
        if self._title and data.strip():
            self.title = data.strip()


def luminance(hex6):
    def channel(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(hex6[i : i + 2]) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def colors(css):
    names = dict(re.findall(r"--([a-z]+):#([0-9a-f]{6})", css))
    return lambda v: names.get(v[6:-1], "") if v.startswith("var(") else v.lstrip("#")


class Accessibility(unittest.TestCase):
    def test_document_basics(self):
        for key, html in pages():
            with self.subTest(page=key):
                o = Outline()
                o.feed(html)
                self.assertEqual(o.lang, "en")
                self.assertTrue(o.title)
                self.assertLessEqual(o.h1, 1, "one top-level heading per page")
                self.assertFalse(o.loose, "headings belong inside a page region")

    def test_controls_and_images_are_named(self):
        for key, html in pages():
            with self.subTest(page=key):
                o = Outline()
                o.feed(html)
                for tag, ident, named in o.controls:
                    self.assertTrue(named or ident in o.labels, f"{tag}#{ident} has no label")
                for tag, named in o.images:
                    self.assertTrue(named, f"{tag} image has no text alternative")

    def test_repeated_landmarks_are_distinguished(self):
        for key, html in pages():
            with self.subTest(page=key):
                o = Outline()
                o.feed(html)
                for kind in ("nav", "aside"):
                    found = [name for tag, name in o.landmarks if tag == kind]
                    if kind == "aside" or len(found) > 1:
                        self.assertTrue(all(found), f"every {kind} needs a label")

    def test_focus_indicator_contrast(self):
        for key, html in pages():
            with self.subTest(page=key):
                css = "".join(re.findall(r"<style>(.*?)</style>", html, re.S))
                pick = colors(css)
                body = re.search(r"body\s*\{[^}]*background:\s*([^;}\s]+)", css)
                rings = re.findall(r"([^{}]*):focus(?:-visible)?\s*\{[^}]*outline:\s*\d+px solid ([^;}\s]+)", css)
                self.assertTrue(rings, "keyboard focus must be visible")
                for selector, ring in rings:
                    if "header" in selector or ".hero" in selector:
                        continue  # checked against their own dark backgrounds below
                    page = pick(body.group(1)) if body else "ffffff"
                    # Light pages also place controls on white cards.
                    for ground in {page, "ffffff"} if luminance(page) > 0.5 else {page}:
                        self.assertGreaterEqual(
                            contrast(pick(ring), ground), 3, f"{selector} focus ring on #{ground}"
                        )

    def test_dark_areas_use_their_own_focus_color(self):
        css = (ROOT / "enterprise/console.html").read_text()
        ring = re.search(r"\.hero :focus-visible\{outline-color:#([0-9a-f]{6})", css)
        self.assertIsNotNone(ring)
        self.assertGreaterEqual(contrast(ring.group(1), colors(css)("var(--navy)")), 3)

    def test_sliders_describe_time(self):
        for key in ("replay", "comparison", "warehouse"):
            with self.subTest(page=key):
                path, name, _ = TEMPLATES[key]
                self.assertIn("aria-valuetext", constant(path, name))


if __name__ == "__main__":
    unittest.main()
