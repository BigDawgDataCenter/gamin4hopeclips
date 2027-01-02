#!/usr/bin/env python3
"""Site checks. The local server wait is a connect, never a timed sleep."""
import json
import os
import socket
import threading
import unittest
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ("index.html", "privacy.html", "404.html")


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
        self.srcs = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("a", "link") and d.get("href"):
            self.hrefs.append(d["href"])
        if tag in ("img", "script") and d.get("src"):
            self.srcs.append(d["src"])


class QuietHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def log_message(self, format, *args):
        return


def local_path(url):
    if url.startswith(("http://", "https://", "mailto:", "#", "data:")):
        return None
    path = url.split("?", 1)[0].split("#", 1)[0]
    if path.startswith("/"):
        path = path[1:]
    if path in ("", "./"):
        return "index.html"
    return path


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
        cls.port = cls.httpd.server_address[1]
        cls.ready = threading.Event()

        def serve():
            cls.ready.set()
            cls.httpd.serve_forever()

        cls.thread = threading.Thread(target=serve, daemon=True)
        cls.thread.start()
        cls.ready.wait()
        # Bound and serving: a connect succeeds only after listen, which is the event.
        with socket.create_connection(("127.0.0.1", cls.port)):
            pass
        cls.base = f"http://127.0.0.1:{cls.port}/"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.thread.join()

    def fetch(self, path):
        with urlopen(self.base + path) as r:
            return r.status, r.read()

    def test_pages_and_assets_answer(self):
        for path in PAGES + (
            "site.css",
            "app.js",
            "clips.json",
            "og-image.jpg",
            "assets/icon.svg",
            "assets/fonts/barlow-condensed-900i.woff2",
            "assets/fonts/chakra-petch-700.woff2",
        ):
            status, body = self.fetch(path)
            self.assertEqual(status, 200, path)
            self.assertTrue(body, path)

    def test_internal_links_and_pictures_resolve(self):
        for page in PAGES:
            _, raw = self.fetch(page)
            parser = LinkParser()
            parser.feed(raw.decode("utf-8"))
            for url in parser.hrefs + parser.srcs:
                path = local_path(url)
                if path is None:
                    continue
                full = os.path.join(ROOT, path)
                self.assertTrue(os.path.isfile(full), f"{page} -> {url}")
                status, _ = self.fetch(path)
                self.assertEqual(status, 200, f"{page} -> {url}")

    def test_pages_live_on_our_own_address(self):
        with open(os.path.join(ROOT, "CNAME"), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), "gamin4hope.bigdaddydatacenter.com")
        for page in PAGES:
            with open(os.path.join(ROOT, page), encoding="utf-8") as f:
                html = f.read().lower()
            self.assertNotIn("github", html, page)
            self.assertNotIn('"/gamin4hopeclips/', html, page)

    def test_share_picture_stays_1200_by_630(self):
        path = os.path.join(ROOT, "og-image.jpg")
        with open(path, "rb") as f:
            data = f.read()
        self.assertTrue(data.startswith(b"\xff\xd8"))
        self.assertLess(len(data), 159807)
        # JPEG SOF0/SOF2 marker holds the size.
        i = 2
        w = h = None
        while i < len(data) - 8:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h = int.from_bytes(data[i + 5:i + 7], "big")
                w = int.from_bytes(data[i + 7:i + 9], "big")
                break
            if marker == 0xD8 or marker == 0xD9:
                i += 2
                continue
            length = int.from_bytes(data[i + 2:i + 4], "big")
            i += 2 + length
        self.assertEqual((w, h), (1200, 630))

    def test_clip_wall_ids_are_youtube_ids(self):
        with open(os.path.join(ROOT, "clips.json"), encoding="utf-8") as f:
            clips = json.load(f)["clips"]
        self.assertTrue(clips)
        for clip in clips:
            self.assertRegex(clip["id"], r"^[\w-]{11}$")
            self.assertTrue(clip.get("title"))

    def test_script_asks_for_lighter_clip_pictures_and_falls_back(self):
        with open(os.path.join(ROOT, "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn("vi_webp/", js)
        self.assertIn(".webp", js)
        self.assertIn("dataset.fell !== 'jpg'", js)
        self.assertIn("hqdefault", js)
        with open(os.path.join(ROOT, "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("app.js?v=20261228a", html)

    def test_missing_page_is_not_found_on_this_server(self):
        with self.assertRaises(HTTPError) as caught:
            urlopen(self.base + "no-such-page")
        self.assertEqual(caught.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
