"""转码任务：后台调用 ffmpeg 把文件转成浏览器可播的 MP4 并缓存。"""
import os
import subprocess
import threading

from .cache import cache_path, ensure_cache_dir
from .tools import ffmpeg_info
from .media import probe_media

_jobs = {}
_jobs_lock = threading.Lock()


def convert_status(cache_file):
    with _jobs_lock:
        return _jobs.get(cache_file)


def start_convert(full, maxh=0):
    if not ensure_cache_dir():
        return {"state": "error", "pct": 0.0, "speed": "", "eta": "",
                "err": "缓存目录不可写：%LOCALAPPDATA% 和 %TEMP% 都创建失败。",
                "label": ""}
    out = cache_path(full, maxh)
    with _jobs_lock:
        job = _jobs.get(out)
        if job and job["state"] == "running":
            return job
        job = {"state": "running", "pct": 0.0, "speed": "", "eta": "",
               "err": "", "label": ""}
        _jobs[out] = job
    threading.Thread(target=_convert_worker, args=(full, out, maxh, job),
                     daemon=True).start()
    return job


def _convert_worker(full, out, maxh, job):
    ff, enc = ffmpeg_info()
    info = probe_media(full)
    dur = info["duration"]
    if info["vcodec"] == "h264":
        vargs = ["-c:v", "copy"]
        aargs = (["-c:a", "copy"] if info["acodec"] in ("aac", "mp3")
                 else ["-c:a", "aac", "-b:a", "192k", "-ac", "2"])
        job["label"] = "只换容器，画质无损"
    else:
        if enc == "h264_nvenc":
            vargs = ["-c:v", "h264_nvenc", "-preset", "medium",
                     "-rc", "vbr", "-cq", "23", "-b:v", "0"]
        else:
            vargs = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"]
        vargs += ["-pix_fmt", "yuv420p"]
        if maxh:
            vargs += ["-vf", f"scale=-2:{maxh}"]
        aargs = ["-c:a", "aac", "-b:a", "160k", "-ac", "2"]
        job["label"] = "重新编码"

    if not ensure_cache_dir():
        job["state"] = "error"
        job["err"] = "缓存目录不可写：%LOCALAPPDATA% 和 %TEMP% 都创建失败。"
        return
    tmp = out + ".part"
    errpath = out + ".log"
    cmd = ([ff, "-y", "-hide_banner", "-loglevel", "error", "-nostdin",
            "-progress", "pipe:1", "-i", full,
            "-map", "0:v:0", "-map", "0:a:0?"] + vargs + aargs +
           ["-movflags", "+faststart", "-f", "mp4", tmp])
    last_us = 0
    try:
        with open(errpath, "w", encoding="utf-8", errors="replace") as errf:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errf,
                text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("out_time_us="):
                    try:
                        last_us = int(line.split("=", 1)[1])
                    except ValueError:
                        continue
                    if dur > 0:
                        job["pct"] = max(0.0, min(99.0, last_us / 1e6 / dur * 100))
                elif line.startswith("speed="):
                    sp = line.split("=", 1)[1]
                    job["speed"] = sp
                    try:
                        mult = float(sp.rstrip("x"))
                        if mult > 0 and dur > 0:
                            left = max(0.0, dur - last_us / 1e6) / mult
                            job["eta"] = (f"{int(left // 60)} 分 {int(left % 60)} 秒"
                                          if left >= 60 else f"{int(left)} 秒")
                    except ValueError:
                        pass
            proc.wait()
        if proc.returncode == 0 and os.path.exists(tmp):
            os.replace(tmp, out)
            job["state"] = "done"
            job["pct"] = 100.0
        else:
            job["state"] = "error"
            try:
                with open(errpath, encoding="utf-8", errors="replace") as f:
                    job["err"] = f.read()[-400:] or "ffmpeg 返回了错误但没有输出"
            except OSError:
                job["err"] = "转换失败"
    except Exception as exc:
        job["state"] = "error"
        job["err"] = str(exc)
