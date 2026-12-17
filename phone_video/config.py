"""用户配置的读取与保存（%APPDATA%，写不进去时退到程序目录）。"""
import json
import os
import secrets

from .paths import EXE_DIR

CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "PhoneVideo")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
DEFAULT_PORT = 8000


def load_config():
    cfg = {"roots": [], "port": DEFAULT_PORT, "cache_dir": "", "allow_files": False,
           "password": "".join(
        secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(6))}
    data = None
    for path in (CONFIG_PATH, os.path.join(EXE_DIR, "config.json")):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            break
        except (OSError, ValueError):
            continue
    try:
        if not isinstance(data, dict):
            return cfg
        if isinstance(data.get("roots"), list):
            cfg["roots"] = [str(p) for p in data["roots"]]
        if isinstance(data.get("port"), int):
            cfg["port"] = data["port"]
        if isinstance(data.get("password"), str):
            cfg["password"] = data["password"]
        if isinstance(data.get("cache_dir"), str):
            cfg["cache_dir"] = data["cache_dir"]
        if isinstance(data.get("allow_files"), bool):
            cfg["allow_files"] = data["allow_files"]
    except Exception:
        pass
    return cfg


def save_config(cfg):
    """优先写 %APPDATA%，写不进去就退到程序目录（便携模式）。"""
    for path in (CONFIG_PATH, os.path.join(EXE_DIR, "config.json")):
        try:
            folder = os.path.dirname(path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            return path
        except OSError:
            continue
    return None
