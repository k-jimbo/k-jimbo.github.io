# k-jimbo.github.io

神保康紀の研究紹介サイト（https://k-jimbo.github.io/）のソースです。
[Academic Pages](https://github.com/academicpages/academicpages.github.io) テンプレート（Jekyll）をもとにしています。

## ページ構成

| 日本語 | 英語 | 内容の置き場所 |
|---|---|---|
| `/` ホーム | `/en/` | `_pages/home.md`, `_pages/en/home.md`、お知らせは `_data/news.yml` |
| `/research/` 研究内容 | `/en/research/` | `_pages/research.md`, `_pages/en/research.md` |
| `/publications/` 業績 | `/en/publications/` | 論文・講演・産業財産権（CSV から生成） |
| `/awards/` 受賞・研究費 | `/en/awards/` | 受賞・研究課題（CSV から生成） |
| `/cv/` 経歴 | `/en/cv/` | 職歴・学歴・学位・委員歴・所属学会・担当科目（CSV から生成） |

- ヘッダーのメニューは `_data/navigation.yml`（`ja` と `en`）で設定します。
- 各ページの front matter の `lang`（`ja` / `en`）で表示言語が決まり、`alt_url` が言語切り替えリンクの行き先になります。
- サイドバーの氏名・所属・写真・リンクは `data/site/profile.csv` で設定します。

## データの管理（data/site/*.csv）

業績・経歴などは `data/site/` の CSV（項目ごとに1ファイル、UTF-8 BOM 付き）で管理します。

| ファイル | 内容 | 表示先 |
|---|---|---|
| `profile.csv` | 氏名・所属・写真・外部リンク | サイドバー、ホーム |
| `papers.csv` | 論文 | 業績 |
| `presentations.csv` | 講演・口頭発表等 | 業績 |
| `patents.csv` | 産業財産権 | 業績 |
| `awards.csv` | 受賞 | 受賞・研究費 |
| `research_projects.csv` | 研究課題（科研費など） | 受賞・研究費 |
| `research_experience.csv` | 職歴 | 経歴 |
| `education.csv` / `degrees.csv` | 学歴 / 学位 | 経歴 |
| `committee_memberships.csv` | 委員歴 | 経歴 |
| `association_memberships.csv` | 所属学会 | 経歴 |
| `teaching_experience.csv` | 担当経験のある科目 | 経歴 |
| `research_interests.csv` / `research_areas.csv` | 研究キーワード / 研究分野 | ホーム、研究内容 |

- 「サイト掲載」列を `FALSE` にした行はサイトに表示されません。
- `presentations.csv` の「講演論文集のページ番号」「発表番号」は researchmap に無い独自列です。
- researchmap に無い業績は、ID を空欄にして行を追加できます。
- 「国際会議」列が空欄の発表は、取り込み時に会議名（International を含むか）と言語から推定して埋めます。違っていれば書き換えてください。

### 更新手順

1. （researchmap を更新した場合）researchmap から全データを JSONL 形式でエクスポートし、
   `data/rm_researchers<日付>/rm_researchers<日付>.jsonl` として置いて取り込みます。
   ID ごとに researchmap の値で更新され、CSV で追記した列は保持されます。

   ```
   python scripts/import_researchmap.py
   ```

2. （必要なら）CSV を Excel などで直接編集します。
3. サイト用データを生成し、`_data/*.json` と CSV をコミットして push します。

   ```
   python scripts/build_data.py
   ```

## ローカルでの確認

Ruby と Bundler を入れたうえで、次を実行して http://localhost:4000 を開きます。

```
bundle install
bundle exec jekyll serve
```
