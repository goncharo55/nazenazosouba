"""「どこで買える？」の小さな案内ページ（docs/guide/）。build_site.py から呼ばれる。

記事を読んで「やってみたい」と思った人が、口座を開く直前に調べることに答えるページ。
- 正面からの証券会社比較はしない。話題ごとに、取り扱いのある口座を1つ例に出すだけ。
- 手数料などの数字は、各社の公式ページで確かめた値だけを COSTS_* に書く（確かめた日を CHECKED に）。
  変わったら直す。確かめられない数字は書かない。
- 値動きの数字は、サイトのマスタ（data/history.json＋最新の market_*.json）から計算する。
- 売買をすすめない・断定しない。広告は affiliate.py の1枠（PR表記つき）だけ。
"""
import json
from pathlib import Path

import affiliate
import render
from render import esc, masthead, page_shell, SITE_NAME_A, SITE_NAME_B

NAME = SITE_NAME_A + SITE_NAME_B
BASE = Path(__file__).parent
CHECKED = "2026年12月7日"

# DMM 株の公式ページ（https://kabu.dmm.com/commission/ ・ /us/ ・ /us/stock/etf/）で確かめた内容
DMM_US_COSTS = [
    ("米国株・米国ETFの取引手数料", "約定金額 × 0.495%（税込）。約定金額2.22ドル以下は0ドル、上限は22ドル"),
    ("円のまま買うとき（円貨決済）", "上の手数料 × 適用為替レート（買うときはTTS）"),
    ("先にドルに替えるとき（外貨決済）の為替コスト", "1ドルあたり25銭（片道）"),
    ("NISA口座の取引手数料", "国内株式・米国株式とも無料"),
    ("口座の開設・管理、出金", "0円"),
    ("取引できるまで", "最短即日（本人確認がすぐ終わった場合。休業日や、申込内容に不備があるときを除く）"),
]


def guide_url(slug: str) -> str:
    return f"{render.SITE_ROOT}/guide/{slug}.html"


def _series(ticker: str) -> list:
    """マスタの終値（history.json に、最新の market_*.json の分を足す）"""
    h = json.loads((BASE / "data" / "history.json").read_text(encoding="utf-8")).get(ticker, [])
    files = sorted((BASE / "data").glob("market_*.json"))
    if files:
        m = json.loads(files[-1].read_text(encoding="utf-8"))
        h = {d: v for d, v in h} | {d: v for d, v in m.get("history", {}).get(ticker, [])}
        h = sorted(h.items())
    return [(d, v) for d, v in h if v is not None]


def _md(d: str) -> str:
    y, m, dd = d.split("-")
    return f"{int(y)}年{int(m)}月{int(dd)}日"


def _cost_table(rows) -> str:
    trs = "".join(f"<tr><th>{esc(a)}</th><td>{esc(b)}</td></tr>" for a, b in rows)
    return f"""<table class="guide-table">{trs}</table>
    <p class="guide-small">DMM 株の公式ページの内容です（{CHECKED}時点）。手数料は変わることがあるので、申し込む前に公式ページでご確認ください。</p>"""


def _page(slug: str, title: str, description: str, eyebrow: str, lead: str, sections: str, topic: str) -> str:
    a_url, g_url = render.archive_url(), render.glossary_url()
    ad = affiliate.box_html(affiliate.for_topic(topic, "2026-12-07"), with_guide=False)
    others = "".join(f'<li><a href="{esc(guide_url(s))}">{esc(t)}</a></li>' for s, t, *_ in GUIDES if s != slug)
    body = f"""
  {masthead("はじめての買い方", a_url, g_url, page="guide")}

  <section class="hero">
    <p class="eyebrow">{esc(eyebrow)}</p>
    <h1 class="headline">{esc(title)}</h1>
    <p style="color:var(--ink-soft); max-width:66ch;">{lead}</p>
  </section>

  <section class="article guide">
{sections}
    {ad}
    <h3>ほかの「どこで買える？」</h3>
    <ul>{others}</ul>
    <p class="guide-small">このページは、金融商品の買い方を説明するためのものです。特定の銘柄・金融商品の売買をすすめるものではありません。投資の判断はご自身でお願いします。</p>
  </section>

  <footer class="footer">
    <p>{NAME}は、公開データと報道をもとに毎営業日まとめている市場概況です。特定の銘柄の売買を推奨するものではありません。</p>
  </footer>
"""
    return page_shell(f"{title} — {NAME}", body, description=description, standalone=True,
                      canonical_path=guide_url(slug))


def soxl_html() -> str:
    sections = f"""
    <div class="guide-answer">
      <p><strong>答え：</strong>SOXLはアメリカの取引所に上場しているETF（上場投資信託）です。日本では、<strong>米国株を取り扱う証券会社の口座</strong>で、ふつうの株と同じように<strong>1株単位</strong>で買えます。</p>
    </div>

    <h3>SOXLってどんなもの？</h3>
    <p>正式な名前は「Direxion デイリー 半導体株 ブル3倍 ETF」。半導体株の指数の<strong>1日の値動きの3倍</strong>をめざすETFです。指数が1日で1%上がれば約3%、1%下がれば約3%下がるように作られています。</p>
    <p>反対に、指数が下がると値上がりする「ベア3倍」（SOXS）もあります。名前が似ているので、注文するときはティッカー（SOXL／SOXS）をよく確かめましょう。</p>

    <h3>「3倍」で気をつけたいこと</h3>
    <p>3倍になるのは<strong>1日ごと</strong>の値動きです。何日も持つと、指数の3倍とはずれていきます。上がって下がってをくり返すと、指数が元の値に戻っても、SOXLは元に戻らないことがあります。</p>
    <table class="guide-table">
      <tr><th></th><td><strong>指数</strong></td><td><strong>3倍のETF</strong></td></tr>
      <tr><th>はじめ</th><td>100</td><td>100</td></tr>
      <tr><th>1日目に指数が+10%</th><td>110</td><td>130（+30%）</td></tr>
      <tr><th>2日目に指数が−10%</th><td>99</td><td>91（−30%）</td></tr>
    </table>
    <p class="guide-small">計算の例です（手数料・経費は入れていません）。指数は−1%なのに、3倍のETFは−9%になります。</p>

    <h3>買うまでの流れ</h3>
    <ol>
      <li><strong>米国株を取り扱う証券口座を開く</strong>（スマホで本人確認書類を撮って申し込むのが一般的です）。</li>
      <li><strong>口座にお金を入れる</strong>。円のまま買える会社と、先にドルに替えて買う会社・買い方があります。</li>
      <li><strong>「SOXL」で検索して、買う株数を入れる</strong>。1株から注文できます。</li>
    </ol>
    <p><strong>最低いくらから？</strong>　1株の値段（ドル）× その時の為替レート ＋ 手数料、が最低の目安です。たとえば株価が仮に30ドル、1ドル＝155円なら、1株およそ4,650円＋手数料です。株価も為替も毎日変わります。</p>

    <h3>例：DMM 株で買う場合の費用</h3>
    <p>当サイトが広告を掲載しているDMM 株では、SOXLを取り扱っています（DMM 株の公式ページの米国ETF売買代金ランキング（2025年4〜6月）で1位と紹介されています）。</p>
    {_cost_table(DMM_US_COSTS[:3] + DMM_US_COSTS[4:])}
    <p class="guide-small">NISAの成長投資枠では、金融庁の説明で「デリバティブ取引を用いた一定の投資信託等」が対象外とされています。レバレッジ型のETFをNISA口座で買えるかは、証券会社の公式ページでご確認ください。</p>
"""
    return _page("soxl", "SOXLはどこで買える？1株単位の買い方・手数料・3倍の注意点",
                 "半導体株の3倍ETF「SOXL」は、米国株を扱う証券口座で1株単位で買えます。買うまでの流れ、最低いくらからの目安、手数料の例、「3倍」の注意点をまとめました。",
                 "Guide", "半導体株のニュースでよく名前が出る「SOXL」。どこで、いくらから買えるのか、買う前に知っておきたい「3倍」のしくみと一緒にまとめました。",
                 sections, "us_stock")


def gold_html() -> str:
    g = _series("GC=F")
    hi = max(g, key=lambda x: x[1])
    after = [x for x in g if x[0] > hi[0]]
    lo = min(after, key=lambda x: x[1]) if after else None
    last = g[-1]
    move = ""
    if lo and lo[1] < hi[1]:
        move = f"""<p>金は「安全資産」と呼ばれますが、値下がりもします。NY金先物（1トロイオンスあたりのドル建て）は、{_md(hi[0])}に{hi[1]:,.1f}ドルをつけたあと、{_md(lo[0])}には{lo[1]:,.1f}ドルまで下がりました（{(lo[1] / hi[1] - 1) * 100:+.1f}%）。{_md(last[0])}は{last[1]:,.1f}ドルです。</p>
    <p>米国の金ETFを円で買う場合は、金の値段に加えて<strong>ドル円の動き</strong>も損益に響きます。</p>"""
    gold_costs = [DMM_US_COSTS[0], DMM_US_COSTS[1], DMM_US_COSTS[2], DMM_US_COSTS[3], DMM_US_COSTS[5]]
    sections = f"""
    <div class="guide-answer">
      <p><strong>答え：</strong>手軽なのは<strong>金ETF</strong>です。証券口座があれば、株と同じように取引所で売買できます。日本の取引所に上場している金ETFと、アメリカに上場している金ETF（SPDR ゴールド・シェア＝GLDなど）があります。</p>
    </div>

    <h3>金を持つ方法は大きく4つ</h3>
    <table class="guide-table">
      <tr><th>金の地金・コイン</th><td>現物を手元に置ける。買う店・売る店で値段が変わり、保管にも気をつかう</td></tr>
      <tr><th>純金積立</th><td>毎月決まった額で少しずつ買う。地金商や証券会社が取り扱う</td></tr>
      <tr><th>金ETF</th><td>取引所に上場していて、株と同じように売買できる。値段がリアルタイムで分かる</td></tr>
      <tr><th>金の投資信託</th><td>1日1回決まる値段で買う。少額から積み立てられるものが多い</td></tr>
    </table>

    <h3>金の値動き</h3>
    {move}

    <h3>金ETFを買うまでの流れ</h3>
    <ol>
      <li><strong>証券口座を開く</strong>。米国の金ETFを買うなら、米国株を取り扱う口座が必要です。</li>
      <li><strong>口座にお金を入れる</strong>。</li>
      <li><strong>銘柄を検索して、株数（口数）を入れる</strong>。米国の金ETFは1株から注文できます。</li>
    </ol>

    <h3>例：DMM 株で米国の金ETFを買う場合の費用</h3>
    <p>当サイトが広告を掲載しているDMM 株では、米国の金ETF「SPDR ゴールド・シェア（GLD）」を取り扱っています。公式ページでは「金現物の値動きに連動する投資成果を目指すETF」と紹介されています。</p>
    {_cost_table(gold_costs)}
    <p class="guide-small">NISA口座で買える銘柄かどうかは、銘柄ごとに証券会社の公式ページでご確認ください。</p>
"""
    return _page("gold-etf", "金に投資するには？金ETFを証券口座で買う方法と手数料",
                 "金に投資する方法（地金・純金積立・金ETF・投資信託）のちがいと、金ETFを証券口座で買うまでの流れ、手数料の例をまとめました。金の値下がりの例も紹介します。",
                 "Guide", "金の値段のニュースを見て「自分も少し持ってみたい」と思ったときに。金を持つ方法のちがいと、金ETFを証券口座で買う流れをまとめました。",
                 sections, "gold")


GUIDES = [
    ("soxl", "SOXLはどこで買える？1株単位の買い方・手数料・3倍の注意点", soxl_html),
    ("gold-etf", "金に投資するには？金ETFを証券口座で買う方法と手数料", gold_html),
]


def build_all(docs: Path) -> list[str]:
    out = docs / "guide"
    out.mkdir(exist_ok=True)
    urls = []
    for slug, _t, fn in GUIDES:
        (out / f"{slug}.html").write_text(fn(), encoding="utf-8")
        urls.append(render.SITE_PUBLIC_URL + guide_url(slug))
    print("wrote guide pages:", ", ".join(s for s, *_ in GUIDES))
    return urls
