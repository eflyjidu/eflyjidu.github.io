"""顯示語言切換（需-003 第二期，D-081；無參數）。

1. 各實際書卷（馬太福音、使徒行傳）依自己的資料判斷：有 name_en 且至少一題有 fragment_en 才顯示語言切換
   （個人首頁與帶領者設定頁）；沒有英文資料的不顯示（需-004：馬太福音已有英文題庫後仍適用）。
2. 臨時測試卷 zzbi：複製馬太福音（先清除複製來的英文欄位），事件、金句由程式從所在章的 BSB 子句選英文片段（不手打經文；選不到唯一片段的不加），
   英文說明為測試用的非經文句子，name_en、sections_en 設定；經 verify、generate、audit、build_web。
3. 對 zh／bi／en 三種模式，在 320／360／1200 寬走過主要畫面（首頁、範圍、作答與揭曉、結果、事件排序與檢查、錯題本、
   關於、帶領者設定與作答、公布）：
   - 不得有 JS 錯誤、不得橫向溢出；
   - en：<html lang="en">、標題為英文，畫面（語言切換鈕除外）不得有任何中文字；
   - bi：題目同時有中文與英文片段，介面為中文；
   - zh：不出現英文片段。
4. 切換按鈕會存設定（zb-ch-lang），重新載入後保留。
5. 中英模式事件排序：用 ▲▼ 與拖曳都能改變卡片順序。
6. 結束後刪除 books/zzbi/、web/zzbi/。

用法：python3 tests/t_lang.py
"""
import json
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

ZB, ZW = ROOT / "books/zzbi", ROOT / "web/zzbi"
OUT = ROOT / "tests/out"
CJK = re.compile(r"[㐀-鿿　-〿＀-￯]")
fails = []


def strip_en(kb):
    """清除從馬太福音複製來的英文欄位（*_en、names_en）與 tr_diff，測試卷只保留本測試自己加的英文（需-004、需-006）。"""
    kb.pop("names_en", None)
    for r in kb["records"]:
        for k in [k for k in r if k.endswith("_en") or k == "tr_diff"]:
            del r[k]
    return kb


def pick(pg, lang):
    """頁首 ⚙ 設定選單（X9）：打開後點語言選項。"""
    pg.click("#setbtn"); pg.click(f'#langsec [data-lang="{lang}"]')


def lang_opts(pg):
    """打開 ⚙ 設定選單，回傳 (語言選項數, 可切換的選項數)，再關閉。"""
    pg.click("#setbtn")
    n = pg.locator("#langsec .lopt").count(); en = pg.locator("#langsec .lopt:not([disabled])").count()
    pg.keyboard.press("Escape")
    return n, en


def has_en(key):
    """書卷資料是否應顯示語言切換：book.json 有 name_en，且 knowledge.json 至少一筆有 fragment_en。"""
    bk = Book(key)
    return bool(bk.cfg.get("name_en")) and any(r.get("fragment_en") for r in bk.load("knowledge.json")["records"])


def check(cond, msg):
    print(("通過 " if cond else "失敗 ") + msg)
    if not cond:
        fails.append(msg)


def run(tool):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / tool), "--book", "zzbi"], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:]


def make_book():
    mt = Book("matthew")
    T = mt.text_en()
    book_en = "\n".join(v for c in T.values() for v in c.values())
    ZB.mkdir(parents=True, exist_ok=True)
    for f in ("cuv.json", "bsb.json"):
        shutil.copy(mt.path(f), ZB / f)
    shutil.copytree(mt.path("pwa"), ZB / "pwa", dirs_exist_ok=True)
    cfg = dict(mt.cfg)
    cfg.update(key="zzbi", name="測試卷", prefix="zb", stats_code="zb", out_dir="web/zzbi", name_en="Test Book",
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
        done = False
        for v in order:
            t = T[str(ch)][str(v)]
            for k in range(len(pieces_en(t)) if t else 0):
                a, b = span_en(t, k, k)
                f = t[a:b]
                if 4 <= en_word_count(f) <= 20 and book_en.count(f) == 1 and f not in used and not re.search(r"[()\[\]{}]", f):
                    r["fragment_en"] = to_tmpl_en(T, ch, v, k, k)
                    r["note_en"] = f"Test note {r['id']}, written for the language test only."
                    used.add(f); n += 1; done = True
                    break
            if done:
                break
    json.dump(kb, open(ZB / "knowledge.json", "w", encoding="utf-8"), ensure_ascii=False)
    return n


SEED = "(()=>{let s=777;Math.random=()=>{s=(s*16807)%2147483647;return (s-1)/2147483646}})();"
VIS = """() => { const c = document.body.cloneNode(true); c.querySelectorAll('.langs,script,style,[hidden]').forEach(x=>x.remove());
  return document.title + '\\n' + c.innerText; }"""


def walk(pg, lang, w):
    """走過主要畫面；回傳 [(畫面, 可見文字)]，並檢查溢出。"""
    shots = []

    def snap(tag):
        over = pg.evaluate("()=>document.documentElement.scrollWidth>innerWidth")
        check(not over, f"{lang} {w}px {tag}：不橫向溢出")
        shots.append((tag, pg.evaluate(VIS)))
        if tag in ("home", "q1", "a1", "o1", "lsetup", "lq", "lrev") and w in (360, 1200):
            pg.screenshot(path=str(OUT / f"lang_{lang}_{tag}_{w}.png"), full_page=True)
    snap("home")
    pg.click('[data-g="locate"]'); snap("scope")
    pg.click('[data-sc="all"]'); snap("q1")
    if lang == "bi":
        check(pg.locator(".frag:not(.en)").count() == 1 and pg.locator(".frag.en.sub").count() == 1 and pg.locator(".ask").inner_text() == "這是第幾章？",
              f"bi {w}px：題目有中文與英文片段、介面中文")
    if lang == "en":
        check(pg.locator(".frag.en").count() == 1 and pg.locator(".frag:not(.en)").count() == 0, f"en {w}px：題目只有英文片段")
    pg.locator(".cell").nth(0).click(); pg.wait_for_timeout(60); snap("a1")
    pg.click("#nx"); pg.locator(".cell").nth(1).click()
    pg.locator("#q .link").click(); snap("quitask"); pg.locator("#q [data-y]").click(); snap("summary")
    pg.click("#bk"); pg.click('[data-g="order"]'); pg.click('[data-sc="all"]'); snap("o1")
    pg.click("#ck"); snap("o1check"); pg.click("#ck"); pg.locator("#q .link").click(); pg.locator("#q [data-y]").click(); snap("osum")
    pg.click("#bk"); pg.click('[data-g="wrong"]'); snap("wrong")
    if pg.locator('[data-w="locate"]').count() and pg.locator('[data-w="locate"]').is_enabled():
        pg.click('[data-w="locate"]'); pg.locator(".cell").nth(2).click(); snap("wa")
        pg.locator("#q .link").click(); pg.locator("#q [data-y]").click(); snap("wsum")
    pg.click("#home"); pg.click("#about-link"); snap("about"); pg.click("#bk")
    pg.click('.modes button[data-mode="leader"]'); snap("lsetup")
    pg.click("#go"); snap("lq")
    pg.locator(".cell").nth(3).click(); pg.click("#ok"); pg.click("#skip"); snap("lturn")
    (pg.click("#rvNow") if pg.locator("#rvNow").count() else pg.click("#rv")); snap("lrev")
    pg.click("#nx"); pg.locator("#q .link").click(); pg.locator("#q [data-y]").click(); snap("lfinal")
    pg.click("#again"); pg.select_option("#g", "order"); pg.click("#go"); snap("lo")
    pg.click("#ok"); pg.click("#skip"); pg.click("#skip"); pg.click("#rv"); snap("lorev")
    pg.click('.modes button[data-mode="solo"]')
    return shots


try:
    OUT.mkdir(exist_ok=True)
    n = make_book()
    print(f"  測試卷英文片段 {n} 筆")
    for tool in ("verify.py", "generate.py", "audit_scripture.py", "build_web.py"):
        rc, last = run(tool)
        check(rc == 0, f"zzbi {tool}：{last}")
    with sync_playwright() as p:
        b = p.chromium.launch()
        # 1. 實際書卷：依資料決定是否顯示切換
        for key, path in (("matthew", ROOT / "web/matthew/index.html"), ("acts", ROOT / "web/acts/index.html")):
            want = has_en(key)
            show = "顯示" if want else "不顯示"
            say = ("有英文資料，" if want else "沒有英文資料，") + show
            pg = b.new_page()
            pg.goto("file://" + str(path)); pg.wait_for_timeout(150)
            check((lang_opts(pg)[0] == 3) == want, f"{key}：設定選單{say}語言切換")
            pg.click('.modes button[data-mode="leader"]')
            check((lang_opts(pg)[0] == 3) == want, f"{key}：帶領者設定頁也{show}")
            pg.close()
        url = "file://" + str(ZW / "index.html")
        # 2. 三種模式走過主要畫面
        for lang in ("zh", "bi", "en"):
            for w in (320, 360, 1200):
                pg = b.new_page(viewport={"width": w, "height": 860})
                pg.add_init_script(SEED + f"try{{localStorage.setItem('zb-ch-lang','{lang}')}}catch(e){{}}")
                errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(url); pg.wait_for_timeout(150)
                pg.click("#setbtn")
                box = pg.locator("#setmenu").bounding_box()
                check(pg.locator("#setmenu").is_visible() and box["x"] >= 0 and box["x"] + box["width"] <= w + 0.5, f"{lang} {w}px：設定選單打開、在畫面內")
                check(pg.locator("#langsec [aria-checked=true]").get_attribute("data-lang") == lang and pg.locator("#sfx").is_visible() and pg.locator("#bgm").is_visible(), f"{lang} {w}px：設定選單有音效、音樂，語言打勾為目前模式")
                pg.mouse.click(5, 700)
                check(not pg.locator("#setmenu").is_visible(), f"{lang} {w}px：點選單外面會關閉")
                check(not pg.evaluate("()=>document.documentElement.scrollWidth>innerWidth"), f"{lang} {w}px：頁首不溢出")
                if w == 360:
                    check(pg.evaluate("document.documentElement.lang") == ("en" if lang == "en" else "zh-Hant"), f"{lang}：<html lang> 正確")
                shots = walk(pg, lang, w)
                check(not errs, f"{lang} {w}px：沒有 JS 錯誤 {errs[:2]}")
                if lang == "en":
                    bad = [(tag, CJK.findall(txt)[:8]) for tag, txt in shots if CJK.search(txt)]
                    check(not bad, f"en {w}px：畫面沒有中文字 {bad[:3]}")
                pg.close()
        # zh 模式不出現英文片段
        pg = b.new_page(viewport={"width": 390, "height": 860})
        pg.add_init_script(SEED)
        pg.goto(url); pg.wait_for_timeout(150)
        pg.click('[data-g="locate"]'); pg.click('[data-sc="all"]')
        check(pg.locator(".frag.en").count() == 0, "zh：題目只有中文片段")
        # 4. 切換與保存
        pg.click("#home"); pick(pg, "en")
        check(pg.evaluate("localStorage.getItem('zb-ch-lang')") == "en" and pg.title().endswith("Which Chapter?"), "按 EN 後設定存為 en、標題改英文")
        check(pg.locator("#home small").inner_text() == "Scripture Game" and pg.locator('.modes [data-mode="leader"]').inner_text() == "Leader", "頁首改英文")
        pg.reload(); pg.wait_for_timeout(150)
        check(pg.evaluate("document.documentElement.lang") == "en", "重新載入後保留英文")
        pick(pg, "zh")
        check(pg.locator("#home small").inner_text() == "原文小遊戲" and pg.evaluate("document.documentElement.lang") == "zh-Hant", "切回中文")
        # 5. 中英模式事件排序：▲▼ 與拖曳
        pick(pg, "bi"); pg.click('[data-g="order"]')
        n, en = lang_opts(pg)
        check(n == 3 and en == 0, "遊戲進行中：設定選單的語言選項停用（回首頁才能切換）"); pg.click('[data-sc="all"]')
        keys = lambda: pg.evaluate("()=>[...document.querySelectorAll('#L .ocard')].map(x=>x.dataset.k).join(',')")
        k0 = keys(); pg.locator("#L .ocard").nth(1).locator('[data-mv="up"]').click()
        k1 = keys(); check(k1 != k0 and k1.split(",")[0] == k0.split(",")[1], "中英：▲ 可移動卡片")
        h = pg.locator("#L .ocard").nth(0).locator(".handle").bounding_box()
        last = pg.locator("#L .ocard").last.bounding_box()
        pg.mouse.move(h["x"] + h["width"] / 2, h["y"] + h["height"] / 2); pg.mouse.down()
        pg.mouse.move(h["x"] + h["width"] / 2, last["y"] + last["height"] - 2, steps=8); pg.mouse.up()
        k2 = keys(); check(k2 != k1 and k2.split(",")[-1] == k1.split(",")[0], "中英：拖曳可移動卡片（第一張拖到最後）")
        check(pg.locator("#L .en2").count() == pg.locator("#L .ocard").count(), "中英：每張卡片都有英文")
        pg.close()
        b.close()
finally:
    shutil.rmtree(ZB, ignore_errors=True)
    shutil.rmtree(ZW, ignore_errors=True)

print("全部通過" if not fails else f"失敗 {len(fails)} 項")
sys.exit(1 if fails else 0)
