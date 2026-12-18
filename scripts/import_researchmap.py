#!/usr/bin/env python3
"""researchmap の全データ（JSONL）を、サイト管理用の CSV（data/site/*.csv）に取り込む。

    python scripts/import_researchmap.py data/rm_researchers20261218/rm_researchers20261218.jsonl

引数を省略すると data/ 以下で最も新しい rm_researchers*.jsonl を使う。

CSV は項目ごとに 1 ファイル（papers.csv, presentations.csv, awards.csv ...）。
Excel で開けるよう UTF-8（BOM 付き）で書き出す。

既に CSV がある場合は、ID ごとに次のように統合する。
- researchmap 側に値がある列は researchmap の値で上書きする
- researchmap 側が空の列は CSV の値を残す
  （「講演論文集のページ番号」「発表番号」「サイト掲載」など、CSV で追記した内容は消えない）
- ID が空の行（CSV に手で追加した業績）はそのまま残す
- ID があるのに researchmap に無くなった行は削除する（実行時に一覧を表示）

取り込み後は scripts/build_data.py でサイト用データを再生成する。
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
SITE_DIR = DATA_DIR / "site"

ROLE_JA = {
    "principal_investigator": "研究代表者",
    "coinvestigator_buntan": "研究分担者",
    "coinvestigator_renkei": "連携研究者",
    "cooperator": "研究協力者",
    "others": "その他",
}
PATENT_TYPE_JA = {
    "patent_right": "特許権",
    "utility_model_right": "実用新案権",
    "design_right": "意匠権",
    "trademark_right": "商標権",
}


# ------------------------------------------------------------- extractors

def lang(m: dict, key: str, lg: str) -> str:
    v = m.get(key)
    if isinstance(v, dict):
        v = v.get(lg, "")
    return str(v).strip() if isinstance(v, (str, int)) else ""


def names(m: dict, key: str, lg: str) -> str:
    v = m.get(key)
    if not isinstance(v, dict):
        return ""
    out = []
    for item in v.get(lg, []) or []:
        raw = (item.get("name") or "").replace("◎", "").replace("○", "")
        # 1 つの name に複数人が入っている場合（"A,B,C" / "A and B"）も分割する
        out += [n.strip() for n in re.split(r"\\,|,|，|、|\s+and\s+", raw) if n.strip()]
    return ", ".join(out)


def first_id(m: dict, key: str) -> str:
    v = (m.get("identifiers") or {}).get(key) or []
    return v[0] if v else ""


def see_also(m: dict, *labels: str) -> str:
    for s in m.get("see_also") or []:
        if s.get("label") in labels:
            return s.get("@id", "")
    return ""


def tf(v) -> str:
    return "" if v is None else ("TRUE" if v else "FALSE")


def to_date(m: dict, key: str = "to_date") -> str:
    v = m.get(key, "") or ""
    return "現在" if v.startswith("9999") else v


def site_flag(m: dict) -> str:
    """researchmap で非公開の項目はサイトにも載せない。公開なら空（＝既存値を維持、新規は TRUE）。"""
    return "FALSE" if m.get("display") not in (None, "disclosed") else ""


Col = tuple[str, Callable[[dict], str]]

SPECS: dict[str, tuple[str, list[Col]]] = {
    "published_papers": ("papers.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("主要業績", lambda m: tf(m.get("major_achievement"))),
        ("タイトル(日本語)", lambda m: lang(m, "paper_title", "ja")),
        ("タイトル(英語)", lambda m: lang(m, "paper_title", "en")),
        ("著者(日本語)", lambda m: names(m, "authors", "ja")),
        ("著者(英語)", lambda m: names(m, "authors", "en")),
        ("誌名(日本語)", lambda m: lang(m, "publication_name", "ja")),
        ("誌名(英語)", lambda m: lang(m, "publication_name", "en")),
        ("巻", lambda m: str(m.get("volume", ""))),
        ("号", lambda m: str(m.get("number", ""))),
        ("開始ページ", lambda m: str(m.get("starting_page", ""))),
        ("終了ページ", lambda m: str(m.get("ending_page", ""))),
        ("出版年月日", lambda m: m.get("publication_date", "")),
        ("査読", lambda m: tf(m.get("referee"))),
        ("招待", lambda m: tf(m.get("invited"))),
        ("掲載種別", lambda m: m.get("published_paper_type", "")),
        ("記述言語", lambda m: ",".join(m.get("languages") or [])),
        ("DOI", lambda m: first_id(m, "doi")),
        ("URL", lambda m: next((s["@id"] for s in m.get("see_also") or []
                                if s.get("label") == "url"), "")),
        ("出版者(日本語)", lambda m: lang(m, "publisher", "ja")),
        ("出版者(英語)", lambda m: lang(m, "publisher", "en")),
    ]),
    "presentations": ("presentations.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("主要業績", lambda m: tf(m.get("major_achievement"))),
        ("タイトル(日本語)", lambda m: lang(m, "presentation_title", "ja")),
        ("タイトル(英語)", lambda m: lang(m, "presentation_title", "en")),
        ("講演者(日本語)", lambda m: names(m, "presenters", "ja")),
        ("講演者(英語)", lambda m: names(m, "presenters", "en")),
        ("会議名(日本語)", lambda m: lang(m, "event", "ja")),
        ("会議名(英語)", lambda m: lang(m, "event", "en")),
        ("発表年月日", lambda m: m.get("publication_date", "")),
        ("開催年月日(From)", lambda m: m.get("from_event_date", "")),
        ("開催年月日(To)", lambda m: m.get("to_event_date", "")),
        ("国際会議", lambda m: tf(m.get("is_international_presentation"))),
        ("招待", lambda m: tf(m.get("invited"))),
        ("会議種別", lambda m: m.get("presentation_type", "")),
        ("記述言語", lambda m: ",".join(m.get("languages") or [])),
        ("主催者(日本語)", lambda m: lang(m, "promoter", "ja")),
        ("主催者(英語)", lambda m: lang(m, "promoter", "en")),
        ("開催地(日本語)", lambda m: lang(m, "location", "ja")),
        ("開催地(英語)", lambda m: lang(m, "location", "en")),
        ("国・地域", lambda m: m.get("address_country", "")),
        ("URL", lambda m: see_also(m, "url")),
        ("講演論文集のページ番号", lambda m: ""),   # CSV で追記する列
        ("発表番号", lambda m: ""),                 # CSV で追記する列
    ]),
    "industrial_property_rights": ("patents.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("種別", lambda m: PATENT_TYPE_JA.get(m.get("industrial_property_right_type", ""),
                                              m.get("industrial_property_right_type", ""))),
        ("名称(日本語)", lambda m: lang(m, "industrial_property_right_title", "ja")),
        ("名称(英語)", lambda m: lang(m, "industrial_property_right_title", "en")),
        ("発明者(日本語)", lambda m: names(m, "inventors", "ja")),
        ("発明者(英語)", lambda m: names(m, "inventors", "en")),
        ("出願人", lambda m: ", ".join(lang(a, "applicant", "ja") or lang(a, "applicant", "en")
                                       for a in m.get("applicants") or [])),
        ("出願番号", lambda m: m.get("application_number", "")),
        ("出願日", lambda m: m.get("application_date", "")),
        ("公開番号", lambda m: m.get("patent_announcement_number", "")),
        ("公開日", lambda m: m.get("patent_announcement_date", "")),
        ("特許番号", lambda m: m.get("patent_number", "")),
        ("登録日", lambda m: m.get("patent_date", "")),
        ("URL", lambda m: see_also(m, "url", "j_global")),
    ]),
    "awards": ("awards.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("受賞年月", lambda m: m.get("award_date", "")),
        ("賞名(日本語)", lambda m: lang(m, "award_name", "ja")),
        ("賞名(英語)", lambda m: lang(m, "award_name", "en")),
        ("受賞者(日本語)", lambda m: names(m, "winners", "ja")),
        ("受賞者(英語)", lambda m: names(m, "winners", "en")),
        ("受賞対象(日本語)", lambda m: lang(m, "award_title", "ja")),
        ("受賞対象(英語)", lambda m: lang(m, "award_title", "en")),
        ("授与機関(日本語)", lambda m: lang(m, "association", "ja")),
        ("授与機関(英語)", lambda m: lang(m, "association", "en")),
    ]),
    "research_projects": ("research_projects.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("開始年月", lambda m: m.get("from_date", "")),
        ("終了年月", to_date),
        ("課題名(日本語)", lambda m: lang(m, "research_project_title", "ja")),
        ("課題名(英語)", lambda m: lang(m, "research_project_title", "en")),
        ("制度名(日本語)", lambda m: lang(m, "system_name", "ja")),
        ("制度名(英語)", lambda m: lang(m, "system_name", "en")),
        ("研究種目(日本語)", lambda m: lang(m, "category", "ja")),
        ("研究種目(英語)", lambda m: lang(m, "category", "en")),
        ("提供機関(日本語)", lambda m: lang(m, "offer_organization", "ja")),
        ("提供機関(英語)", lambda m: lang(m, "offer_organization", "en")),
        ("所属機関(日本語)", lambda m: lang(m, "institution_name", "ja")),
        ("所属機関(英語)", lambda m: lang(m, "institution_name", "en")),
        ("役割", lambda m: ROLE_JA.get(m.get("research_project_owner_role", ""),
                                        m.get("research_project_owner_role", ""))),
        ("課題番号", lambda m: first_id(m, "grant_number")),
        ("総額(円)", lambda m: str((m.get("overall_grant_amount") or {}).get("total_cost", ""))),
        ("URL", lambda m: see_also(m, "kaken", "url")),
    ]),
    "research_experience": ("research_experience.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("開始年月", lambda m: m.get("from_date", "")),
        ("終了年月", to_date),
        ("所属(日本語)", lambda m: lang(m, "affiliation", "ja")),
        ("所属(英語)", lambda m: lang(m, "affiliation", "en")),
        ("部署(日本語)", lambda m: lang(m, "section", "ja")),
        ("部署(英語)", lambda m: lang(m, "section", "en")),
        ("職名(日本語)", lambda m: lang(m, "job", "ja")),
        ("職名(英語)", lambda m: lang(m, "job", "en")),
    ]),
    "education": ("education.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("開始年月", lambda m: m.get("from_date", "")),
        ("終了年月", to_date),
        ("学校(日本語)", lambda m: lang(m, "affiliation", "ja")),
        ("学校(英語)", lambda m: lang(m, "affiliation", "en")),
        ("学部・研究科(日本語)", lambda m: lang(m, "department", "ja")),
        ("学部・研究科(英語)", lambda m: lang(m, "department", "en")),
        ("学科・専攻(日本語)", lambda m: lang(m, "course", "ja")),
        ("学科・専攻(英語)", lambda m: lang(m, "course", "en")),
    ]),
    "association_memberships": ("association_memberships.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("開始年月", lambda m: m.get("from_date", "")),
        ("終了年月", to_date),
        ("学会名(日本語)", lambda m: lang(m, "academic_society_name", "ja")),
        ("学会名(英語)", lambda m: lang(m, "academic_society_name", "en")),
    ]),
    "committee_memberships": ("committee_memberships.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("開始年月", lambda m: m.get("from_date", "")),
        ("終了年月", to_date),
        ("委員名(日本語)", lambda m: lang(m, "committee_name", "ja")),
        ("委員名(英語)", lambda m: lang(m, "committee_name", "en")),
        ("団体名(日本語)", lambda m: lang(m, "association", "ja")),
        ("団体名(英語)", lambda m: lang(m, "association", "en")),
    ]),
    "teaching_experience": ("teaching_experience.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("開始年月", lambda m: m.get("from_date", "")),
        ("終了年月", to_date),
        ("科目名(日本語)", lambda m: lang(m, "subject_name", "ja")),
        ("科目名(英語)", lambda m: lang(m, "subject_name", "en")),
        ("機関(日本語)", lambda m: lang(m, "institution_name", "ja")),
        ("機関(英語)", lambda m: lang(m, "institution_name", "en")),
    ]),
    "research_interests": ("research_interests.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("キーワード(日本語)", lambda m: lang(m, "keyword", "ja")),
        ("キーワード(英語)", lambda m: lang(m, "keyword", "en")),
    ]),
    "research_areas": ("research_areas.csv", [
        ("ID", lambda m: m["_id"]),
        ("サイト掲載", site_flag),
        ("分野(日本語)", lambda m: lang(m, "discipline", "ja")),
        ("分野(英語)", lambda m: lang(m, "discipline", "en")),
        ("細目(日本語)", lambda m: lang(m, "research_field", "ja")),
        ("細目(英語)", lambda m: lang(m, "research_field", "en")),
    ]),
}

DEGREE_COLS: list[Col] = [
    ("ID", lambda m: m["_id"]),
    ("サイト掲載", site_flag),
    ("取得年月", lambda m: m.get("degree_date", "")),
    ("学位(日本語)", lambda m: lang(m, "degree", "ja")),
    ("学位(英語)", lambda m: lang(m, "degree", "en")),
    ("授与機関(日本語)", lambda m: lang(m, "degree_institution", "ja")),
    ("授与機関(英語)", lambda m: lang(m, "degree_institution", "en")),
]

# profile.csv: 1 行 1 項目（key は build_data.py が参照する名前）。
# researchmap に無い項目（email など）は CSV で入力し、取り込み時も保持される。
PROFILE_ROWS = [
    ("name", "氏名"),
    ("kana", "氏名（カナ）"),
    ("affiliation", "所属"),
    ("section", "部署"),
    ("job", "職名"),
    ("bio", "サイドバーの紹介文"),
    ("location", "所在地"),
    ("email", "メールアドレス"),
    ("image", "写真（URL または images/ 内のファイル名）"),
    ("researchmap", "researchmap"),
    ("jglobal", "J-GLOBAL"),
    ("erad", "e-Rad 研究者番号"),
    ("orcid", "ORCID"),
    ("googlescholar", "Google Scholar"),
    ("researchgate", "ResearchGate"),
    ("github", "GitHub ユーザー名"),
]
PROFILE_HEADER = ["key", "項目", "日本語", "英語"]


# ------------------------------------------------------------------ CSV io

def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.exists():
        return [], []
    with path.open(encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        return list(r.fieldnames or []), [dict(row) for row in r]


def write_csv(path: Path, header: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore", lineterminator="\r\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: row.get(k, "") or "" for k in header})


DATE_COLS = re.compile(r"年月|日")


def is_more_precise(old: str, new: str, col: str) -> bool:
    """CSV の日付が researchmap より詳しい（例: CSV 2025-09-10 / researchmap 2025-09）なら True。"""
    return bool(DATE_COLS.search(col)) and len(old) > len(new) and old.startswith(new)


def infer_international(row: dict[str, str]) -> str:
    """国際会議の区分が空欄の発表について、会議名と言語から推定する。"""
    event = (row.get("会議名(英語)") or row.get("会議名(日本語)") or "").lower()
    if "international" in event or "eng" in (row.get("記述言語") or ""):
        return "TRUE"
    return "FALSE"


FILLERS: dict[str, dict[str, Callable[[dict[str, str]], str]]] = {
    "presentations.csv": {"国際会議": infer_international},
}


def merge(path: Path, cols: list[Col], records: list[dict]) -> str:
    header = [c for c, _ in cols]
    old_header, old_rows = read_csv(path)
    # CSV 側で独自に追加された列も残す
    header += [h for h in old_header if h and h not in header]
    old_by_id = {r.get("ID", ""): r for r in old_rows if r.get("ID")}

    rows, seen = [], set()
    added = updated = 0
    for m in records:
        new = {c: (f(m) or "") for c, f in cols}
        old = old_by_id.get(new["ID"])
        if old is None:
            added += 1
            if not new["サイト掲載"]:
                new["サイト掲載"] = "TRUE"
            rows.append(new)
        else:
            merged = dict(old)
            for k, v in new.items():
                if v and not is_more_precise(old.get(k) or "", v, k):
                    merged[k] = v
            if merged != old:
                updated += 1
            rows.append(merged)
        seen.add(new["ID"])

    manual = [r for r in old_rows if not r.get("ID")]
    removed = [r for r in old_rows if r.get("ID") and r["ID"] not in seen]
    rows += manual
    for col, fill in FILLERS.get(path.name, {}).items():
        for r in rows:
            if not r.get(col):
                r[col] = fill(r)
    write_csv(path, header, rows)

    msg = f"{path.name}: {len(rows)} 件（新規 {added} / 更新 {updated} / 手動追加 {len(manual)}"
    if removed:
        msg += f" / researchmap から消えたため削除 {len(removed)}"
        for r in removed:
            title = next((v for k, v in r.items() if k.startswith(("タイトル", "賞名", "課題名")) and v), "")
            msg += f"\n    - ID {r['ID']} {title[:40]}"
    return msg + "）"


def merge_profile(path: Path, researcher: dict) -> str:
    aff = (researcher.get("affiliations") or [{}])[0]
    fam, giv = researcher.get("family_name", {}), researcher.get("given_name", {})
    permalink = researcher.get("permalink", "")
    rm = {
        "name": (f"{fam.get('ja', '')} {giv.get('ja', '')}".strip(),
                 f"{giv.get('en', '')} {fam.get('en', '').capitalize()}".strip()),
        "kana": (f"{fam.get('ja-Kana', '')} {giv.get('ja-Kana', '')}".strip(), ""),
        "affiliation": (lang(aff, "affiliation", "ja"), lang(aff, "affiliation", "en")),
        "section": (lang(aff, "section", "ja"), lang(aff, "section", "en")),
        "job": (lang(aff, "job", "ja"), lang(aff, "job", "en")),
        "image": ((researcher.get("image", ""),) * 2
                  if researcher.get("display_image") == "disclosed" else ("", "")),
        "researchmap": ((f"https://researchmap.jp/{permalink}",) * 2 if permalink else ("", "")),
        "jglobal": (see_also(researcher, "j_global"),) * 2,
        "erad": (first_id(researcher, "erad_id"),) * 2,
    }
    _, old_rows = read_csv(path)
    old = {r["key"]: r for r in old_rows if r.get("key")}
    rows = []
    for key, label in PROFILE_ROWS:
        row = dict(old.get(key, {"key": key, "項目": label, "日本語": "", "英語": ""}))
        ja, en = rm.get(key, ("", ""))
        if ja:
            row["日本語"] = ja
        if en:
            row["英語"] = en
        rows.append(row)
    rows += [r for k, r in old.items() if k not in dict(PROFILE_ROWS)]
    write_csv(path, PROFILE_HEADER, rows)
    return f"{path.name}: {len(rows)} 項目"


# -------------------------------------------------------------------- main

def latest_jsonl() -> Path:
    files = sorted(DATA_DIR.glob("**/rm_researchers*.jsonl"), key=lambda p: p.name)
    if not files:
        sys.exit("error: data/ 以下に rm_researchers*.jsonl が見つかりません")
    return files[-1]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("jsonl", nargs="?", type=Path, help="researchmap からエクスポートした JSONL")
    args = ap.parse_args()
    src = args.jsonl or latest_jsonl()

    by_type: dict[str, list[dict]] = {}
    researcher: dict = {}
    for line in src.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        ins, m = rec.get("insert", {}), dict(rec.get("merge", {}))
        m["_id"] = str(ins.get("id", ""))
        if ins.get("type") == "researchers":
            researcher = m
        else:
            by_type.setdefault(ins.get("type", ""), []).append(m)

    print(f"入力: {src}")
    for rtype, (fname, cols) in SPECS.items():
        print(merge(SITE_DIR / fname, cols, by_type.get(rtype, [])))

    degrees = []
    for i, d in enumerate(researcher.get("degrees") or [], 1):
        d = dict(d)
        d["_id"] = f"degree-{i}"
        d["display"] = d.get("display_degree")
        degrees.append(d)
    print(merge(SITE_DIR / "degrees.csv", DEGREE_COLS, degrees))
    print(merge_profile(SITE_DIR / "profile.csv", researcher))

    unknown = sorted(set(by_type) - set(SPECS))
    if unknown:
        print("※ 取り込み対象外の項目:", ", ".join(unknown))


if __name__ == "__main__":
    main()
