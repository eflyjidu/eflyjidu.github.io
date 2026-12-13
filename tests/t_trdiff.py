"""中英譯本差異標記 †（需-005，D-087；無參數）。

1. 臨時測試卷 zztd：複製馬太福音（先清除複製來的英文欄位），事件、金句由程式從所在章的 BSB 子句選英文片段
   （不手打經文），全部加 tr_diff: true；另做壞資料兩筆：tr_diff 不是 true、沒有英文片段卻寫 tr_diff → verify 擋下。
   去掉壞資料後 verify、generate、audit、build_web 通過；questions.json 與網頁資料帶 tr_diff／td。
2. 網頁（zh／bi／en × 360、1200 寬）：
   - 經文定位題目：每個片段（中、英）都有 † 標記（class td，title 說明）；
   - 作答後前後文：每段前後文（中、英）都在標示的片段前有 †；
   - 事件排序：每張卡片的每種語言片段前各一個 †；
   - 關於頁：有 † 說明（zh、bi 中文，en 英文）；
   - 無 JS 錯誤、不橫向溢出；en 模式畫面沒有中文字。
3. 實際書卷（馬太福音、使徒行傳）：資料沒有 tr_diff 時，畫面與關於頁都不出現 †。
4. 結束後刪除 books/zztd/、web/zztd/。

用法：python3 tests/t_trdiff.py（設環境變數 KEEP=1 則保留測試卷，供人工檢視；看完請自行刪除 books/zztd/、web/zztd/）
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from books import Book  # noqa: E402
from clauses import pieces_en, span_en, to_tmpl_en  # noqa: E402
from scripture import en_word_count  # noqa: E402

ZB, ZW = ROOT / "books/zztd", ROOT / "web/zztd"
CJK = re.compile(r"[㐀-鿿　-〿＀-￯]")
fails = []


def check(cond, msg):
    print(("通過 " if cond else "失敗 ") + msg)
    if not cond:
        fails.append(msg)


def strip_en(kb):
    kb.pop("names_en", None)
    for r in kb["records"]:
        for k in [k for k in r if k.endswith("_en") or k == "tr_diff"]:
            del r[k]
    return kb


def run(tool):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / tool), "--book", "zztd"], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:]


def make_book(with_bad):
    mt = Book("matthew")
    T = mt.text_en()
    book_en = "\n".join(v for c in T.values() for v in c.values())
    ZB.mkdir(parents=True, exist_ok=True)
    for f in ("cuv.json", "bsb.json"):
        shutil.copy(mt.path(f), ZB / f)
    shutil.copytree(mt.path("pwa"), ZB / "pwa", dirs_exist_ok=True)
    cfg = {k: v for k, v in mt.cfg.items() if not k.endswith("_en")}
    cfg.update(key="zztd", name="測試卷", prefix="zt", stats_code="zt", out_dir="web/zztd", name_en="Test Book",
               sections_en=[f"Part {i}" for i in range(1, len(mt.cfg["sections"]) + 1)])
    cfg.pop("review_sheet", None)
    json.dump(cfg, open(ZB / "book.json", "w", encoding="utf-8"), ensure_ascii=False)
    kb = strip_en(mt.load("knowledge.json"))
    used, n = set(), 0
    for r in kb["records"]:
        if r["type"] not in ("event", "verse"):
            continue
        ch, vs, ve = r["ref"]
        order = [r["anchor_ref"][1]] + [v for v in range(vs, ve + 1) if v != r["anchor_ref"][1]]
        for v in order:
            t = T[str(ch)][str(v)]
            hit = None
            for k in range(len(pieces_en(t)) if t else 0):
                f = t[slice(*span_en(t, k, k))]
                if 4 <= en_word_count(f) <= 20 and book_en.count(f) == 1 and f not in used and not re.search(r"[()\[\]{}]", f):
                    hit = k
                    break
            if hit is not None:
                r["fragment_en"] = to_tmpl_en(T, ch, v, hit, hit)
                r["tr_diff"] = True
                used.add(t[slice(*span_en(t, hit, hit))]); n += 1
                break
    if with_bad:
        en = next(r for r in kb["records"] if r.get("fragment_en"))
        b1 = json.loads(json.dumps(en)); b1.update(id="BAD-VAL", tr_diff="yes")
        b2 = json.loads(json.dumps(en)); b2.update(id="BAD-NOEN", tr_diff=True); b2.pop("fragment_en")
        kb["records"] += [b1, b2]
    json.dump(kb, open(ZB / "knowledge.json", "w", encoding="utf-8"), ensure_ascii=False)
    return n


DAG = "()=>document.querySelectorAll('.dag').length"


try:
    # 1. 壞資料被擋
    make_book(True)
    run("verify.py")
    rep = {x["id"]: x for x in json.load(open(ZB / "verify_report.json", encoding="utf-8"))["results"]}
    check(not rep["BAD-VAL"]["passed"] and any("只能寫 true" in i for i in rep["BAD-VAL"]["issues"]), f"tr_diff 不是 true 被擋下 {rep['BAD-VAL']['issues'][:2]}")
    check(not rep["BAD-NOEN"]["passed"] and any("只用於有英文片段" in i for i in rep["BAD-NOEN"]["issues"]), f"沒有英文片段卻寫 tr_diff 被擋下 {rep['BAD-NOEN']['issues'][:2]}")
    # 正式測試卷
    n = make_book(False)
    print(f"  測試卷英文片段＋tr_diff {n} 筆")
    for tool in ("verify.py", "generate.py", "audit_scripture.py", "build_web.py"):
        rc, last = run(tool)
        check(rc == 0, f"zztd {tool}：{last}")
    q = json.load(open(ZB / "questions.json", encoding="utf-8"))
    loc_en = [x for x in q["locate"] if "prompt_en" in x]
    check(loc_en and all(x.get("tr_diff") is True for x in loc_en), f"questions.json 經文定位 {len(loc_en)} 題都帶 tr_diff")
    check(all(it.get("tr_diff") is True for o in q["order"] for it in o["items"] if "card_en" in it), "questions.json 排序卡片帶 tr_diff")
    html = (ZW / "index.html").read_text(encoding="utf-8")
    check('"td": 1' in html or '"td":1' in html, "網頁資料有 td")

    with sync_playwright() as p:
        b = p.chromium.launch()
        url = "file://" + str(ZW / "index.html")
        for lang in ("zh", "bi", "en"):
            nl = 2 if lang == "bi" else 1
            for w in (360, 1200):
                pg = b.new_page(viewport={"width": w, "height": 860})
                pg.add_init_script(f"try{{localStorage.setItem('zt-ch-lang','{lang}')}}catch(e){{}}")
                errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(url); pg.wait_for_timeout(150)
                pg.click('[data-g="locate"]'); pg.click('[data-sc="all"]')
                fr = pg.locator(".frag")
                check(fr.count() == nl and pg.locator(".frag.td[title]").count() == nl, f"{lang} {w}px：題目 {nl} 個片段都有 †")
                before = pg.evaluate("()=>getComputedStyle(document.querySelector('.frag.td'),'::before').content")
                check("†" in before, f"{lang} {w}px：† 顯示在引號前（{before}）")
                pg.locator(".cell").nth(0).click(); pg.wait_for_timeout(60)
                check(pg.locator(".ctx .dag").count() == nl and pg.locator(".ctx .dag + mark").count() == nl, f"{lang} {w}px：前後文 {nl} 段，標示片段前各有 †")
                over = pg.evaluate("()=>document.documentElement.scrollWidth>innerWidth")
                check(not over, f"{lang} {w}px：作答後不溢出")
                if lang == "en":
                    txt = pg.evaluate("()=>{const c=document.body.cloneNode(true);c.querySelectorAll('.langs,script,style').forEach(x=>x.remove());return c.innerText}")
                    check(not CJK.search(txt), f"en {w}px：畫面沒有中文字")
                pg.locator("#q .link").click(); pg.locator("#q [data-y]").click(); pg.click("#bk")
                pg.click('[data-g="order"]'); pg.click('[data-sc="all"]')
                cards = pg.locator("#L .ocard").count()
                check(cards and pg.locator("#L .dag").count() == cards * nl, f"{lang} {w}px：排序 {cards} 張卡片，每種語言片段前各一個 †")
                check(not pg.evaluate("()=>document.documentElement.scrollWidth>innerWidth"), f"{lang} {w}px：排序不溢出")
                pg.goto(url); pg.wait_for_timeout(150)
                pg.click("#about-link")
                about = pg.inner_text(".about")
                want = "The † mark" if lang == "en" else "† 記號"
                check(want in about, f"{lang} {w}px：關於頁有 † 說明")
                check(not errs, f"{lang} {w}px：沒有 JS 錯誤 {errs[:2]}")
                pg.close()
        # 3. 實際書卷沒有 tr_diff
        for key, path, pfx in (("matthew", ROOT / "web/matthew/index.html", "mt"), ("acts", ROOT / "web/acts/index.html", "ac")):
            has = any(r.get("tr_diff") for r in Book(key).load("knowledge.json")["records"])
            for lang in ("zh", "bi", "en"):
                pg = b.new_page(viewport={"width": 390, "height": 860})
                pg.add_init_script(f"try{{localStorage.setItem('{pfx}-ch-lang','{lang}')}}catch(e){{}}")
                pg.goto("file://" + str(path)); pg.wait_for_timeout(150)
                pg.click("#about-link")
                check(("†" in pg.inner_text(".about")) == has, f"{key} {lang}：關於頁{'有' if has else '沒有'} † 說明（資料 tr_diff：{has}）")
                pg.close()
        b.close()
finally:
    if not os.environ.get("KEEP"):
        shutil.rmtree(ZB, ignore_errors=True)
        shutil.rmtree(ZW, ignore_errors=True)

print("全部通過" if not fails else f"失敗 {len(fails)} 項")
sys.exit(1 if fails else 0)
