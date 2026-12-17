#!/usr/bin/env pythonw
"""手机看视频 —— 启动入口。

真正的代码在 phone_video/ 包里，这个文件只负责把程序拉起来。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from phone_video.cli import main_entry

if __name__ == "__main__":
    main_entry()
