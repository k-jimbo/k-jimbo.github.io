# data/

サイトのデータの元になるファイルを置く場所です（`data/` はサイトには公開されません）。

- `site/*.csv` … サイト管理用 CSV（項目ごとに1ファイル）。サイトはこの CSV から作られます。
- `rm_researchers<日付>/` … researchmap からエクスポートした全データ（JSONL）。

researchmap を更新したら、新しい JSONL を置いて次の 2 つを実行します。

```
python scripts/import_researchmap.py   # JSONL → site/*.csv（最新の JSONL を自動で使用）
python scripts/build_data.py           # site/*.csv → _data/*.json（サイト表示用）
```

詳しくはリポジトリ直下の README.md を参照してください。
