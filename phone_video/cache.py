"""转码缓存的目录管理、容量统计与过期清理。"""
import hashlib
import os
import time


DEFAULT_CACHE_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                                 "PhoneVideo", "converted")


CACHE_DIR = DEFAULT_CACHE_DIR


CACHE_DAYS = 7


CACHE_MAX_GB = 40


_cache_ready = {"ok": False}


def ensure_cache_dir():
    """缓存目录优先放 %LOCALAPPDATA%，不可写时退到 %TEMP%。"""
    global CACHE_DIR
    if _cache_ready["ok"]:
        return CACHE_DIR
    candidates = [CACHE_DIR,
                  os.path.join(os.environ.get("TEMP", ""), "PhoneVideo", "converted")]
    for d in candidates:
        if not d:
            continue
        try:
            os.makedirs(d, exist_ok=True)
            probe = os.path.join(d, ".probe")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("1")
            os.remove(probe)
        except OSError:
            continue
        CACHE_DIR = d
        _cache_ready["ok"] = True
        return d
    return None


def set_cache_dir(path):
    global CACHE_DIR
    CACHE_DIR = path or DEFAULT_CACHE_DIR
    _cache_ready["ok"] = False
    return ensure_cache_dir()


def cache_path(full, maxh=0):
    key = hashlib.sha1(
        f"{full}|{os.path.getmtime(full)}|{os.path.getsize(full)}|{maxh}".encode("utf-8")
    ).hexdigest()[:20]
    return os.path.join(CACHE_DIR, key + ".mp4")


def cleanup_cache():
    ensure_cache_dir()
    try:
        now = time.time()
        files = []
        for name in os.listdir(CACHE_DIR):
            p = os.path.join(CACHE_DIR, name)
            try:
                st = os.stat(p)
            except OSError:
                continue
            # 转码中断留下的临时文件，超过一天就清掉
            if name.endswith((".part", ".log")):
                if now - st.st_mtime > 86400:
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                continue
            if now - st.st_mtime > CACHE_DAYS * 86400:
                os.remove(p)
            else:
                files.append((st.st_mtime, st.st_size, p))
        total = sum(f[1] for f in files)
        for _mtime, size, p in sorted(files):
            if total <= CACHE_MAX_GB * 1024 ** 3:
                break
            try:
                os.remove(p)
                total -= size
            except OSError:
                pass
    except OSError:
        pass


def cache_size():
    total = 0
    try:
        for name in os.listdir(CACHE_DIR):
            if name.endswith(".mp4"):
                try:
                    total += os.path.getsize(os.path.join(CACHE_DIR, name))
                except OSError:
                    pass
    except OSError:
        pass
    return total
