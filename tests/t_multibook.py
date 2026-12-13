"""多卷引擎測試（規格 v2.0 第 5、8 節）：用一卷臨時「測試卷」確認引擎不寫死馬太福音，且兩卷互不干擾。

測試卷 = 馬太福音第 1–9 章（經文仍由程式從 books/matthew/cuv.json 取出，D-011；只測中文，複製來的英文欄位先清除，需-004），
分 3 段、存檔前綴 zz、輸出到 web/zz/。測試結束後刪除 books/zz/ 與 web/zz/。

檢查：
1. 測試卷網頁：章節條 9 格、3 段、標題與書名為「測試卷」、不含「馬太福音」、存檔與快取用 zz 前綴。
2. 產生測試卷後，馬太福音 web/ 的檔案完全沒有改變。
3. 瀏覽器（本機伺服器，根目錄＝馬太福音、/zz/＝測試卷）：
   各自的 Service Worker 控制各自的頁面；兩卷本機紀錄鍵名不同；
   兩卷離線快取名稱不同；開過測試卷後，馬太福音的快取仍在。

用法：python3 tests/t_multibook.py
"""
import functools
import hashlib
import http.server
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ZB, ZW = ROOT / "books/zz", ROOT / "web/zz"
fails = []


def strip_en(kb):
    """清除從馬太福音複製來的英文欄位（*_en、names_en）與 tr_diff，測試卷只保留本測試自己加的英文（需-004、需-006）。"""
    kb.pop("names_en", None)
    for r in kb["records"]:
        for k in [k for k in r if k.endswith("_en") or k == "tr_diff"]:
            del r[k]
    return kb


def check(cond, msg):
    print(("通過 " if cond else "失敗 ") + msg)
    if not cond:
        fails.append(msg)


def digest(d):
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(d.rglob("*")) if p.is_file() and "zz" not in p.parts}


def make_test_book():
    mt = ROOT / "books/matthew"
    ZB.mkdir(parents=True, exist_ok=True)
    cuv = json.load(open(mt / "cuv.json", encoding="utf-8"))
    cuv["chapters"] = {c: v for c, v in cuv["chapters"].items() if int(c) <= 9}
    cuv["book"] = "測試卷"
    json.dump(cuv, open(ZB / "cuv.json", "w", encoding="utf-8"), ensure_ascii=False)
    kb = json.load(open(mt / "knowledge.json", encoding="utf-8"))
    kb["book"] = "測試卷"
    kb["records"] = [r for r in kb["records"] if r["ref"][0] <= 9 and r["type"] in ("event", "verse")]
    strip_en(kb)
    json.dump(kb, open(ZB / "knowledge.json", "w", encoding="utf-8"), ensure_ascii=False)
    shutil.copytree(mt / "pwa", ZB / "pwa", dirs_exist_ok=True)
    man = json.load(open(ZB / "pwa/manifest.webmanifest", encoding="utf-8"))
    man.update(name="測試卷・這是第幾章？", short_name="測試卷")
    json.dump(man, open(ZB / "pwa/manifest.webmanifest", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"key": "zz", "name": "測試卷", "chapters": 9,
               "sections": [[1, 2, "甲段"], [3, 4, "乙段"], [5, 9, "丙段"]],
               "prefix": "zz", "out_dir": "web/zz",
               "order": {"seed": 1, "full_groups": 2, "full_cards": 3,
                         "section_min_chapters": 3, "section_cards": 3}},
              open(ZB / "book.json", "w", encoding="utf-8"), ensure_ascii=False)


def run(*tool):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / tool[0]), "--book", "zz", *tool[1:]],
                       capture_output=True, text=True)
    print(f"  {tool[0]}：{r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-200:]}")
    return r.returncode


try:
    before = digest(ROOT / "web")
    make_test_book()
    check(run("verify.py") == 0, "測試卷 verify 通過")
    check(run("generate.py") == 0, "測試卷 generate 成功")
    check(run("audit_scripture.py") == 0, "測試卷 audit 通過")
    check(run("build_web.py") == 0, "測試卷 build_web 成功")
    html = (ZW / "index.html").read_text(encoding="utf-8")
    sw = (ZW / "sw.js").read_text(encoding="utf-8")
    shell = html.split("const DATA")[0] + html.split("const DATA")[1].split("\n", 1)[1]  # 去掉資料（借用的說明文字會提到馬太）
    check("const DATA" in html and "馬太福音" not in shell and "mt-ch-" not in html,
          "測試卷網頁（模板部分）不含「馬太福音」，也沒有 mt- 存檔名稱")
    check("<title>測試卷・這是第幾章？</title>" in html and '"zz-ch-game"' in html and '"zz-ch-sfx"' in html,
          "測試卷標題與存檔名稱（zz-ch-game、zz-ch-sfx）")
    check('"zz-shell-"' in sw and '"zz-runtime"' in sw and "mt-" not in sw, "測試卷快取名稱 zz-shell-*、zz-runtime")
    check(digest(ROOT / "web") == before, "產生測試卷後，馬太福音 web/ 檔案完全未變")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    H = functools.partial(Quiet, directory=str(ROOT / "web"))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8771), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context()
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        info = {}
        for name, url in (("馬太福音", "http://127.0.0.1:8771/matthew/"), ("測試卷", "http://127.0.0.1:8771/zz/")):
            pg.goto(url)
            pg.wait_for_function("navigator.serviceWorker.controller !== null", timeout=15000)
            # 玩一題經文定位（全書），讓遊戲寫入本機紀錄
            pg.click('.game[data-g="locate"]')
            pg.click('[data-sc="all"]')
            pg.wait_for_selector(".strip .cell")
            cells, secs = pg.locator(".strip .cell").count(), pg.locator(".strip .sec-label").count()
            pg.locator(".strip .cell").first.click()
            pg.wait_for_timeout(300)
            info[name] = pg.evaluate("""async () => ({
                scope: (await navigator.serviceWorker.getRegistration()).scope,
                title: document.title, caches: await caches.keys(),
                ls: Object.keys(localStorage).sort()})""")
            info[name].update(cells=cells, secs=secs)
        m, z = info["馬太福音"], info["測試卷"]
        print("  馬太福音:", m)
        print("  測試卷:", z)
        check(m["scope"] == "http://127.0.0.1:8771/matthew/" and z["scope"] == "http://127.0.0.1:8771/zz/",
              "兩卷 Service Worker 範圍各自獨立（/matthew/ 與 /zz/）")
        check(m["title"].startswith("馬太福音") and z["title"].startswith("測試卷"), "兩卷頁面標題正確")
        check(m["cells"] == 28 and m["secs"] == 7, f"馬太福音章節條 28 格、7 段（實際 {m['cells']} 格、{m['secs']} 段）")
        check(z["cells"] == 9 and z["secs"] == 3, f"測試卷章節條 9 格、3 段（實際 {z['cells']} 格、{z['secs']} 段）")
        check(m["ls"] == ["mt-ch-game"], f"馬太福音只寫 mt- 紀錄：{m['ls']}")
        check(z["ls"] == ["mt-ch-game", "zz-ch-game"], f"測試卷另寫 zz- 紀錄、馬太福音紀錄仍在：{z['ls']}")
        check(any(k.startswith("mt-shell-") for k in z["caches"]) and any(k.startswith("zz-shell-") for k in z["caches"]),
              f"開過兩卷後兩組離線快取並存：{z['caches']}")
        check(not errs, f"沒有 JS 錯誤 {errs}")
        b.close()
    srv.shutdown()
finally:
    shutil.rmtree(ZB, ignore_errors=True)
    shutil.rmtree(ZW, ignore_errors=True)

print("全部通過" if not fails else f"失敗 {len(fails)} 項")
sys.exit(1 if fails else 0)
