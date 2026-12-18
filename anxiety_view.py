"""「不安なときに見るページ」(/anshin.html) と、記事の「きょうの安心材料／気をつけること」。

数字はすべて data/anxiety.json（anxiety.py が過去の終値から作る）と、記事の指標カードの値だけ。
方針（2026-12-18）：「下がらない」と言い切らない。過去のデータで、戻りやすかった面と、気をつけたい面を同じ重さで並べる。
普段（条件をつけないとき）の割合も必ず並べて、盛らない。売買の助言はしない。
"""
from __future__ import annotations

from datetime import date

import anxiety
import render
import underwater

URL = "/anshin.html"
HORIZONS = ["翌日", "1週間後", "1か月後", "3か月後", "6か月後", "1年後"]


def data() -> dict | None:
    return anxiety.load()


def available() -> bool:
    return anxiety.OUT.exists()


def _study(d: dict, sid: str) -> dict | None:
    return next((s for s in d["studies"] if s["id"] == sid), None)


def _p(v: float, digits: int = 0) -> str:
    return f"{v:.{digits}f}%"


def _sg(v: float, digits: int = 1) -> str:
    return f"{v:+.{digits}f}%"


def _months(days: int) -> str:
    m = days / 21
    return f"約{m:.0f}か月" if m < 24 else f"約{m / 12:.1f}年"


# ------------------------------------------------------------------ 文章の部品（記事のブロックでも使う）
def facts(s: dict) -> tuple[list[str], list[str]]:
    """1つの検証から、(戻りやすかった面, 気をつけたい面) の文を作る。数字は検証の値だけ。
    「戻りやすかった面」は、普段より明らかに（5ポイント以上）上がっていたものだけ。そうでなければ、そう書く。"""
    good, care = [], []
    sm, base = s["summary"], s["baseline"]
    n, t = s["n"], s["title"]
    better = [h for h in ("1か月後", "3か月後") if h in sm and sm[h]["win_rate"] - base[h]["win_rate"] >= 5]
    if better:
        h = better[0]
        good.append(f"{t}（過去{n}回）のあと、{h}に上がっていたのは{_p(sm[h]['win_rate'])}でした"
                    f"（普段は{_p(base[h]['win_rate'])}）。中央値は{_sg(sm[h]['median'])}です。")
    rec = s.get("recovery")
    if rec and rec["recovered"]:
        good.append(f"過去{rec['n']}回のうち{rec['recovered']}回は、あとで元の高値を取り戻しています"
                    f"（1年以内に取り戻したのは{_p(rec['within_1y'])}）。")
    # 気をつけたい面
    if "1か月後" in sm and "1年後" in sm:
        care.append(f"{t}のあとでも、1か月後に{_sg(sm['1か月後']['worst'], 0)}、1年後に{_sg(sm['1年後']['worst'], 0)}まで下がった例があります。")
    if rec and rec["median_days"]:
        care.append(f"元の高値を取り戻すまでは、中央値で{rec['median_days']}営業日（{_months(rec['median_days'])}）かかっています。")
    if not better and "1か月後" in sm:
        w, b = sm["1か月後"]["win_rate"], base["1か月後"]["win_rate"]
        care.append(f"{t}のあとは、普段より上がりやすいとは言えませんでした（1か月後に上がっていた割合：{_p(w)}、普段は{_p(b)}）。")
    return good, care


def _card(ed: dict, ticker: str):
    for i in ed.get("indices") or []:
        if i.get("ticker") == ticker:
            return i
    return None


def anxious(ed: dict) -> dict | None:
    """不安になりやすい日か。日経平均・S&P500が1日で2%以上下がった日、またはVIXが30以上の日。"""
    n, s, v = _card(ed, "^N225"), _card(ed, "^GSPC"), _card(ed, "^VIX")
    out = {}
    if n and n.get("pct") is not None and float(n["pct"]) <= -2:
        out["n225"] = float(n["pct"])
    if s and s.get("pct") is not None and float(s["pct"]) <= -2:
        out["spx"] = float(s["pct"])
    try:
        if v and float(str(v["value_text"]).replace(",", "")) >= 30:
            out["vix"] = float(str(v["value_text"]).replace(",", ""))
    except (KeyError, ValueError):
        pass
    return out or None


def _upcoming(ed: dict, days: int = 7) -> list[dict]:
    import events
    base = date.fromisoformat(ed["edition_date"])
    return [e for e in events.all_events()
            if 1 <= (date.fromisoformat(e["date"]) - base).days <= days and e["importance"] >= 2][:3]


def block_html(ed: dict) -> str:
    """記事の「きょうの安心材料／気をつけること」。不安になりやすい日、または近く大きな予定があるときだけ。"""
    d = data()
    if not d:
        return ""
    a = anxious(ed)
    good: list[str] = []
    care: list[str] = []
    intro = ""
    if a:
        picks = []
        if "n225" in a:
            sid = "n225_drop5" if a["n225"] <= -5 else "n225_drop3" if a["n225"] <= -3 else "n225_drop2"
            picks.append((_study(d, sid), f"日経平均が{abs(a['n225']):.2f}%下がりました"))
        if "spx" in a:
            sid = "spx_drop3" if a["spx"] <= -3 else "spx_drop2"
            picks.append((_study(d, sid), f"S&P500が{abs(a['spx']):.2f}%下がりました"))
        if "vix" in a:
            picks.append((_study(d, "vix30"), f"VIX（恐怖指数）が{a['vix']:.1f}と、30を超えています"))
        intro = "。".join(t for _, t in picks) + "。同じような日のあと、過去にどうなったかを、確認しておきます。"
        for s, _ in picks:
            if s:
                g, c = facts(s)
                good += g
                care += c
        good, care = good[:3], care[:3]
    # 近づく大きな予定（直近の記事だけ。過去の記事に今の予定を出さない）
    from datetime import datetime, timedelta, timezone
    today = datetime.now(timezone(timedelta(hours=9))).date()
    if (today - date.fromisoformat(ed["edition_date"])).days <= 2:
        for e in _upcoming(ed):
            dd = date.fromisoformat(e["date"])
            care.append(f"{dd.month}/{dd.day}（{'月火水木金土日'[dd.weekday()]}）に「{e['short']}」があります。発表の前後は、値動きが大きくなりやすい日です。")
    if not good and not care:
        return ""
    cols = ""
    if good:
        cols += '<div class="anx-col ok"><h3>安心材料</h3><ul>' + "".join(f"<li>{render.esc(x)}</li>" for x in good) + "</ul></div>"
    if care:
        cols += '<div class="anx-col ng"><h3>気をつけること</h3><ul>' + "".join(f"<li>{render.esc(x)}</li>" for x in care) + "</ul></div>"
    title = "きょうの安心材料と、気をつけること" if good else "きょうの、気をつけること"
    return (f'<section class="anx-block" aria-label="{title}"><p class="anx-title">{title}</p>'
            + (f'<p class="anx-intro">{render.esc(intro)}</p>' if intro else "")
            + f'<div class="anx-cols">{cols}</div>'
            f'<p class="anx-foot">過去の結果であり、この先を保証するものではありません。くわしくは<a href="{URL}">不安なときに見るページ</a>へ。</p></section>')


def link_line_html() -> str:
    return f'<p class="anx-link">株の下げが不安なときは → <a href="{URL}">過去の同じくらいの下落のあと、どうなったか</a></p>'


# ------------------------------------------------------------------ ページ
def _table(s: dict, hl: bool = False) -> str:
    rows = []
    for h in HORIZONS:
        m, b = s["summary"].get(h), s["baseline"].get(h)
        if not m:
            continue
        up = m["win_rate"] - b["win_rate"] >= 5
        rows.append(
            f'<tr><th>{h}</th><td class="t-bar"><span class="bar"><i style="width:{m["win_rate"]:.0f}%"></i>'
            f'<b style="left:{b["win_rate"]:.0f}%" title="普段 {b["win_rate"]:.0f}%"></b></span>'
            f'<span class="{"hi" if up else ""}">{m["win_rate"]:.0f}%</span><small>普段 {b["win_rate"]:.0f}%</small></td>'
            f'<td class="num">{m["median"]:+.1f}%</td><td class="num worst">{m["worst"]:+.0f}%</td></tr>')
    rec = ""
    r = s.get("recovery")
    if r and r.get("median_days"):
        rec = (f'<p class="st-rec">元の高値（52週高値）を取り戻すまでの日数：中央値 {r["median_days"]}営業日（{_months(r["median_days"])}）。'
               f'3か月以内に取り戻したのは{_p(r["within_3m"])}、1年以内は{_p(r["within_1y"])}。</p>')
    return (f'<div class="study{" hl" if hl else ""}"><h3>{render.esc(s["title"])}<small>過去{s["n"]}回（{s["data_from"][:4]}年〜）</small></h3>'
            '<table class="st-table"><thead><tr><th></th><th>そのあと上がっていた割合</th><th>中央値</th><th>最悪の例</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>{rec}</div>')


def page_html() -> str:
    d = data()
    now = d["now"]
    uw = underwater.load_latest()
    vq = d["vix_quantiles"]
    n, s, v = now["n225"], now["spx"], now["vix"]

    def idx_card(name, x):
        cls = "down" if x["pct"] < 0 else "up"
        return (f'<div class="now-card"><p class="now-name">{name}</p><p class="now-val">{x["close"]:,.0f}'
                f'<span class="now-pct {cls}">{x["pct"]:+.2f}%</span></p>'
                f'<p class="now-sub">52週高値（{x["high52"]:,.0f}、{x["high52_date"][5:7].lstrip("0")}/{x["high52_date"][8:].lstrip("0")}）から <b>{x["dd52"]:+.1f}%</b></p>'
                f'<p class="now-date">{x["date"][5:7].lstrip("0")}/{x["date"][8:].lstrip("0")}の終値</p></div>')
    cards = idx_card("日経平均", n) + idx_card("S&P500", s)
    cards += (f'<div class="now-card"><p class="now-name">VIX（恐怖指数）</p><p class="now-val">{v["close"]:.1f}</p>'
              f'<p class="now-sub">過去の{v["rank"]:.0f}%の日より高い水準（30を超えると「不安が強い」とされます）</p>'
              f'<p class="now-date">{v["date"][5:7].lstrip("0")}/{v["date"][8:].lstrip("0")}の値</p></div>')
    if uw:
        cards += (f'<div class="now-card"><p class="now-name">日経225の含み損（推定）</p><p class="now-val">{uw["under_cap_weighted"] * 100:.1f}%</p>'
                  f'<p class="now-sub">保有株のうち、含み損と推定される割合。<a href="/underwater.html">含み損メーター</a>へ</p></div>')

    # いま近い条件の検証を目立たせる
    hl = set()
    if n["pct"] <= -5: hl.add("n225_drop5")
    elif n["pct"] <= -3: hl.add("n225_drop3")
    elif n["pct"] <= -2: hl.add("n225_drop2")
    if s["pct"] <= -3: hl.add("spx_drop3")
    elif s["pct"] <= -2: hl.add("spx_drop2")
    if v["close"] >= 30: hl.add("vix30")
    for key, nm in (("n225", "n225"), ("spx", "spx")):
        dd = now[key]["dd52"]
        if dd <= -20: hl.add(f"{nm}_dd20")
        elif dd <= -10: hl.add(f"{nm}_dd10")

    def group(g):
        return "".join(_table(x, x["id"] in hl) for x in d["studies"] if x["group"] == g)

    def _med(i):
        r = (_study(d, i) or {}).get("recovery") or {}
        return f"{r['median_days']}営業日（{_months(r['median_days'])}）" if r.get("median_days") else "データなし"
    rec_n10, rec_s10, rec_n20, rec_s20 = _med("n225_dd10"), _med("spx_dd10"), _med("n225_dd20"), _med("spx_dd20")
    parts = []
    s5, sv = _study(d, "n225_drop5"), _study(d, "vix30")
    if s5 and "1か月後" in s5["summary"]:
        m, b = s5["summary"]["1か月後"], s5["baseline"]["1か月後"]
        parts.append(f"日経平均が1日で5%以上下がった日の1か月後に上がっていたのは{_p(m['win_rate'])}（普段は{_p(b['win_rate'])}）")
    if sv and "1か月後" in sv["summary"]:
        m, b = sv["summary"]["1か月後"], sv["baseline"]["1か月後"]
        parts.append(f"VIXが30を超えた日の1か月後のS&P500が上がっていたのは{_p(m['win_rate'])}（普段は{_p(b['win_rate'])}）")
    big_txt = "。".join(parts) if parts else "表を参照"

    import events
    today = date.today()
    ups = [e for e in events.all_events() if e["date"] >= today.isoformat() and e["importance"] >= 3][:4]
    up_html = "".join(f'<li><b>{int(e["date"][5:7])}/{int(e["date"][8:])}（{"月火水木金土日"[date.fromisoformat(e["date"]).weekday()]}）</b>　{render.esc(e["title"])}</li>' for e in ups)

    body = f"""
  {render.masthead("不安なときに見るページ", render.archive_url(), render.glossary_url(), page="anshin")}

  <section class="hero">
    <p class="eyebrow">When the market scares you</p>
    <h1 class="headline">株が下がって不安なときに見るページ</h1>
    <p style="color:var(--ink-soft); max-width:66ch;">相場が大きく下がると、不安になります。このページでは、<strong>過去のデータで「同じくらい下がったあと、どうなったか」</strong>を確認できます。
    「必ず戻る」とは言えません。それでも、良かった面と、気をつけたい面の両方を知っておくと、少し落ち着いて相場を見られます。売買をすすめるものではありません。</p>
  </section>

  <section class="uw-section"><h2>いまの状態</h2><div class="now-grid">{cards}</div>
    <p class="uw-cap">日付は、各市場の最新の終値です。52週高値は、過去1年（約252営業日）の最高の終値です。</p></section>

  <section class="anx-read"><h2>このデータの読み方</h2><ul>
    <li><strong>「下がったあとは必ず上がる」とは言えません。</strong>1日で2〜3%下がった程度の日のあとは、普段より上がりやすいとは言えませんでした（各表の「普段」と比べてください。ほぼ同じか、やや低めのものもあります）。</li>
    <li>一方、<strong>1日で5%以上の急落のあとや、恐怖指数（VIX）が30を超えたあと</strong>は、普段より戻りやすい傾向がありました（{big_txt}）。</li>
    <li><strong>戻るまでに時間がかかることがあります。</strong>52週高値から10%下がった場合、高値を取り戻すまでの中央値は、日経平均で{rec_n10}、S&P500で{rec_s10}。20%下がった場合は、日経平均で{rec_n20}、S&P500で{rec_s20}でした。</li>
    <li>どの条件でも、<strong>そのあとさらに大きく下がった例</strong>（「最悪の例」）があります。</li></ul></section>

  <section class="uw-section"><h2>1日で大きく下がった日のあと</h2>
    <p class="uw-cap" style="margin:0 0 10px">同じ局面を何度も数えないよう、一度数えた日から20営業日以内は、数えていません。</p>
    {group("drop")}</section>
  <section class="uw-section"><h2>高値から下がったあと、元に戻るまで</h2>{group("drawdown")}</section>
  <section class="uw-section"><h2>恐怖指数（VIX）が跳ね上がった日のあと</h2>{group("vix")}</section>

  <section class="uw-section"><h2>不安なときに、いっしょに見ておくこと</h2><ul class="big-list">
    <li><a href="/calendar.html">経済カレンダー</a>：このあとの大きな予定。発表の前後は値動きが大きくなりやすい日です。{('<ul>' + up_html + '</ul>') if up_html else ''}</li>
    <li><a href="/underwater.html">含み損メーター</a>：日経225を持っている人のうち、どれくらいが含み損かの推定。</li>
    <li><a href="/">きょうの記事</a>：きょうの値動きの理由を、やさしい言葉で。</li>
    <li>用語：<a href="{render.esc(render.term_url('ベアマーケット(Bear Market)'))}">ベアマーケット</a>・<a href="{render.esc(render.term_url('リスクオン・リスクオフ'))}">リスクオン・リスクオフ</a>・<a href="{render.esc(render.term_url('VIX指数（恐怖指数）'))}">VIX指数</a>・<a href="{render.esc(render.term_url('質への逃避（フライト・トゥ・クオリティ）'))}">質への逃避</a></li></ul></section>

  <section class="cal-note"><h2>求め方と注意</h2><ul>
    <li>データは、日経平均（1970年〜）・S&P500（1970年〜）・VIX（1990年〜）の過去の終値です。{d["data_until"][:4]}年{int(d["data_until"][5:7])}月{int(d["data_until"][8:])}日までを使っています。</li>
    <li>「上がっていた割合」は、条件に当てはまった日の終値を基準に、その何営業日後（翌日=1日、1週間=5日、1か月=21日、3か月=63日、6か月=126日、1年=252日）の終値が上だった回数の割合です。「普段」は、条件をつけずに、すべての日で同じ計算をした割合です。</li>
    <li>過去の結果であり、将来の値動きを保証するものではありません。回数が少ない条件は、たまたまの偏りが大きく出ます。特定の銘柄・商品の売買をすすめるものではありません。投資の判断は、ご自身の責任でお願いします。</li></ul></section>

  <footer class="footer">
    <p>{render.SITE_NAME_A}{render.SITE_NAME_B}は、公開データをもとにまとめている市場概況です。 ／ <a href="{render.esc(render.archive_url())}">過去の記事一覧</a> ／ <a href="{render.esc(render.glossary_url())}">金融用語辞典</a> ／ <a href="{render.esc(render.privacy_url())}">プライバシーポリシー</a></p>
  </footer>
"""
    return render.page_shell(
        "株が下がって不安なとき｜過去の同じくらいの下落のあと、どうなった？ — なぜなぞ相場", body,
        description="株が大きく下がって不安なときに。日経平均・S&P500が1日で大きく下がった日や、高値から下がった日のあと、過去にどうなったかを、普段との比較つきで確認できます（過去の結果であり将来を保証しません）。",
        standalone=True, canonical_path=URL)


CSS = """
  /* ---- 不安なときに見るページ／記事のブロック ---- */
  .now-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(210px,1fr)); gap:12px; }
  .now-card { background: var(--surface); border:1px solid var(--line); border-radius:12px; padding:14px 16px; }
  .now-name { font-size:13px; color: var(--ink-faint); margin:0 0 2px; }
  .now-val { font-family:'IBM Plex Mono',monospace; font-size:26px; font-weight:600; margin:0; }
  .now-pct { font-size:14px; margin-left:8px; } .now-pct.up { color: var(--up); } .now-pct.down { color: var(--down); }
  .now-sub { font-size:13px; color: var(--ink-soft); margin:4px 0 0; line-height:1.6; } .now-date { font-size:11.5px; color: var(--ink-faint); margin:4px 0 0; }
  .anx-read { background: var(--brand-soft); border-radius:12px; padding:16px 22px; margin:28px 0; }
  .anx-read h2 { font-size:17px; margin:0 0 8px; } .anx-read ul { margin:0; padding-left:1.2em; } .anx-read li { margin:0 0 8px; font-size:15px; line-height:1.8; }
  .study { background: var(--surface); border:1px solid var(--line); border-radius:12px; padding:14px 18px 10px; margin:0 0 14px; }
  .study.hl { border-color: var(--brand); box-shadow: 0 0 0 2px color-mix(in srgb, var(--brand) 18%, transparent); }
  .study h3 { font-size:16px; margin:0 0 8px; } .study h3 small { font-size:12px; font-weight:400; color: var(--ink-faint); margin-left:10px; }
  .st-table { width:100%; border-collapse:collapse; font-size:14px; }
  .st-table th, .st-table td { padding:6px 8px; border-top:1px solid var(--line); text-align:left; vertical-align:middle; }
  .st-table thead th { font-size:12px; color: var(--ink-faint); font-weight:500; border-top:none; }
  .st-table tbody th { font-weight:500; white-space:nowrap; width:5.5em; }
  .st-table .num { font-family:'IBM Plex Mono',monospace; text-align:right; white-space:nowrap; } .st-table .worst { color: var(--down); }
  .st-table thead th:nth-child(n+3) { text-align:right; }
  .t-bar { display:flex; align-items:center; gap:10px; min-width:200px; }
  .t-bar .bar { position:relative; flex:0 0 110px; height:8px; border-radius:4px; background: var(--surface-2); }
  .t-bar .bar i { display:block; height:100%; border-radius:4px; background: color-mix(in srgb, var(--brand) 55%, var(--surface-2)); }
  .t-bar .bar b { position:absolute; top:-3px; width:2px; height:14px; background: var(--ink-faint); }
  .t-bar span.hi { color:#2F855A; font-weight:700; } .t-bar small { color: var(--ink-faint); font-size:11.5px; }
  .st-rec { font-size:13.5px; color: var(--ink-soft); margin:8px 0 2px; }
  .anx-block { margin:0 0 26px; background: var(--surface); border:1px solid var(--line); border-radius:14px; padding:16px 20px 12px; }
  .anx-title { font-weight:600; margin:0 0 4px; font-size:16px; } .anx-intro { margin:0 0 10px; font-size:14px; color: var(--ink-soft); line-height:1.7; }
  .anx-cols { display:grid; grid-template-columns: 1fr 1fr; gap:12px; }
  .anx-col { border-radius:10px; padding:10px 14px; } .anx-col.ok { background: color-mix(in srgb, #2F855A 9%, var(--surface)); } .anx-col.ng { background: color-mix(in srgb, #D69E2E 11%, var(--surface)); }
  .anx-col h3 { font-size:14px; margin:0 0 4px; } .anx-col ul { margin:0; padding-left:1.1em; } .anx-col li { font-size:14px; line-height:1.75; margin:0 0 6px; }
  .anx-foot { font-size:12px; color: var(--ink-faint); margin:8px 0 2px; }
  .anx-link { font-size:13px; margin:10px 0 0; color: var(--ink-soft); }
  @media (max-width: 640px) { .anx-cols { grid-template-columns: 1fr; } .t-bar { min-width:0; } .t-bar .bar { flex-basis:70px; } .t-bar small { display:none; } }
"""
