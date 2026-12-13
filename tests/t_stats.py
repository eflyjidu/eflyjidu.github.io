#!/usr/bin/env python3
"""瀏覽器測試：匿名使用統計（GoatCounter）、意見回饋與授權說明（共用/上線管理規範 v1.1 第 6～8 節），兩卷都測。

- repo 有 LICENSE（程式 MIT、經文公版與來源、說明文字 CC BY 4.0、音樂、字型）
- 本機檔案（file://）：STATS_ON 為 false、track() 不送出、未載入 GoatCounter、無對外請求；關於頁內容
- 正式網址（tools/site.json 的 host，D-099；以 Playwright 攔截，改由本機 web/ 提供；gc.zgo.at/count.js 換成假計數器；
  service_workers="block"）：載入正確站名；個人三種遊戲、錯題本、帶領者兩種玩法的開始／完成與背景音樂各送出
  一次正確事件；中途放棄不算完成；事件名稱皆有該卷前綴；無 JS 錯誤；未對外送出

用法：python3 tests/t_stats.py（無參數；需先執行 tools/build_web.py --book matthew 與 --book acts）
"""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
SITE = json.loads((ROOT / "tools/site.json").read_text(encoding="utf-8"))
ORIGIN = "https://" + SITE["host"]
BOOKS = []
for key in ("matthew", "acts"):
    cfg = json.loads((ROOT / "books" / key / "book.json").read_text(encoding="utf-8"))
    out = ROOT / cfg["out_dir"]
    rel = out.relative_to(WEB).as_posix()
    BOOKS.append({"key": key, "name": cfg["name"], "pfx": cfg["prefix"], "gc": cfg.get("stats_code", ""),
                  "feedback": cfg.get("feedback_url", ""), "out": out,
                  "url": ORIGIN + "/" + ("" if rel == "." else rel + "/")})
results, fails = [], []


def ok(cond, msg):
    results.append(msg)
    if not cond:
        fails.append(msg)


STUB = "window.goatcounter = { count: function(o){ (window.__ev = window.__ev || []).push(o.path + (o.event ? '' : '#pv')); } };"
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


def play_locate(page):
    """作答到結果頁：每題點第一個可點的章，再按下一題。"""
    for _ in range(40):
        if page.locator("#again").count() or page.locator(".score").count():
            return
        page.locator("#s .cell:not(:disabled)").first.click()
        page.click("#nx")


def play_order(page):
    for _ in range(40):
        if page.locator(".score").count():
            return
        page.click("#ck")      # 檢查順序
        page.click("#ck")      # 下一組／看結果


def smallest(page, game):
    """回傳題目最少（但 > 0）的範圍按鈕，讓測試快一點。"""
    best, n = None, 10 ** 9
    for b in page.locator(".level:not(:disabled)").all():
        r = b.inner_text()
        import re
        m = re.search(r"(\d+) [題組]", r)
        if m and int(m.group(1)) < n:
            best, n = b.get_attribute("data-sc"), int(m.group(1))
    return best


# ---- LICENSE ----
lic = (ROOT / "LICENSE").read_text(encoding="utf-8") if (ROOT / "LICENSE").is_file() else ""
ok("MIT License" in lic and f"Copyright (c) 2026 {SITE['host'].split('.')[0]}" in lic, "repo 有 LICENSE（程式 MIT）")
ok(all(k in lic for k in ("ChiUn", "Public Domain", "59b18c5af5845728c275d5b7178ad0d024172b1f", "Copyright (c) 2024 Scrollmapper")),
   "LICENSE：經文來源、公版、固定 commit、scrollmapper MIT 聲明")
ok(all(k in lic for k in ("CC BY 4.0", "NEW BRITAIN", "Open Font License")), "LICENSE：說明文字 CC BY 4.0、音樂、字型")
ok("## 授權" in (ROOT / "README.md").read_text(encoding="utf-8"), "README 有「授權」一節")

with sync_playwright() as p:
    br = p.chromium.launch()
    for B in BOOKS:
        tag = B["name"]
        ok(B["gc"] in ("mt", "acts") and B["gc"] == {"matthew": "mt", "acts": "acts"}[B["key"]], f"{tag}：統計代號 {B['gc']!r} 符合共用規範")
        ok(B["feedback"].startswith("https://forms.gle/"), f"{tag}：book.json 有意見回饋表單 forms.gle 連結（{B['feedback'] or '空白'}）")

        # ---- 本機檔案：不載入統計；關於頁 ----
        ctx = br.new_context(viewport={"width": 390, "height": 844})
        page = ctx.new_page()
        hits, errs = [], []
        page.on("request", lambda r: hits.append(r.url) if "goatcounter" in r.url or "zgo.at" in r.url else None)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto((B["out"] / "index.html").as_uri())
        ok(page.evaluate("STATS_ON") is False, f"{tag} 本機檔案：STATS_ON 為 false")
        page.evaluate(STUB)
        page.click(".game[data-g='locate']"); page.locator(".level:not(:disabled)").first.click()
        ok(page.evaluate("window.__ev") is None, f"{tag} 本機檔案：track() 不送出")
        ok(page.locator("script[data-goatcounter]").count() == 0 and not hits, f"{tag} 本機檔案：未載入 GoatCounter、無對外請求")
        page.goto((B["out"] / "index.html").as_uri())
        page.click("#about-link")
        txt = page.inner_text("#app")
        a = page.locator("#a-feedback")
        ok(a.count() == 1 and B["feedback"] and a.get_attribute("href") == B["feedback"] and a.get_attribute("target") == "_blank"
           and "noopener" in (a.get_attribute("rel") or ""), f"{tag} 關於頁：意見回饋連結正確（新分頁開啟）")
        ok(all(k in txt for k in ("意見回饋", "GoatCounter", "不使用 cookie", "MIT", "github.com/" + SITE["repo"],
                                  "ChiUn", "公版", "CC BY 4.0", "NEW BRITAIN", "Open Font License")),
           f"{tag} 關於頁：意見回饋、使用統計、MIT、經文來源、說明文字、音樂、字型")
        page.click("#bk")
        ok(page.locator("#mastery").count() == 1, f"{tag} 關於頁「返回」回到首頁")
        page.click(".modes button[data-mode='leader']"); page.click("#about-link"); page.click("#bk")
        ok(page.locator("#go").count() == 1, f"{tag} 帶領者設定頁有關於連結，返回回到設定頁")
        ok(not errs, f"{tag} 本機檔案：無 JS 錯誤" + (f"：{errs[:2]}" if errs else ""))
        ctx.close()

        # ---- 正式網址（攔截）：載入統計並送出事件 ----
        ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
        outside = []
        ctx.route(ORIGIN + "/**", serve)
        ctx.route("https://gc.zgo.at/count.js", lambda r: r.fulfill(status=200, body=STUB, headers={"content-type": "text/javascript"}))
        ctx.route("**/*goatcounter.com/**", lambda r: (outside.append(r.request.url), r.abort()))
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(B["url"])
        page.wait_for_function("!!(window.goatcounter && window.goatcounter.count)", timeout=5000)
        ok(page.evaluate("STATS_ON") is True, f"{tag} 正式網址：STATS_ON 為 true")
        ok(page.evaluate("document.title").startswith(B["name"]) or B["name"] in page.inner_text("#home"), f"{tag} 正式網址：載入的是本卷網頁")
        sc = page.locator("script[data-goatcounter]")
        ok(sc.count() == 1 and sc.get_attribute("data-goatcounter") == f"https://{SITE['goatcounter']}.goatcounter.com/count"
           and sc.get_attribute("src") == "https://gc.zgo.at/count.js", f"{tag} 正式網址：載入 GoatCounter，站名 {SITE['goatcounter']}")

        # 個人：經文定位（完整一局）、再玩一局後放棄、事件排序（完整一局）
        page.click(".game[data-g='locate']"); page.click(f".level[data-sc='{smallest(page, 'locate')}']")
        play_locate(page)
        page.click("#again")                                   # 再玩一局 → play/locate 第 2 次
        page.locator("#s .cell:not(:disabled)").first.click(); page.click("#nx")
        page.click("#q .quit button"); page.click("#q [data-y]")   # 放棄 → 不算完成
        page.click("#bk")
        page.click(".game[data-g='order']"); page.click(f".level[data-sc='{smallest(page, 'order')}']")
        play_order(page)
        page.click("#bk")
        # 錯題本：先放一題經文定位、一組事件排序
        page.evaluate(f"""(() => {{ const r = JSON.parse(localStorage.getItem('{B['pfx']}-ch-game') || '{{}}');
            r.wrong = [DATA.locate[0].id]; r.wrongOrder = [DATA.order[0].id]; localStorage.setItem('{B['pfx']}-ch-game', JSON.stringify(r)); }})()""")
        page.click(".game[data-g='wrong']"); page.click("[data-w='locate']"); play_locate(page); page.click("#bk")
        page.click("[data-w='order']"); play_order(page); page.click("#bk")
        page.click("#bk")
        # 背景音樂打開一次
        page.click("#setbtn"); page.click("#bgm"); page.keyboard.press("Escape")
        # 帶領者：兩種玩法各 1 題，直接公布答案
        for g in ("locate", "order"):
            page.click(".modes button[data-mode='leader']")
            page.select_option("#g", g); page.fill("#n", "1"); page.dispatch_event("#n", "change")
            page.click("#go"); page.click("#rvNow"); page.click("#nx")
        # 帶領者：開始後「結束這一輪」→ 不算完成
        page.click(".modes button[data-mode='leader']")
        page.select_option("#g", "locate"); page.fill("#n", "2"); page.dispatch_event("#n", "change")
        page.click("#go"); page.click("#q .quit button"); page.click("#q [data-y]")

        ev = page.evaluate("window.__ev || []")
        G = B["gc"]
        want = {"play/locate": 2, "finish/locate": 1, "play/order": 1, "finish/order": 1,
                "play/wrong-locate": 1, "finish/wrong-locate": 1, "play/wrong-order": 1, "finish/wrong-order": 1,
                "bgm/on": 1, "play/leader-locate": 2, "finish/leader-locate": 1, "play/leader-order": 1, "finish/leader-order": 1}
        got = {k: ev.count(f"{G}/{k}") for k in want}
        ok(got == want, f"{tag} 正式網址：各事件次數正確" + ("" if got == want else f"（{got}）"))
        ok(ev and all(e.startswith(G + "/") for e in ev), f"{tag} 正式網址：事件名稱皆有 {G}/ 前綴（{len(ev)} 筆）")
        ok(not outside, f"{tag} 正式網址：測試未對外送出")
        ok(not errs, f"{tag} 正式網址：無 JS 錯誤" + (f"：{errs[:2]}" if errs else ""))
        ctx.close()
    br.close()

print(f"t_stats: {len(results) - len(fails)}/{len(results)} 通過")
for f in fails:
    print("  失敗：", f)
sys.exit(1 if fails else 0)
