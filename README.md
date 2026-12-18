# k-jimbo.github.io

神保康紀の研究紹介サイト（https://k-jimbo.github.io/）のソースです。
[Academic Pages](https://github.com/academicpages/academicpages.github.io) テンプレート（Jekyll）をもとにしています。

## ページ構成

| 日本語 | 英語 | 内容の置き場所 |
|---|---|---|
| `/` ホーム | `/en/` | `_pages/home.md`, `_pages/en/home.md`, お知らせは `_data/news.yml` |
| `/research/` 研究内容 | `/en/research/` | `_pages/research.md`, `_pages/en/research.md` |
| `/publications/` 業績 | `/en/publications/` | `_data/publications.json`, `_data/presentations.json`（自動生成） |
| `/awards/` 受賞・研究費 | `/en/awards/` | `_data/awards.yml`, `_data/grants.yml` |
| `/cv/` 経歴 | `/en/cv/` | `_pages/cv.md`, `_pages/en/cv.md` |

- ヘッダーのメニューは `_data/navigation.yml`（`ja` と `en`）で設定します。
- 各ページの front matter の `lang`（`ja` / `en`）で表示言語が決まり、`alt_url` が言語切り替えリンクの行き先になります。
- サイドバーの氏名・所属・リンクは `_config.yml` の `author:` で設定します（`*_en` は英語ページ用）。

## 業績の更新手順

1. researchmap から論文（published_papers）と講演（presentations）の CSV をエクスポートし、
   `data/rm_published_papers<日付>.csv`、`data/rm_presentations<日付>.csv` として置く。
   講演 CSV には独自列「講演論文集のページ番号」「発表番号」を追加できる。
2. 次を実行する（`data/` 内で日付が最も新しい CSV が自動で使われる）。

   ```
   python scripts/build_data.py
   ```

3. 生成された `_data/publications.json` と `_data/presentations.json` をコミットして push する。

## ローカルでの確認

Ruby と Bundler を入れたうえで、次を実行して http://localhost:4000 を開きます。

```
bundle install
bundle exec jekyll serve
```
