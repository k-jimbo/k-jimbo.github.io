#!/usr/bin/env python3
"""サイト管理用 CSV（data/site/*.csv）から、サイト表示用のデータ（_data/*.json）を生成する。

    python scripts/build_data.py

CSV の作成・更新は scripts/import_researchmap.py（researchmap の JSONL から取り込み）で行い、
researchmap に無い情報（講演論文集のページ番号、発表番号など）は CSV に直接書き込む。
「サイト掲載」列を FALSE にした行はサイトに表示しない。

各業績は日本語版（"ja"）と英語版（"en"）の表示用 HTML を持つ。
- 日本語ページ: 日本語タイトルがあれば日本語の書誌、なければ英語の書誌
- 英語ページ  : 英語タイトルがあれば英語の書誌、なければ日本語の書誌
"""

from __future__ import annotations

import csv
import html
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = REPO_ROOT / "data" / "site"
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

# 英語欄が空のときに使う定型語の英訳
TERMS_EN = {
    "科学研究費助成事業": "Grants-in-Aid for Scientific Research (KAKENHI)",
    "若手研究": "Grant-in-Aid for Early-Career Scientists",
    "特別研究員奨励費": "Grant-in-Aid for JSPS Fellows",
    "基盤研究(A)": "Grant-in-Aid for Scientific Research (A)",
    "基盤研究(B)": "Grant-in-Aid for Scientific Research (B)",
    "基盤研究(C)": "Grant-in-Aid for Scientific Research (C)",
    "挑戦的研究(萌芽)": "Grant-in-Aid for Challenging Research (Exploratory)",
    "日本学術振興会": "Japan Society for the Promotion of Science",
    "研究代表者": "Principal Investigator",
    "研究分担者": "Co-Investigator",
    "連携研究者": "Collaborating Researcher",
    "研究協力者": "Research Collaborator",
    "特許権": "Patent",
    "明治大学": "Meiji University",
    "東京電機大学": "Tokyo Denki University",
}


# ---------------------------------------------------------------- helpers

def read_csv(name: str) -> list[dict[str, str]]:
    path = SITE_DIR / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(f)]
    return [r for r in rows
            if any(r.values()) and r.get("サイト掲載", "TRUE").upper() not in ("FALSE", "0", "NO")]


def tf(v: str) -> bool:
    return v.strip().upper() == "TRUE"


def has_cjk(s: str) -> bool:
    return bool(re.search(r"[\u3040-\u30ff\u3400-\u9fff]", s))


def pick(r: dict, base: str, src: str) -> str:
    """src 言語の列を優先し、空ならもう一方の列を返す。"""
    a, b = (f"{base}(日本語)", f"{base}(英語)") if src == "ja" else (f"{base}(英語)", f"{base}(日本語)")
    return r.get(a) or r.get(b) or ""


def en_term(r: dict, base: str) -> str:
    return r.get(f"{base}(英語)") or TERMS_EN.get(r.get(f"{base}(日本語)", ""), r.get(f"{base}(日本語)", ""))


def parse_names(raw: str) -> list[str]:
    raw = raw.strip().strip("[]")
    return [_normalize_name(n.strip())
            for n in re.split(r"\\,|,|，|、|\s+and\s+", raw) if n.strip()]


def _normalize_name(name: str) -> str:
    # "Koki JIMBO" -> "Koki Jimbo"（日本語氏名はそのまま）
    return " ".join(w.capitalize() if w.isupper() and len(w) > 1 else w for w in name.split())


def is_self(name: str) -> bool:
    key = re.sub(r"\s+", "", name).lower()
    return any(s in key for s in SELF_NAMES)


def fmt_authors(names: list[str], sep: str) -> str:
    return sep.join(f"<strong>{esc(n)}</strong>" if is_self(n) else esc(n) for n in names)


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def parse_date(raw: str) -> tuple[int, int, int]:
    """(year, month, day) を返す。不明な部分は 0。Excel が崩した "Sep-24" も読む。"""
    raw = raw.strip()
    m = re.fullmatch(r"([A-Za-z]{3})-(\d{2})", raw)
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
    if not y:
        return ""
    return f"{y}年" + (f"{mo}月" if mo else "") + (f"{da}日" if mo and da else "")


def date_en(d: tuple[int, int, int], short: bool = False) -> str:
    y, mo, da = d
    if not y:
        return ""
    if not mo:
        return str(y)
    month = MONTHS_EN[mo - 1][:3] if short else MONTHS_EN[mo - 1]
    return f"{month} {da}, {y}" if da and not short else f"{month} {y}"


def period(start: str, end: str = "") -> dict[str, str]:
    s, e = parse_date(start), parse_date(end) if end and end != "現在" else (0, 0, 0)
    ja = date_ja((s[0], s[1], 0))
    en = date_en(s, short=True)
    if end == "現在":
        ja, en = f"{ja} – 現在", f"{en} – present"
    elif e[0]:
        ja, en = f"{ja} – {date_ja((e[0], e[1], 0))}", f"{en} – {date_en(e, short=True)}"
    return {"ja": ja, "en": en}


def sort_key(r: dict, *cols: str) -> str:
    for c in cols:
        if r.get(c):
            return iso(parse_date(r[c]))
    return "0000"


def write_json(name: str, data) -> None:
    (OUT_DIR / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ papers

def build_papers() -> list[dict]:
    items = []
    for r in read_csv("papers.csv"):
        d = parse_date(r.get("出版年月日", ""))
        vol, no = r.get("巻", ""), r.get("号", "")
        sp, ep = r.get("開始ページ", ""), r.get("終了ページ", "")
        if sp and ep and sp != ep:
            pages = f"pp. {sp}–{ep}"
        elif sp or ep:
            pages = sp or ep
            pages = f"p. {pages}" if pages.isdigit() else pages
        else:
            pages = ""
        vol_parts = [p for p in (f"Vol. {vol}" if vol else "", f"No. {no}" if no else "", pages) if p]

        def citation(src: str) -> str:
            title, journal = pick(r, "タイトル", src), pick(r, "誌名", src)
            authors = parse_names(pick(r, "著者", src))
            if src == "ja":
                s = f"{fmt_authors(authors, '，')}：{esc(title)}，{esc(journal)}"
                return s + ("，" + ", ".join(vol_parts) if vol_parts else "") + f"（{d[0]}）．"
            s = f"{fmt_authors(authors, ', ')}, “{esc(title)},” <i>{esc(journal)}</i>"
            return s + (", " + ", ".join(vol_parts) if vol_parts else "") + f" ({d[0]})."

        has_ja = has_cjk(r.get("タイトル(日本語)", ""))
        has_en = bool(r.get("タイトル(英語)"))
        doi, url = r.get("DOI", ""), r.get("URL", "")

        def links(lang: str) -> list[dict]:
            if doi:
                return [{"label": "DOI", "url": f"https://doi.org/{doi}"}]
            if url:
                return [{"label": "リンク" if lang == "ja" else "Link", "url": url}]
            return []

        items.append({
            "id": r.get("ID", ""),
            "date": iso(d),
            "year": str(d[0]),
            "type": r.get("掲載種別") or "scientific_journal",
            "refereed": tf(r.get("査読", "")),
            "featured": tf(r.get("主要業績", "")),
            "ja": {"citation": citation("ja" if has_ja else "en"), "links": links("ja")},
            "en": {"citation": citation("en" if has_en or not has_ja else "ja"), "links": links("en")},
        })
    items.sort(key=lambda x: (x["date"], x["id"]), reverse=True)
    return items


# ----------------------------------------------------------- presentations

def build_presentations() -> list[dict]:
    items = []
    for r in read_csv("presentations.csv"):
        # 発表日が年月までしかなく、開催初日がより詳しい場合はそちらを使う
        raw = r.get("発表年月日", "")
        start = r.get("開催年月日(From)", "")
        if not raw or (start.startswith(raw) and len(start) > len(raw)):
            raw = start or raw
        d = parse_date(raw)
        kind = r.get("会議種別", "")
        invited = tf(r.get("招待", "")) or kind.startswith("invited")
        poster = kind == "poster_presentation"
        international = tf(r.get("国際会議", ""))
        country = r.get("国・地域", "")
        pp, no, url = r.get("講演論文集のページ番号", ""), r.get("発表番号", ""), r.get("URL", "")

        def same_no(a: str, b: str) -> bool:
            norm = lambda x: re.sub(r"^no\.?|\s", "", x.lower())
            return norm(a) == norm(b)

        def citation(src: str, lang: str) -> str:
            """src: 使う書誌の言語、lang: 表示するページの言語（タグ用）"""
            title, conf, place = pick(r, "タイトル", src), pick(r, "会議名", src), pick(r, "開催地", src)
            names = parse_names(pick(r, "講演者", src)) or [SELF_DISPLAY[src]]
            cname = COUNTRIES.get(country, (country, country))[0 if src == "ja" else 1]
            show_country = international or country not in ("", "JPN")
            details = ([pp] if pp and not same_no(pp, no) else []) + \
                      ([f"発表番号 {no}" if src == "ja" else f"No. {no}"] if no else [])
            if src == "ja":
                loc = "，".join(p for p in (place, cname if show_country else "") if p)
                parts = [esc(conf)] + ([esc(loc)] if loc else []) + [date_ja(d)] + [esc(x) for x in details]
                s = f"{fmt_authors(names, '，')}：{esc(title)}，" + "，".join(parts) + "．"
            else:
                loc = ", ".join(p for p in (place, cname if show_country else "") if p)
                parts = [f"<i>{esc(conf)}</i>"] + ([esc(loc)] if loc else []) + [date_en(d)] + \
                        [esc(x) for x in details]
                s = f"{fmt_authors(names, ', ')}, “{esc(title)},” " + ", ".join(parts) + "."
            if lang == "ja":
                tags = ("【招待講演】" if invited else "") + ("【ポスター】" if poster else "")
            else:
                tags = ("[Invited] " if invited else "") + ("[Poster] " if poster else "")
            return (f'<span class="bib-tag">{tags.strip()}</span> ' if tags else "") + s

        has_ja = has_cjk(r.get("タイトル(日本語)", ""))
        has_en = bool(r.get("タイトル(英語)"))
        items.append({
            "id": r.get("ID", ""),
            "date": iso(d),
            "year": str(d[0]),
            "scope": "international" if international else "domestic",
            "invited": invited,
            "featured": tf(r.get("主要業績", "")),
            "ja": {"citation": citation("ja" if has_ja else "en", "ja"),
                   "links": [{"label": "講演会情報", "url": url}] if url else []},
            "en": {"citation": citation("en" if has_en or not has_ja else "ja", "en"),
                   "links": [{"label": "Conference", "url": url}] if url else []},
        })
    items.sort(key=lambda x: (x["date"], x["id"]), reverse=True)
    return items


# ----------------------------------------------------------------- patents

def patent_no_en(s: str) -> str:
    s = s.strip()
    for ja, en in (("特願", "Japanese Patent Application No. "),
                   ("特開", "Japanese Unexamined Patent Publication No. "),
                   ("特許第", "Japanese Patent No. ")):
        if s.startswith(ja):
            return en + s[len(ja):].rstrip("号")
    return s


def build_patents() -> list[dict]:
    items = []
    for r in read_csv("patents.csv"):
        d = parse_date(r.get("出願日", ""))
        url = r.get("URL", "")
        ja_parts = [p for p in (
            r.get("種別", ""),
            f"{r['出願番号']}（出願日 {date_ja(d)}）" if r.get("出願番号") else "",
            f"{r['公開番号']}（公開日 {date_ja(parse_date(r['公開日']))}）" if r.get("公開番号") else "",
            f"{r['特許番号']}（登録日 {date_ja(parse_date(r['登録日']))}）" if r.get("特許番号") else "",
            f"出願人：{r['出願人']}" if r.get("出願人") else "",
        ) if p]
        en_parts = [p for p in (
            f"{patent_no_en(r['出願番号'])} (filed {date_en(d)})" if r.get("出願番号") else "",
            f"{patent_no_en(r['公開番号'])} ({date_en(parse_date(r['公開日']))})" if r.get("公開番号") else "",
            f"{patent_no_en(r['特許番号'])} ({date_en(parse_date(r['登録日']))})" if r.get("特許番号") else "",
        ) if p]
        ja = (f"{fmt_authors(parse_names(pick(r, '発明者', 'ja')), '，')}："
              f"{esc(pick(r, '名称', 'ja'))}，" + "，".join(esc(p) for p in ja_parts) + "．")
        en = (f"{fmt_authors(parse_names(pick(r, '発明者', 'en')), ', ')}, "
              f"“{esc(pick(r, '名称', 'en'))},” " + ", ".join(esc(p) for p in en_parts) + ".")
        items.append({
            "id": r.get("ID", ""), "date": iso(d), "year": str(d[0]),
            "ja": {"citation": ja, "links": [{"label": "J-GLOBAL", "url": url}] if url else []},
            "en": {"citation": en, "links": [{"label": "J-GLOBAL", "url": url}] if url else []},
        })
    items.sort(key=lambda x: (x["date"], x["id"]), reverse=True)
    return items


# ---------------------------------------------------- awards / grants / cv

def build_awards() -> list[dict]:
    items = []
    for r in sorted(read_csv("awards.csv"), key=lambda r: sort_key(r, "受賞年月"), reverse=True):
        name_ja, name_en = pick(r, "賞名", "ja"), pick(r, "賞名", "en")
        org_ja, org_en = pick(r, "授与機関", "ja"), pick(r, "授与機関", "en")
        target_ja, target_en = pick(r, "受賞対象", "ja"), pick(r, "受賞対象", "en")
        ja = f"{esc(name_ja)}（{esc(org_ja)}）" if org_ja else esc(name_ja)
        if target_ja:
            ja += f"<br>受賞対象：{esc(target_ja)}"
        en = f"{esc(name_en)}, {esc(org_en)}" if org_en else esc(name_en)
        if target_en:
            en += f"<br>For: “{esc(target_en)}”"
        items.append({"period": period(r.get("受賞年月", "")), "ja": ja, "en": en})
    return items


def build_grants() -> list[dict]:
    items = []
    for r in sorted(read_csv("research_projects.csv"),
                    key=lambda r: sort_key(r, "開始年月"), reverse=True):
        no, url = r.get("課題番号", ""), r.get("URL", "")
        role_ja = r.get("役割", "")
        ja_meta = "，".join(p for p in (r.get("制度名(日本語)", ""), r.get("研究種目(日本語)", ""),
                                       role_ja, f"課題番号 {no}" if no else "") if p)
        en_meta = ", ".join(p for p in (en_term(r, "制度名"), en_term(r, "研究種目"),
                                        TERMS_EN.get(role_ja, role_ja),
                                        f"Grant No. {no}" if no else "") if p)
        ja = f"{esc(pick(r, '課題名', 'ja'))}<br><span class=\"dl-meta\">{esc(ja_meta)}</span>"
        en = f"{esc(pick(r, '課題名', 'en'))}<br><span class=\"dl-meta\">{esc(en_meta)}</span>"
        if url:
            ja += f' <a class="bib-link" href="{esc(url)}">KAKEN</a>'
            en += f' <a class="bib-link" href="{esc(url)}">KAKEN</a>'
        items.append({"period": period(r.get("開始年月", ""), r.get("終了年月", "")), "ja": ja, "en": en})
    return items


def joined(r: dict, cols: list[str], lang: str, sep: str) -> str:
    return sep.join(v for v in (pick(r, c, lang) for c in cols) if v)


def dated(rows: list[dict], fmt) -> list[dict]:
    rows = sorted(rows, key=lambda r: sort_key(r, "開始年月", "取得年月"), reverse=True)
    out = []
    for r in rows:
        ja, en = fmt(r)
        out.append({"period": period(r.get("開始年月") or r.get("取得年月", ""), r.get("終了年月", "")),
                    "ja": esc(ja), "en": esc(en)})
    return out


def build_cv(profile: dict) -> dict:
    return {
        "current": profile["position"],
        "education": dated(read_csv("education.csv"), lambda r: (
            joined(r, ["学校", "学部・研究科", "学科・専攻"], "ja", " "),
            joined(r, ["学科・専攻", "学部・研究科", "学校"], "en", ", "))),
        "degrees": dated(read_csv("degrees.csv"), lambda r: (
            f"{pick(r, '学位', 'ja')}（{pick(r, '授与機関', 'ja')}）",
            f"{pick(r, '学位', 'en')}, {pick(r, '授与機関', 'en')}")),
        "experience": dated(read_csv("research_experience.csv"), lambda r: (
            joined(r, ["所属", "部署", "職名"], "ja", " "),
            joined(r, ["職名", "部署", "所属"], "en", ", "))),
        "committees": dated(read_csv("committee_memberships.csv"), lambda r: (
            f"{pick(r, '団体名', 'ja')} {pick(r, '委員名', 'ja')}",
            f"{pick(r, '委員名', 'en')}, {pick(r, '団体名', 'en')}")),
        "memberships": dated(read_csv("association_memberships.csv"), lambda r: (
            pick(r, "学会名", "ja"), pick(r, "学会名", "en"))),
        "teaching": dated(read_csv("teaching_experience.csv"), lambda r: (
            f"{pick(r, '科目名', 'ja')}（{pick(r, '機関', 'ja')}）",
            f"{pick(r, '科目名', 'en')} ({pick(r, '機関', 'en')})")),
    }


# ----------------------------------------------------------------- profile

LINK_DEFS = [  # key, 表示名, アイコン（Font Awesome / Academicons）
    ("researchmap", "researchmap", "fas fa-fw fa-flask"),
    ("jglobal", "J-GLOBAL", "fas fa-fw fa-globe"),
    ("orcid", "ORCID", "ai ai-orcid ai-fw"),
    ("googlescholar", "Google Scholar", "ai ai-google-scholar ai-fw"),
    ("researchgate", "ResearchGate", "fab fa-fw fa-researchgate"),
]


def build_profile() -> dict:
    p: dict[str, dict[str, str]] = {}
    path = SITE_DIR / "profile.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("key"):
                    ja, en = (r.get("日本語") or "").strip(), (r.get("英語") or "").strip()
                    p[r["key"]] = {"ja": ja or en, "en": en or ja}
    v = lambda k, lg: p.get(k, {}).get(lg, "")

    links = [{"label": label, "url": v(k, "ja"), "icon": icon}
             for k, label, icon in LINK_DEFS if v(k, "ja")]
    if v("github", "ja"):
        links.append({"label": "GitHub", "url": f"https://github.com/{v('github', 'ja')}",
                      "icon": "fab fa-fw fa-github"})

    keywords = [{"ja": pick(r, "キーワード", "ja"), "en": pick(r, "キーワード", "en")}
                for r in read_csv("research_interests.csv")]
    areas = [{"ja": joined(r, ["分野", "細目"], "ja", "／"), "en": joined(r, ["分野", "細目"], "en", " / ")}
             for r in read_csv("research_areas.csv")]
    return {
        "name": p.get("name", SELF_DISPLAY),
        "kana": v("kana", "ja"),
        "position": {
            "ja": " ".join(x for x in (v("affiliation", "ja"), v("section", "ja"), v("job", "ja")) if x),
            "en": ", ".join(x for x in (v("job", "en"), v("section", "en"), v("affiliation", "en")) if x),
        },
        "bio": p.get("bio", {"ja": "", "en": ""}),
        "location": p.get("location", {"ja": "", "en": ""}),
        "email": v("email", "ja"),
        "image": v("image", "ja"),
        "links": links,
        "keywords": {"ja": [k["ja"] for k in keywords], "en": [k["en"] for k in keywords]},
        "areas": {"ja": [a["ja"] for a in areas], "en": [a["en"] for a in areas]},
    }


# -------------------------------------------------------------------- main

def main() -> None:
    if not SITE_DIR.exists():
        sys.exit("error: data/site/ がありません。先に scripts/import_researchmap.py を実行してください")
    profile = build_profile()
    outputs = {
        "publications.json": build_papers(),
        "presentations.json": build_presentations(),
        "patents.json": build_patents(),
        "awards.json": build_awards(),
        "grants.json": build_grants(),
        "cv.json": build_cv(profile),
        "profile.json": profile,
    }
    for name, data in outputs.items():
        write_json(name, data)
    talks = outputs["presentations.json"]
    intl = sum(t["scope"] == "international" for t in talks)
    print(f"論文 {len(outputs['publications.json'])} / 講演 {len(talks)}（国際 {intl} / 国内 {len(talks) - intl}）"
          f" / 特許 {len(outputs['patents.json'])} / 受賞 {len(outputs['awards.json'])}"
          f" / 研究費 {len(outputs['grants.json'])} -> _data/*.json")


if __name__ == "__main__":
    main()
