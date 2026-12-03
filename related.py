"""記事どうしの関連づけ（内部リンク用）。

- related_editions(ed)  : 同じテーマ・同じ用語・まれなタグを共有している過去の記事（理由つき）
- terms_in(ed)          : その記事の本文に出てくる用語（用語ページへのリンク用）
どちらも、実際の記事の文章とタグだけから決める（推測や生成はしない）。build_site.py が init() で材料を渡す。
"""
from __future__ import annotations

import math
import re
from datetime import date

import visuals

_EDS: list[dict] = []
_TERMS: list[dict] = []
_TAGFREQ: dict[str, int] = {}
_CACHE: dict[str, dict] = {}

GENERIC_TERM_SHARE = 0.35  # これ以上の記事に出てくる用語は、関連づけの手がかりにしない（「決算」など）


def _base(term: str) -> str:
    return re.split(r"[（(]", term, maxsplit=1)[0].strip()


def _plain(t: str) -> str:
    return re.sub(r"<[^>]+>", "", t or "")


def _text(ed: dict) -> str:
    parts = [ed.get("headline", ""), ed.get("lesson_title", "")]
    parts += ed.get("summary") or []
    parts += ed.get("lesson_body_paragraphs") or []
    for sec in ed.get("narrative") or []:
        parts += sec.get("paragraphs") or []
    return _plain("".join(parts))


def init(editions: list[dict], terms: list[dict]) -> None:
    global _EDS, _TERMS, _TAGFREQ
    _EDS = sorted(editions, key=lambda e: e["edition_date"], reverse=True)
    _TERMS = terms
    _CACHE.clear()
    _TI.clear()
    freq: dict[str, int] = {}
    for e in _EDS:
        for t in set(e.get("tags") or []):
            freq[t] = freq.get(t, 0) + 1
    _TAGFREQ = freq
    # 用語ごとに、出てくる記事の割合を数える
    texts = {e["edition_date"]: _text(e) for e in _EDS}
    for e in _EDS:
        _CACHE[e["edition_date"]] = {"text": texts[e["edition_date"]]}
    share: dict[str, float] = {}
    for t in terms:
        b = _base(t["term"])
        if len(b) >= 2:
            share[t["term"]] = sum(1 for x in texts.values() if b in x) / max(1, len(texts))
    _CACHE["__share__"] = share


def _share(term: str) -> float:
    return _CACHE.get("__share__", {}).get(term, 0.0)


_TI: dict[tuple, list] = {}


def terms_in(ed: dict, limit: int = 8) -> list[dict]:
    """記事に出てくる用語。見出し・用語解説・3行まとめに出る用語を先に、あとは出る回数の多い順。ありふれた用語は除く。"""
    k = (ed["edition_date"], limit)
    if k in _TI:
        return _TI[k]
    text = _CACHE.get(ed["edition_date"], {}).get("text") or _text(ed)
    key_text = _plain(ed.get("headline", "") + ed.get("lesson_title", "") + "".join(ed.get("summary") or []))
    out = []
    for t in _TERMS:
        b = _base(t["term"])
        if len(b) < 2 or b not in text:
            continue
        is_key = b in key_text
        if _share(t["term"]) >= GENERIC_TERM_SHARE and not is_key:
            continue
        out.append((0 if is_key else 1, -text.count(b), t))
    out.sort(key=lambda x: (x[0], x[1]))
    _TI[k] = [x[2] for x in out[:limit]]
    return _TI[k]


def related_editions(ed: dict, n: int = 5) -> list[tuple[dict, str]]:
    """[(関連する記事, 理由の文)]。同じ記事自身と、同じ日付は除く。"""
    me = ed["edition_date"]
    N = max(2, len(_EDS))
    my_tags = set(ed.get("tags") or [])
    my_theme = visuals.pick_theme(ed)
    my_terms = {t["term"] for t in terms_in(ed, 12)}
    my_lesson = _base(ed.get("lesson_title", "")).strip("「」")
    scored = []
    for o in _EDS:
        d = o["edition_date"]
        if d == me:
            continue
        shared_tags = [t for t in (o.get("tags") or []) if t in my_tags]
        tag_score = sum(math.log(N / max(1, _TAGFREQ.get(t, 1))) for t in shared_tags)
        o_terms = {t["term"] for t in terms_in(o, 12)}
        shared_terms = sorted(my_terms & o_terms)
        same_theme = visuals.pick_theme(o) == my_theme and my_theme != "market"
        score = tag_score + 1.2 * len(shared_terms) + (1.0 if same_theme else 0.0)
        if my_lesson and len(my_lesson) >= 3 and my_lesson in _plain(o.get("lesson_title", "") + o.get("headline", "")):
            score += 2.0
        if score <= 0:
            continue
        gap = abs((date.fromisoformat(d) - date.fromisoformat(me)).days)
        score -= min(1.0, gap / 120)  # 近い日付をほんの少し優先
        reason = ""
        rare = sorted(shared_tags, key=lambda t: _TAGFREQ.get(t, 1))
        if shared_terms:
            reason = "共通の用語：" + "・".join(_base(t) for t in shared_terms[:2])
        elif rare:
            reason = "共通のタグ：" + "・".join(rare[:2])
        elif same_theme:
            reason = "同じテーマ：" + visuals.THEME_LABEL.get(my_theme, "")
        scored.append((score, d, o, reason))
    scored.sort(key=lambda x: x[1], reverse=True)   # 日付の新しい順にそろえてから
    scored.sort(key=lambda x: -x[0])                # 点数の高い順（同点なら新しいほう）
    return [(o, r) for _, _, o, r in scored[:n]]


def short_headline(e: dict, n: int = 58) -> str:
    h = (e.get("headline") or "").strip()
    return h if len(h) <= n else h[:n - 1] + "…"


CSS = """
  /* ---- 関連記事・この記事に出てきた用語 ---- */
  .related { margin: 44px 0 0; }
  .related h2 { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-size:21px; margin:0 0 12px; }
  .rel-list { list-style:none; margin:0; padding:0; border-top:1px solid var(--line); }
  .rel-list li { padding:11px 0; border-bottom:1px solid var(--line); display:grid; grid-template-columns: 82px minmax(0,1fr); gap:4px 12px; align-items:baseline; }
  .rel-date { font-family:'IBM Plex Mono',monospace; font-size:12.5px; color: var(--ink-faint); }
  .rel-list a { font-size:15.5px; line-height:1.6; font-weight:500; }
  .rel-why { grid-column:2; font-size:12px; color: var(--brand); }
  .rel-terms { display:flex; flex-wrap:wrap; gap:8px; margin:0; padding:0; list-style:none; }
  .rel-terms a { display:inline-block; font-size:13.5px; padding:6px 12px; border:1px solid var(--line); border-radius:999px; background: var(--surface); text-decoration:none; color: var(--ink); }
  .rel-terms a:hover { border-color: var(--brand); color: var(--brand); }
  @media (max-width: 560px) { .rel-list li { grid-template-columns: 1fr; } .rel-why { grid-column:1; } }
"""

