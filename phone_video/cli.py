"""程序入口：无参数启动图形界面，--serve 以无界面模式启动服务（调试用）。"""
import sys

from .cache import cleanup_cache
from .config import DEFAULT_PORT
from .server import VideoServer
from .ui import main


def main_entry():
    if "--serve" in sys.argv:
        paths = sys.argv[sys.argv.index("--serve") + 1:]
        cleanup_cache()
        srv = VideoServer(("0.0.0.0", DEFAULT_PORT), paths, "test123")
        print("listening on", DEFAULT_PORT, flush=True)
        srv.serve_forever()
    else:
        main()
