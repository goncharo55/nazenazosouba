"""含み損メーター（日経225）の画面。データは underwater.py が作る data/underwater_latest.json。

数字はすべて「推定」。画面にもそう書く。
"""
from __future__ import annotations

from datetime import date

import render
import underwater
import visuals

URL = "/underwater.html"


def available() -> bool:
    return underwater.LATEST.exists()


def _pct(v: float, d: int = 1) -> str:
    return f"{v * 100:.{d}f}%"


def level_text(v: float) -> tuple[str, str]:
    """(短い見出し, ひとこと)。助言ではなく、きょうの状態の言い換え。"""
    if v < 0.15:
        return "含み損はごく少ない", "日経225を持っている人の大半は、含み益の状態と推定されます。"
    if v < 0.25:
        return "含み損は少なめ", "含み損の人は全体の1〜2割台。多くは含み益の状態と推定されます。"
    if v < 0.35:
        return "含み損はおよそ3割", "保有株のおよそ3割が含み損と推定されます。"
    return "含み損が多い", "保有株の3割を超える分が含み損と推定されます。相場が大きく下げたあとに増えやすい数字です。"


def _stats(series: list) -> dict:
    vals = [v for _, v in series]
    today = vals[-1]
    def back(n):
        return vals[-1 - n] if len(vals) > n else None
    below = sum(1 for v in vals if v < today)
    return {"today": today, "d1": (today - vals[-2]) * 100 if len(vals) > 1 else None,
            "w1": back(5), "m1": back(21), "max": max(vals), "min": min(vals),
            "max_d": series[vals.index(max(vals))][0], "min_d": series[vals.index(min(vals))][0],
            "more_days": len(vals) - below - 1, "n": len(vals), "avg": sum(vals) / len(vals)}


def _chart(series: list, alerts: dict) -> str:
    W, H, L, R, T, B = 820, 250, 44, 14, 14, 30
    vals = [v for _, v in series]
    ymax = max(0.5, (int(max(vals) * 10) + 1) / 10)
    n = len(series)
    x = lambda i: L + (W - L - R) * i / (n - 1)
    y = lambda v: T + (H - T - B) * (1 - v / ymax)
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(series))
    area = f"{x(0):.1f},{H - B} {pts} {x(n - 1):.1f},{H - B}"
    grid = "".join(f'<line x1="{L}" x2="{W - R}" y1="{y(g / 100):.1f}" y2="{y(g / 100):.1f}" class="ch-grid"/>'
                   f'<text x="{L - 6}" y="{y(g / 100) + 4:.1f}" class="ch-ylab" text-anchor="end">{g}%</text>'
                   for g in range(0, int(ymax * 100) + 1, 10))
    # 月の目盛り
    labs, seen = [], set()
    for i, (d, _) in enumerate(series):
        ym = d[:7]
        if ym not in seen:
            seen.add(ym)
            if i > 4 and (int(ym[5:]) % 2 == 1 or ym == series[-1][0][:7]):
                labs.append(f'<text x="{x(i):.1f}" y="{H - 10}" class="ch-xlab" text-anchor="middle">{int(ym[:4]) % 100}/{int(ym[5:])}</text>')
    dots = "".join(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="3.2" class="ch-alert"><title>{d}：{v * 100:.1f}%</title></circle>'
                   for i, (d, v) in enumerate(series) if d in alerts and any(k.startswith("jump") for k in alerts[d]["kinds"]))
    lx, ly = x(n - 1), y(vals[-1])
    imax, imin = vals.index(max(vals)), vals.index(min(vals))
    ann = (f'<text x="{x(imax):.1f}" y="{y(vals[imax]) - 7:.1f}" class="ch-ann" text-anchor="middle">最高 {vals[imax] * 100:.1f}%</text>'
           f'<text x="{x(imin):.1f}" y="{y(vals[imin]) + 16:.1f}" class="ch-ann" text-anchor="middle">最低 {vals[imin] * 100:.1f}%</text>')
    return (f'<svg class="uw-chart" viewBox="0 0 {W} {H}" role="img" aria-label="含み損の割合の推移（推定）">{grid}{"".join(labs)}'
            f'<polygon points="{area}" class="ch-area"/><polyline points="{pts}" class="ch-line" fill="none"/>{dots}{ann}'
            f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" class="ch-now"/></svg>')


def _bar(v: float) -> str:
    return f'<span class="bar"><i style="width:{v * 100:.1f}%"></i></span>'


def _rank_list(stocks: list, title: str, note: str) -> str:
    rows = "".join(f'<li><span class="rk-name">{render.esc(s["name"])}<small>{s["code"]}</small></span>{_bar(s["under"])}'
                   f'<span class="rk-pct">{_pct(s["under"], 0)}</span></li>' for s in stocks)
    return f'<div class="rk"><h3>{title}</h3><p class="rk-note">{note}</p><ol>{rows}</ol></div>'


def _table(stocks: list) -> str:
    rows = []
    for s in stocks:
        pl = (s["price"] / s["avg_cost"] - 1) * 100 if s["avg_cost"] else 0
        rows.append(f'<tr data-name="{render.esc(s["name"])} {s["code"]}"><td class="t-name">{render.esc(s["name"])}<small>{s["code"]}</small></td>'
                    f'<td data-v="{s["under"]:.4f}" class="t-under">{_bar(s["under"])}<span>{_pct(s["under"], 0)}</span></td>'
                    f'<td data-v="{s["avg_cost"]}" class="t-cost">{s["avg_cost"]:,.0f}</td><td data-v="{s["price"]}" class="t-px">{s["price"]:,.0f}</td>'
                    f'<td data-v="{pl:.2f}" class="t-pl {"up" if pl >= 0 else "down"}">{pl:+.0f}%</td></tr>')
    return ('<div class="uw-tools"><input id="uwSearch" type="search" placeholder="銘柄名・コードで探す（例：ソフトバンク、9984）" aria-label="銘柄を探す"></div>'
            '<div class="uw-tablewrap"><table class="uw-table" id="uwTable"><thead><tr>'
            '<th data-k="0">銘柄</th><th data-k="1" class="sorted">含み損の割合 ▼</th><th data-k="2" class="t-cost">推定の平均取得価格</th>'
            '<th data-k="3" class="t-px">現在値</th><th data-k="4">平均的な損益</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>')


def page_html() -> str:
    j = underwater.load_latest()
    series, stocks = j["series"], j["stocks"]
    alerts = underwater.load_alerts()
    st = _stats(series)
    head, sub = level_text(st["today"])
    d = date.fromisoformat(j["date"])
    d1 = st["d1"]
    cmp_ = lambda lab, v: (f'<div class="uw-cmp"><span>{lab}</span><b>{_pct(v)}</b><em class="{"up" if st["today"] - v >= 0 else "down"}">'
                           f'{(st["today"] - v) * 100:+.1f}pt</em></div>' if v is not None else "")
    top = stocks[:10]
    low = sorted(stocks, key=lambda s: s["under"])[:10]
    # 時価総額が大きいのに含み損が多い銘柄（指数への影響が大きい）
    big = sorted([s for s in stocks if s["w"] >= 0.01], key=lambda s: -s["under"])[:8]
    # きょうのひとこと（キャラ）
    n_txt = f'<span class="num">{_pct(st["today"], 1)}</span>'
    lines = [("zunda", "surprise" if st["today"] >= 0.35 else ("happy" if st["today"] < 0.2 else "think"),
              f"日経225の保有株のうち、{n_txt}が含み損なのだ。みんなの{round(st['today'] * 10)}割くらいが、いま損をしている計算なのだ。"),
             ("metan", "think", f"前日より<span class=\"num\">{abs(d1):.1f}ポイント</span>{'増え' if d1 >= 0 else '減り'}、過去1年の最高は"
                                f"<span class=\"num\">{_pct(st['max'], 1)}</span>、最低は<span class=\"num\">{_pct(st['min'], 1)}</span>よ。"
                                "どれも出来高から割り出した推定値だから、目安として見てね。")]
    body = f"""
  {render.masthead("含み損メーター", render.archive_url(), render.glossary_url(), page="underwater")}

  <section class="hero">
    <p class="eyebrow">Underwater Meter</p>
    <h1 class="headline">含み損メーター（日経225）</h1>
    <p style="color:var(--ink-soft); max-width:66ch;">いま日経225の株を持っている人の、どれくらいが含み損なのか。毎日の出来高と値動きから<strong>推定</strong>しました（{render.format_jp_date(j['date'])}の終値時点）。
    実際の保有者の取得価格ではなく、人数ではなく株数ベースの推定値です。</p>
  </section>

  <section class="uw-meter">
    <p class="uw-label">日経225を構成する{j['n']}銘柄・時価総額で重みづけ</p>
    <div class="uw-big"><span class="num">{st['today'] * 100:.1f}</span><span class="uw-unit">%</span><span class="uw-head">{render.esc(head)}</span></div>
    <p class="uw-sub">{render.esc(sub)}</p>
    <div class="uw-gauge" role="img" aria-label="含み損の割合 {st['today'] * 100:.1f}%"><div class="g-fill" style="width:{st['today'] * 100:.1f}%"></div>
      <div class="g-mark" style="left:{st['today'] * 100:.1f}%"></div><span class="g-0">0%</span><span class="g-50">50%</span><span class="g-100">100%</span></div>
    <div class="uw-cmps">{cmp_("前日", series[-2][1])}{cmp_("1週間前", st["w1"])}{cmp_("1か月前", st["m1"])}</div>
    <p class="uw-pos">過去{st['n']}営業日のうち、きょうより含み損が多かった日は{st['more_days']}日。1年の最高は{_pct(st['max'])}（{render.format_jp_date(st['max_d'])}）、最低は{_pct(st['min'])}（{render.format_jp_date(st['min_d'])}）です。</p>
  </section>

  {visuals.render_lines(lines, "きょうのひとこと")}

  <section class="uw-section">
    <h2>この1年の推移（推定）</h2>
    {_chart(series, alerts)}
    <p class="uw-cap"><span style="color:#E0A12B">●</span> は、前日から5ポイント以上動いた日です。日経平均が急に下がった日に、含み損が一気に増える傾向があります。</p>
  </section>

  <section class="uw-section">
    <h2>銘柄ごとの含み損</h2>
    <div class="rk-grid">
      {_rank_list(top, "含み損の割合が高い10銘柄", "いまの株価より高い価格で買った人が多い銘柄")}
      {_rank_list(low, "ほとんど含み益の10銘柄", "いまの株価が、買った人の多くの価格より高い銘柄")}
    </div>
    <h3 class="uw-sub3">指数への影響が大きい銘柄（時価総額の上位で含み損が多い）</h3>
    <ul class="big-list">{"".join(f'<li><b>{render.esc(s["name"])}</b>（{s["code"]}）　含み損 {_pct(s["under"], 0)}・指数に占める割合 {s["w"] * 100:.1f}%</li>' for s in big)}</ul>
    <h3 class="uw-sub3">全{j['n']}銘柄の一覧（見出しをクリックで並べ替え）</h3>
    {_table(stocks)}
  </section>

  <section class="cal-note"><h2>求め方と注意（かならずお読みください）</h2>
    <ul>
    <li><strong>求め方</strong>：銘柄ごとに、毎日の出来高を発行済み株式数で割った割合だけ保有者が入れ替わると考え、その日の売買価格（安値〜高値）で買った人が増えるとして、過去3年ぶんを積み上げます。古い保有者は同じ割合だけ薄まります。きょうの株価より高い価格で買った分を「含み損」とみなし、{j['n']}銘柄を時価総額で重みづけして合計しています。</li>
    <li><strong>これは推定です</strong>。実際の保有者の取得価格を集めたデータではありません。また「保有者の何割」ではなく「保有株の何割」（株数ベース）です。</li>
    <li>持ち合い株の多い銘柄は、保有者の入れ替わりが実際より遅く見えます。配当・信用取引・NISAなどの事情は織り込めていません。計算の出発点（3年前）の保有者の分布は、時間がたつと薄まりますが、わずかに残ります（中央値で{_pct(j['unknown_median'], 1)}）。</li>
    <li>相場の上げ下げに応じて数字が大きく動く日があります。株価が、多くの人の取得価格が集まっている水準をまたぐと、一気に増減するためです。</li>
    <li>特定の銘柄の売買をすすめるものではありません。投資の判断は、ご自身の責任でお願いします。</li>
    </ul></section>

  <script>
  (function() {{
    var t = document.getElementById('uwTable'), body = t.tBodies[0];
    var rows = Array.prototype.slice.call(body.rows);
    var inp = document.getElementById('uwSearch');
    inp.addEventListener('input', function() {{
      var q = inp.value.trim().toLowerCase();
      rows.forEach(function(r) {{ r.style.display = (!q || r.getAttribute('data-name').toLowerCase().indexOf(q) >= 0) ? '' : 'none'; }});
    }});
    var dir = {{}};
    t.tHead.querySelectorAll('th').forEach(function(th) {{
      th.addEventListener('click', function() {{
        var k = parseInt(th.getAttribute('data-k'), 10);
        dir[k] = dir[k] === 'desc' ? 'asc' : 'desc';
        rows.sort(function(a, b) {{
          var x, y;
          if (k === 0) {{ x = a.cells[0].textContent; y = b.cells[0].textContent; return dir[k] === 'asc' ? x.localeCompare(y, 'ja') : y.localeCompare(x, 'ja'); }}
          x = parseFloat(a.cells[k].getAttribute('data-v')); y = parseFloat(b.cells[k].getAttribute('data-v'));
          return dir[k] === 'asc' ? x - y : y - x;
        }});
        rows.forEach(function(r) {{ body.appendChild(r); }});
        t.tHead.querySelectorAll('th').forEach(function(h) {{ h.classList.remove('sorted'); h.textContent = h.textContent.replace(/ [▲▼]$/, ''); }});
        th.classList.add('sorted'); th.textContent += dir[k] === 'asc' ? ' ▲' : ' ▼';
      }});
    }});
  }})();
  </script>

  <footer class="footer">
    <p>{render.SITE_NAME_A}{render.SITE_NAME_B}は、公開データをもとにまとめている市場概況です。特定の銘柄の売買を推奨するものではありません。
      ／ <a href="{render.esc(render.archive_url())}">過去の記事一覧</a> ／ <a href="{render.esc(render.glossary_url())}">金融用語辞典</a>
      ／ <a href="{render.esc(render.privacy_url())}">プライバシーポリシー</a></p>
  </footer>
"""
    return render.page_shell(
        "含み損メーター（日経225）— いま株を持っている人の何割が含み損か（推定）｜なぜなぞ相場", body,
        description=f"日経225の保有株のうち、どれくらいが含み損かを毎日の出来高から推定。{render.format_jp_date(j['date'])}時点は{st['today'] * 100:.1f}%。1年の推移と銘柄別の一覧つき（推定値）。",
        standalone=True, canonical_path=URL)


CSS = """
  /* ---- 含み損メーター ---- */
  .uw-meter { background: var(--surface); border:1px solid var(--line); border-radius:16px; padding:22px 24px 18px; box-shadow: var(--shadow); margin:0 0 24px; }
  .uw-label { font-size:12.5px; color: var(--ink-faint); margin:0 0 4px; }
  .uw-big { display:flex; align-items:baseline; gap:8px; flex-wrap:wrap; }
  .uw-big .num { font-size:64px; font-weight:600; line-height:1; color: var(--down); }
  .uw-unit { font-size:26px; color: var(--down); }
  .uw-head { font-size:19px; font-weight:600; margin-left:12px; }
  .uw-sub { margin:6px 0 14px; color: var(--ink-soft); }
  .uw-gauge { position:relative; height:16px; border-radius:999px; background: var(--surface-2); border:1px solid var(--line); margin:6px 0 30px; }
  .g-fill { height:100%; border-radius:999px; background: linear-gradient(90deg, color-mix(in srgb, var(--down) 45%, var(--surface)), var(--down)); }
  .g-mark { position:absolute; top:-5px; width:4px; height:24px; background: var(--ink); border-radius:2px; transform:translateX(-2px); }
  .uw-gauge span { position:absolute; top:20px; font-size:11px; color: var(--ink-faint); }
  .g-0 { left:0; } .g-50 { left:50%; transform:translateX(-50%); } .g-100 { right:0; }
  .uw-cmps { display:flex; gap:12px; flex-wrap:wrap; margin-bottom:10px; }
  .uw-cmp { background: var(--surface-2); border-radius:10px; padding:8px 14px; display:flex; gap:10px; align-items:baseline; font-size:13px; }
  .uw-cmp b { font-family:'IBM Plex Mono',monospace; font-size:15px; } .uw-cmp em { font-style:normal; font-family:'IBM Plex Mono',monospace; font-size:12.5px; }
  .uw-cmp em.up { color: var(--up); } .uw-cmp em.down { color: var(--down); }
  .uw-pos { font-size:13px; color: var(--ink-soft); margin:6px 0 0; }
  .uw-section { margin: 36px 0; } .uw-section h2 { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-size:23px; margin:0 0 12px; }
  .uw-sub3 { font-size:15px; margin:26px 0 8px; }
  .uw-chart { width:100%; height:auto; background: var(--surface); border:1px solid var(--line); border-radius:12px; }
  .ch-grid { stroke: var(--line); stroke-width:1; } .ch-ylab, .ch-xlab { font-size:11px; fill: var(--ink-faint); font-family:'IBM Plex Mono',monospace; }
  .ch-line { stroke: var(--down); stroke-width:2; stroke-linejoin:round; } .ch-area { fill: var(--down); opacity:.10; }
  .ch-now { fill: var(--down); stroke: var(--surface); stroke-width:2; } .ch-alert { fill:#E0A12B; stroke: var(--surface); stroke-width:1; }
  .ch-ann { font-size:11px; fill: var(--ink-soft); font-family:'IBM Plex Mono',monospace; }
  .uw-cap { font-size:12.5px; color: var(--ink-faint); margin:8px 0 0; }
  .rk-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(300px,1fr)); gap:18px; }
  .rk { background: var(--surface); border:1px solid var(--line); border-radius:12px; padding:14px 16px 8px; }
  .rk h3 { font-size:15px; margin:0 0 2px; } .rk-note { font-size:12.5px; color: var(--ink-faint); margin:0 0 8px; }
  .rk ol { list-style:none; margin:0; padding:0; } .rk li { display:grid; grid-template-columns: minmax(0,1fr) 90px 40px; gap:10px; align-items:center; padding:6px 0; border-top:1px solid var(--line); font-size:14px; }
  .rk-name small, .t-name small { display:block; font-size:11px; color: var(--ink-faint); font-family:'IBM Plex Mono',monospace; }
  .rk-pct { text-align:right; font-family:'IBM Plex Mono',monospace; font-size:13px; }
  .bar { display:block; height:7px; border-radius:4px; background: var(--surface-2); overflow:hidden; } .bar i { display:block; height:100%; background: var(--down); }
  .big-list { margin:0; padding-left:1.2em; font-size:14.5px; } .big-list li { margin-bottom:4px; }
  .uw-tools { margin:8px 0 10px; } #uwSearch { width:100%; max-width:420px; padding:10px 14px; border:1px solid var(--line); border-radius:999px; background: var(--surface); color: var(--ink); font:inherit; font-size:14px; }
  .uw-tablewrap { max-height:560px; overflow:auto; border:1px solid var(--line); border-radius:12px; background: var(--surface); }
  .uw-table { border-collapse:collapse; width:100%; font-size:14px; }
  .uw-table th { position:sticky; top:0; background: var(--surface-2); text-align:left; font-size:12.5px; font-weight:600; padding:9px 12px; cursor:pointer; white-space:nowrap; border-bottom:1px solid var(--line); }
  .uw-table td { padding:8px 12px; border-top:1px solid var(--line); vertical-align:middle; }
  .t-under { min-width:150px; } .t-under .bar { display:inline-block; width:90px; margin-right:8px; vertical-align:middle; } .t-under span { font-family:'IBM Plex Mono',monospace; font-size:13px; }
  .t-cost, .t-px, .t-pl { font-family:'IBM Plex Mono',monospace; text-align:right; } .t-pl.up { color: var(--up); } .t-pl.down { color: var(--down); }
  @media (max-width: 600px) {
    .uw-cmps { display:grid; grid-template-columns: repeat(3, 1fr); gap:8px; } .uw-cmp { flex-direction:column; gap:2px; padding:8px 10px; align-items:flex-start; }
    .uw-big .num { font-size:52px; } .uw-head { margin-left:0; font-size:17px; } .uw-meter { padding:18px 16px 14px; }
    .uw-table .t-cost, .uw-table th.t-cost { display:none; } .t-under .bar { width:60px; }
    .rk li { grid-template-columns: minmax(0,1fr) 60px 36px; }
  }
"""
