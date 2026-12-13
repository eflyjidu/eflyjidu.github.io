"""章節條版面測試（需-001，D-079）：章數多的書卷改多列，28 章兩卷畫面不變。

建立臨時「50 章測試卷」zz50：第 1–28 章取馬太福音、第 29–50 章取使徒行傳第 1–22 章，
經文仍全由程式從兩卷 cuv.json 取出（D-011），題目沿用馬太福音 questions.json（只落在 1–28 章，段落改為測試卷的 7 段；
只測中文版面，複製來的英文欄位先清除，需-004），
分 7 段、存檔前綴 z5、輸出到 web/zz50/。測試結束後刪除 books/zz50/ 與 web/zz50/。

對馬太福音、使徒行傳、50 章測試卷，在 320／360／390／1200 寬檢查三處章節條：
首頁熟練度、經文定位作答、帶領者經文定位作答：
1. 頁面不橫向溢出（scrollWidth ≤ 視窗寬）。
2. 章格：28 章——手機每列 14 格、桌面單列 28 格（與修改前相同）；
   50 章——每列 10 格、共 5 列；360px 以上每格寬至少 28px，320px 至少 24px。
3. 50 章時顯示段落圖例，段數＝book.json 段數；28 章時不顯示。
4. 章號文字不超出章格。
截圖存 tests/out/strip_<卷>_<畫面>_<寬>.png。

用法：python3 tests/t_strip.py（設環境變數 KEEP=1 則保留測試卷，供人工檢視；看完請自行刪除 books/zz50/、web/zz50/）
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ZB, ZW = ROOT / "books/zz50", ROOT / "web/zz50"
OUT = ROOT / "tests/out"
fails = []


def strip_en(x):
    """遞迴清除 *_en 欄位（book.json 的 name_en、sections_en，questions.json 的英文題目）與 tr_diff，測試卷只測中文版面（需-004、需-006）。"""
    if isinstance(x, dict):
        return {k: strip_en(v) for k, v in x.items() if not (k.endswith("_en") or k == "tr_diff")}
    if isinstance(x, list):
        return [strip_en(v) for v in x]
    return x


def check(cond, msg):
    print(("通過 " if cond else "失敗 ") + msg)
    if not cond:
        fails.append(msg)


def make_book():
    mt, ac = ROOT / "books/matthew", ROOT / "books/acts"
    ZB.mkdir(parents=True, exist_ok=True)
    cm = json.load(open(mt / "cuv.json", encoding="utf-8"))
    ca = json.load(open(ac / "cuv.json", encoding="utf-8"))
    chs = dict(cm["chapters"])
    for c, v in ca["chapters"].items():
        if int(c) <= 22:
            chs[str(int(c) + 28)] = v
    cm["chapters"] = chs
    cm["book"] = "測試卷"
    json.dump(cm, open(ZB / "cuv.json", "w", encoding="utf-8"), ensure_ascii=False)
    shutil.copytree(mt / "pwa", ZB / "pwa", dirs_exist_ok=True)
    cfg = json.load(open(mt / "book.json", encoding="utf-8"))
    cfg.update(key="zz50", name="測試卷", chapters=50, prefix="z5", stats_code="z5", out_dir="web/zz50",
               sections=[[1, 11, "甲段"], [12, 25, "乙段"], [26, 28, "丙段"], [29, 36, "丁段"],
                         [37, 41, "戊段"], [42, 45, "己段"], [46, 50, "庚段"]])
    cfg.pop("review_sheet", None)
    cfg = strip_en(cfg)
    q = strip_en(json.load(open(mt / "questions.json", encoding="utf-8")))
    q["book"] = "測試卷"; q["sections"] = cfg["sections"]   # 網頁的段落取自 questions.json
    json.dump(q, open(ZB / "questions.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(cfg, open(ZB / "book.json", "w", encoding="utf-8"), ensure_ascii=False)


MEASURE = """() => {
  const s = [...document.querySelectorAll('.strip')].pop();
  const cells = [...s.querySelectorAll('.cell')];
  const tops = new Set(cells.map(c => c.offsetTop));
  const perRow = cells.filter(c => c.offsetTop === cells[0].offsetTop).length;
  const w = Math.min(...cells.map(c => c.getBoundingClientRect().width));
  const h = Math.min(...cells.map(c => c.getBoundingClientRect().height));
  const clip = cells.filter(c => c.scrollWidth > c.clientWidth + 1).length;
  const rs = cells.map(c => c.getBoundingClientRect());
  const overlap = rs.filter((r,i) => i && Math.abs(r.top - rs[i-1].top) < 1 && r.left < rs[i-1].right - 0.5).length
                + (rs.some(r => r.right > s.getBoundingClientRect().right + 0.5) ? 1 : 0);   // 章格互相重疊或超出章節條（AA）
  const lg = s.parentElement.querySelector('.strip-legend');
  return {n: cells.length, rows: tops.size, perRow, w: Math.round(w*10)/10, h: Math.round(h),
          clip, overlap, legend: lg && getComputedStyle(lg).display !== 'none' ? lg.querySelectorAll('.lg').length : 0,
          over: document.documentElement.scrollWidth > innerWidth};
}"""


def screens(pg, url, tag, w):
    """回傳三個畫面的量測：home、locate、leader。"""
    res = {}
    pg.goto(url); pg.wait_for_timeout(250)
    res["home"] = pg.evaluate(MEASURE); pg.screenshot(path=str(OUT / f"strip_{tag}_home_{w}.png"), full_page=True)
    pg.click('[data-g="locate"]'); pg.wait_for_timeout(80); pg.click('[data-sc="all"]'); pg.wait_for_timeout(120)
    res["locate"] = pg.evaluate(MEASURE); pg.screenshot(path=str(OUT / f"strip_{tag}_locate_{w}.png"), full_page=True)
    pg.click('.modes button[data-mode="leader"]'); pg.wait_for_timeout(80); pg.click("#go"); pg.wait_for_timeout(150)
    res["leader"] = pg.evaluate(MEASURE); pg.screenshot(path=str(OUT / f"strip_{tag}_leader_{w}.png"), full_page=True)
    return res


try:
    OUT.mkdir(exist_ok=True)
    make_book()
    r = subprocess.run([sys.executable, str(ROOT / "tools/build_web.py"), "--book", "zz50"], capture_output=True, text=True)
    check(r.returncode == 0, "50 章測試卷 build_web 成功 " + (r.stdout.strip()[-120:] or r.stderr.strip()[-200:]))
    books = [("mt", ROOT / "web/matthew/index.html", 28, 7), ("acts", ROOT / "web/acts/index.html", 28, None),
             ("zz50", ZW / "index.html", 50, 7)]
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tag, path, N, _ in books:
            nsec = len(json.load(open(ROOT / {"mt": "books/matthew", "acts": "books/acts", "zz50": "books/zz50"}[tag]
                                      / "book.json", encoding="utf-8"))["sections"])
            for w in (320, 360, 390, 641, 768, 900, 1200):   # 641／768／900：平板寬度不溢出（AA）
                pg = b.new_page(viewport={"width": w, "height": 860 if w > 640 else 760})
                errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
                res = screens(pg, "file://" + str(path), tag, w)
                for scr, m in res.items():
                    lab = f"{tag} {w}px {scr}"
                    print(f"  {lab}: {m}")
                    check(m["n"] == N and not m["over"] and m["clip"] == 0 and m["overlap"] == 0, f"{lab}：{N} 格、不溢出、章號不超出、章格不重疊")
                    if N <= 30:
                        want = 14 if w <= 640 else N
                        check(m["perRow"] == want and m["legend"] == 0, f"{lab}：每列 {want} 格、無圖例（與修改前相同）")
                    else:
                        minw = 24 if w < 360 else 28
                        check(m["perRow"] == 10 and m["rows"] == 5, f"{lab}：每列 10 格、5 列")
                        check(m["w"] >= minw and m["h"] >= 36, f"{lab}：章格寬 {m['w']} ≥ {minw}px、高 {m['h']} ≥ 36px")
                        check(m["legend"] == nsec, f"{lab}：段落圖例 {m['legend']} 段")
                check(not errs, f"{tag} {w}px 無 JS 錯誤 {errs}")
                pg.close()
        b.close()
finally:
    if not os.environ.get("KEEP"):
        shutil.rmtree(ZB, ignore_errors=True)
        shutil.rmtree(ZW, ignore_errors=True)

print("全部通過" if not fails else f"失敗 {len(fails)} 項")
sys.exit(1 if fails else 0)
