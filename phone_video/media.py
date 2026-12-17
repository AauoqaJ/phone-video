"""媒体能力：探测编码信息、生成缩略图与 PDF 页面图。"""
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid

from .tools import find_poppler, find_tool

try:
    from PIL import Image as _PILImage
    HAS_PIL = True
except Exception:
    HAS_PIL = False

_probe_lock = threading.Lock()
_probe_cache = {}

_thumb_cache = {}
_thumb_lock = threading.Lock()

_pdf_cache = {}
_pdf_lock = threading.Lock()
_pdf_pages_cache = {}


def probe_media(full):
    """返回 {vcodec, acodec, height, duration}，结果缓存。"""
    key = (full, os.path.getmtime(full))
    with _probe_lock:
        hit = _probe_cache.get(key)
    if hit:
        return hit
    info = {"vcodec": "", "acodec": "", "height": 0, "duration": 0.0}
    ffprobe = find_tool("ffprobe.exe")
    if not ffprobe:
        return info
    try:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,height:format=duration",
             "-of", "json", full],
            capture_output=True, text=True, timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(r.stdout or "{}")
        for st in data.get("streams", []):
            kind = st.get("codec_type")
            if kind == "video" and not info["vcodec"]:
                info["vcodec"] = st.get("codec_name", "") or ""
                try:
                    info["height"] = int(st.get("height") or 0)
                except (TypeError, ValueError):
                    pass
            elif kind == "audio" and not info["acodec"]:
                info["acodec"] = st.get("codec_name", "") or ""
        try:
            info["duration"] = float((data.get("format") or {}).get("duration") or 0)
        except (TypeError, ValueError):
            pass
    except Exception:
        pass
    with _probe_lock:
        _probe_cache[key] = info
    return info


def pdf_page_count(full):
    key = (full, os.path.getmtime(full))
    with _pdf_lock:
        hit = _pdf_pages_cache.get(key)
    if hit is not None:
        return hit
    count = 0
    pdfinfo = find_poppler("pdfinfo.exe")
    if pdfinfo:
        try:
            r = subprocess.run([pdfinfo, full], capture_output=True, timeout=30,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            m = re.search(rb"Pages:\s+(\d+)", r.stdout)
            if m:
                count = int(m.group(1))
        except Exception:
            pass
    with _pdf_lock:
        _pdf_pages_cache[key] = count
    return count


def render_pdf_page(full, page, width=1400):
    """把 PDF 的某一页渲染成 JPEG，带内存缓存。"""
    tool = find_poppler("pdftoppm.exe")
    if not tool:
        return None
    key = (full, os.path.getmtime(full), page, width)
    with _pdf_lock:
        hit = _pdf_cache.get(key)
    if hit:
        return hit
    tmpdir = os.path.join(tempfile.gettempdir(), "PhoneVideo_pdf", uuid.uuid4().hex[:10])
    try:
        os.makedirs(tmpdir, exist_ok=True)
    except OSError:
        return None
    base = os.path.join(tmpdir, "page")
    cmd = [tool, "-jpeg", "-jpegopt", "quality=82", "-scale-to", str(width),
           "-f", str(page), "-l", str(page), "-singlefile", full, base]
    data = None
    try:
        subprocess.run(cmd, capture_output=True, timeout=90,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        path = base + ".jpg"
        if os.path.isfile(path):
            with open(path, "rb") as f:
                data = f.read()
    except Exception:
        data = None
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    if data:
        with _pdf_lock:
            if len(_pdf_cache) > 24:
                _pdf_cache.clear()
            _pdf_cache[key] = data
    return data


def make_thumb(full, size=200):
    key = (full, os.path.getmtime(full), os.path.getsize(full))
    with _thumb_lock:
        hit = _thumb_cache.get(key)
    if hit:
        return hit
    im = _PILImage.open(full)
    try:
        im.draft("RGB", (size * 2, size * 2))
    except Exception:
        pass
    im = im.convert("RGB")
    w, h = im.size
    side = min(w, h)
    im = im.crop(((w - side) // 2, (h - side) // 2,
                  (w + side) // 2, (h + side) // 2)).resize((size, size), _PILImage.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=72, optimize=True)
    data = buf.getvalue()
    with _thumb_lock:
        if len(_thumb_cache) > 400:
            _thumb_cache.clear()
        _thumb_cache[key] = data
    return data


def components_text():
    def mark(ok):
        return "✓" if ok else "—"
    return ("照片缩略图 " + mark(HAS_PIL) +
            "   视频转码 " + mark(bool(find_tool("ffmpeg.exe"))) +
            "   PDF " + mark(bool(find_poppler("pdftoppm.exe"))))
