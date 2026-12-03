"""用語集ページの「中身」を厚くするための追加内容と、記事からの抜き出し。

- glossary_extra/part*.json : 用語ごとの追加説明（term → {p, w, n, f?, e?, cta?}）
    p=かんたんに言うと / w=相場での見方 / n=よくある勘違い・注意 / f=計算式 / e=計算の例 / cta=calendar|underwater
  内容は一般的な金融の知識だけ。特定の銘柄・価格・日付・予想は書かない（日付は経済カレンダー側で公式確認したものだけ）。
- excerpt()  : その用語が出てくる記事の本文から、その用語を含む1文を抜き出す（実際の記事の文なので、数字の検証済み）。
- related_terms() : 関連する用語（説明文の中で触れている用語を優先）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DIR = Path(__file__).parent / "glossary_extra"
_CACHE: dict | None = None

CTA = {
    "calendar": ('<a href="/calendar.html">経済カレンダー</a>で、この用語に関わる予定日を確認できます。', "経済カレンダー"),
    "underwater": ('<a href="/underwater.html">含み損メーター</a>で、日経225の保有株のどれくらいが含み損かの推定を見られます。', "含み損メーター"),
}


def load() -> dict:
    global _CACHE
    if _CACHE is None:
        d: dict = {}
        for p in sorted(DIR.glob("part*.json")):
            d.update(json.loads(p.read_text(encoding="utf-8")))
        _CACHE = d
    return _CACHE


def get(term: str) -> dict | None:
    return load().get(term)


def extra_len(term: str) -> int:
    e = get(term)
    return sum(len(e.get(k, "")) for k in ("p", "w", "n", "f", "e")) if e else 0


def _plain(t: str) -> str:
    return re.sub(r"<[^>]+>", "", t or "")


def excerpt(base: str, edition: dict, maxlen: int = 120) -> str:
    """edition の本文から、base を含む最初の1文（長ければ、base の前後を切り出す）。無ければ空。"""
    chunks = list(edition.get("summary") or [])
    for sec in edition.get("narrative") or []:
        chunks += sec.get("paragraphs") or []
    chunks += edition.get("lesson_body_paragraphs") or []
    for ch in chunks:
        for s in re.split(r"(?<=。)", _plain(ch)):
            if base in s:
                s = s.strip()
                if len(s) <= maxlen:
                    return s
                i = s.find(base)
                a = max(0, i - 30)
                return ("…" if a else "") + s[a:a + maxlen] + "…"
    return ""


def related_terms(term: str, base_of, all_terms: list[dict], limit: int = 6) -> list[dict]:
    """この用語の説明文で触れている他の用語を優先し、足りなければ同じカテゴリから。"""
    e = get(term) or {}
    me = next((t for t in all_terms if t["term"] == term), {})
    text = _plain(me.get("definition", "")) + "".join(e.get(k, "") for k in ("p", "w", "n"))
    hits = []
    for t in all_terms:
        if t["term"] == term:
            continue
        b = base_of(t["term"])
        if len(b) >= 2 and b in text:
            hits.append(t)
    cat = me.get("category") or ""
    if len(hits) < limit and cat:
        for t in all_terms:
            if t["term"] != term and t.get("category") == cat and t not in hits:
                hits.append(t)
    return hits[:limit]


def coverage(terms: list[dict]) -> tuple[list[str], list[str]]:
    """(追加内容が無い用語, 用語集に無いのに追加内容がある用語)"""
    have = set(load())
    names = {t["term"] for t in terms}
    return sorted(names - have), sorted(have - names)


CSS = """
  /* ---- 用語ページの追加セクション ---- */
  .term-extra { margin: 28px 0 0; display: grid; gap: 14px; }
  .term-card { background: var(--surface); border:1px solid var(--line); border-radius:12px; padding:16px 20px; }
  .term-card h2 { font-size:14px; letter-spacing:.04em; margin:0 0 6px; color: var(--brand); font-family:'IBM Plex Sans',sans-serif; }
  .term-card p { margin:0; font-size:15.5px; line-height:1.9; max-width:66ch; }
  .term-card.formula { background: var(--surface-2); }
  .term-card.formula .fm { font-family:'IBM Plex Mono',monospace; font-size:14px; margin:0 0 6px; }
  .term-card.cta { border-style:dashed; font-size:14.5px; }
  .term-ex { display:block; font-size:13.5px; color: var(--ink-soft); margin-top:2px; line-height:1.7; }
"""
