"""A8.netのアフィリエイト広告。記事の内容に合うものを、1ページに1つだけ出す。

広告の中身は assets/a8_ads.json だけで管理する（リンクの差し替え・追加はそのファイルを直す）。
- 動画（週刊なぜなぞ相場）には使わない。サイトの記事ページだけ。
- 必ず「PR」を付ける。売買をすすめる書き方・断定的な言い回しはしない。
"""
import json
import re
import zlib
from datetime import date
from html import escape
from pathlib import Path

ADS_FILE = Path(__file__).parent / "assets" / "a8_ads.json"
_CACHE = None


def _load():
    global _CACHE
    if _CACHE is None:
        _CACHE = json.loads(ADS_FILE.read_text(encoding="utf-8")) if ADS_FILE.exists() else {"topics": {}, "programs": []}
    return _CACHE


def active_programs() -> list[dict]:
    return [p for p in _load()["programs"] if p.get("a8mat") and p.get("text") and p.get("pixel")]


def _topics_of(prog: dict) -> list[str]:
    """案件が出る話題。topics（複数）が無ければ topic（1つ）"""
    return prog.get("topics") or [prog["topic"]]


def _count(text: str, words) -> int:
    """キーワードの出現数。「3007円安」「784円高」のような値幅の「円安・円高」は数えない"""
    n = 0
    for k in words:
        pat = re.escape(k)
        if k in ("円安", "円高"):
            pat = r"(?<![0-9０-９,，.万億])" + pat
        n += len(re.findall(pat, text))
    return n


def _in_season(day: str, seasons) -> bool:
    md = day[5:10]
    for a, b in seasons or []:
        if (a <= md <= b) if a <= b else (md >= a or md <= b):
            return True
    return False


def _texts(edition: dict) -> tuple[str, str]:
    """（見出し・タグ）と（3行まとめ・本文）。広告の話題は見出しかタグに出たものだけ（まとめや本文の「ドル円」程度では出さない）"""
    head = " ".join([edition.get("headline", ""), " ".join(edition.get("tags", []))])
    body = [" ".join(edition.get("summary", []))]
    for sec in edition.get("narrative", []):
        if isinstance(sec, dict):
            body.append(sec.get("title", ""))
            body.extend(sec.get("paragraphs", []))
    body.append(edition.get("lesson_title", ""))
    return head, " ".join(body)


def pick(edition: dict) -> dict | None:
    """記事に合う案件を1つ選ぶ（無ければ None）。見出し・タグに出る話題を優先し、無ければ証券口座。"""
    progs = active_programs()
    if not progs:
        return None
    topics = _load()["topics"]
    head, body = _texts(edition)
    day = edition.get("edition_date", date.today().isoformat())
    best, best_score = None, 0
    for name, t in topics.items():
        if not any(name in _topics_of(p) for p in progs):
            continue
        h = _count(head, t.get("strong", []))
        h += sum(1 for tag in edition.get("tags", []) if tag.lstrip("#") in t.get("tags", []))  # 「#金」のように完全一致で見るタグ
        b = min(_count(body, t.get("strong", [])), 3)
        score = 3 * h + b + (5 if _in_season(day, t.get("seasons")) else 0)
        if t.get("need_strong", True) and h == 0 and not _in_season(day, t.get("seasons")):
            continue
        if not t.get("need_strong", True):
            score = max(score, 1)  # 何も当たらないときの受け皿
        if score > best_score:
            best, best_score = name, score
    if not best:
        return None
    return for_topic(best, day)


def for_topic(name: str, day: str) -> dict | None:
    """話題 name の案件を1つ（同じ話題に複数あれば日付で出し分け）"""
    t = _load()["topics"].get(name)
    pool = [p for p in active_programs() if name in _topics_of(p)]
    if not t or not pool:
        return None
    prog = pool[zlib.crc32(day.encode()) % len(pool)]
    return {**prog, "lead": t["lead"], "topic_name": name, "guide": t.get("guide")}


def ad_html(edition: dict) -> str:
    return box_html(pick(edition))


def box_html(p: dict | None, with_guide: bool = True) -> str:
    if not p:
        return ""
    m = escape(p["a8mat"])
    guide = ""
    g = p.get("guide") if with_guide else None
    if g:  # 当サイトの「どこで買える？」ページ（広告ではない、ふつうの内部リンク）
        guide = f'<p class="guide-link">あわせて読む：<a href="{escape(g["url"])}">{escape(g["label"])}</a></p>\n  '
    risk = ""
    if p.get("risk_url"):  # 広告主の条件：投資にかかる手数料・リスク等のページを案内する（DMM 株）
        risk = f'<br><a href="{escape(p["risk_url"])}" rel="nofollow noopener" target="_blank">投資にかかる手数料、リスク等について（{escape(p["name"])}）</a>'
    return f"""{guide}<aside class="pr-box" aria-label="広告">
    <p class="pr-head"><span class="pr">PR</span>{escape(p['lead'])}</p>
    <p class="pr-link"><a href="https://px.a8.net/svt/ejp?a8mat={m}" rel="sponsored nofollow noopener" target="_blank">{escape(p['text'])}</a><img src="https://{escape(p['pixel'])}.a8.net/0.gif?a8mat={m}" width="1" height="1" alt="" loading="lazy"></p>
    <p class="pr-note">アフィリエイト広告です。リンク先の商品・サービスを当サイトがすすめるものではありません。申し込む前に、内容・手数料・リスクをご自身でご確認ください。{risk}</p>
  </aside>"""
