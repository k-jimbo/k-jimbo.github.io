# data/

researchmap からエクスポートした CSV を置く場所です（サイトには公開されません）。

- `rm_published_papers<日付>.csv` … 論文
- `rm_presentations<日付>.csv` … 講演・口頭発表等（独自列「講演論文集のページ番号」「発表番号」を追加可）

CSV を置いたら、リポジトリのルートで次を実行します。日付が最も新しい CSV が自動で使われます。

```
python scripts/build_data.py
```

結果は `_data/publications.json` と `_data/presentations.json` に書き出され、
業績ページ（`/publications/`、`/en/publications/`）に表示されます。
古い CSV は削除してかまいません。
