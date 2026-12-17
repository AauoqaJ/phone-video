"""HTTP 服务：路由、鉴权、Range 分段传输。"""
import hashlib
import os
import sys
import threading
import time
from base64 import b64decode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from .cache import cache_path
from .constants import IMAGE_EXT, MIME, VIDEO_EXT
from .media import HAS_PIL, make_thumb, pdf_page_count, render_pdf_page
from .pages import (m3u_bytes, page, render_convert, render_converted, render_dir,
                    render_login, render_pdf, render_photo, render_play, render_root,
                    render_search)
from .utils import natural_key

_fails = {}
_fails_lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "PhoneVideo/2.0"

    def log_message(self, fmt, *args):
        pass

    @property
    def roots(self):
        return self.server.roots

    @property
    def password(self):
        return self.server.password

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _redirect(self, loc):
        self.send_response(303)
        self.send_header("Location", loc)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _cookie(self):
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == "lanvid":
                return v
        return ""

    def _authed(self):
        if not self.password:
            return True
        if self._cookie() == self.server.token:
            return True
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Basic "):
            try:
                dec = b64decode(auth[6:]).decode("utf-8", "replace")
            except Exception:
                return False
            return dec.partition(":")[2] == self.password
        return False

    def do_GET(self):
        self._route()

    def do_HEAD(self):
        self._route()

    def do_POST(self):
        if urlparse(self.path).path == "/login":
            self._login()
        else:
            self._send(405, b"method not allowed", "text/plain")

    def _login(self):
        ip = self.client_address[0]
        with _fails_lock:
            count, until = _fails.get(ip, (0, 0.0))
        if time.time() < until:
            self._send(429, render_login("尝试次数太多，请稍后再试"))
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            data = self.rfile.read(min(n, 4096)).decode("utf-8", "replace")
        except Exception:
            data = ""
        form = parse_qs(data)
        pw = form.get("k", [""])[0]
        nxt = form.get("next", ["/"])[0] or "/"
        if not nxt.startswith("/"):
            nxt = "/"
        if self.password and pw == self.password:
            with _fails_lock:
                _fails.pop(ip, None)
            self.send_response(303)
            self.send_header("Location", nxt)
            self.send_header("Set-Cookie",
                             f"lanvid={self.server.token}; Path=/; Max-Age=2592000; "
                             "HttpOnly; SameSite=Lax")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        time.sleep(0.8)
        with _fails_lock:
            count += 1
            _fails[ip] = (0 if count >= 5 else count,
                          time.time() + 60 if count >= 5 else 0.0)
        self._send(401, render_login("密码不对"))

    def _resolve(self, p):
        """p 形如 "0/sub/file.mp4"，第一段是共享位置的序号。"""
        parts = p.split("/")
        i = int(parts[0])
        if i < 0 or i >= len(self.roots):
            raise ValueError("bad root")
        base = self.roots[i]
        rel = "/".join(parts[1:])
        if not rel:
            return base
        if not os.path.isdir(base):
            raise ValueError("not a dir")
        full = os.path.normpath(os.path.join(base, rel.replace("/", os.sep)))
        root_norm = os.path.normpath(base)
        prefix = root_norm if root_norm.endswith(os.sep) else root_norm + os.sep
        if not full.startswith(prefix):
            raise ValueError("escape")
        return full

    def _route(self):
        try:
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            p = qs.get("p", [""])[0]

            if u.path == "/logout":
                self.send_response(303)
                self.send_header("Location", "/login")
                self.send_header("Set-Cookie", "lanvid=; Path=/; Max-Age=0; HttpOnly")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if u.path == "/login":
                self._send(200, render_login())
                return
            if not self._authed():
                if self.command == "GET" and "text/html" in self.headers.get("Accept", ""):
                    self._redirect("/login?next=" + quote(self.path))
                else:
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", 'Basic realm="video"')
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                return

            if u.path in ("/", "/index.html"):
                self._send(200, render_root(self.roots, self.server.allow_files))
            elif u.path == "/browse":
                parts = p.split("/")
                i = int(parts[0])
                if i < 0 or i >= len(self.roots):
                    raise ValueError("bad root")
                self._send(200, render_dir(i, "/".join(parts[1:]), self.roots,
                                           self.server.allow_files))
            elif u.path == "/play":
                full = self._resolve(p)
                if not os.path.isfile(full):
                    raise ValueError("not a file")
                self._send(200, render_play(full, p, self.headers.get("Host", ""), self.password))
            elif u.path == "/photo":
                full = self._resolve(p)
                if not os.path.isfile(full):
                    raise ValueError("not a file")
                if "/" in p:
                    dirp = p.rsplit("/", 1)[0]
                    folder = os.path.dirname(full)
                    try:
                        names = sorted(
                            [n for n in os.listdir(folder)
                             if os.path.splitext(n)[1].lower() in IMAGE_EXT],
                            key=natural_key)
                    except OSError:
                        names = [os.path.basename(full)]
                    back = "/browse?p=" + quote(dirp)
                else:
                    names = [os.path.basename(full)]
                    back = "/"
                base_name = os.path.basename(full)
                idx = names.index(base_name) if base_name in names else 0
                self._send(200, render_photo(p, names, idx, back))
            elif u.path == "/thumb":
                self._thumb(p)
            elif u.path == "/pdf":
                full = self._resolve(p)
                if not os.path.isfile(full):
                    raise ValueError("not a file")
                total = pdf_page_count(full)
                try:
                    n = int(qs.get("n", ["1"])[0])
                except (TypeError, ValueError):
                    n = 1
                back = ("/browse?p=" + quote(p.rsplit("/", 1)[0])
                        if "/" in p else "/")
                self._send(200, render_pdf(p, n, total, back))
            elif u.path == "/pdfpage":
                full = self._resolve(p)
                if not os.path.isfile(full):
                    raise ValueError("not a file")
                try:
                    n = int(qs.get("n", ["1"])[0])
                except (TypeError, ValueError):
                    n = 1
                try:
                    w = int(qs.get("w", ["1400"])[0])
                except (TypeError, ValueError):
                    w = 1400
                data = render_pdf_page(full, max(1, n), max(400, min(2400, w)))
                if not data:
                    self._send(404, b"no page", "text/plain")
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=3600")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
            elif u.path == "/search":
                self._send(200, render_search(qs.get("q", [""])[0], self.roots))
            elif u.path == "/stream":
                self._stream(p)
            elif u.path == "/download":
                self._stream(p, attachment=True)
            elif u.path == "/open.m3u":
                full = self._resolve(p)
                if not os.path.isfile(full):
                    raise ValueError("not a file")
                name = os.path.basename(full)
                data = m3u_bytes(p, self.headers.get("Host", ""), self.password, name)
                fname = os.path.splitext(name)[0] + ".m3u"
                self.send_response(200)
                self.send_header("Content-Type", "audio/x-mpegurl; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Disposition",
                                 'attachment; filename="play.m3u"; filename*=UTF-8\'\''
                                 + quote(fname, safe=""))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
            elif u.path in ("/convert", "/converted"):
                full = self._resolve(p)
                if not os.path.isfile(full):
                    raise ValueError("not a file")
                try:
                    maxh = int(qs.get("h", ["0"])[0])
                except (TypeError, ValueError):
                    maxh = 0
                maxh = maxh if maxh in (0, 480, 720, 1080, 1440, 2160) else 0
                if u.path == "/converted":
                    self._send(200, render_converted(p, os.path.basename(full), maxh))
                else:
                    self._send(200, render_convert(full, p, maxh))
            elif u.path == "/converted/stream":
                full = self._resolve(p)
                try:
                    maxh = int(qs.get("h", ["0"])[0])
                except (TypeError, ValueError):
                    maxh = 0
                maxh = maxh if maxh in (0, 480, 720, 1080, 1440, 2160) else 0
                self._serve_file(cache_path(full, maxh))
            else:
                self._send(404, page("404", '<div class="empty">页面不存在</div>'))
        except ValueError:
            self._send(404, page("没找到", '<div class="empty">这个位置不存在或已被移除。</div>'))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _thumb(self, p):
        if not HAS_PIL:
            self._send(404, b"no thumb", "text/plain")
            return
        try:
            full = self._resolve(p)
        except ValueError:
            self._send(404, b"not found", "text/plain")
            return
        if not os.path.isfile(full):
            self._send(404, b"not found", "text/plain")
            return
        try:
            data = make_thumb(full)
        except Exception:
            self._send(404, b"thumb failed", "text/plain")
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _stream(self, p, attachment=False):
        try:
            full = self._resolve(p)
        except ValueError:
            self._send(404, b"not found", "text/plain")
            return
        self._serve_file(full, attachment)

    def _serve_file(self, full, attachment=False):
        if not os.path.isfile(full):
            self._send(404, b"not found", "text/plain")
            return

        size = os.path.getsize(full)
        ext = os.path.splitext(full)[1].lower()
        ctype = MIME.get(ext, "application/octet-stream")
        start, end = 0, size - 1
        partial = False
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            spec = rng[6:].split(",")[0].strip()
            if "-" in spec:
                a, _, b = spec.partition("-")
                try:
                    if a == "":
                        start = max(0, size - int(b))
                    else:
                        start = int(a)
                        if b:
                            end = min(int(b), size - 1)
                    if start > end or start >= size:
                        self.send_response(416)
                        self.send_header("Content-Range", f"bytes */{size}")
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    partial = True
                except ValueError:
                    pass

        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-store")
        if attachment:
            stem = "video" if ext in VIDEO_EXT else "file"
            self.send_header(
                "Content-Disposition",
                'attachment; filename="' + stem + ext + '"; filename*=UTF-8\'\''
                + quote(os.path.basename(full), safe=""))
        self.end_headers()
        if self.command == "HEAD":
            return

        try:
            with open(full, "rb") as f:
                f.seek(start)
                left = length
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


class VideoServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows 下 SO_REUSEADDR 会让两个进程抢同一个端口，关掉它才能正确发现端口被占用
    allow_reuse_address = False

    def __init__(self, addr, roots, password, allow_files=False):
        super().__init__(addr, Handler)
        self.roots = list(roots)
        self.password = password
        self.allow_files = allow_files
        self.token = hashlib.sha256(("phonevideo:" + password).encode()).hexdigest()[:40]

    def handle_error(self, request, client_address):
        et = sys.exc_info()[0]
        if et and issubclass(et, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)
