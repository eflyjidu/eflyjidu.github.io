"""使徒行傳網頁與兩卷並存（規格 v2.0 第 5.2、5.3、8 節；第 4 階段）。

先執行：python3 tools/build_web.py --book matthew 與 --book acts
檢查：
1. 馬太福音（web/matthew/，D-099）圖示與 v0.7.1 相同、manifest 名稱與圖示不變，id／start_url／scope 解析後都是 /matthew/、
   不包含 /acts/；存檔與快取名稱不變。
2. web/acts/：標題、書名、存檔與快取前綴 ac；模板部分不含「馬太福音」、沒有 mt- 名稱；
   manifest 名稱、短名，id／start_url／scope 解析後都是 /acts/。
3. 資料：經文定位 88 題、事件排序 20 組；每題前後文的全形括號成對（古卷異文 8:37、28:29）、不含佔位節。
4. 瀏覽器（本機伺服器，/matthew/＝馬太福音、/acts/＝使徒行傳）：各自的 Service Worker 控制各自的頁面；
   使徒行傳章節條 28 格、5 段；兩卷本機紀錄與離線快取名稱不同且並存。

用法：python3 tests/t_acts.py
"""
import functools
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
W, A = ROOT / "web/matthew", ROOT / "web/acts"
SITE = "https://" + json.load(open(ROOT / "tools/site.json", encoding="utf-8"))["host"] + "/"
V071 = "7602679"
fails = []


def check(cond, msg):
    print(("通過 " if cond else "失敗 ") + msg)
    if not cond:
        fails.append(msg)


def at_commit(path):
    return subprocess.run(["git", "-C", str(ROOT), "show", f"{V071}:{path}"], capture_output=True).stdout


# 1. 馬太福音：圖示與 v0.7.1 相同；manifest 名稱與圖示不變；新網域（D-099）放在 /matthew/，範圍 ./ 不包含 /acts/
files = [f"icons/{n}" for n in ("icon-192.png", "icon-512.png", "maskable-512.png", "apple-touch-icon.png")]
same = [f for f in files if (W / f).read_bytes() == at_commit("web/" + f)]
check(len(same) == len(files), f"馬太福音 4 張圖示與 v0.7.1（{V071}）逐位元組相同（{len(same)}/{len(files)}）")
old_m = json.loads(at_commit("web/manifest.webmanifest"))
new_m = json.load(open(W / "manifest.webmanifest", encoding="utf-8"))
check(all(new_m[k] == old_m[k] for k in ("id", "name", "short_name", "icons")), "馬太福音 manifest 的 id、名稱、短名、圖示與 v0.7.1 相同")
mbase = SITE + "matthew/manifest.webmanifest"
check(all(urljoin(mbase, new_m[k]) == SITE + "matthew/" for k in ("id", "start_url", "scope")),
      "馬太福音 manifest 的 id、start_url、scope 在新網域都解析為 /matthew/（D-099）")
check(not (SITE + "acts/").startswith(urljoin(mbase, new_m["scope"])) and not SITE.startswith(urljoin(mbase, new_m["scope"])),
      "馬太福音範圍不包含 /acts/ 與首頁（兩個 App 不重疊）")
mh, ms = (W / "index.html").read_text(encoding="utf-8"), (W / "sw.js").read_text(encoding="utf-8")
check('"mt-ch-game"' in mh and '"mt-ch-sfx"' in mh and '"mt-shell-"' in ms and '"mt-runtime"' in ms and "ac-" not in ms,
      "馬太福音存檔與快取名稱仍為 mt-ch-game、mt-ch-sfx、mt-shell-*、mt-runtime")

# 2. 使徒行傳網頁與 manifest
html = (A / "index.html").read_text(encoding="utf-8")
sw = (A / "sw.js").read_text(encoding="utf-8")
head, rest = html.split("const DATA = ", 1)
data = json.loads(rest.split(";\n", 1)[0])
shell = head + rest.split(";\n", 1)[1]
check("<title>使徒行傳・這是第幾章？</title>" in html, "標題「使徒行傳・這是第幾章？」")
check("馬太" not in shell and "mt-" not in html and "mt-" not in sw, "模板部分不含「馬太」，沒有 mt- 名稱")
check('"ac-ch-game"' in html and '"ac-ch-sfx"' in html, "本機紀錄 ac-ch-game、ac-ch-sfx")
check('"ac-shell-"' in sw and '"ac-runtime"' in sw, "離線快取 ac-shell-*、ac-runtime")
man = json.load(open(A / "manifest.webmanifest", encoding="utf-8"))
base = SITE + "acts/manifest.webmanifest"
check(man["name"] == "使徒行傳・這是第幾章？" and man["short_name"] == "使徒行傳", "manifest 名稱與短名")
check(all(urljoin(base, man[k]) == SITE + "acts/" for k in ("id", "start_url", "scope")),
      "manifest 的 id、start_url、scope 在 Pages 上都解析為 /acts/")

# 3. 資料
check(len(data["locate"]) == 88 and len(data["order"]) == 20, f"經文定位 {len(data['locate'])} 題、事件排序 {len(data['order'])} 組")
bad = [x["id"] for x in data["locate"]
       if sum(c["t"].count("（") - c["t"].count("）") for c in x["ctx"]) != 0
       or any(c["t"].count("）") > c["t"].count("（") for c in x["ctx"][:1])
       or any(c["t"].strip() == "a" for c in x["ctx"])]
check(not bad, f"前後文括號成對、不含佔位節（問題：{bad}）")
e = {x["id"]: [c["v"] for c in x["ctx"]] for x in data["locate"]}
check(e.get("LOC-E19") == [36, 37, 38, 39] and e.get("LOC-E81") == [28, 29, 30, 31],
      f"LOC-E19 前後文 8:{e.get('LOC-E19')}、LOC-E81 前後文 28:{e.get('LOC-E81')}")

# 4. 瀏覽器：兩卷並存


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8772), functools.partial(Quiet, directory=str(ROOT / "web")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context().new_page()
    errs = []
    pg.on("pageerror", lambda x: errs.append(str(x)))
    info = {}
    for name, url in (("馬太福音", "http://127.0.0.1:8772/matthew/"), ("使徒行傳", "http://127.0.0.1:8772/acts/")):
        pg.goto(url)
        pg.wait_for_function("navigator.serviceWorker.controller !== null", timeout=15000)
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
    m, a = info["馬太福音"], info["使徒行傳"]
    print("  馬太福音:", m)
    print("  使徒行傳:", a)
    check(m["scope"] == "http://127.0.0.1:8772/matthew/" and a["scope"] == "http://127.0.0.1:8772/acts/",
          "兩卷 Service Worker 範圍各自獨立（/matthew/ 與 /acts/）")
    check(m["title"].startswith("馬太福音") and a["title"].startswith("使徒行傳"), "兩卷頁面標題正確")
    check(m["cells"] == 28 and m["secs"] == 7, f"馬太福音章節條 28 格、7 段（實際 {m['cells']}、{m['secs']}）")
    check(a["cells"] == 28 and a["secs"] == 5, f"使徒行傳章節條 28 格、5 段（實際 {a['cells']}、{a['secs']}）")
    check(m["ls"] == ["mt-ch-game"], f"馬太福音只寫 mt- 紀錄：{m['ls']}")
    check(a["ls"] == ["ac-ch-game", "mt-ch-game"], f"使徒行傳另寫 ac- 紀錄、馬太福音紀錄仍在：{a['ls']}")
    check(any(k.startswith("mt-shell-") for k in a["caches"]) and any(k.startswith("ac-shell-") for k in a["caches"]),
          f"兩組離線快取並存：{a['caches']}")
    check(not errs, f"沒有 JS 錯誤 {errs}")
    b.close()
srv.shutdown()

print("全部通過" if not fails else f"失敗 {len(fails)} 項")
sys.exit(1 if fails else 0)
