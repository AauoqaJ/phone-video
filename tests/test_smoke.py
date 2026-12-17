"""核心行为的冒烟测试（仅用标准库，不依赖 ffmpeg / Pillow）。

运行：python -m unittest discover -s tests -v
"""
import base64
import http.client
import os
import sys
import tempfile
import threading
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from phone_video.cache import cache_path
from phone_video.server import VideoServer
from phone_video.utils import human, natural_key

PASSWORD = "secret"
ROOT_TEXT = b"hello world, this is a test file"


def _basic():
    return "Basic " + base64.b64encode(("video:" + PASSWORD).encode()).decode()


class ServerSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = os.path.join(tempfile.gettempdir(), "pv_test_" + uuid.uuid4().hex[:8])
        os.makedirs(os.path.join(cls.tmp, "sub"))
        with open(os.path.join(cls.tmp, "a.txt"), "w", encoding="utf-8") as f:
            f.write(ROOT_TEXT.decode())
        with open(os.path.join(cls.tmp, "sub", "b.txt"), "w", encoding="utf-8") as f:
            f.write("second")

        cls.srv = VideoServer(("127.0.0.1", 0), [cls.tmp], PASSWORD, allow_files=True)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def request(self, method, path, headers=None, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path, body=body, headers=headers or {})
        r = conn.getresponse()
        data = r.read()
        conn.close()
        return r.status, r.getheaders(), data

    def test_unauthenticated_root_is_401(self):
        status, _, _ = self.request("GET", "/")
        self.assertEqual(status, 401)

    def test_login_bad_and_good(self):
        status, _, _ = self.request(
            "POST", "/login",
            {"Content-Type": "application/x-www-form-urlencoded"}, "k=wrong")
        self.assertEqual(status, 401)

        status, headers, _ = self.request(
            "POST", "/login",
            {"Content-Type": "application/x-www-form-urlencoded"}, "k=" + PASSWORD)
        self.assertEqual(status, 303)
        cookie = dict(headers).get("Set-Cookie", "")
        self.assertIn("lanvid=", cookie)

    def test_root_lists_folder(self):
        status, _, body = self.request("GET", "/", {"Authorization": _basic()})
        self.assertEqual(status, 200)
        self.assertIn(os.path.basename(self.tmp).encode(), body)

    def test_browse_lists_other_files(self):
        status, _, body = self.request("GET", "/browse?p=0", {"Authorization": _basic()})
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        self.assertIn("a.txt", text)
        self.assertIn("/download?p=0/a.txt", text)

    def test_download_content(self):
        status, headers, body = self.request(
            "GET", "/download?p=0/a.txt", {"Authorization": _basic()})
        self.assertEqual(status, 200)
        self.assertEqual(body, ROOT_TEXT)
        self.assertIn("attachment", dict(headers).get("Content-Disposition", ""))

    def test_range_request(self):
        headers = {"Authorization": _basic(), "Range": "bytes=0-4"}
        status, hdrs, body = self.request("GET", "/stream?p=0/a.txt", headers)
        self.assertEqual(status, 206)
        self.assertEqual(body, b"hello")
        self.assertEqual(dict(hdrs).get("Content-Range"), f"bytes 0-4/{len(ROOT_TEXT)}")

    def test_traversal_is_blocked(self):
        status, _, _ = self.request("GET", "/download?p=0/../outside.txt",
                                    {"Authorization": _basic()})
        self.assertEqual(status, 404)

    def test_bad_root_is_404(self):
        status, _, _ = self.request("GET", "/play?p=9", {"Authorization": _basic()})
        self.assertEqual(status, 404)

    def test_m3u_contains_credentials(self):
        status, _, body = self.request("GET", "/open.m3u?p=0/a.txt",
                                       {"Authorization": _basic(), "Host": "127.0.0.1:8000"})
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        self.assertIn("#EXTM3U", text)
        self.assertIn("video:" + PASSWORD + "@127.0.0.1:8000/stream?p=0/a.txt", text)


class UtilsTest(unittest.TestCase):
    def test_human(self):
        self.assertEqual(human(512), "512 B")
        self.assertEqual(human(2048), "2.0 KB")

    def test_natural_key(self):
        names = ["ep10", "ep2", "ep1"]
        self.assertEqual(sorted(names, key=natural_key), ["ep1", "ep2", "ep10"])

    def test_cache_path_differs_by_height(self):
        here = os.path.abspath(__file__)
        self.assertNotEqual(cache_path(here, 0), cache_path(here, 1080))


if __name__ == "__main__":
    unittest.main()
