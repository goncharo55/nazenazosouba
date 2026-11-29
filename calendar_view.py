"""経済カレンダー（主要イベント）の画面。データは events.py（公式サイトで確認した日付だけ）。

- calendar_page_html()  : /calendar.html（月ごとのカレンダー＋一覧）
- upcoming_html(today)  : トップに出す「これからの主要イベント」
"""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timezone, timedelta

import events
import render

JST = timezone(timedelta(hours=9))
CAL_URL = "/calendar.html"
ICS_URL = "/calendar.ics"
WD = "月火水木金土日"


def today_jst() -> date:
    return datetime.now(JST).date()


def _stars(n: int) -> str:
    return "★" * n


def _label(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.month}/{d.day}({WD[d.weekday()]})"


def _time(e: dict) -> str:
    t = (e.get("time") or "").strip()
    if not t:
        return ""
    return f"日本時間 {t}" if t[0].isdigit() else f"日本時間・{t}"


# ------------------------------------------------------------------ トップの「これからの主要イベント」
def upcoming_html(today: date | None = None, n: int = 5) -> str:
    today = today or today_jst()
    ups = [e for e in events.all_events() if e["date"] >= today.isoformat() and e["importance"] >= 2][:n]
    if not ups:
        return ""
    rows = []
    for e in ups:
        d = date.fromisoformat(e["date"])
        days = (d - today).days
        when = "きょう" if days == 0 else ("あす" if days == 1 else f"あと{days}日")
        t = e.get("time", "")
        tm = f'<span class="up-time">{render.esc(t)}</span>' if t and t[0].isdigit() else ""
        rows.append(f'<li class="up-row cat-{e["category"]}"><span class="up-date">{_label(e["date"])}</span>'
                    f'<span class="up-when">{when}</span>'
                    f'<span class="up-title">{render.esc(e["short"])}<span class="up-long">　{render.esc(e["title"])}</span></span>'
                    f'{tm}<span class="up-star" aria-label="重要度{e["importance"]}">{_stars(e["importance"])}</span></li>')
    return (f'<section class="upcoming" aria-label="これからの主要イベント"><div class="up-head">'
            f'<p class="up-label">これからの主要イベント</p><a class="up-more" href="{CAL_URL}">カレンダーを見る →</a></div>'
            f'<ul class="up-list">{"".join(rows)}</ul></section>')


# ------------------------------------------------------------------ カレンダー本体
def _month_grid(y: int, m: int, by_date: dict, today: date) -> str:
    cal = calendar.Calendar(firstweekday=6)  # 日曜はじまり
    head = "".join(f'<div class="cal-dow {"sun" if i == 0 else "sat" if i == 6 else ""}">{"日月火水木金土"[i]}</div>' for i in range(7))
    cells = []
    for d in cal.itermonthdates(y, m):
        if d.month != m:
            cells.append('<div class="cal-cell cal-out"></div>')
            continue
        iso = d.isoformat()
        evs = by_date.get(iso, [])
        cls = ["cal-cell"]
        if d.weekday() == 6:
            cls.append("sun")
        if d.weekday() == 5:
            cls.append("sat")
        if iso < today.isoformat():
            cls.append("past")
        if evs:
            cls.append("has-ev")
        chips = "".join(
            f'<span class="chip cat-{e["category"]} imp-{e["importance"]}" data-cat="{e["category"]}" '
            f'title="{render.esc(e["title"] + (" " + _time(e) if _time(e) else ""))}">{render.esc(e["short"])}</span>' for e in evs)
        dots = "".join(f'<i class="dot cat-{e["category"]}" data-cat="{e["category"]}"></i>' for e in evs[:4])
        cells.append(f'<div class="{" ".join(cls)}" data-date="{iso}"><span class="cal-day">{d.day}</span>'
                     f'<div class="chips">{chips}</div><div class="dots">{dots}</div></div>')
    return f'<div class="cal-grid"><div class="cal-head">{head}</div><div class="cal-body">{"".join(cells)}</div></div>'


def _month_list(evs: list[dict]) -> str:
    rows = []
    for e in evs:
        d = date.fromisoformat(e["date"])
        tm = _time(e)
        note = f'<p class="ev-note">{render.esc(e["note"])}</p>' if e["note"] else ""
        rows.append(
            f'<li class="ev-row cat-{e["category"]}" data-cat="{e["category"]}" data-date="{e["date"]}">'
            f'<div class="ev-when"><span class="ev-date {"sun" if d.weekday() == 6 else "sat" if d.weekday() == 5 else ""}">{_label(e["date"])}</span>'
            f'<span class="ev-time">{render.esc(tm)}</span></div>'
            f'<div class="ev-main"><p class="ev-title"><span class="ev-cat cat-{e["category"]}">{events.CATEGORIES[e["category"]]}</span>'
            f'{render.esc(e["title"])}<span class="ev-star" aria-label="重要度{e["importance"]}">{_stars(e["importance"])}</span></p>'
            f'{note}<p class="ev-src">出典：<a href="{render.esc(e["source_url"])}" target="_blank" rel="noopener nofollow">{render.esc(e["source"])}</a></p></div></li>')
    return f'<ul class="ev-list">{"".join(rows)}</ul>'


def calendar_page_html() -> str:
    today = today_jst()
    evs = events.all_events()
    by_date: dict = defaultdict(list)
    for e in evs:
        by_date[e["date"]].append(e)
    months = sorted({e["date"][:7] for e in evs if e["date"] >= today.replace(day=1).isoformat()})
    sections = []
    for ym in months:
        y, m = int(ym[:4]), int(ym[5:])
        mevs = [e for e in evs if e["date"].startswith(ym)]
        sections.append(f'<section class="cal-month" id="m{ym}"><h2>{y}年{m}月</h2>{_month_grid(y, m, by_date, today)}'
                        f'<details class="ev-details" open><summary>{m}月の予定の一覧（{len(mevs)}件）</summary>{_month_list(mevs)}</details></section>')
    legend = "".join(f'<button type="button" class="legend-btn cat-{k} on" data-cat="{k}" aria-pressed="true">{v}</button>'
                     for k, v in events.CATEGORIES.items())
    a_url, g_url = render.archive_url(), render.glossary_url()
    body = f"""
  {render.masthead("経済カレンダー", a_url, g_url, page="calendar")}

  <section class="hero">
    <p class="eyebrow">Economic Calendar</p>
    <h1 class="headline">主要イベントカレンダー</h1>
    <p style="color:var(--ink-soft); max-width:66ch;">相場が動きやすい日（FOMC・日銀会合・米雇用統計・米CPI・SQなど）をひと目で。
    日付はすべて<strong>日本時間</strong>で、公式サイトで確認したものだけを載せています（{events.VERIFIED_ON}確認・{events.HORIZON_END[:4]}年{int(events.HORIZON_END[5:7])}月{int(events.HORIZON_END[8:])}日までの予定）。
    ★の数は注目度の目安です。</p>
    <div class="cal-tools"><div class="legend" role="group" aria-label="種類で絞り込む">{legend}</div>
    <a class="ics-link" href="{ICS_URL}" download>カレンダーアプリに取り込む（.ics）</a></div>
  </section>

  {"".join(sections)}

  <section class="cal-note"><h2>見方と注意</h2>
    <ul><li>米国の指標・会合は、日本では夜〜翌朝になります。この表は<strong>日本時間の日付</strong>で並べています（米国の日付はメモ欄）。</li>
    <li>米国は2027年3月14日から夏時間になり、日本時間では1時間早まります（雇用統計・CPIは22:30→21:30）。</li>
    <li>SQは「第2金曜日」というルールから日付を出しています（その日が東証の休業日なら前営業日）。</li>
    <li>予定は変更されることがあります。確認できていない予定（日銀短観・米GDP・PCEなど）は載せていません。投資の判断は、ご自身の責任でお願いします。</li></ul></section>

  <script>
  (function() {{
    var today = new Date(new Date().getTime() + 9*3600*1000).toISOString().slice(0,10);
    document.querySelectorAll('.cal-cell[data-date]').forEach(function(c) {{
      var d = c.getAttribute('data-date');
      if (d === today) c.classList.add('today'); else if (d < today) c.classList.add('past');
    }});
    document.querySelectorAll('.ev-row[data-date]').forEach(function(r) {{
      if (r.getAttribute('data-date') < today) r.classList.add('past');
    }});
    var btns = document.querySelectorAll('.legend-btn');
    function apply() {{
      var on = {{}};
      btns.forEach(function(b) {{ on[b.getAttribute('data-cat')] = b.classList.contains('on'); b.setAttribute('aria-pressed', on[b.getAttribute('data-cat')]); }});
      document.querySelectorAll('[data-cat]').forEach(function(el) {{
        if (el.classList.contains('legend-btn')) return;
        el.style.display = on[el.getAttribute('data-cat')] ? '' : 'none';
      }});
    }}
    btns.forEach(function(b) {{ b.addEventListener('click', function() {{ b.classList.toggle('on'); apply(); }}); }});
  }})();
  </script>

  <footer class="footer">
    <p>{render.SITE_NAME_A}{render.SITE_NAME_B}は、公開データと報道をもとにまとめている市場概況です。特定の銘柄の売買を推奨するものではありません。
      ／ <a href="{render.esc(a_url)}">過去の記事一覧</a> ／ <a href="{render.esc(g_url)}">金融用語辞典</a>
      ／ <a href="{render.esc(render.privacy_url())}">プライバシーポリシー</a></p>
  </footer>
"""
    return render.page_shell(
        f"主要イベントカレンダー（FOMC・日銀・米雇用統計・CPI・SQ）— {render.SITE_NAME_A}{render.SITE_NAME_B}", body,
        description="FOMC・日銀会合・米雇用統計・米CPI・SQ・東証の休場日など、相場が動きやすい主要イベントの日程を、日本時間でひと目で確認できるカレンダーです。日付は公式サイトで確認したものだけ。",
        standalone=True, canonical_path=CAL_URL)


# ------------------------------------------------------------------ CSS
CSS = """
  /* ---- 経済カレンダー ---- */
  :root { --c-cb:#2B6CB0; --c-us:#B7791F; --c-jp:#2F855A; --c-mk:#718096; }
  @media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { --c-cb:#6FA0D6; --c-us:#E0A44A; --c-jp:#5DB98A; --c-mk:#9AA8B8; } }
  :root[data-theme="dark"] { --c-cb:#6FA0D6; --c-us:#E0A44A; --c-jp:#5DB98A; --c-mk:#9AA8B8; }
  .cat-cb { --c: var(--c-cb); } .cat-us { --c: var(--c-us); } .cat-jp { --c: var(--c-jp); } .cat-mk { --c: var(--c-mk); }
  .cal-tools { display:flex; flex-wrap:wrap; gap:10px 16px; align-items:center; margin-top:14px; }
  .legend { display:flex; flex-wrap:wrap; gap:8px; }
  .legend-btn { font:inherit; font-size:13px; border:1.5px solid var(--c); color: var(--c); background: transparent; border-radius:999px;
    padding:5px 13px; cursor:pointer; }
  .legend-btn.on { background: var(--c); color:#fff; }
  .ics-link { font-size:13px; }
  .cal-month { margin: 34px 0; }
  .cal-month h2 { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-size:24px; margin:0 0 12px; }
  .cal-grid { border:1px solid var(--line); border-radius:12px; overflow:hidden; background: var(--surface); }
  .cal-head, .cal-body { display:grid; grid-template-columns: repeat(7, minmax(0,1fr)); }
  .cal-dow { text-align:center; font-size:12px; padding:6px 0; background: var(--surface-2); color: var(--ink-soft); border-bottom:1px solid var(--line); }
  .cal-dow.sun, .cal-day-sun { color: var(--up); } .cal-dow.sat { color: var(--down); }
  .cal-cell { min-height:92px; padding:4px 5px 6px; border-right:1px solid var(--line); border-bottom:1px solid var(--line); position:relative; }
  .cal-cell:nth-child(7n) { border-right:none; }
  .cal-out { background: var(--surface-2); opacity:.45; }
  .cal-day { font-family:'IBM Plex Mono',monospace; font-size:12.5px; color: var(--ink-soft); }
  .cal-cell.sun .cal-day { color: var(--up); } .cal-cell.sat .cal-day { color: var(--down); }
  .cal-cell.past { opacity:.55; }
  .cal-cell.today { background: color-mix(in srgb, var(--brand) 9%, var(--surface)); box-shadow: inset 0 0 0 2px var(--brand); opacity:1; }
  .chips { display:flex; flex-direction:column; gap:3px; margin-top:3px; }
  .chip { display:block; font-size:11px; line-height:1.35; padding:1px 5px; border-radius:4px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
    color:#fff; background: var(--c); }
  .chip.imp-2 { background: color-mix(in srgb, var(--c) 18%, var(--surface)); color: var(--ink); border-left:3px solid var(--c); }
  .chip.imp-1 { background: transparent; color: var(--ink-soft); border-left:3px solid var(--c); }
  .dots { display:none; gap:3px; margin-top:4px; flex-wrap:wrap; }
  .dot { width:7px; height:7px; border-radius:50%; background: var(--c); display:inline-block; }
  .ev-details { margin-top:14px; }
  .ev-details summary { cursor:pointer; font-size:14px; color: var(--brand); padding:6px 0; }
  .ev-list { list-style:none; margin:6px 0 0; padding:0; }
  .ev-row { display:grid; grid-template-columns: 112px minmax(0,1fr); gap:14px; padding:12px 0; border-top:1px solid var(--line); }
  .ev-row.past { opacity:.55; }
  .ev-date { display:block; font-weight:600; font-size:15px; } .ev-date.sun { color: var(--up); } .ev-date.sat { color: var(--down); }
  .ev-time { display:block; font-size:12px; color: var(--ink-faint); margin-top:2px; }
  .ev-title { margin:0; font-weight:600; font-size:15.5px; line-height:1.55; }
  .ev-cat { display:inline-block; font-size:11px; font-weight:500; color:#fff; background: var(--c); border-radius:4px; padding:0 6px; margin-right:8px; vertical-align:1px; }
  .ev-star { margin-left:8px; color:#E0A12B; font-size:12.5px; letter-spacing:.05em; }
  .ev-note { margin:2px 0 0; font-size:13.5px; color: var(--ink-soft); line-height:1.6; }
  .ev-src { margin:3px 0 0; font-size:11.5px; color: var(--ink-faint); } .ev-src a { color: var(--ink-faint); }
  .cal-note { margin: 40px 0; background: var(--surface-2); border-radius:10px; padding:18px 22px; font-size:14px; }
  .cal-note h2 { font-size:15px; margin:0 0 8px; } .cal-note ul { margin:0; padding-left:1.2em; } .cal-note li { margin-bottom:6px; }
  @media (max-width: 640px) {
    .cal-cell { min-height:52px; padding:3px 3px 4px; }
    .chips { display:none; } .dots { display:flex; }
    .cal-day { font-size:12px; }
    .ev-row { grid-template-columns: 1fr; gap:4px; padding:11px 0; }
    .ev-when { display:flex; gap:10px; align-items:baseline; }
  }

  /* ---- トップの「これからの主要イベント」 ---- */
  .upcoming { margin: 0 0 22px; background: var(--surface); border:1px solid var(--line); border-radius:14px; padding:14px 18px 8px; }
  .up-head { display:flex; justify-content:space-between; align-items:baseline; gap:10px; margin-bottom:4px; flex-wrap:wrap; }
  .up-label { font-family:'IBM Plex Mono',monospace; font-size:12px; letter-spacing:0.08em; color: var(--brand); margin:0; }
  .up-more { font-size:13px; }
  .up-list { list-style:none; margin:0; padding:0; }
  .up-row { display:grid; grid-template-columns: 78px 52px minmax(0,1fr) auto auto; gap:10px; align-items:baseline; padding:8px 0; border-top:1px solid var(--line); font-size:14.5px; }
  .up-row:first-child { border-top:none; }
  .up-date { font-family:'IBM Plex Mono',monospace; font-size:13px; font-weight:600; }
  .up-when { font-size:11.5px; color: var(--ink-faint); }
  .up-title { font-weight:600; border-left:3px solid var(--c); padding-left:8px; min-width:0; }
  .up-long { font-weight:400; font-size:12.5px; color: var(--ink-soft); }
  .up-time { font-size:12px; color: var(--ink-faint); white-space:nowrap; }
  .up-star { color:#E0A12B; font-size:12px; white-space:nowrap; }
  @media (max-width: 560px) {
    .up-row { grid-template-columns: 70px minmax(0,1fr) auto; row-gap:0; }
    .up-when { display:none; } .up-long { display:none; } .up-time { display:none; }
  }
"""
