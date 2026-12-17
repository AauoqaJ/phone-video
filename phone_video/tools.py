"""外部工具的发现与能力探测：ffmpeg / ffprobe / Poppler。"""
import glob
import os
import shutil
import subprocess
import threading

from .paths import EXE_DIR, HERE

_ff = {"checked": False, "path": None, "encoder": None}
_ff_lock = threading.Lock()
_poppler_cache = {}


def _winget_ffmpeg(name):
    """winget 装的 ffmpeg 不一定在 PATH 里，直接去包目录找。"""
    base = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages")
    try:
        for entry in os.listdir(base):
            if "ffmpeg" not in entry.lower():
                continue
            for root, _dirs, files in os.walk(os.path.join(base, entry)):
                if name in files:
                    return os.path.join(root, name)
    except OSError:
        pass
    return None


def find_tool(name):
    for cand in (os.path.join(EXE_DIR, name), os.path.join(HERE, name),
                 shutil.which(name), _winget_ffmpeg(name)):
        if cand and os.path.isfile(cand):
            return cand
    return None


def ffmpeg_info():
    """找 ffmpeg，并探测有没有 NVIDIA 硬件编码器。结果只算一次。"""
    with _ff_lock:
        if _ff["checked"]:
            return _ff["path"], _ff["encoder"]
        _ff["checked"] = True
        path = find_tool("ffmpeg.exe")
        if not path:
            return None, None
        enc = "libx264"
        try:
            r = subprocess.run(
                [path, "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                 "-i", "color=c=black:s=320x240:d=0.2", "-c:v", "h264_nvenc",
                 "-f", "null", "-"],
                capture_output=True, timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode == 0:
                enc = "h264_nvenc"
        except Exception:
            pass
        _ff["path"], _ff["encoder"] = path, enc
        return path, enc


def find_poppler(name):
    if name in _poppler_cache:
        return _poppler_cache[name]
    home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    direct = [os.path.join(EXE_DIR, name), os.path.join(HERE, name), shutil.which(name),
              os.path.join(home, ".cache", "codex-runtimes", "codex-primary-runtime",
                           "dependencies", "native", "poppler", "Library", "bin", name)]
    # 别人机器上可能用 winget / Scoop / 绿色版装的 poppler
    patterns = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""),
                     "Microsoft", "WinGet", "Packages", "*poppler*", "**", "bin", name),
        os.path.join(home, "scoop", "apps", "poppler", "**", "bin", name),
        "C:\\Program Files\\poppler*\\Library\\bin\\" + name,
        "C:\\Program Files\\poppler*\\bin\\" + name,
    ]
    for cand in direct:
        if cand and os.path.isfile(cand):
            _poppler_cache[name] = cand
            return cand
    for pat in patterns:
        try:
            for cand in glob.glob(pat, recursive=True):
                if os.path.isfile(cand):
                    _poppler_cache[name] = cand
                    return cand
        except Exception:
            pass
    _poppler_cache[name] = None
    return None
