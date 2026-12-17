"""HTML 页面渲染逻辑（服务端拼 HTML，无前端框架）。"""
import html
import json
import os
from urllib.parse import quote

from .cache import cache_path
from .config import DEFAULT_PORT
from .constants import (BROWSER_OK, IMAGE_EXT, PDF_EXT, UNSUPPORTED_VIDEO,
                        VIDEO_EXT)
from .convert import convert_status, start_convert
from .media import HAS_PIL, probe_media
from .network import lan_ip
from .templates import PAGE_HEAD, PDF_PAGE, PHOTO_PAGE
from .tools import ffmpeg_info, find_poppler
from .utils import human, natural_key


def page(title, body):
    return (PAGE_HEAD.format(title=html.escape(title)) + body + "</body></html>").encode("utf-8")


def badge_for(ext):
    if ext in IMAGE_EXT:
        return ""
    return ('<span class="badge">可直接播</span>' if ext in BROWSER_OK
            else '<span class="badge warn">需播放器</span>')


def root_label(path):
    name = os.path.basename(path.rstrip("\\/")) or path
    return name


def render_root(roots, allow_files=False):
    rows = []
    for i, path in enumerate(roots):
        if os.path.isdir(path):
            rows.append(
                f'<a class="row" href="/browse?p={i}">'
                f'<div class="ico">📁</div><div class="nm">{html.escape(root_label(path))}'
                f'<div class="meta">{html.escape(path)}</div></div></a>'
            )
        elif os.path.isfile(path):
            ext = os.path.splitext(path)[1].lower()
            is_pic = ext in IMAGE_EXT
            is_pdf = ext in PDF_EXT
            if is_pic:
                kind, icon = "photo", "🖼"
            elif is_pdf:
                kind, icon = "pdf", "📖"
            elif ext in VIDEO_EXT or not allow_files:
                kind, icon = "play", "▶"
            else:
                kind, icon = "download", "📄"
            rows.append(
                f'<a class="row" href="/{kind}?p={i}">'
                f'<div class="ico">{icon}</div><div class="nm">'
                f'{html.escape(os.path.splitext(os.path.basename(path))[0])}'
                f'<div class="meta">{ext[1:].upper()} · {human(os.path.getsize(path))}</div>'
                f'</div>{badge_for(ext)}</a>'
            )
    if not rows:
        rows.append('<div class="empty">还没有添加任何文件夹或视频。</div>')
    body = (
        f'<header><h1>我的视频</h1><div class="crumb">共 {len(roots)} 个位置</div>'
        '<form class="search" action="/search" method="get">'
        '<input name="q" placeholder="搜索文件名…" autocomplete="off">'
        "<button>搜</button></form></header>"
        f'<div class="list">{"".join(rows)}</div>'
        '<footer>电脑需保持开机 · 同一 WiFi 下使用<br><a href="/logout">退出登录</a></footer>'
    )
    return page("我的视频", body)


def render_dir(i, rel_dir, roots, allow_files=False):
    base = roots[i]
    full = os.path.normpath(os.path.join(base, rel_dir.replace("/", os.sep))) if rel_dir else base
    if not os.path.isdir(full):
        return page("未找到", '<div class="empty">这个文件夹不存在。</div>')

    dirs, files, photos, docs, others = [], [], [], [], []
    try:
        with os.scandir(full) as it:
            for e in it:
                if e.name.startswith(".") or e.name in ("$RECYCLE.BIN", "System Volume Information"):
                    continue
                try:
                    if e.is_dir():
                        if e.name.startswith("$"):
                            continue
                        dirs.append(e.name)
                    else:
                        ext = os.path.splitext(e.name)[1].lower()
                        if ext in VIDEO_EXT:
                            files.append((e.name, e.stat().st_size))
                        elif ext in IMAGE_EXT:
                            photos.append((e.name, e.stat().st_size))
                        elif ext in PDF_EXT:
                            docs.append((e.name, e.stat().st_size))
                        elif allow_files:
                            others.append((e.name, e.stat().st_size))
                except OSError:
                    continue
    except OSError as exc:
        return page("打不开", f'<div class="empty">读取失败：{html.escape(str(exc))}</div>')

    dirs.sort(key=natural_key)
    files.sort(key=lambda x: natural_key(x[0]))
    photos.sort(key=lambda x: natural_key(x[0]))
    docs.sort(key=lambda x: natural_key(x[0]))
    others.sort(key=lambda x: natural_key(x[0]))

    root_url = f"/browse?p={i}"
    crumbs = [f'<a href="/">首页</a>', f'<a href="{root_url}">{html.escape(root_label(base))}</a>']
    acc = []
    for part in [p for p in rel_dir.split("/") if p]:
        acc.append(part)
        crumbs.append(f'<a href="/browse?p={i}/{quote("/".join(acc))}">{html.escape(part)}</a>')

    rows = []
    parent = "/".join([p for p in rel_dir.split("/") if p][:-1])
    if rel_dir:
        rows.append(
            f'<a class="row" href="/browse?p={i}/{quote(parent)}">'
            '<div class="ico">↩</div><div class="nm">返回上一级</div></a>'
        )
    for d in dirs:
        sub = f"{rel_dir}/{d}" if rel_dir else d
        rows.append(
            f'<a class="row" href="/browse?p={i}/{quote(sub)}">'
            f'<div class="ico">📁</div><div class="nm">{html.escape(d)}</div></a>'
        )
    for name, size in files:
        sub = f"{rel_dir}/{name}" if rel_dir else name
        ext = os.path.splitext(name)[1].lower()
        rows.append(
            f'<a class="row" href="/play?p={i}/{quote(sub)}">'
            f'<div class="ico">▶</div><div class="nm">{html.escape(os.path.splitext(name)[0])}'
            f'<div class="meta">{ext[1:].upper()} · {human(size)}</div></div>'
            f'{badge_for(ext)}</a>'
        )
    gal = []
    if docs:
        gal.append('<div class="list">')
        gal.append(f'<div class="sect">PDF 文档 · {len(docs)} 个</div>')
        for name, size in docs:
            sub = f"{rel_dir}/{name}" if rel_dir else name
            gal.append(
                f'<a class="row" href="/pdf?p={i}/{quote(sub)}">'
                f'<div class="ico">📖</div><div class="nm">'
                f'{html.escape(os.path.splitext(name)[0])}'
                f'<div class="meta">PDF · {human(size)}</div></div></a>'
            )
        gal.append("</div>")
    if others:
        gal.append('<div class="list">')
        gal.append(f'<div class="sect">其他文件 · {len(others)} 个（点击下载）</div>')
        for name, size in others[:300]:
            sub = f"{rel_dir}/{name}" if rel_dir else name
            ext = os.path.splitext(name)[1].lower()
            label = ext[1:].upper() if ext else "文件"
            gal.append(
                f'<a class="row" href="/download?p={i}/{quote(sub)}">'
                f'<div class="ico">📄</div><div class="nm">{html.escape(name)}'
                f'<div class="meta">{label} · {human(size)}</div></div>'
                '<span class="badge">下载</span></a>'
            )
        if len(others) > 300:
            gal.append(f'<div class="empty">还有 {len(others) - 300} 个文件未显示</div>')
        gal.append("</div>")
    if photos:
        gal.append(f'<div class="sect">照片 · {len(photos)} 张</div><div class="gal">')
        for name, size in photos:
            sub = f"{rel_dir}/{name}" if rel_dir else name
            rel = f"{i}/{sub}"
            if HAS_PIL:
                thumb = f'<img loading="lazy" decoding="async" src="/thumb?p={quote(rel)}" alt="">'
            else:
                thumb = ""
            gal.append(
                f'<a class="cell" href="/photo?p={quote(rel)}">{thumb}'
                f'<span>{html.escape(name)}</span></a>'
            )
        gal.append("</div>")

    if not rows and not photos and not docs and not others:
        rows.append('<div class="empty">这里没有视频、照片、PDF 或子文件夹。</div>')

    body = (
        f'<header><h1>{html.escape(os.path.basename(full) or root_label(base))}</h1>'
        f'<div class="crumb">{" / ".join(crumbs)}</div></header>'
        f'<div class="list">{"".join(rows)}</div>'
        f'{"".join(gal)}'
        '<footer>电脑需保持开机 · 同一 WiFi 下使用<br><a href="/logout">退出登录</a></footer>'
    )
    return page("浏览", body)


def direct_url(p, host, password):
    host = host or f"{lan_ip()}:{DEFAULT_PORT}"
    if password:
        return f"http://video:{quote(password)}@{host}/stream?p={quote(p)}"
    return f"http://{host}/stream?p={quote(p)}"


def m3u_bytes(p, host, password, name):
    return ("#EXTM3U\n#EXTINF:-1," + name + "\n"
            + direct_url(p, host, password) + "\n").encode("utf-8")


def render_play(full, p, host, password):
    name = os.path.basename(full)
    ext = os.path.splitext(name)[1].lower()
    size = human(os.path.getsize(full))
    stream = "/stream?p=" + quote(p)
    download = "/download?p=" + quote(p)
    back = "/browse?p=" + quote(p.rsplit("/", 1)[0]) if "/" in p else "/"
    ok = ext in BROWSER_OK
    vcodec = ""
    if ok:
        vcodec = (probe_media(full) or {}).get("vcodec", "") or ""
        # 扩展名是 mp4/mov，但里面装的是浏览器不认的编码（如 MPEG-4 Part 2）
        if vcodec in UNSUPPORTED_VIDEO:
            ok = False

    direct = direct_url(p, host, password)

    if ok:
        player = (f'<video class="plyr" controls autoplay playsinline '
                  f'preload="metadata" src="{stream}"></video>')
        explain = ""
    else:
        player = (
            '<div style="padding:20px 18px;background:#151a22;border-radius:14px">'
            '<div style="font-size:17px;font-weight:600;margin-bottom:8px">这个格式浏览器解不了</div>'
            '<div style="color:#98a0ae;font-size:14px;line-height:1.75">'
            f"文件是 {html.escape(ext[1:].upper())} 容器，里面的视频编码是 "
            f"<b>{html.escape(vcodec.upper() or '未知')}</b>，手机浏览器不支持，"
            "通常表现为黑屏但能听到声音。"
            "手机自己的硬件解码器其实是能放的，只是浏览器不负责这件事。两条路："
            "</div></div>"
        )
        ff_path, _ff_enc = ffmpeg_info()
        if ff_path:
            _info = probe_media(full)
            if _info["vcodec"] == "h264":
                lead = "这个文件本身是 H.264，电脑只需换个容器，几秒钟就好，画质完全不变。"
            else:
                lead = "电脑在后台重新编码一次（走显卡），转完就能像本地文件一样拖。"
            trans_card = (
                '<div style="background:#151a22;border:1px solid #232a38;border-radius:14px;'
                'padding:18px;margin-top:12px">'
                '<div style="font-weight:600;font-size:15px;margin-bottom:6px">'
                "③ 做成能在浏览器里拖动的版本</div>"
                '<div style="color:#98a0ae;font-size:13.5px;line-height:1.75">'
                + lead +
                " 转好的文件缓存在电脑上，手机不占空间，下次打开秒开。</div>"
                f'<a href="/convert?p={quote(p)}" style="display:block;text-align:center;'
                'margin-top:12px;background:#2f6df6;border-radius:10px;color:#fff;'
                'padding:13px;font-size:15px">开始转换</a></div>'
            )
        else:
            trans_card = (
                '<div style="background:#151a22;border:1px dashed #2f3a4d;border-radius:14px;'
                'padding:18px;margin-top:12px">'
                '<div style="font-weight:600;font-size:15px;margin-bottom:6px;color:#98a0ae">'
                "③ 在浏览器里直接看 · 需要 ffmpeg</div>"
                '<div style="color:#6f7889;font-size:13px;line-height:1.75">'
                "装上 ffmpeg 后这里会多一个按钮，由电脑实时转码。在 PowerShell 里执行 "
                '<code style="background:#0e131b;padding:2px 6px;border-radius:5px">'
                "winget install Gyan.FFmpeg</code>，然后重启本程序。</div></div>"
            )
        explain = (
            '<div style="padding:14px 2px 0">'
            '<div style="background:#151a22;border:1px solid #232a38;border-radius:14px;'
            'padding:18px;margin-bottom:12px">'
            '<div style="font-weight:600;font-size:15px;margin-bottom:6px">① 交给播放器串流 · 推荐</div>'
            '<div style="color:#98a0ae;font-size:13.5px;line-height:1.75">'
            '不占手机空间，边下边播，<b>拖进度条正常</b>，画质无损。手机装 <b>VLC</b>（免费），'
            '点下面的一键按钮，会下载一个播放列表，点它选 VLC 打开即可。</div>'
            f'<a href="/open.m3u?p={quote(p)}" style="display:block;text-align:center;'
            'margin-top:12px;background:#2f6df6;border-radius:10px;color:#fff;'
            'padding:13px;font-size:15px">用播放器打开（一键）</a>'
            f'<input id="d" readonly value="{html.escape(direct)}" onclick="this.select()" '
            'style="width:100%;margin-top:10px;background:#0e131b;border:1px solid #2a2f3a;'
            'border-radius:10px;padding:10px 12px;color:#8b95a8;font-size:11.5px">'
            '<button id="cp" onclick="copyDirect()" style="width:100%;margin-top:8px;'
            'background:#232833;border:0;border-radius:10px;color:#c9d1e0;padding:11px;font-size:13.5px">'
            "复制直链</button></div>"
            '<div style="background:#151a22;border:1px solid #232a38;border-radius:14px;padding:18px">'
            '<div style="font-weight:600;font-size:15px;margin-bottom:6px">② 下载到手机本地</div>'
            '<div style="color:#98a0ae;font-size:13.5px;line-height:1.75">'
            f'存进手机后由系统相册或播放器硬解，最稳。代价是占 {size} 空间，'
            "WiFi 传输要几分钟，看完还得自己删。</div>"
            f'<a href="{download}" style="display:block;text-align:center;margin-top:12px;'
            'background:#232833;border:1px solid #333c4d;border-radius:10px;color:#e9ecf1;'
            f'padding:13px;font-size:15px">下载到手机（{size}）</a></div>'
            + trans_card +
            "</div>"
            "<script>function copyDirect(){var i=document.getElementById('d');i.select();"
            "i.setSelectionRange(0,99999);var done=false;"
            "if(navigator.clipboard){navigator.clipboard.writeText(i.value);done=true;}"
            "else{try{done=document.execCommand('copy');}catch(e){}}"
            "var b=document.getElementById('cp');"
            "if(done){b.textContent='已复制，去 VLC 粘贴';b.style.background='#1f7a45';}}</script>"
        )

    body = (
        f'<header><h1>{html.escape(name)}</h1>'
        f'<div class="crumb">{html.escape(ext[1:].upper())} · {size} · '
        f'<a href="{back}">返回</a> · <a href="{download}">下载</a></div></header>'
        f'<div style="padding:12px 10px">{player}</div>'
        f'<div style="padding:0 10px 40px">{explain}</div>'
    )
    return page(name, body)


def render_convert(full, p, maxh):
    out = cache_path(full, maxh)
    job = convert_status(out)
    if job is None:
        job = start_convert(full, maxh)
    info = probe_media(full)
    back = "/play?p=" + quote(p)

    if job["state"] == "done":
        return page("准备完成", (
            '<meta http-equiv="refresh" content="0;url=/converted?p=' + quote(p) +
            ('&h=%d' % maxh if maxh else '') + '">'
            '<div class="empty">准备完成，正在打开…</div>'))

    if job["state"] == "error":
        body = (
            '<header><h1>转换失败</h1><div class="crumb">'
            f'<a href="{back}">返回</a></div></header>'
            '<div style="padding:16px">'
            '<div style="color:#ff8f8f;font-size:14px;white-space:pre-wrap;'
            'background:#1a1214;border:1px solid #43242a;border-radius:12px;padding:14px">'
            f'{html.escape(job["err"])}</div>'
            f'<form method="get" action="/convert" style="margin-top:14px">'
            f'<input type="hidden" name="p" value="{html.escape(p)}">'
            '<button style="background:#2f6df6;border:0;border-radius:10px;color:#fff;'
            'padding:12px 18px;font-size:15px">重试</button></form></div>'
        )
        return page("转换失败", body)

    pct = job["pct"]
    note = ("这个文件是 H.264，只需要换容器，几秒钟就好。"
            if info["vcodec"] == "h264" else
            "需要重新编码，时间取决于片长和显卡。")
    body = (
        '<meta http-equiv="refresh" content="2">'
        '<header><h1>电脑正在准备</h1>'
        f'<div class="crumb"><a href="{back}">返回</a></div></header>'
        '<div style="padding:18px 16px">'
        '<div style="height:10px;background:#1a1f29;border-radius:6px;overflow:hidden">'
        f'<div style="height:100%;width:{pct:.1f}%;background:#2f6df6;transition:width .4s"></div>'
        "</div>"
        f'<div style="margin-top:12px;font-size:15px">{pct:.0f}%'
        f'{" · " + job["speed"] if job["speed"] else ""}'
        f'{" · 还剩约 " + job["eta"] if job["eta"] else ""}</div>'
        f'<div style="color:#8b93a1;font-size:13px;margin-top:8px">{html.escape(note)}'
        f'{" · " + job["label"] if job["label"] else ""}</div>'
        '<div style="color:#5f6673;font-size:12px;margin-top:18px;line-height:1.8">'
        "转好的文件存在电脑上，手机不占空间。完成后可以像本地文件一样随意拖动进度条。<br>"
        "这页每 2 秒自动刷新。</div></div>"
    )
    return page("准备中", body)


def render_converted(p, name, maxh):
    src = "/converted/stream?p=" + quote(p) + (f"&h={maxh}" if maxh else "")
    return page(name, (
        '<div style="padding:10px 10px 8px">'
        f'<video class="plyr" controls autoplay playsinline preload="metadata" '
        f'src="{src}"></video></div>'
        '<div style="padding:0 16px 30px;color:#8b93a1;font-size:12.5px;line-height:1.8">'
        "这是电脑转好的版本，缓存在电脑上，可以随意拖动。"
        f'<br><a href="/play?p={quote(p)}" style="color:#7aa2ff">返回其他播放方式</a></div>'
    ))


def render_photo(p, names, idx, back):
    n = len(names)
    name = names[idx]
    src = "/stream?p=" + quote(p)
    if n > 1:
        dirp = p.rsplit("/", 1)[0]
        prev_href = "/photo?p=" + quote(f"{dirp}/{names[(idx - 1) % n]}")
        next_href = "/photo?p=" + quote(f"{dirp}/{names[(idx + 1) % n]}")
        hidden = ""
    else:
        prev_href = next_href = "/photo?p=" + quote(p)
        hidden = ' style="visibility:hidden"'
    return (PHOTO_PAGE % {
        "title": html.escape(name),
        "src": html.escape(src),
        "fname": html.escape(name),
        "back": html.escape(back),
        "name": html.escape(name),
        "pos": f"{idx + 1} / {n}",
        "prev": f'<a href="{prev_href}"{hidden}>‹</a>',
        "next": f'<a href="{next_href}"{hidden}>›</a>',
        "prev_js": json.dumps(prev_href),
        "next_js": json.dumps(next_href),
    }).encode("utf-8")


def render_pdf(p, page, total, back):
    src = "/stream?p=" + quote(p)
    if not find_poppler("pdftoppm.exe") or total <= 0:
        body = (
            '<div style="padding:12px 10px">'
            f'<iframe src="{src}" style="width:100%;height:76vh;border:0;border-radius:12px;'
            'background:#fff"></iframe>'
            '<div style="color:#8b93a1;font-size:12.5px;margin-top:10px;line-height:1.8">'
            "浏览器直接打开 PDF。安卓上如果出现空白页，请用下载按钮，"
            "在文件管理器里点开。<br>"
            f'<a href="/download?p={quote(p)}" style="color:#7aa2ff">下载 PDF</a> · '
            f'<a href="{back}" style="color:#7aa2ff">返回</a></div></div>'
        )
        return page("PDF", body)

    page = max(1, min(page, total))
    prev_p = page - 1 if page > 1 else total
    next_p = page + 1 if page < total else 1
    prev_href = f"/pdf?p={quote(p)}&n={prev_p}"
    next_href = f"/pdf?p={quote(p)}&n={next_p}"
    first = "/pdfpage?p=" + quote(p) + "&n=" + str(page) + "&w=1400"
    nxt = "/pdfpage?p=" + quote(p) + "&n=" + str(next_p) + "&w=1400"
    name = os.path.basename(p)
    return (PDF_PAGE % {
        "title": html.escape(name),
        "src": html.escape(first),
        "back": html.escape(back),
        "dl": "/download?p=" + quote(p),
        "p": html.escape(p, quote=True),
        "page": page,
        "total": total,
        "pos": f"{page} / {total}",
        "prev": f'<a href="{prev_href}">‹</a>',
        "next": f'<a href="{next_href}">›</a>',
        "prev_js": json.dumps(prev_href),
        "next_js": json.dumps(next_href),
        "prefetch": json.dumps(nxt),
    }).encode("utf-8")


def render_search(q, roots):
    q = (q or "").strip()
    hits = []
    for i, base in enumerate(roots):
        if os.path.isfile(base):
            if not q or q.lower() in os.path.basename(base).lower():
                hits.append((os.path.basename(base), str(i), os.path.getsize(base)))
            continue
        for dirpath, dirnames, filenames in os.walk(base, onerror=lambda e: None):
            dirnames[:] = [d for d in dirnames if not d.startswith("$")]
            for fn in filenames:
                ext = os.path.splitext(fn)[1].lower()
                if ext not in VIDEO_EXT and ext not in IMAGE_EXT and ext not in PDF_EXT:
                    continue
                if q and q.lower() not in fn.lower():
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, base).replace("\\", "/")
                try:
                    size = os.path.getsize(full)
                except OSError:
                    continue
                hits.append((fn, f"{i}/{rel}", size))
                if len(hits) >= 400:
                    break
            if len(hits) >= 400:
                break

    hits.sort(key=lambda x: x[2], reverse=True)
    rows = []
    for name, p, size in hits[:300]:
        ext = os.path.splitext(name)[1].lower()
        is_pic = ext in IMAGE_EXT
        is_pdf = ext in PDF_EXT
        kind = "photo" if is_pic else ("pdf" if is_pdf else "play")
        icon = "🖼" if is_pic else ("📖" if is_pdf else "▶")
        rows.append(
            f'<a class="row" href="/{kind}?p={quote(p)}">'
            f'<div class="ico">{icon}</div>'
            f'<div class="nm">{html.escape(os.path.splitext(name)[0])}'
            f'<div class="meta">{human(size)}</div></div>{badge_for(ext)}</a>'
        )
    if not rows:
        rows.append(f'<div class="empty">没找到“{html.escape(q)}”。</div>')

    body = (
        f'<header><h1>搜索：{html.escape(q)}</h1>'
        f'<div class="crumb">共 {len(hits)} 个 · <a href="/">回首页</a></div>'
        '<form class="search" action="/search" method="get">'
        f'<input name="q" value="{html.escape(q)}" autocomplete="off"><button>搜</button></form>'
        "</header>"
        f'<div class="list">{"".join(rows)}</div>'
    )
    return page("搜索", body)


def render_login(err=""):
    warn = (f'<div style="color:#ff8f8f;font-size:14px;margin-bottom:12px">{html.escape(err)}</div>'
            if err else "")
    body = (
        '<div style="max-width:380px;margin:22vh auto 0;padding:0 22px">'
        '<div style="font-size:22px;font-weight:650;margin-bottom:6px">私密视频库</div>'
        '<div style="color:#8b93a1;font-size:14px;margin-bottom:22px">输入密码后本机浏览器会记住 30 天</div>'
        f"{warn}"
        '<form method="post" action="/login">'
        '<input name="k" type="password" autofocus placeholder="访问密码" '
        'style="width:100%;background:#191d24;border:1px solid #2a2f3a;border-radius:12px;'
        'padding:14px 15px;color:#e9ecf1;font-size:17px;outline:none">'
        '<button style="width:100%;margin-top:12px;background:#2f6df6;border:0;border-radius:12px;'
        'color:#fff;padding:14px;font-size:16px">进入</button>'
        "</form></div>"
    )
    return page("需要密码", body)
