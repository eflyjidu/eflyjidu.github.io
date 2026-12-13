#!/usr/bin/env python3
"""選卷首頁與網站分開（聖經 D-099；共用/上線管理規範 v1.1）。

先執行：python3 tools/build_web.py --book matthew、--book acts，再 python3 tools/build_home.py
檢查：
1. web/index.html：依 tools/site.json 的 home 依序列出各卷，連到各卷資料夾，圖示存在；
   有 noindex；不是 App（沒有 manifest、不註冊 Service Worker）。
2. 網站分開：要部署的檔案（web/index.html 與各卷資料夾）與 repo 的說明檔、模板、工具中，
   不出現另一個網站或舊帳號的字樣（eflychan、mikechou、MikeChou、zen-koan、無門關、公案）；
   GoatCounter 只用本站站名。
3. 瀏覽器（攔截正式網址，改由本機 web/ 提供；gc.zgo.at/count.js 換成假計數器）：
   320／390／768／1200 寬不溢出、無 JS 錯誤；只在正式網址載入本站 GoatCounter；
   點各卷卡片進入該卷；本機檔案不載入統計。截圖存 tests/out/site_*.png。

用法：python3 tests/t_site.py（無參數）
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
SITE = json.loads((ROOT / "tools/site.json").read_text(encoding="utf-8"))
ORIGIN = "https://" + SITE["host"]
OUT = ROOT / "tests/out"
OUT.mkdir(parents=True, exist_ok=True)
fails = []


def check(cond, msg):
    print(("通過 " if cond else "失敗 ") + msg)
    if not cond:
        fails.append(msg)


books = []
for key in SITE["home"]:
    cfg = json.loads((ROOT / "books" / key / "book.json").read_text(encoding="utf-8"))
    rel = (ROOT / cfg["out_dir"]).relative_to(WEB).as_posix()
    books.append((key, rel, cfg["name"]))

# 1. 首頁內容
home = (WEB / "index.html").read_text(encoding="utf-8")
hrefs = re.findall(r'<a class="book" href="([^"]+)" data-book="([^"]+)"', home)
check([k for _, k in hrefs] == [k for k, _, _ in books], f"首頁依序列出 {SITE['home']}（實際 {[k for _, k in hrefs]}）")
check([h for h, _ in hrefs] == [r + "/" for _, r, _ in books], f"各卷連到自己的資料夾 {[h for h, _ in hrefs]}")
check(all(r not in ("", ".") for _, r, _ in books), "沒有任何一卷放在網站根目錄（根目錄是選卷首頁）")
check(all((WEB / r / "icons/icon-192.png").is_file() and (WEB / r / "index.html").is_file() for _, r, _ in books), "各卷網頁與圖示存在")
check('name="robots" content="noindex, nofollow"' in home, "首頁有 noindex（試玩期，D-023）")
check('rel="manifest"' not in home and "serviceWorker" not in home, "首頁不是 App：沒有 manifest、不註冊 Service Worker")
check(all(n in home for _, _, n in books), "首頁顯示各卷名稱")

# 2. 網站分開
BAD = ["eflychan", "mikechou", "MikeChou", "zen-koan", "無門關", "公案"]
deploy = [WEB / "index.html"] + [p for _, r, _ in books for p in sorted((WEB / r).rglob("*")) if p.is_file() and p.suffix in (".html", ".js", ".webmanifest")]
hit = [(p.relative_to(ROOT).as_posix(), w) for p in deploy for w in BAD if w in p.read_text(encoding="utf-8")]
check(not hit, f"要部署的檔案不含另一網站或舊帳號字樣（{len(deploy)} 個檔；發現：{hit}）")
tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "README.md", "LICENSE", "tools", "web", "tests/README.md"],
                         capture_output=True, text=True).stdout.split()
tracked += [str(p.relative_to(ROOT)) for p in (WEB / "index.html", WEB / "home.template.html", ROOT / "tools/site.json",
                                                   ROOT / "tools/build_home.py") if p.exists()]
src_hit = sorted({(f, w) for f in set(tracked) if (ROOT / f).is_file() and (ROOT / f).suffix in (".md", ".py", ".json", ".html", ".js", "")
                  for w in BAD if w in (ROOT / f).read_text(encoding="utf-8", errors="ignore")})
check(not src_hit, f"README、LICENSE、tools/、web/ 不含另一網站或舊帳號字樣（發現：{src_hit}）")
gcs = set(re.findall(r"https://([a-z0-9-]+)\.goatcounter\.com", "".join(p.read_text(encoding="utf-8") for p in deploy)))
check(gcs == {SITE["goatcounter"]}, f"GoatCounter 只用本站站名 {SITE['goatcounter']}（實際 {gcs}）")

# 3. 瀏覽器
STUB = "window.goatcounter = { count: function(o){ (window.__ev = window.__ev || []).push(o.path); } };"
TYPES = {".html": "text/html", ".js": "text/javascript", ".webmanifest": "application/manifest+json", ".png": "image/png"}


def serve(route):
    url = route.request.url.split("#")[0].split("?")[0]
    rel = url[len(ORIGIN) + 1:] if url.startswith(ORIGIN + "/") else ""
    f = WEB / rel
    if not rel or rel.endswith("/"):
        f = WEB / rel / "index.html"
    if f.is_file():
        route.fulfill(status=200, body=f.read_bytes(), headers={"content-type": TYPES.get(f.suffix, "application/octet-stream")})
    else:
        route.fulfill(status=404, body="")


with sync_playwright() as p:
    br = p.chromium.launch()
    # 本機檔案：不載入統計
    ctx = br.new_context()
    pg = ctx.new_page()
    reqs = []
    pg.on("request", lambda r: reqs.append(r.url) if "zgo.at" in r.url or "goatcounter" in r.url else None)
    pg.goto((WEB / "index.html").as_uri())
    pg.wait_for_timeout(300)
    check(pg.locator("script[data-goatcounter]").count() == 0 and not reqs, "本機檔案：首頁不載入 GoatCounter")
    ctx.close()

    for w in (320, 390, 768, 1200):
        ctx = br.new_context(viewport={"width": w, "height": 800}, service_workers="block")
        ctx.route(ORIGIN + "/**", serve)
        ctx.route("https://gc.zgo.at/count.js", lambda r: r.fulfill(status=200, body=STUB, headers={"content-type": "text/javascript"}))
        ctx.route("https://cdn.jsdelivr.net/**", lambda r: r.fulfill(status=200, body="", headers={"content-type": "text/css"}))
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(ORIGIN + "/")
        pg.wait_for_function("!!window.goatcounter", timeout=5000)
        sc = pg.locator("script[data-goatcounter]")
        check(sc.count() == 1 and sc.get_attribute("data-goatcounter") == f"https://{SITE['goatcounter']}.goatcounter.com/count",
              f"{w}px 正式網址：首頁載入 GoatCounter，站名 {SITE['goatcounter']}")
        sw = pg.evaluate("document.documentElement.scrollWidth")
        check(sw <= w, f"{w}px 首頁不溢出（scrollWidth {sw}）")
        imgs = pg.evaluate("[...document.images].every(i => i.complete && i.naturalWidth > 0)")
        check(imgs, f"{w}px 各卷圖示都載入")
        pg.screenshot(path=str(OUT / f"site_home_{w}.png"), full_page=True)
        if w == 390:
            for key, rel, name in books:
                pg.goto(ORIGIN + "/")
                pg.click(f'a.book[data-book="{key}"]')
                pg.wait_for_load_state()
                check(pg.url == f"{ORIGIN}/{rel}/" and pg.title().startswith(name), f"點「{name}」進入 {pg.url}")
        check(not errs, f"{w}px 無 JS 錯誤 {errs[:2]}")
        ctx.close()
    br.close()

print("全部通過" if not fails else f"失敗 {len(fails)} 項")
sys.exit(1 if fails else 0)
