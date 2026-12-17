"""HTML 页面模板与内联 CSS。"""

PAGE_HEAD = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0e1014">
<title>{title}</title><style>
:root{{color-scheme:dark}}
*{{box-sizing:border-box;-webkit-tap-highlight-color:transparent}}
body{{margin:0;background:#0e1014;color:#e9ecf1;
font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}}
header{{position:sticky;top:0;background:rgba(14,16,20,.93);backdrop-filter:blur(12px);
padding:14px 16px;border-bottom:1px solid #22262e;z-index:5}}
h1{{font-size:17px;margin:0;font-weight:600}}
.crumb{{font-size:13px;color:#8b93a1;margin-top:6px;word-break:break-all}}
a{{color:inherit;text-decoration:none}}
.list{{padding:8px 10px 30px}}
.row{{display:flex;align-items:center;gap:12px;padding:13px 12px;border-radius:12px;
border-bottom:1px solid #1a1e25}}
.row:active{{background:#1b1f27}}
.ico{{width:34px;height:34px;flex:0 0 34px;border-radius:9px;background:#232833;
display:flex;align-items:center;justify-content:center;font-size:15px}}
.nm{{flex:1;min-width:0;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.meta{{font-size:12px;color:#79808d;margin-top:2px;white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}}
.badge{{font-size:11px;padding:2px 7px;border-radius:20px;background:#2a3a2f;color:#7bd88f;white-space:nowrap}}
.badge.warn{{background:#3a3122;color:#e0b070}}
.search{{display:flex;gap:8px;margin-top:10px}}
.search input{{flex:1;background:#191d24;border:1px solid #2a2f3a;border-radius:10px;
padding:11px 13px;color:#e9ecf1;font-size:15px;outline:none}}
.search button{{background:#2f6df6;border:0;border-radius:10px;color:#fff;padding:0 16px;font-size:15px}}
.empty{{padding:40px 20px;text-align:center;color:#79808d}}
footer{{padding:20px 16px 36px;color:#5f6673;font-size:12px;text-align:center;line-height:1.9}}
.sect{{margin:24px 8px 10px;font-size:12.5px;color:#8b93a1;letter-spacing:.5px}}
.gal{{display:grid;grid-template-columns:repeat(auto-fill,minmax(102px,1fr));gap:6px;padding:0 4px}}
.cell{{position:relative;aspect-ratio:1;border-radius:9px;overflow:hidden;background:#1a1f29;display:block}}
.cell img{{width:100%;height:100%;object-fit:cover;display:block}}
.cell:active{{opacity:.75}}
.cell span{{position:absolute;left:0;right:0;bottom:0;padding:14px 6px 4px;font-size:10px;
color:#dfe5ef;background:linear-gradient(transparent,rgba(0,0,0,.72));overflow:hidden;
text-overflow:ellipsis;white-space:nowrap}}
video.plyr{{display:block;width:100%;background:#000;max-height:70vh}}
@media (orientation:landscape) and (max-height:600px){{
  video.plyr{{max-height:calc(100dvh - 72px)}}
}}
</style></head><body>"""


PHOTO_PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#000000"><title>%(title)s</title><style>
html,body{margin:0;height:100%%;background:#000;overflow:hidden}
img.pic{position:absolute;inset:0;width:100%%;height:100%%;object-fit:contain}
.top{position:fixed;top:0;left:0;right:0;display:flex;justify-content:space-between;gap:12px;
padding:14px 18px;background:linear-gradient(rgba(0,0,0,.72),transparent);z-index:5;
font:14px/1.4 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#fff}
.top a{color:#fff;text-decoration:none;opacity:.92}
.nav{position:fixed;bottom:0;left:0;right:0;display:flex;justify-content:space-between;
align-items:center;padding:14px 18px 26px;background:linear-gradient(transparent,rgba(0,0,0,.8));z-index:5}
.nav a{width:54px;height:54px;border-radius:50%%;background:rgba(255,255,255,.15);
display:grid;place-items:center;color:#fff;font-size:26px;text-decoration:none;flex:0 0 54px}
.nav a:active{background:rgba(255,255,255,.32)}
.cnt{color:#b9c2d0;font:12px/1.5 -apple-system,"PingFang SC",sans-serif;text-align:center;
max-width:58vw;overflow:hidden}
.cnt b{display:block;color:#fff;font-size:13px;font-weight:600;
overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
</style></head><body>
<img class="pic" src="%(src)s" alt="">
<div class="top"><a href="%(back)s">‹ 返回</a><a href="%(src)s" download="%(fname)s">下载</a></div>
<div class="nav">%(prev)s<div class="cnt"><b>%(name)s</b>%(pos)s</div>%(next)s</div>
<script>
var P=%(prev_js)s,N=%(next_js)s,x0=null;
document.addEventListener('touchstart',function(e){x0=e.touches[0].clientX;},{passive:true});
document.addEventListener('touchend',function(e){
  if(x0===null)return;var dx=e.changedTouches[0].clientX-x0;x0=null;
  if(Math.abs(dx)>60){location.href=dx<0?N:P;}});
document.addEventListener('keydown',function(e){
  if(e.key==='ArrowLeft')location.href=P;if(e.key==='ArrowRight')location.href=N;});
</script></body></html>"""


PDF_PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0b0d12"><title>%(title)s</title><style>
html,body{margin:0;height:100%%;background:#0b0d12;overflow:hidden}
img.pg{position:absolute;inset:0;width:100%%;height:100%%;object-fit:contain;background:#0b0d12}
.top{position:fixed;top:0;left:0;right:0;display:flex;justify-content:space-between;
align-items:center;gap:10px;padding:12px 16px;background:linear-gradient(rgba(0,0,0,.78),transparent);
z-index:5;font:13.5px/1.4 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;color:#fff}
.top a{color:#fff;text-decoration:none;opacity:.92}
.top b{font-weight:600}
.nav{position:fixed;bottom:0;left:0;right:0;display:flex;justify-content:space-between;
align-items:center;gap:10px;padding:12px 14px 22px;
background:linear-gradient(transparent,rgba(0,0,0,.82));z-index:5}
.nav a{width:52px;height:52px;border-radius:50%%;background:rgba(255,255,255,.15);
display:grid;place-items:center;color:#fff;font-size:24px;text-decoration:none;flex:0 0 52px}
.nav a:active{background:rgba(255,255,255,.32)}
.jump{display:flex;gap:6px;align-items:center}
.jump input{width:62px;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.2);
border-radius:9px;padding:9px;color:#fff;font-size:14px;text-align:center}
.jump button{background:rgba(255,255,255,.16);border:0;border-radius:9px;color:#fff;
padding:9px 12px;font-size:13.5px}
</style></head><body>
<img class="pg" src="%(src)s" alt="">
<div class="top"><a href="%(back)s">‹ 返回</a>
<div><b>%(page)d</b> / %(total)d</div>
<a href="%(dl)s">下载</a></div>
<div class="nav">%(prev)s
<form class="jump" method="get" action="/pdf">
<input type="hidden" name="p" value="%(p)s">
<input name="n" type="number" min="1" max="%(total)d" value="%(page)d" inputmode="numeric">
<button>跳转</button></form>
%(next)s</div>
<script>
var P=%(prev_js)s,N=%(next_js)s,x0=null;
document.addEventListener('touchstart',function(e){x0=e.touches[0].clientX;},{passive:true});
document.addEventListener('touchend',function(e){
  if(x0===null)return;var dx=e.changedTouches[0].clientX-x0;x0=null;
  if(Math.abs(dx)>60){location.href=dx<0?N:P;}});
document.addEventListener('keydown',function(e){
  if(e.key==='ArrowLeft')location.href=P;if(e.key==='ArrowRight')location.href=N;});
try{var im=new Image();im.src=%(prefetch)s;}catch(e){}
</script></body></html>"""
