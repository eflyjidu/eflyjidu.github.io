"""書卷設定（規格 v2.0 第 5 節）：所有工具以 --book <key> 指定書卷，預設 matthew。

每卷一個資料夾 books/<key>/：
  book.json            書名、章數、分段、存檔前綴、輸出位置、事件排序參數
  cuv.json             和合本原文（只能由程式取出，D-011）
  bsb.json             英文 BSB 原文（選用；只能由程式取出，D-081）
  knowledge.json       知識資料庫
  verify_report.json   驗證結果
  questions.json       自動產生的題目
  pwa/                 manifest.webmanifest、icons/
  review/              AI 審核與人工審核資料
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = "matthew"


class Book:
    def __init__(self, key=DEFAULT):
        self.key = key
        self.dir = ROOT / "books" / key
        cfg = self.dir / "book.json"
        if not cfg.exists():
            raise SystemExit(f"找不到書卷設定 {cfg.relative_to(ROOT)}")
        self.cfg = json.load(open(cfg, encoding="utf-8"))
        self.name = self.cfg["name"]
        self.prefix = self.cfg["prefix"]
        self.sections = [tuple(s) for s in self.cfg["sections"]]
        self.out_dir = ROOT / self.cfg["out_dir"]

    def path(self, name):
        return self.dir / name

    def load(self, name):
        return json.load(open(self.path(name), encoding="utf-8"))

    def text(self):
        """經文原文（章 → 節 → 文字）。"""
        return self.load("cuv.json")["chapters"]

    def has_en(self):
        return self.path("bsb.json").exists()

    def text_en(self):
        """英文 BSB 原文（章 → 節 → 文字）；沒有 bsb.json 時回傳 None。"""
        return self.load("bsb.json")["chapters"] if self.has_en() else None


def site():
    """網站設定 tools/site.json（正式網址主機、GoatCounter 站名、repo、選卷首頁書卷；聖經 D-099）。"""
    return json.load(open(ROOT / "tools" / "site.json", encoding="utf-8"))


def get_book(argv=None, description=None):
    """解析命令列的 --book；其餘參數放在 book.args（list）。"""
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--book", default=DEFAULT, help="書卷代碼（books/ 下的資料夾名稱），預設 matthew")
    ns, rest = ap.parse_known_args(argv)
    b = Book(ns.book)
    b.args = rest
    return b
