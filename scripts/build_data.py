#!/usr/bin/env python3
"""researchmap からエクスポートした CSV を、サイト用のデータファイルに変換する。

    python scripts/build_data.py

入力（data/ に置く。ファイル名の末尾の日付が最も新しいものを自動で使う）
    rm_published_papers*.csv  -> _data/publications.json  （論文）
    rm_presentations*.csv     -> _data/presentations.json （講演・口頭発表等）

特定のファイルを使いたい場合は --papers / --presentations で指定する。

各業績は日本語版（"ja"）と英語版（"en"）の書誌情報を持つ。
- 日本語ページ: 日本語タイトルがあれば日本語の書誌、なければ英語の書誌
- 英語ページ  : 英語タイトルがあれば英語の書誌、なければ日本語の書誌
ページ側（_includes/bib-list.html）は citation と links をそのまま表示するだけ。

presentations CSV には researchmap にない独自列
「講演論文集のページ番号」「発表番号」を追加してよい（空欄なら省略）。
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
OUT_DIR = REPO_ROOT / "_data"

# 本人として太字にする氏名（小文字・空白除去で部分一致）
SELF_NAMES = ("神保康紀", "kokijimbo", "jimbokoki", "kokijinbo")
SELF_DISPLAY = {"ja": "神保康紀", "en": "Koki Jimbo"}

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]
MONTH_ABBR = {m[:3].lower(): i + 1 for i, m in enumerate(MONTHS_EN)}

COUNTRIES = {
    "JPN": ("日本", "Japan"), "AUS": ("オーストラリア", "Australia"),
    "EGY": ("エジプト", "Egypt"), "ITA": ("イタリア", "Italy"),
    "DEU": ("ドイツ", "Germany"), "USA": ("アメリカ", "USA"),
    "CHN": ("中国", "China"), "KOR": ("韓国", "Korea"),
    "TWN": ("台湾", "Taiwan"), "FRA": ("フランス", "France"),
    "GBR": ("イギリス", "UK"), "SGP": ("シンガポール", "Singapore"),
    "THA": ("タイ", "Thailand"), "CAN": ("カナダ", "Canada"),
    "ESP": ("スペイン", "Spain"), "AUT": ("オーストリア", "Austria"),
    "CHE": ("スイス", "Switzerland"), "NLD": ("オランダ", "Netherlands"),
    "VNM": ("ベトナム", "Vietnam"), "MYS": ("マレーシア", "Malaysia"),
}


# ---------------------------------------------------------------- CSV utils

def latest_csv(prefix: str) -> Path:
    files = sorted(DATA_DIR.glob(f"{prefix}*.csv"))
    if not files:
        sys.exit(f"error: data/{prefix}*.csv が見つかりません")
    return files[-1]


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    # 1行目は種別マーカー行（published_papers / presentations）、2行目がヘッダ
    header = rows[1]
    return [dict(zip(header, r)) for r in rows[2:] if any(c.strip() for c in r)]


def get(row: dict[str, str], key: str) -> str:
    v = (row.get(key) or "").strip()
    return "" if v.lower() == "null" else v


def parse_names(raw: str) -> list[str]:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    names = [n.strip() for n in re.split(r"\\,|,|，|、|\s+and\s+", raw) if n.strip()]
    return [_normalize_name(n) for n in names]


def _normalize_name(name: str) -> str:
    # "Koki JIMBO" -> "Koki Jimbo"（日本語氏名はそのまま）
    return " ".join(w.capitalize() if w.isupper() and len(w) > 1 else w
                    for w in name.split())


def is_self(name: str) -> bool:
    key = re.sub(r"\s+", "", name).lower()
    return any(s in key for s in SELF_NAMES)


def fmt_authors(names: list[str], sep: str) -> str:
    out = []
    for n in names:
        e = html.escape(n)
        out.append(f"<strong>{e}</strong>" if is_self(n) else e)
    return sep.join(out)


def parse_date(raw: str) -> tuple[int, int, int]:
    """(year, month, day) を返す。不明な部分は 0。"""
    raw = raw.strip()
    m = re.fullmatch(r"([A-Za-z]{3})-(\d{2})", raw)  # Excel が崩した "Sep-24"
    if m:
        return 2000 + int(m.group(2)), MONTH_ABBR.get(m.group(1).lower(), 0), 0
    m = re.match(r"(\d{4})(?:\D+(\d{1,2}))?(?:\D+(\d{1,2}))?", raw)
    if m:
        return int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)
    return 0, 0, 0


def iso(d: tuple[int, int, int]) -> str:
    return f"{d[0]:04d}-{max(d[1], 1):02d}-{max(d[2], 1):02d}"


def date_ja(d: tuple[int, int, int]) -> str:
    y, mo, da = d
    s = f"{y}年"
    if mo:
        s += f"{mo}月"
        if da:
            s += f"{da}日"
    return s


def date_en(d: tuple[int, int, int]) -> str:
    y, mo, da = d
    if mo and da:
        return f"{MONTHS_EN[mo - 1]} {da}, {y}"
    if mo:
        return f"{MONTHS_EN[mo - 1]} {y}"
    return str(y)


def esc(s: str) -> str:
    return html.escape(s, quote=False)


# ------------------------------------------------------------------ papers

def build_papers(rows: list[dict[str, str]]) -> list[dict]:
    items = []
    for r in rows:
        if get(r, "公開の有無") not in ("", "disclosed"):
            continue
        d = parse_date(get(r, "出版年月"))
        vol, no = get(r, "巻"), get(r, "号")
        sp, ep = get(r, "開始ページ"), get(r, "終了ページ")
        if sp and ep and sp != ep:
            pages = f"pp. {sp}–{ep}"
        elif sp or ep:
            pages = sp or ep
            pages = f"p. {pages}" if pages.isdigit() else pages
        else:
            pages = ""

        def citation(lang: str, src: str) -> str:
            """lang: 表示形式（ja/en）、src: 使う書誌の言語（ja/en）"""
            suffix = "(日本語)" if src == "ja" else "(英語)"
            other = "(英語)" if src == "ja" else "(日本語)"
            title = get(r, "タイトル" + suffix) or get(r, "タイトル" + other)
            journal = get(r, "誌名" + suffix) or get(r, "誌名" + other)
            authors = parse_names(get(r, "著者" + suffix) or get(r, "著者" + other))
            vol_parts = [p for p in (f"Vol. {vol}" if vol else "",
                                     f"No. {no}" if no else "", pages) if p]
            if src == "ja":
                s = f"{fmt_authors(authors, '，')}：{esc(title)}，{esc(journal)}"
                if vol_parts:
                    s += "，" + ", ".join(vol_parts)
                return s + f"（{d[0]}）．"
            s = f"{fmt_authors(authors, ', ')}, “{esc(title)},” <i>{esc(journal)}</i>"
            if vol_parts:
                s += ", " + ", ".join(vol_parts)
            return s + f" ({d[0]})."

        has_ja = bool(get(r, "タイトル(日本語)"))
        has_en = bool(get(r, "タイトル(英語)"))
        doi = get(r, "DOI")
        url = get(r, "URL2") or get(r, "URL")

        def links(lang: str) -> list[dict]:
            out = []
            if doi:
                out.append({"label": "DOI", "url": f"https://doi.org/{doi}"})
            elif url:
                out.append({"label": "リンク" if lang == "ja" else "Link", "url": url})
            return out

        items.append({
            "id": get(r, "ID"),
            "date": iso(d),
            "year": str(d[0]),
            "type": get(r, "掲載種別") or "scientific_journal",
            "refereed": get(r, "査読の有無").upper() == "TRUE",
            "featured": get(r, "主要な業績かどうか").upper() == "TRUE",
            "ja": {"citation": citation("ja", "ja" if has_ja else "en"),
                   "links": links("ja")},
            "en": {"citation": citation("en", "en" if has_en else "ja"),
                   "links": links("en")},
        })
    items.sort(key=lambda x: (x["date"], x["id"]), reverse=True)
    return items


# ----------------------------------------------------------- presentations

def build_presentations(rows: list[dict[str, str]]) -> list[dict]:
    items = []
    for r in rows:
        if get(r, "公開の有無") not in ("", "disclosed"):
            continue
        d = parse_date(get(r, "発表年月日") or get(r, "開催年月日(From)"))
        kind = get(r, "会議種別")
        invited = get(r, "招待の有無").upper() == "TRUE" or kind.startswith("invited")
        poster = kind == "poster_presentation"
        international = get(r, "国際・国内会議").upper() == "TRUE"
        country = get(r, "国・地域")
        pp = get(r, "講演論文集のページ番号")
        no = get(r, "発表番号")
        url = get(r, "URL") or get(r, "URL2")

        def same_no(a: str, b: str) -> bool:
            norm = lambda x: re.sub(r"^no\.?|\s", "", x.lower())
            return norm(a) == norm(b)

        def citation(src: str, lang: str) -> str:
            """src: 使う書誌の言語、lang: 表示するページの言語（タグ用）"""
            suffix = "(日本語)" if src == "ja" else "(英語)"
            other = "(英語)" if src == "ja" else "(日本語)"
            title = get(r, "タイトル" + suffix) or get(r, "タイトル" + other)
            conf = get(r, "会議名" + suffix) or get(r, "会議名" + other)
            place = get(r, "開催地" + suffix) or get(r, "開催地" + other)
            names = parse_names(get(r, "講演者" + suffix) or get(r, "講演者" + other))
            if not names:  # 講演者欄が空（招待講演など）は本人の単独講演とみなす
                names = [SELF_DISPLAY[src]]
            cname = COUNTRIES.get(country, (country, country))[0 if src == "ja" else 1]
            show_country = international or country not in ("", "JPN")
            details = []
            if pp and not same_no(pp, no):
                details.append(pp)
            if no:
                details.append(f"発表番号 {no}" if src == "ja" else f"No. {no}")
            if src == "ja":
                loc = "，".join(p for p in (place, cname if show_country else "") if p)
                parts = [esc(conf)] + ([esc(loc)] if loc else []) + [date_ja(d)]
                parts += [esc(x) for x in details]
                s = f"{fmt_authors(names, '，')}：{esc(title)}，" + "，".join(parts) + "．"
            else:
                loc = ", ".join(p for p in (place, cname if show_country else "") if p)
                parts = [f"<i>{esc(conf)}</i>"] + ([esc(loc)] if loc else []) + [date_en(d)]
                parts += [esc(x) for x in details]
                s = f"{fmt_authors(names, ', ')}, “{esc(title)},” " + ", ".join(parts) + "."
            if lang == "ja":
                tags = ("【招待講演】" if invited else "") + ("【ポスター】" if poster else "")
            else:
                tags = ("[Invited] " if invited else "") + ("[Poster] " if poster else "")
            return (f'<span class="bib-tag">{tags.strip()}</span> ' if tags else "") + s

        has_ja = bool(get(r, "タイトル(日本語)"))
        has_en = bool(get(r, "タイトル(英語)"))
        items.append({
            "id": get(r, "ID"),
            "date": iso(d),
            "year": str(d[0]),
            "scope": "international" if international else "domestic",
            "invited": invited,
            "featured": get(r, "主要な業績かどうか").upper() == "TRUE",
            "ja": {"citation": citation("ja" if has_ja else "en", "ja"),
                   "links": [{"label": "講演会情報", "url": url}] if url else []},
            "en": {"citation": citation("en" if has_en else "ja", "en"),
                   "links": [{"label": "Conference", "url": url}] if url else []},
        })
    items.sort(key=lambda x: (x["date"], x["id"]), reverse=True)
    return items


# -------------------------------------------------------------------- main

def write_json(path: Path, data: list[dict]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--papers", type=Path, help="論文CSV（省略時は最新を自動選択）")
    ap.add_argument("--presentations", type=Path, help="講演CSV（省略時は最新を自動選択）")
    args = ap.parse_args()

    papers_csv = args.papers or latest_csv("rm_published_papers")
    talks_csv = args.presentations or latest_csv("rm_presentations")

    papers = build_papers(read_rows(papers_csv))
    talks = build_presentations(read_rows(talks_csv))
    write_json(OUT_DIR / "publications.json", papers)
    write_json(OUT_DIR / "presentations.json", talks)

    intl = sum(t["scope"] == "international" for t in talks)
    print(f"{papers_csv.name}: 論文 {len(papers)} 件 -> _data/publications.json")
    print(f"{talks_csv.name}: 講演 {len(talks)} 件（国際 {intl} / 国内 {len(talks) - intl}）"
          " -> _data/presentations.json")


if __name__ == "__main__":
    main()
