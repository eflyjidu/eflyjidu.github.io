# 聖經學習遊戲（Bible Learning Games）

單卷原文小遊戲系列：「這是第幾章？」（經文定位）＋事件排序，每卷一個網頁／App，共用同一套遊戲引擎（規格 v2.0，多卷架構）。

網站：https://eflyjidu.github.io/（選卷首頁；只列本站的聖經軟體，D-099）
- 馬太福音：https://eflyjidu.github.io/matthew/
- 使徒行傳：https://eflyjidu.github.io/acts/
- 創世記：預定 https://eflyjidu.github.io/genesis/（製作中）

## 授權
各部分授權不同，見 `LICENSE`：程式碼 MIT；經文和合本（ChiUn）公版，取自 scrollmapper/bible_databases（MIT）；英文經文 Berean Standard Bible（BSB）CC0（馬太福音英文版，需-003）；說明文字與題目設計 CC BY 4.0；背景音樂為公版曲調 NEW BRITAIN（1835）；字型 Noto（OFL，本 repo 不含字型檔）。

## 意見回饋與使用統計（共用/上線管理規範 v1.1）
- 意見回饋：每卷一份 Google 表單，網址寫在 `books/<key>/book.json` 的 `feedback_url`（關於頁連結）
- 使用統計：GoatCounter（站名 eflyjidu，https://eflyjidu.goatcounter.com）。只在 eflyjidu.github.io 載入（主機、站名、repo 寫在 `tools/site.json`）；選卷首頁只記開啟次數；事件前綴＝`book.json` 的 `stats_code`（馬太福音 `mt`、使徒行傳 `acts`）：
  `play/locate`、`finish/locate`、`play/order`、`finish/order`、`play/wrong-locate`、`finish/wrong-locate`、`play/wrong-order`、`finish/wrong-order`、`play/leader-locate`、`finish/leader-locate`、`play/leader-order`、`finish/leader-order`、`bgm/on`、`lang/zh`、`lang/bi`、`lang/en`（切換顯示語言；只在有英文資料的書卷）（finish＝完整一局，中途放棄不計）
- 測試：`python3 tests/t_stats.py`

## 目錄
- `books/<key>/`：每卷一個資料夾（目前 `matthew`、`acts`；使徒行傳題庫 v0.1 草稿，待審核）
  - `book.json`：書名、章數、來源書名（source_book）、分段、存檔前綴（prefix）、輸出位置（out_dir）、事件排序參數
  - `bsb.json`：英文 BSB 原文（選用；CC0；`tools/extract_book.py --translation bsb` 產生，文字不改動）
  - `cuv.json`：和合本繁體原文（ChiUn，公版；來源 scrollmapper/bible_databases @ 59b18c5，僅移除斷詞空白），由 `tools/extract_book.py` 產生
  - `knowledge.json`：知識資料庫（事件、人物、金句、地點；每筆附章節與錨點）
  - `verify_report.json`：驗證結果；`questions.json`：自動產生的題目
  - `fragment_selection.json`：片段選擇（由 apply_fragments.py 套用）
  - `pwa/`：manifest.webmanifest、icons/
  - `review/`：獨立 AI 審核結果、審核處理紀錄、人工審核表
- `tools/`：共用程式，全部用 `--book <key>` 指定書卷（預設 matthew）；`tools/books.py` 讀取書卷設定
- `tools/site.json`：網站設定（正式網址主機、GoatCounter 站名、repo、選卷首頁列出的書卷）
- `web/template.html`、`web/sw.template.js`：共用網頁模板；書卷文字以 `%%BOOK%%`、`%%N%%`、`%%PFX%%` 等在產生時代入
- `web/<key>/`：各卷輸出（index.html、sw.js、manifest.webmanifest、icons/；位置由 book.json 的 out_dir 決定：`web/matthew/`、`web/acts/`），部署到 gh-pages 同名資料夾
- `web/home.template.html` → `web/index.html`：選卷首頁（`python3 tools/build_home.py`，先產生各卷網頁），部署到 gh-pages 根目錄；不是 App
- `tests/`：Playwright 測試（見 tests/README.md）

## 經文規則（D-011，所有書卷適用）
經文一律由程式從 `books/<key>/cuv.json` 取出，不由人或 AI 輸入。
- 原文檔由 `tools/extract_book.py` 從固定來源（scrollmapper/bible_databases commit 59b18c5 的 formats/json/ChiUn.json）取出；下載後先核對 Git blob SHA-1，只移除斷詞空白。下載的來源檔放在 `.cache/`（不入 repo）。
  ```
  python3 tools/extract_book.py --book acts --crosscheck   # 取出並與同 commit 的 CSV、TXT 交叉核對
  python3 tools/extract_book.py --book matthew --check     # 重取並與現有 cuv.json 逐位元組比對
  ```
- 錨點只存章節（anchor_ref），文字由程式取出。
- 選片段時不手打經文：`python3 tools/clauses.py --book acts 13` 印出每節的編號子句，片段選擇寫成 `[章, 節, 起句, 迄句]`（books/<key>/fragment_selection.json），由 `tools/apply_fragments.py` 轉成模板（使徒行傳起使用；馬太福音沿用舊的字串格式）。
- 來源檔的佔位節（使徒行傳 1:25、4:30 原檔只有「a」）不改動；verify 會擋下緊鄰佔位節的錨點，因為遊戲會顯示前後文。
- 編者文字（標題、線索、解說）中的引文一律寫成模板 `{{q:章:節:起:迄}}`，顯示時由 `tools/scripture.py` 從原文取出。
- `tools/verify.py` 會擋下手打的「」與任何未經模板、與經文逐字相同 6 字以上的片段；`tools/audit_scripture.py` 再稽核玩家會看到的所有經文片段；`tools/build_web.py` 打包時再逐筆核對。

## 流程（以馬太福音為例；其他書卷加 --book <key>）
```
python3 tools/verify.py --book matthew
python3 tools/generate.py --book matthew
python3 tools/audit_scripture.py --book matthew
python3 tools/build_review_sheet.py --book matthew
python3 tools/build_web.py --book matthew
```

## 存檔與快取（規格 v2.0 第 5.3 節）
每卷用自己的前綴：本機紀錄 `<prefix>-ch-game`、`<prefix>-ch-sfx`；離線快取 `<prefix>-shell-*`、`<prefix>-runtime`。
馬太福音固定為 `mt`，不得更改（已安裝的 App 與玩家紀錄依賴這些名稱）。

專案紀錄（WORK_LOG、DECISION_LOG、SESSION_LOG、正式規格）存於 claude.ai Project「程式設計」文件「聖經學習遊戲/」。
