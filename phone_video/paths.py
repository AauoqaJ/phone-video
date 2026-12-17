"""程序目录与静态资源路径（兼容源码运行与 PyInstaller 打包）。"""
import os
import sys

APP_TITLE = "手机看视频"

if getattr(sys, "frozen", False):
    # PyInstaller 打包后，资源在临时解包目录里
    HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    EXE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    # phone_video/ 的上一级就是项目根目录
    HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    EXE_DIR = HERE

ICON_PATH = os.path.join(HERE, "icon.ico")
