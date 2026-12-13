"""產生選卷首頁 web/index.html（聖經 D-099；共用/上線管理規範 v1.1）。

依 tools/site.json 的 home（書卷代碼，依序）列出各卷；每卷的連結為其輸出資料夾（book.json out_dir），
名稱與說明取自該卷的 manifest.webmanifest，圖示用該卷的 icons/icon-192.png。
本頁只列本站的聖經軟體，不連到其他網站；不是 App（不放 manifest、不註冊 Service Worker）。
先執行各卷的 build_web.py，再執行本程式。
用法：python3 tools/build_home.py
"""
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from books import ROOT, Book, site  # noqa: E402

SITE = site()
WEB = ROOT / "web"
cards = []
first_icon = None
for key in SITE["home"]:
    b = Book(key)
    rel = b.out_dir.relative_to(WEB).as_posix()
    if rel in ("", "."):
        sys.exit(f"{key} 的輸出位置是網站根目錄；根目錄保留給選卷首頁（D-099）")
    man_p = b.out_dir / "manifest.webmanifest"
    icon = b.out_dir / "icons" / "icon-192.png"
    if not (b.out_dir / "index.html").exists() or not man_p.exists() or not icon.exists():
        sys.exit(f"{key} 尚未產生網頁，請先執行 python3 tools/build_web.py --book {key}")
    man = json.load(open(man_p, encoding="utf-8"))
    has_en = bool(b.cfg.get("name_en")) and b.has_en()
    tag = '\n        <span class="tag">中文／English</span>' if has_en else ""
    icon_rel = f"{rel}/icons/icon-192.png"
    first_icon = first_icon or icon_rel
    cards.append(f"""    <a class="book" href="{rel}/" data-book="{key}">
      <img src="{icon_rel}" alt="" width="64" height="64">
      <div>
        <div class="name">{html.escape(man["name"])}</div>
        <div class="desc">{html.escape(man.get("description", ""))}</div>{tag}
      </div>
      <span class="go" aria-hidden="true">›</span>
    </a>""")

tpl = (WEB / "home.template.html").read_text(encoding="utf-8")
out = (tpl.replace("%%CARDS%%", "\n".join(cards))
          .replace("%%ICON%%", first_icon)
          .replace("%%HOST%%", SITE["host"])
          .replace("%%GCSITE%%", SITE["goatcounter"]))
if "%%" in out:
    sys.exit("首頁模板有未代入的佔位符")
(WEB / "index.html").write_text(out, encoding="utf-8")
print(f"web/index.html（選卷首頁）：{len(cards)} 卷：{'、'.join(SITE['home'])}")
