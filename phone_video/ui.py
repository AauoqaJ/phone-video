"""桌面界面（Tkinter）：选择共享内容、设置密码与端口、启动/停止服务。"""
import os
import secrets
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .cache import cache_size, cleanup_cache, ensure_cache_dir, set_cache_dir
from .config import load_config, save_config
from .constants import IMAGE_EXT, VIDEO_EXT
from .media import components_text
from .network import lan_ips
from .paths import APP_TITLE, ICON_PATH
from .server import VideoServer
from .utils import human


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = load_config()
        self.server = None
        self.thread = None
        self.url = ""

        root.title(APP_TITLE)
        root.geometry("620x600")
        root.minsize(560, 520)
        if self.cfg.get("cache_dir"):
            set_cache_dir(self.cfg["cache_dir"])
        if os.path.exists(ICON_PATH):
            try:
                root.iconbitmap(ICON_PATH)
            except Exception:
                pass

        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("TButton", font=("Microsoft YaHei UI", 10), padding=6)
        style.configure("TLabel", font=("Microsoft YaHei UI", 10))
        style.configure("Hint.TLabel", foreground="#6b7280", font=("Microsoft YaHei UI", 9))

        pad = {"padx": 16}
        ttk.Label(root, text=APP_TITLE, font=("Microsoft YaHei UI", 17, "bold")).pack(
            anchor="w", pady=(16, 2), **pad)
        ttk.Label(root, text="同一 WiFi 下，用手机浏览器打开链接即可看视频、照片和 PDF",
                  style="Hint.TLabel").pack(anchor="w", pady=(0, 12), **pad)

        box = ttk.LabelFrame(root, text=" 共享的内容 ", padding=10)
        box.pack(fill="both", expand=True, **pad)

        inner = ttk.Frame(box)
        inner.pack(fill="both", expand=True)
        self.listbox = tk.Listbox(inner, height=7, activestyle="none",
                                  font=("Microsoft YaHei UI", 9),
                                  selectmode="extended", borderwidth=1, relief="solid",
                                  highlightthickness=0)
        sb = ttk.Scrollbar(inner, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        btns = ttk.Frame(box)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="添加文件夹…", command=self.add_folder).pack(side="left")
        ttk.Button(btns, text="添加视频/照片…", command=self.add_files).pack(side="left", padx=6)
        ttk.Button(btns, text="移除选中", command=self.remove_selected).pack(side="left")

        cfgbox = ttk.LabelFrame(root, text=" 访问设置 ", padding=10)
        cfgbox.pack(fill="x", pady=(12, 0), **pad)

        row = ttk.Frame(cfgbox)
        row.pack(fill="x")
        ttk.Label(row, text="密码").pack(side="left")
        self.pw_var = tk.StringVar(value=self.cfg["password"])
        self.pw_entry = ttk.Entry(row, textvariable=self.pw_var, width=18)
        self.pw_entry.pack(side="left", padx=(8, 8))
        ttk.Button(row, text="换一个", command=self.random_pw).pack(side="left")
        ttk.Label(row, text="端口").pack(side="left", padx=(24, 0))
        self.port_var = tk.StringVar(value=str(self.cfg["port"]))
        self.port_entry = ttk.Entry(row, textvariable=self.port_var, width=7)
        self.port_entry.pack(side="left", padx=(8, 0))

        ttk.Label(cfgbox, text="手机打开下面这个地址，输入上面这个密码即可",
                  style="Hint.TLabel").pack(anchor="w", pady=(10, 0))
        self.files_var = tk.BooleanVar(value=bool(self.cfg.get("allow_files")))
        ttk.Checkbutton(cfgbox, text="允许在手机上下载任意文件（不只是视频 / 照片 / PDF）",
                        variable=self.files_var).pack(anchor="w", pady=(8, 0))

        self.start_btn = tk.Button(root, text="启动服务", command=self.toggle,
                                   font=("Microsoft YaHei UI", 12, "bold"),
                                   bg="#2f6df6", fg="white", activebackground="#2559cf",
                                   activeforeground="white", relief="flat", cursor="hand2",
                                   height=2)
        self.start_btn.pack(fill="x", pady=(14, 8), **pad)

        self.url_var = tk.StringVar(value="服务未启动")
        self.url_label = tk.Label(root, textvariable=self.url_var,
                                  font=("Consolas", 13, "bold"), fg="#2563eb",
                                  cursor="hand2")
        self.url_label.pack(**pad)
        self.url_label.bind("<Button-1>", lambda e: self.copy_url())

        self.hint_var = tk.StringVar(value="")
        ttk.Label(root, textvariable=self.hint_var, style="Hint.TLabel",
                  wraplength=560, justify="left").pack(anchor="w", pady=(8, 16), **pad)

        cache_row = ttk.Frame(root)
        cache_row.pack(fill="x", pady=(0, 14), **pad)
        ttk.Button(cache_row, text="打开缓存文件夹", command=self.open_cache).pack(side="left")
        ttk.Button(cache_row, text="更改缓存位置…", command=self.change_cache).pack(
            side="left", padx=6)
        self.cache_var = tk.StringVar(value="")
        ttk.Label(cache_row, textvariable=self.cache_var, style="Hint.TLabel").pack(
            side="left", padx=10)
        self.refresh_cache_label()

        ttk.Label(root, text="组件：" + components_text(), style="Hint.TLabel").pack(
            anchor="w", pady=(0, 12), **pad)

        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh()

    def open_cache(self):
        d = ensure_cache_dir()
        if d:
            try:
                os.startfile(d)
            except OSError:
                pass
        self.refresh_cache_label()

    def change_cache(self):
        d = filedialog.askdirectory(title="选择转码缓存位置")
        if not d:
            return
        target = os.path.normpath(d)
        old_cfg = self.cfg.get("cache_dir") or ""
        got = set_cache_dir(target)
        if got and os.path.normpath(got) == target:
            self.cfg["cache_dir"] = target
            save_config(self.cfg)
            self.refresh_cache_label()
            self.hint_var.set(f"缓存位置已改为 {target}。旧位置的文件不会自动搬，"
                              "需要的话手动删掉即可。")
        else:
            set_cache_dir(old_cfg)
            self.refresh_cache_label()
            messagebox.showerror(APP_TITLE, "这个文件夹写不进去，换一个试试。")

    def refresh_cache_label(self):
        d = ensure_cache_dir()
        if not d:
            self.cache_var.set("缓存位置不可用")
            return
        short = d if len(d) <= 52 else d[:24] + "…" + d[-24:]
        self.cache_var.set(f"{short} · 已用 {human(cache_size())}")

    # ---- 列表

    def refresh(self):
        self.listbox.delete(0, "end")
        for path in self.cfg["roots"]:
            if os.path.isdir(path):
                mark = "📁"
            elif os.path.splitext(path)[1].lower() in IMAGE_EXT:
                mark = "🖼"
            else:
                mark = "🎬"
            self.listbox.insert("end", f"{mark}  {path}")
        if not self.cfg["roots"]:
            self.listbox.insert("end", "（还没有添加内容，点下面的按钮添加）")

    def add_folder(self):
        path = filedialog.askdirectory(title="选择要共享的文件夹")
        if path:
            self._add(os.path.normpath(path))

    def add_files(self):
        files = filedialog.askopenfilenames(
            title="选择视频或照片",
            filetypes=[("视频和照片", " ".join("*" + e for e in sorted(VIDEO_EXT | IMAGE_EXT))),
                       ("视频文件", " ".join("*" + e for e in sorted(VIDEO_EXT))),
                       ("图片文件", " ".join("*" + e for e in sorted(IMAGE_EXT))),
                       ("所有文件", "*.*")])
        for f in files:
            self._add(os.path.normpath(f))

    def _add(self, path):
        if path in self.cfg["roots"]:
            return
        self.cfg["roots"].append(path)
        save_config(self.cfg)
        self.refresh()

    def remove_selected(self):
        idx = list(self.listbox.curselection())
        if not idx or not self.cfg["roots"]:
            return
        for i in reversed(idx):
            if i < len(self.cfg["roots"]):
                del self.cfg["roots"][i]
        save_config(self.cfg)
        self.refresh()
        if self.server:
            self.server.roots = self.cfg["roots"]

    def random_pw(self):
        self.pw_var.set("".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(8)))

    # ---- 启停

    def toggle(self):
        if self.server:
            self.stop()
        else:
            self.start()

    def start(self):
        roots = [p for p in self.cfg["roots"] if os.path.exists(p)]
        if not roots:
            messagebox.showwarning(APP_TITLE, "先添加至少一个文件夹或视频文件。")
            return
        missing = len(self.cfg["roots"]) - len(roots)

        try:
            want = int(self.port_var.get())
        except ValueError:
            messagebox.showwarning(APP_TITLE, "端口要填数字。")
            return

        self.cfg["password"] = self.pw_var.get().strip()
        self.cfg["port"] = want
        self.cfg["allow_files"] = bool(self.files_var.get())
        save_config(self.cfg)

        srv = None
        port = want
        for candidate in range(want, want + 20):
            try:
                srv = VideoServer(("0.0.0.0", candidate), roots,
                                  self.cfg["password"], self.cfg["allow_files"])
                port = candidate
                break
            except OSError:
                continue
        if srv is None:
            messagebox.showerror(APP_TITLE, "端口都被占用了，换一个端口号试试。")
            return

        self.server = srv
        self.thread = threading.Thread(target=srv.serve_forever, daemon=True)
        self.thread.start()

        ips = lan_ips()
        self.url = f"http://{ips[0]}:{port}"
        self.url_var.set(self.url)
        self.start_btn.configure(text="停止服务", bg="#dc2626", activebackground="#b91c1c")
        self.pw_entry.configure(state="disabled")
        self.port_entry.configure(state="disabled")
        tip = "服务运行中。手机连同一个 WiFi，打开上面的地址。"
        if port != want:
            tip += f"（{want} 被占用，改用了 {port}）"
        if missing:
            tip += f" 有 {missing} 个位置已失效，已自动跳过。"
        if not self.cfg["password"]:
            tip += " 你还没设密码，局域网内任何人都能打开。"
        if self.cfg.get("allow_files"):
            tip += " 已开启任意文件下载：共享目录里的所有文件都能被手机下载。"
        if len(ips) > 1:
            tip += " 如果打不开，换个网卡地址试试：" + "、".join(
                f"{ip}:{port}" for ip in ips[1:3])
        self.hint_var.set(tip)

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        self.server = None
        self.url_var.set("服务未启动")
        self.start_btn.configure(text="启动服务", bg="#2f6df6", activebackground="#2559cf")
        self.pw_entry.configure(state="normal")
        self.port_entry.configure(state="normal")
        self.hint_var.set("已停止。")

    def copy_url(self):
        if not self.url:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.url)
        self.hint_var.set("链接已复制，发到手机或直接在手机浏览器输入即可。")

    def on_close(self):
        self.cfg["roots"] = [p for p in self.cfg["roots"]]
        save_config(self.cfg)
        self.stop()
        self.root.destroy()


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    cleanup_cache()
    root = tk.Tk()
    App(root)
    root.mainloop()
