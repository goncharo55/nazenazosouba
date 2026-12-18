"""
そうばノート: HTML描画モジュール

役割:
  - build_edition_html(edition: dict) -> str   … 1日分の記事ページ
  - build_archive_html(editions: list[dict], archive_url: str) -> str … バックナンバー一覧ページ

edition dict の形は README.md の「edition JSONの形」を参照。
このモジュール単体では書かない。呼び出し側(日次パイプライン)が
db.get_edition() や自分で組み立てた dict を渡す。
"""
import html as htmlmod
import json
import random
import re
from pathlib import Path
from urllib.parse import quote

import affiliate
import visuals

BASE = Path(__file__).parent
FONTS = BASE / "fonts"

SITE_NAME_A = "なぜなぞ"
SITE_NAME_B = "相場"
TAGLINE = "むずかしい値動きを、やさしい言葉で。"

# サイトのベースパス。独自ドメイン https://nazenazo-souba.com/ の直下で公開するので空。
# （旧URL https://goncharo55.github.io/nazenazosouba/ はGitHubが新ドメインへ転送する）
SITE_ROOT = ""

# Google タグ(GA4)の測定ID。Google Search Console/アナリティクスの管理画面で発行されたもの。
GA_MEASUREMENT_ID = "G-MW5Y5HWBET"

# AdSense のサイト運営者ID（所有権の確認用メタタグ。審査に通ったら広告コードもこのIDで入れる）
ADSENSE_CLIENT = "ca-pub-5921153595051694"


def home_url() -> str:
    return f"{SITE_ROOT}/"


def archive_url() -> str:
    return f"{SITE_ROOT}/archive.html"


def glossary_url() -> str:
    return f"{SITE_ROOT}/glossary.html"


def privacy_url() -> str:
    return f"{SITE_ROOT}/privacy.html"


def term_slug(term: str) -> str:
    """用語を、ファイル名・URLにそのまま使える形にする(日本語はそのまま残し、危険な記号だけ潰す)。"""
    return re.sub(r'[\\/:*?"<>|#%\s]+', "-", term).strip("-")


def term_url(term: str) -> str:
    return f"{SITE_ROOT}/glossary/{quote(term_slug(term))}.html"


def edition_url(edition_date: str) -> str:
    return f"{SITE_ROOT}/editions/{edition_date}.html"


def tag_archive_url(tag: str) -> str:
    """ハッシュタグ(例: "#AI相場")をクリックした先。バックナンバーを ?tag= で絞り込んだ状態で開く。"""
    return f"{archive_url()}?tag={quote(tag.lstrip('#'))}"


def _b64(name):
    return (FONTS / name).read_text(encoding="utf-8")


FONT_CSS = f"""
  @font-face {{
    font-family: 'Newsreader';
    font-style: normal;
    font-weight: 300 700;
    font-display: swap;
    src: url(data:font/woff2;base64,{_b64('newsreader-var.b64.txt')}) format('woff2');
  }}
  @font-face {{
    font-family: 'Newsreader';
    font-style: italic;
    font-weight: 400 600;
    font-display: swap;
    src: url(data:font/woff2;base64,{_b64('newsreader-italic.b64.txt')}) format('woff2');
  }}
  @font-face {{
    font-family: 'IBM Plex Sans';
    font-style: normal;
    font-weight: 100 700;
    font-display: swap;
    src: url(data:font/woff2;base64,{_b64('ibmplexsans-var.b64.txt')}) format('woff2');
  }}
  @font-face {{
    font-family: 'IBM Plex Mono';
    font-style: normal;
    font-weight: 400;
    font-display: swap;
    src: url(data:font/woff2;base64,{_b64('ibmplexmono-400.b64.txt')}) format('woff2');
  }}
  @font-face {{
    font-family: 'IBM Plex Mono';
    font-style: normal;
    font-weight: 500;
    font-display: swap;
    src: url(data:font/woff2;base64,{_b64('ibmplexmono-500.b64.txt')}) format('woff2');
  }}
"""

# 公開サイト用：フォントは /fonts/*.woff2 の別ファイルにして、ページ間でキャッシュさせる
# （以前は全ページにbase64で約23万バイト埋め込んでいて、表示が遅くなっていた。2026-11-23に変更）
FONT_FILES = ["newsreader-var.woff2", "newsreader-italic.woff2", "ibmplexsans-var.woff2",
              "ibmplexmono-400.woff2", "ibmplexmono-500.woff2"]
FONT_CSS_EXT = ""
for _name, _fam, _style, _w in [("newsreader-var", "Newsreader", "normal", "300 700"),
                                ("newsreader-italic", "Newsreader", "italic", "400 600"),
                                ("ibmplexsans-var", "IBM Plex Sans", "normal", "100 700"),
                                ("ibmplexmono-400", "IBM Plex Mono", "normal", "400"),
                                ("ibmplexmono-500", "IBM Plex Mono", "normal", "500")]:
    FONT_CSS_EXT += (f"\n  @font-face {{ font-family: '{_fam}'; font-style: {_style}; font-weight: {_w}; "
                     f"font-display: swap; src: url({SITE_ROOT}/fonts/{_name}.woff2) format('woff2'); }}")
FONT_CSS_EXT += "\n"

BASE_CSS = """
  /* スマホで押しやすく：上の案内・下の共通リンク・用語ページのリストは、押せる範囲を縦44px前後にする */
  .archive-link a, .site-links a { display: inline-block; padding: 10px 2px; }
  .term-section li a { display: inline-block; padding: 8px 0; }
  .index-intro { color: var(--ink-soft); font-size: 15px; line-height: 1.8; margin: 4px 0 8px; }
  :root {
    --ink: #14181B; --ink-soft: #4A5560; --ink-faint: #7C8790;
    --paper: #F5F6F2; --surface: #FFFFFF; --surface-2: #EEF0EA; --line: #DADFD9;
    --brand: #1F3A5F; --brand-strong: #16283F; --brand-soft: #E7ECF2;
    --up: #C23B33; --down: #2B6CB0;
    --shadow: 0 1px 2px rgba(20,24,27,0.04), 0 8px 24px rgba(20,24,27,0.06);
  }
  @media (prefers-color-scheme: dark) {
    :root:not([data-theme="light"]) {
      --ink: #E9ECEE; --ink-soft: #9BA7B0; --ink-faint: #6B7680;
      --paper: #10161B; --surface: #171F26; --surface-2: #1C252D; --line: #29333B;
      --brand: #6FA0D6; --brand-strong: #8FB6E0; --brand-soft: #1B2C3D;
      --up: #E8635A; --down: #4A8AC4;
      --shadow: 0 1px 2px rgba(0,0,0,0.3), 0 8px 24px rgba(0,0,0,0.35);
    }
  }
  :root[data-theme="dark"] {
    --ink: #E9ECEE; --ink-soft: #9BA7B0; --ink-faint: #6B7680;
    --paper: #10161B; --surface: #171F26; --surface-2: #1C252D; --line: #29333B;
    --brand: #6FA0D6; --brand-strong: #8FB6E0; --brand-soft: #1B2C3D;
    --up: #E8635A; --down: #4A8AC4;
    --shadow: 0 1px 2px rgba(0,0,0,0.3), 0 8px 24px rgba(0,0,0,0.35);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--paper); color: var(--ink);
    font-family: 'IBM Plex Sans','Yu Gothic','Hiragino Kaku Gothic ProN','Meiryo',sans-serif;
    font-size: 16px; line-height: 1.75; -webkit-font-smoothing: antialiased;
  }
  ::selection { background: var(--brand-soft); }
  a { color: var(--brand); }
  .wrap { max-width: 920px; margin: 0 auto; padding: 0 20px 64px; }

  .masthead { border-bottom: 1px solid var(--line); padding: 28px 0 18px; margin-bottom: 28px; }
  .masthead-row { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
  .nameplate { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-weight:600;
    font-size: clamp(28px,5vw,38px); letter-spacing:0.01em; margin:0; color: var(--ink); }
  .nameplate span { color: var(--brand); }
  .nameplate a { color: inherit; text-decoration: none; }
  .tagline { font-size:13.5px; color: var(--ink-soft); margin:6px 0 0; }
  .masthead-meta { text-align:right; font-family:'IBM Plex Mono',monospace; font-size:13px; color: var(--ink-faint); line-height:1.6; }
  .archive-link { font-size: 12.5px; margin-top: 6px; }

  .hero { margin-bottom: 36px; }
  .eyebrow { font-family:'IBM Plex Mono',monospace; font-size:12px; letter-spacing:0.08em; color: var(--down);
    text-transform: uppercase; margin:0 0 10px; }
  .headline { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-weight:600;
    font-size: clamp(26px,4.2vw,38px); line-height:1.35; margin:0 0 18px; text-wrap: balance; color: var(--ink); }
  .tags { display:flex; flex-wrap:wrap; gap:8px; margin:0 0 22px; }
  .tag { font-family:'IBM Plex Mono',monospace; font-size:12px; color: var(--ink-soft); background: var(--surface-2);
    border:1px solid var(--line); border-radius:999px; padding:4px 11px; text-decoration:none; transition:border-color .15s,color .15s; }
  .tag:hover { color: var(--brand); border-color: var(--brand); }
  .summary-box { background: var(--surface); border:1px solid var(--line); border-left:3px solid var(--brand);
    border-radius:6px; padding:18px 22px; box-shadow: var(--shadow); }
  .summary-box h2 { font-family:'IBM Plex Sans',sans-serif; font-size:12.5px; letter-spacing:0.08em; text-transform:uppercase;
    color: var(--brand); margin:0 0 10px; }
  .summary-box ul { margin:0; padding-left:1.15em; }
  .summary-box li { margin-bottom:8px; color: var(--ink); }
  .summary-box li:last-child { margin-bottom:0; }

  .ticker-section { margin: 40px 0; }
  .section-label { font-family:'IBM Plex Mono',monospace; font-size:12px; letter-spacing:0.08em; text-transform:uppercase;
    color: var(--ink-faint); margin:0 0 12px; }
  .ticker-strip { display:grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap:10px; }
  .ticker-card { background: var(--surface); border:1px solid var(--line);
    border-radius:8px; padding:12px 14px; }
  .ticker-card .t-name { font-size:15px; font-weight:600; color: var(--ink); margin-bottom:2px; }
  .ticker-card .t-asof { font-size:10.5px; color: var(--ink-faint); margin-bottom:6px; }
  .ticker-card .t-value { font-family:'IBM Plex Mono',monospace; font-variant-numeric: tabular-nums; font-size:22px;
    font-weight:600; color: var(--ink); margin-bottom:4px; }
  .ticker-card .t-value .t-unit { font-family:'IBM Plex Sans',sans-serif; font-size:12.5px; font-weight:400;
    color: var(--ink-soft); margin-left:3px; white-space:nowrap; }
  .ticker-card .t-change { font-family:'IBM Plex Mono',monospace; font-variant-numeric: tabular-nums; font-size:12.5px;
    display:flex; align-items:center; gap:4px; flex-wrap:wrap; }
  .ticker-card .t-change-label { font-family:'IBM Plex Sans',sans-serif; font-size:11px; color: var(--ink-faint);
    margin-right:2px; }
  .t-change.up { color: var(--up); } .t-change.down { color: var(--down); }

  .article { margin: 44px 0; }
  .article h3 { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-size:22px; font-weight:600;
    color: var(--ink); margin:34px 0 12px; padding-bottom:8px; border-bottom:1px solid var(--line); }
  .article h3 .flag { display:inline-block; font-family:'IBM Plex Mono',monospace; font-size:12px; font-weight:500;
    color: var(--brand); background: var(--brand-soft); border-radius:3px; padding:2px 8px; margin-right:10px;
    vertical-align:middle; transform: translateY(-2px); }
  .article p { margin:0 0 16px; max-width:66ch; color: var(--ink); }
  .num { font-family:'IBM Plex Mono',monospace; font-variant-numeric: tabular-nums; }

  .movers-section { margin: 44px 0; }
  .movers-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(280px,1fr)); gap:20px; }
  .movers-panel { background: var(--surface); border:1px solid var(--line); border-radius:8px;
    padding:18px 20px 8px; box-shadow: var(--shadow); }
  .movers-panel h4 { font-family:'IBM Plex Sans',sans-serif; font-size:13px; letter-spacing:0.04em; color: var(--ink-soft);
    margin:0 0 14px; display:flex; justify-content:space-between; gap: 8px; }
  .mover-row { padding:12px 0; border-top:1px solid var(--line); }
  .mover-row:first-of-type { border-top:none; }
  .mover-top { display:flex; align-items:baseline; justify-content:space-between; gap:10px; margin-bottom:6px; }
  .mover-id { display:flex; align-items:baseline; gap:8px; min-width:0; }
  .mover-ticker { font-family:'IBM Plex Mono',monospace; font-size:12px; color: var(--ink-faint); white-space:nowrap; }
  .mover-name { font-size:14.5px; font-weight:500; color: var(--ink); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .mover-pct { font-family:'IBM Plex Mono',monospace; font-variant-numeric: tabular-nums; font-size:14.5px; font-weight:500; white-space:nowrap; }
  .mover-pct.up { color: var(--up); } .mover-pct.down { color: var(--down); }
  .mover-bar-track { height:5px; background: var(--surface-2); border-radius:3px; overflow:hidden; margin-bottom:8px; }
  .mover-bar { height:100%; border-radius:3px; }
  .mover-bar.up { background: var(--up); } .mover-bar.down { background: var(--down); }
  .mover-why { font-size:13.5px; color: var(--ink-soft); line-height:1.6; margin:0; }

  .lesson { margin:48px 0; background: var(--brand-soft); border:1px solid var(--line); border-radius:10px; padding:26px 28px; }
  .lesson-label { font-family:'IBM Plex Mono',monospace; font-size:12px; letter-spacing:0.08em; text-transform:uppercase;
    color: var(--brand); margin:0 0 10px; }
  .lesson h3 { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-weight:600; font-style:italic;
    font-size:22px; margin:0 0 14px; color: var(--ink); }
  .lesson p { margin:0 0 12px; max-width:66ch; color: var(--ink); }
  .lesson p:last-child { margin-bottom:0; }

  .quiz { margin:32px 0 48px; background: var(--surface); border:1px dashed var(--line); border-radius:10px; padding:26px 28px; }
  .quiz-label { font-family:'IBM Plex Mono',monospace; font-size:12px; letter-spacing:0.08em; text-transform:uppercase;
    color: var(--brand); margin:0 0 10px; }
  .quiz h3 { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-weight:600; font-style:italic;
    font-size:20px; margin:0 0 16px; color: var(--ink); }
  .quiz-choices { display:flex; flex-direction:column; gap:8px; margin:0 0 14px; padding:0; list-style:none; }
  .quiz-choice { text-align:left; width:100%; padding:12px 16px; border:1px solid var(--line); border-radius:8px;
    background: var(--surface); color: var(--ink); font-size:15px; font-family:inherit; cursor:pointer; transition:border-color .15s,background .15s; }
  .quiz-choice:hover { border-color: var(--brand); }
  .quiz-choice.is-correct { border-color: var(--up); background: color-mix(in srgb, var(--up) 12%, var(--surface)); font-weight:600; }
  .quiz-choice.is-wrong { border-color: var(--down); background: color-mix(in srgb, var(--down) 10%, var(--surface)); }
  .quiz-result { display:none; font-size:14px; color: var(--ink-soft); border-top:1px solid var(--line); padding-top:14px; margin-top:4px; }
  .quiz-result p { margin:0 0 6px; max-width:66ch; }
  .quiz-result .quiz-verdict { font-weight:600; color: var(--ink); }

  .footer { margin-top:56px; padding-top:22px; border-top:1px solid var(--line); font-size:12.5px; color: var(--ink-faint); line-height:1.8; }
  .footer p { margin:0 0 8px; max-width:70ch; }
  .footer .sources { color: var(--ink-soft); }
  .site-links { margin:18px 0 40px; font-size:12.5px; color: var(--ink-faint); line-height:2; }
  .site-links a { color: var(--ink-soft); }
  .pr-notice { margin:10px 0 0; font-size:11.5px; color: var(--ink-faint); }
  .pr-box { margin:40px 0 0; padding:16px 18px; border:1px solid var(--line); border-radius:10px; background: var(--surface); }
  .pr-box p { margin:0; }
  .pr-head { font-size:13px; color: var(--ink-soft); }
  .pr-box .pr { display:inline-block; font-size:11px; font-weight:700; letter-spacing:0.05em; color: var(--surface);
    background: var(--ink-faint); border-radius:4px; padding:1px 6px; margin-right:8px; vertical-align:1px; }
  .pr-link { margin-top:8px !important; font-size:15px; font-weight:600; }
  .pr-link a { color: var(--brand); }
  .pr-note { margin-top:8px !important; font-size:11.5px; color: var(--ink-faint); line-height:1.6; }
  .guide-link { margin:40px 0 0; font-size:14px; }
  .guide-link + .pr-box { margin-top:12px; }
  .guide-answer { margin:8px 0 24px; padding:14px 18px; border-left:4px solid var(--brand); background: var(--surface); border-radius:6px; }
  .guide-answer p { margin:0; }
  .guide-table { border-collapse:collapse; width:100%; margin:12px 0 6px; font-size:14px; }
  .guide-table th, .guide-table td { border:1px solid var(--line); padding:8px 10px; text-align:left; vertical-align:top; }
  .guide-table th { width:38%; font-weight:600; color: var(--ink-soft); background: var(--surface); }
  .guide-small { font-size:12px; color: var(--ink-faint); line-height:1.7; }

  /* Archive page */
  .archive-list { margin: 20px 0; display: flex; flex-direction: column; }
  .archive-item { display:flex; gap:18px; padding:18px 0; border-top:1px solid var(--line); align-items: baseline; }
  .archive-item:first-child { border-top: none; }
  .archive-date { font-family:'IBM Plex Mono',monospace; font-size:13px; color: var(--ink-faint); white-space:nowrap; min-width: 92px; }
  .archive-title { font-size:15px; color: var(--ink); }
  .archive-title a { color: var(--ink); text-decoration:none; }
  .archive-title a:hover { color: var(--brand); text-decoration:underline; }
  .archive-empty { color: var(--ink-soft); padding: 24px 0; }
  .archive-filter-banner { background: var(--brand-soft); border:1px solid var(--line); border-radius:8px;
    padding:12px 16px; margin: 0 0 8px; font-size:14px; color: var(--ink); }
  .archive-filter-banner p { margin:0; }
  .archive-filter-banner a { margin-left:10px; }

  /* Glossary page */
  .glossary-search-wrap { position: sticky; top: 0; background: var(--paper); padding: 6px 0 16px; z-index: 5; }
  .glossary-search {
    width: 100%; font-family: 'IBM Plex Sans', sans-serif; font-size: 16px; color: var(--ink);
    background: var(--surface); border: 1px solid var(--line); border-radius: 8px;
    padding: 12px 16px; outline: none; box-shadow: var(--shadow);
  }
  .glossary-search:focus { border-color: var(--brand); }
  .glossary-count { font-family: 'IBM Plex Mono', monospace; font-size: 12.5px; color: var(--ink-faint); margin: 10px 0 0; }
  .glossary-list { display: flex; flex-direction: column; }
  .glossary-item { padding: 18px 0; border-top: 1px solid var(--line); }
  .glossary-item:first-child { border-top: none; }
  .glossary-item-head { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; margin-bottom: 6px; }
  .glossary-term { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-weight: 600; font-size: 19px; color: var(--ink); }
  .glossary-reading { font-size: 12px; color: var(--ink-faint); }
  .glossary-category { font-family:'IBM Plex Mono',monospace; font-size: 11px; color: var(--brand); background: var(--brand-soft);
    border-radius: 999px; padding: 2px 10px; }
  .glossary-def { font-size: 14.5px; color: var(--ink-soft); line-height: 1.75; max-width: 66ch; margin: 0; }
  a.glossary-term { text-decoration: none; }
  a.glossary-term:hover { color: var(--brand); text-decoration: underline; }
  .term-crumb { font-size: 13px; color: var(--ink-faint); margin: 0 0 14px; }
  .term-meta { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; margin: 0 0 18px; }
  .term-def { font-size: 17px; line-height: 1.95; max-width: 66ch; margin: 0 0 8px; }
  .term-section { margin: 40px 0 0; }
  .term-section h2 { font-family:'Newsreader','Yu Mincho','Hiragino Mincho ProN',serif; font-size: 19px; margin: 0 0 12px;
    padding-bottom: 8px; border-bottom: 1px solid var(--line); }
  .term-section ul { margin: 0; padding-left: 1.2em; }
  .term-section li { margin: 0 0 8px; font-size: 15px; }
  .term-section .term-date { font-family:'IBM Plex Mono',monospace; font-size: 12.5px; color: var(--ink-faint); margin-right: 8px; }
  .glossary-empty { display: none; color: var(--ink-soft); padding: 40px 0; text-align: center; }

  @media (max-width:560px) {
    .wrap { padding:0 16px 48px; }
    .masthead-meta { text-align:left; }
    .archive-item { flex-direction: column; gap: 4px; }

    /* Market Snapshotはスマホだと1カラム=12段積みで縦に長すぎるので、
       カードを小型化して3カラムに詰める(スクロール量を大きく減らす)。 */
    .ticker-strip { grid-template-columns: repeat(3, 1fr); gap:6px; }
    .ticker-card { padding:8px 8px; }
    .ticker-card .t-name { font-size:10.5px; margin-bottom:1px; }
    .ticker-card .t-asof { font-size:8.5px; margin-bottom:3px; }
    .ticker-card .t-value { font-size:14px; margin-bottom:2px; }
    .ticker-card .t-value .t-unit { font-size:9px; margin-left:1px; }
    .ticker-card .t-change { font-size:9.5px; gap:2px; }
    .ticker-card .t-change-label { font-size:8.5px; }
  }
"""


def esc(s):
    return htmlmod.escape(str(s), quote=False)


def format_jp_date(iso_date: str) -> str:
    """"2026-08-19" -> "2026年8月19日"。マストヘッドの日付表記用(ISO表記に和文の接尾辞を直接足すと読みにくいため)。"""
    y, m, d = (int(x) for x in iso_date.split("-"))
    return f"{y}年{m}月{d}日"


SITE_PUBLIC_URL = "https://nazenazo-souba.com"  # SITE_ROOTと連結してcanonical URLを作る


def _extra_css() -> str:
    import calendar_view  # 循環importを避けるため呼び出し時に読む
    import underwater_view
    import glossary_extra
    import related
    import anxiety_view
    return visuals.CSS + calendar_view.CSS + underwater_view.CSS + glossary_extra.CSS + related.CSS + anxiety_view.CSS


def page_shell(title: str, body: str, description: str = "", standalone: bool = False,
                canonical_path: str | None = None, page_type: str = "website",
                published_date: str | None = None, extra_head: str = "", og_image: str | None = None) -> str:
    """standalone=True で完全なHTMLドキュメント(<!doctype html>から)を出力する。
    GitHub Pagesなど、Artifactラッパーを経由しない配信先ではこちらを使う。
    canonical_path はSITE_ROOTからの絶対パス(例: "/", "/archive.html", "/editions/2026-08-19.html")。
    指定するとcanonical link・OGP・JSON-LDを出力する(SEO用)。"""
    head_extra = f'<meta name="description" content="{esc(description)}">\n  ' if description else ""
    if not standalone:
        return f"""<title>{esc(title)}</title>
<style>
{FONT_CSS}
{BASE_CSS}{_extra_css()}
</style>
<div class="wrap">
{body}
</div>
"""
    seo_tags = ""
    if canonical_path:
        canonical_url = SITE_PUBLIC_URL + canonical_path
        seo_tags = f"""<link rel="canonical" href="{esc(canonical_url)}">
  <meta property="og:type" content="{'article' if page_type == 'article' else 'website'}">
  <meta property="og:site_name" content="{esc(SITE_NAME_A + SITE_NAME_B)}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(canonical_url)}">
  <meta property="og:locale" content="ja_JP">
  <meta property="og:image" content="{esc(SITE_PUBLIC_URL + (og_image or "/og.png"))}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(description)}">
  <meta name="twitter:image" content="{esc(SITE_PUBLIC_URL + (og_image or "/og.png"))}">
"""
        if page_type == "article" and published_date:
            json_ld = (
                '{"@context":"https://schema.org","@type":"NewsArticle",'
                f'"headline":{json.dumps(title, ensure_ascii=False)},'
                f'"description":{json.dumps(description, ensure_ascii=False)},'
                f'"datePublished":{json.dumps(published_date, ensure_ascii=False)},'
                f'"url":{json.dumps(canonical_url, ensure_ascii=False)},'
                + (f'"image":[{json.dumps(SITE_PUBLIC_URL + og_image, ensure_ascii=False)}],' if og_image else '') +
                '"author":{"@type":"Organization","name":' + json.dumps(SITE_NAME_A + SITE_NAME_B, ensure_ascii=False) + '},'
                '"publisher":{"@type":"Organization","name":' + json.dumps(SITE_NAME_A + SITE_NAME_B, ensure_ascii=False) + '}}'
            )
            seo_tags += f'  <script type="application/ld+json">{json_ld}</script>\n'
    seo_tags += extra_head
    ga_tag = f"""<script async src="https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){{dataLayer.push(arguments);}}
    gtag('js', new Date());
    gtag('config', '{GA_MEASUREMENT_ID}');
  </script>
  """
    return f"""<!doctype html>
<html lang="ja">
<head>
  {ga_tag}<meta charset="utf-8">
  <meta name="google-adsense-account" content="{ADSENSE_CLIENT}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="icon" href="{SITE_ROOT}/favicon.ico" sizes="any">
  <link rel="icon" type="image/png" href="{SITE_ROOT}/favicon-32.png" sizes="32x32">
  <link rel="apple-touch-icon" href="{SITE_ROOT}/apple-touch-icon.png">
  <title>{esc(title)}</title>
  <link rel="preload" href="{SITE_ROOT}/fonts/ibmplexsans-var.woff2" as="font" type="font/woff2" crossorigin>
  {head_extra}{seo_tags}<style>
{FONT_CSS_EXT}
{BASE_CSS}{_extra_css()}
  </style>
</head>
<body>
<div class="wrap">
{body}
{site_links()}
</div>
</body>
</html>
"""


def site_links() -> str:
    """全ページの一番下に出す共通リンク（サイトについて・お問い合わせ・プライバシーポリシーなど）。"""
    links = [("サイトについて", f"{SITE_ROOT}/about.html"), ("お問い合わせ", f"{SITE_ROOT}/contact.html"),
             ("プライバシーポリシー・免責事項", privacy_url()), ("過去の記事一覧", archive_url()),
             ("経済カレンダー", f"{SITE_ROOT}/calendar.html"), ("含み損メーター", f"{SITE_ROOT}/underwater.html"),
             ("不安なときに見るページ", f"{SITE_ROOT}/anshin.html"),
             ("金融用語辞典", glossary_url())]
    html = " ／ ".join(f'<a href="{esc(u)}">{esc(t)}</a>' for t, u in links)
    if YOUTUBE_URL:
        html += f' ／ <a href="{esc(YOUTUBE_URL)}" target="_blank" rel="noopener">YouTube</a>'
    return f'<nav class="site-links" aria-label="サイト案内">{html}<br>© {SITE_NAME_A}{SITE_NAME_B}</nav>'


def masthead(date_label: str, archive_url: str | None = None, glossary_url: str | None = None,
             page: str = "edition") -> str:
    """page: 'edition' | 'archive' | 'glossary' — 現在表示中のページ種別(archive/glossaryへの自分自身へのリンクは出さない)。
    サイト名(なぜなぞ相場)自体は常に home_url()、つまり最新記事にリンクする。"""
    home = f'<a href="{esc(home_url())}">{SITE_NAME_A}<span>{SITE_NAME_B}</span></a>'
    nav_links = []
    if archive_url and page != "archive":
        nav_links.append(f'<a href="{esc(archive_url)}">過去の記事一覧</a>')
    if glossary_url and page != "glossary":
        nav_links.append(f'<a href="{esc(glossary_url)}">金融用語辞典</a>')
    if page != "anshin" and (Path(__file__).parent / "data" / "anxiety.json").exists():
        nav_links.append(f'<a href="{esc(SITE_ROOT)}/anshin.html">不安なときに</a>')
    if page != "underwater" and (Path(__file__).parent / "data" / "underwater_latest.json").exists():
        nav_links.append(f'<a href="{esc(SITE_ROOT)}/underwater.html">含み損メーター</a>')
    if page != "calendar":
        nav_links.append(f'<a href="{esc(SITE_ROOT)}/calendar.html">経済カレンダー</a>')
    if page != "practice" and (Path(__file__).parent / "data" / "practice").exists():
        nav_links.append(f'<a href="{esc(SITE_ROOT)}/practice/">今週の実践</a>')
    nav_line = f'<div class="archive-link">{" ／ ".join(nav_links)}</div>' if nav_links else ""
    return f"""<header class="masthead">
    <div class="masthead-row">
      <div>
        <p class="nameplate">{home}</p>
        <p class="tagline">{esc(TAGLINE)}</p>
        <p class="pr-notice">当サイトはアフィリエイト広告（PR）を利用しています</p>
      </div>
      <div class="masthead-meta">
        {esc(date_label)}
        {nav_line}
      </div>
    </div>
  </header>"""


def render_ticker_cards(indices: list[dict], edition_date: str | None = None) -> str:
    cards = []
    for r in indices:
        delta = r.get("delta") or 0
        pct = r.get("pct") or 0
        direction = "up" if delta >= 0 else "down"
        arrow = "▲" if delta >= 0 else "▼"
        sign = "+" if delta >= 0 else ""
        psign = "+" if pct >= 0 else ""
        unit = r.get("unit", "")
        asof = r.get("asof", "")
        spark = ""
        if edition_date:
            vals = visuals.series_for(r.get("ticker", ""), edition_date, r.get("value_text", ""), live=":" in asof)
            if vals:
                spark = f'<div class="t-spark">{visuals.sparkline(vals, delta >= 0)}</div>'
        cards.append(f"""<div class="ticker-card">
        <div class="t-name">{esc(r['name'])}</div>
        {f'<div class="t-asof">{esc(asof)}時点</div>' if asof else ''}
        <div class="t-value">{esc(r['value_text'])}<span class="t-unit">{esc(unit)}</span></div>
        <div class="t-change {direction}"><span class="t-change-label">前日比</span>{arrow} {sign}{delta:,.2f}{esc(unit)} ({psign}{pct:.2f}%)</div>
        {spark}
      </div>""")
    return "\n      ".join(cards)


def render_narrative(sections: list[dict]) -> str:
    out = []
    for s in sections:
        flag = f'<span class="flag">{esc(s["flag"])}</span>' if s.get("flag") else ""
        out.append(f'<h3>{flag}{esc(s["title"])}</h3>')
        for p in s.get("paragraphs", []):
            out.append(f'<p>{p}</p>')  # allow inline <span class="num"> markup, not escaped
    return "\n    ".join(out)


MARKET_LABELS = {
    "JP": ("日本", "日経225構成銘柄より"),
    "US": ("米国", "S&P500構成銘柄より"),
    "GLOBAL": ("為替・商品・暗号資産", "24時間動く主要資産より"),
}


def group_movers(flat_movers: list[dict]) -> dict:
    """DB由来のフラットなmoversリスト([{market,ticker,name,pct,reason,kind}, ...])を
    market別のパネル辞書にまとめる。market の出現順を保つ。"""
    panels = {}
    for m in flat_movers:
        mkt = m.get("market", "GLOBAL")
        if mkt not in panels:
            label, sub = MARKET_LABELS.get(mkt, (mkt, ""))
            panels[mkt] = {"label": label, "sub": sub, "rows": []}
        panels[mkt]["rows"].append(m)
    return panels


def render_movers_panel(panel: dict) -> str:
    rows = panel.get("rows", [])
    if not rows:
        return ""
    max_abs = max(abs(r["pct"]) for r in rows) or 1
    row_html = []
    for r in rows:
        pct = r["pct"]
        direction = "up" if pct >= 0 else "down"
        width = max(6, round(abs(pct) / max_abs * 100))
        psign = "+" if pct >= 0 else ""
        reason = r.get("reason") or ""
        row_html.append(f"""<div class="mover-row">
          <div class="mover-top">
            <div class="mover-id">
              <span class="mover-ticker">{esc(r['ticker'])}</span>
              <span class="mover-name">{esc(r['name'])}</span>
            </div>
            <span class="mover-pct {direction}">{psign}{pct:.2f}%</span>
          </div>
          <div class="mover-bar-track"><div class="mover-bar {direction}" style="width:{width}%"></div></div>
          {f'<p class="mover-why">{esc(reason)}</p>' if reason else ''}
        </div>""")
    return f"""<div class="movers-panel">
        <h4>{esc(panel['label'])} <span>{esc(panel.get('sub',''))}</span></h4>
        {''.join(row_html)}
      </div>"""


def render_quiz(quiz: dict | None, shuffle_seed: str | None = None) -> str:
    """quiz: {"question": str, "choices": list[str|{"text","explanation"}], "answer_index": int}
    未設定(None)なら空文字を返し、記事にクイズコーナー自体を出さない。
    選択肢は文字列でもよいが、{"text","explanation"}形式にすると
    「不正解の選択肢が実際は何の説明か」もその場で表示できる(誤答も学びになる設計)。
    shuffle_seed（通常はedition_date）を渡すと、その値で決定的にシャッフルした順番で選択肢を表示する。
    記事を書く側（人間でもAIでも）が「正解を先頭に置く」癖に頼らず、正解位置が記事ごとに散らばるようにするため。
    同じseedなら常に同じ並びになるので、再ビルドしても表示がぶれることはない。"""
    if not quiz or not quiz.get("question") or not quiz.get("choices"):
        return ""
    question = esc(quiz["question"])
    answer_index = quiz.get("answer_index", 0)
    norm_choices = []
    for c in quiz["choices"]:
        if isinstance(c, dict):
            norm_choices.append({"text": c.get("text", ""), "explanation": c.get("explanation", "")})
        else:
            norm_choices.append({"text": c, "explanation": ""})
    if shuffle_seed is not None:
        order = list(range(len(norm_choices)))
        random.Random(shuffle_seed).shuffle(order)
        norm_choices = [norm_choices[i] for i in order]
        answer_index = order.index(answer_index)
    choices_html = "\n        ".join(
        f'<li><button type="button" class="quiz-choice" data-index="{i}" '
        f'data-explanation="{esc(c["explanation"])}">{esc(c["text"])}</button></li>'
        for i, c in enumerate(norm_choices)
    )
    return f"""
  <section class="quiz" id="quiz">
    <div class="quiz-head"><img class="quiz-ava" src="/img/chara/metan_think_closed.webp" alt="四国めたん" width="150" height="115" loading="lazy" decoding="async">
      <div><p class="quiz-label">きょうのなぞなぞクイズ</p><p class="quiz-by">めたんからの問題よ。ぜひ挑戦してね。</p></div></div>
    <h3>{question}</h3>
    <ul class="quiz-choices" id="quizChoices">
        {choices_html}
    </ul>
    <div class="quiz-result" id="quizResult">
      <div class="quiz-react"><img id="quizReact" src="/img/chara/zunda_normal_closed.webp" alt="ずんだもん" width="150" height="125" decoding="async">
        <p class="quiz-verdict" id="quizVerdict"></p></div>
      <p id="quizPickedExplain"></p>
      <p id="quizCorrectExplain"></p>
    </div>
  </section>
  <script>
    (function() {{
      var answerIndex = {answer_index};
      var buttons = Array.prototype.slice.call(document.querySelectorAll('#quizChoices .quiz-choice'));
      var result = document.getElementById('quizResult');
      var verdict = document.getElementById('quizVerdict');
      var pickedExplain = document.getElementById('quizPickedExplain');
      var correctExplain = document.getElementById('quizCorrectExplain');
      buttons.forEach(function(btn) {{
        btn.addEventListener('click', function() {{
          var picked = parseInt(btn.getAttribute('data-index'), 10);
          buttons.forEach(function(b, i) {{
            b.classList.remove('is-correct', 'is-wrong');
            if (i === answerIndex) b.classList.add('is-correct');
            else if (i === picked) b.classList.add('is-wrong');
          }});
          var isCorrect = picked === answerIndex;
          verdict.textContent = isCorrect ? '正解なのだ！すごいのだ！' : '不正解…でも、これで1つ覚えたのだ！';
          document.getElementById('quizReact').src = '/img/chara/zunda_' + (isCorrect ? 'happy' : 'trouble') + '_closed.webp';
          var pickedExp = btn.getAttribute('data-explanation') || '';
          pickedExplain.textContent = pickedExp ? ('選んだ「' + btn.textContent + '」：' + pickedExp) : '';
          if (!isCorrect) {{
            var correctBtn = buttons[answerIndex];
            var correctExp = correctBtn.getAttribute('data-explanation') || '';
            correctExplain.textContent = '正解「' + correctBtn.textContent + '」：' + correctExp;
          }} else {{
            correctExplain.textContent = '';
          }}
          result.style.display = 'block';
        }});
      }});
    }})();
  </script>
"""


def seo_title(edition: dict) -> str:
    """検索結果に出るタイトル。日付（「12月2日」）を頭に置き、長い見出しは「―」の前までにして、全体を60字前後に収める。"""
    from datetime import date as _d
    d = _d.fromisoformat(edition["edition_date"])
    base = (edition.get("headline") or "").strip()
    if len(base) > 40:
        first = re.split(r"\s*[―—]+\s*", base)[0].strip()
        if len(first) >= 16:
            base = first
    if len(base) > 44:
        base = base[:43] + "…"
    return f"【{d.month}月{d.day}日】{base} — {SITE_NAME_A}{SITE_NAME_B}"


def build_edition_html(edition: dict, standalone: bool = True, as_index: bool = False,
                       recent: list[dict] | None = None) -> str:
    """as_index=True でトップページ用（サイト自身のタイトル・説明・canonical "/"、最近の記事の一覧つき）。"""
    a_url, g_url = archive_url(), glossary_url()
    date_label = format_jp_date(edition["edition_date"]) + "号"
    if as_index:
        recent_li = "\n      ".join(
            f'<li><span class="term-date">{esc(e["edition_date"])}</span>'
            f'<a href="{esc(edition_url(e["edition_date"]))}">{esc(e["headline"])}</a></li>'
            for e in (recent or [])[:7])
        intro_html = f"""<p class="index-intro">{SITE_NAME_A}{SITE_NAME_B}は、株・為替・金・原油・暗号資産の値動きの「なぜ？」を、毎営業日やさしい言葉で解説するサイトです。いちばん新しい記事（{esc(date_label)}）を下に載せています。</p>"""
        recent_html = f"""<section class="term-section">
    <h2>最近の記事</h2>
    <ul>
      {recent_li}
    </ul>
    <p><a href="{esc(a_url)}">過去の記事をすべて見る</a></p>
  </section>""" if recent_li else ""
        crumb_html = ""
    else:
        intro_html = recent_html = ""
        crumb_html = (f'<p class="term-crumb"><a href="{esc(home_url())}">トップ</a> ／ '
                      f'<a href="{esc(a_url)}">過去の記事一覧</a> ／ {esc(date_label)}</p>')
    tags_html = "\n      ".join(
        f'<a class="tag" href="{esc(tag_archive_url(t))}">{esc(t)}</a>' for t in edition.get("tags", [])
    )
    summary_html = "\n        ".join(f'<li>{esc(s)}</li>' for s in edition.get("summary", []))
    ticker_html = render_ticker_cards(edition.get("indices", []), edition["edition_date"])
    narrative_html = render_narrative(edition.get("narrative", []))
    movers_panels = group_movers(edition.get("movers", []))
    movers_html = "\n      ".join(render_movers_panel(p) for p in movers_panels.values())
    quiz_html = render_quiz(edition.get("quiz"), shuffle_seed=edition["edition_date"])
    import anxiety_view
    anx_html = (anxiety_view.block_html(edition) + anxiety_view.link_line_html()) if anxiety_view.available() else ""

    import related
    rel_eds = related.related_editions(edition, 5)
    rel_terms = related.terms_in(edition, 8)
    related_html = ""
    if rel_eds:
        related_html += ('<section class="related"><h2>あわせて読みたい記事</h2><ul class="rel-list">' + "".join(
            f'<li><span class="rel-date">{esc(o["edition_date"])}</span><a href="{esc(edition_url(o["edition_date"]))}">{esc(related.short_headline(o))}</a>'
            + (f'<span class="rel-why">{esc(why)}</span>' if why else "") + '</li>' for o, why in rel_eds) + '</ul></section>')
    if rel_terms:
        related_html += ('<section class="related"><h2>この記事に出てきた用語</h2><ul class="rel-terms">' + "".join(
            f'<li><a href="{esc(term_url(t["term"]))}">{esc(t["term"])}</a></li>' for t in rel_terms) + '</ul></section>')
    upcoming_widget = ""
    if as_index:
        import calendar_view
        upcoming_widget = calendar_view.upcoming_html()
    body = f"""
  {masthead(date_label, a_url, g_url, page="edition")}
  {crumb_html}{intro_html}

  <section class="hero">
    {visuals.banner_html(edition)}
    <p class="eyebrow">{esc(edition.get('eyebrow', "Today's Market"))}</p>
    <h1 class="headline">{esc(edition['headline'])}</h1>
    <div class="tags">
      {tags_html}
    </div>
    {visuals.weather_html(edition)}
    {upcoming_widget if as_index else ""}
    {visuals.talk_html(edition)}
    <div class="summary-box">
      <h2>3行まとめ</h2>
      <ul>
        {summary_html}
      </ul>
    </div>
    {anx_html}
  </section>

  <section class="ticker-section">
    <p class="section-label">Market Snapshot — 主要指標</p>
    <div class="ticker-strip">
      {ticker_html}
    </div>
  </section>

  <section class="article">
    {narrative_html}
  </section>

  <section class="movers-section">
    <p class="section-label">Movers — きょう大きく動いた銘柄・資産</p>
    <div class="movers-grid">
      {movers_html}
    </div>
  </section>

  <section class="lesson">
    <p class="lesson-label">きょうの用語解説</p>
    <h3>{esc(edition.get('lesson_title',''))}</h3>
    {"".join(f'<p>{p}</p>' for p in edition.get('lesson_body_paragraphs', [edition.get('lesson_body','')]))}
  </section>
  {quiz_html}
  {visuals.video_cta_html(YOUTUBE_URL)}
  {affiliate.ad_html(edition)}
  {related_html}
  {recent_html}
  <footer class="footer">
    <p class="sources">{edition.get('sources_note','')}</p>
    <p>本ページは公開データと報道をもとに自動でまとめた市場概況であり、特定の銘柄の売買を推奨するものではありません。内容の正確性には配慮していますが誤りを含む可能性があります。投資判断はご自身の責任で行ってください。</p>
    <p>{SITE_NAME_A}{SITE_NAME_B} ／ 生成日時: {esc(edition.get('generated_at',''))}
      ／ <a href="{esc(a_url)}">過去の記事一覧</a>
      ／ <a href="{esc(g_url)}">金融用語辞典</a>
      ／ <a href="{esc(privacy_url())}">プライバシーポリシー</a></p>
  </footer>
"""
    summary = [x for x in edition.get("summary") or [] if (x or "").strip()]
    description = summary[0] if summary else edition.get("headline", "")
    if as_index:
        name = SITE_NAME_A + SITE_NAME_B
        json_ld = json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": name,
                              "url": SITE_PUBLIC_URL + home_url(),
                              "description": "株・為替・金・原油・暗号資産の値動きの理由を、毎営業日やさしく解説"},
                             ensure_ascii=False)
        return page_shell(f"{name}｜株・為替・金の値動きの「なぜ？」を毎日やさしく解説", body,
                          description=f"{name}は、株・為替・金・原油・暗号資産の値動きの理由を毎営業日やさしく解説するサイトです。最新：{edition['headline']}",
                          standalone=standalone, canonical_path=home_url(),
                          extra_head=f'  <script type="application/ld+json">{json_ld}</script>\n')
    crumbs = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "トップ", "item": SITE_PUBLIC_URL + home_url()},
        {"@type": "ListItem", "position": 2, "name": "過去の記事一覧", "item": SITE_PUBLIC_URL + a_url},
        {"@type": "ListItem", "position": 3, "name": date_label,
         "item": SITE_PUBLIC_URL + edition_url(edition["edition_date"])}]}, ensure_ascii=False)
    return page_shell(seo_title(edition), body,
                       description=description if len(description) <= 150 else description[:148] + "…", standalone=standalone,
                       canonical_path=edition_url(edition["edition_date"]), page_type="article",
                       og_image=f"/og/{edition['edition_date']}.jpg",
                       published_date=edition.get("generated_at", edition["edition_date"]),
                       extra_head=f'  <script type="application/ld+json">{crumbs}</script>\n')


def build_archive_html(editions: list[dict], standalone: bool = True) -> str:
    g_url = glossary_url()
    items = []
    for e in editions:
        d = e["edition_date"]
        headline = e["headline"]
        url = edition_url(d)
        data_tags = esc(",".join(t.lstrip("#") for t in e.get("tags", [])))
        items.append(f"""<div class="archive-item" data-tags="{data_tags}">
        <span class="archive-date">{esc(d)}</span>
        <span class="archive-title"><a href="{esc(url)}">{esc(headline)}</a></span>
      </div>""")
    list_html = "\n      ".join(items) if items else '<p class="archive-empty">まだ記事がありません。</p>'

    body = f"""
  {masthead("バックナンバー", archive_url(), g_url, page="archive")}

  <section class="hero">
    <p class="eyebrow">Archive</p>
    <h1 class="headline">過去の記事一覧</h1>
    <p style="color:var(--ink-soft); max-width:66ch;">これまでに配信した「{SITE_NAME_A}{SITE_NAME_B}」の一覧です。日々の値動きを振り返って、金融の勉強に役立ててください。</p>
  </section>

  <div class="archive-filter-banner" id="archiveFilterBanner" style="display:none;">
    <p><span id="archiveFilterLabel"></span><a href="{esc(archive_url())}">すべて表示に戻す</a></p>
  </div>

  <section class="archive-list" id="archiveList">
    {list_html}
    <p class="archive-empty" id="archiveFilterEmpty" style="display:none;">このタグの記事はまだありません。</p>
  </section>

  <script>
    (function() {{
      var params = new URLSearchParams(window.location.search);
      var tag = params.get('tag');
      if (!tag) return;
      var items = Array.prototype.slice.call(document.querySelectorAll('#archiveList .archive-item'));
      var visible = 0;
      items.forEach(function(el) {{
        var tags = (el.getAttribute('data-tags') || '').split(',');
        var match = tags.indexOf(tag) !== -1;
        el.style.display = match ? '' : 'none';
        if (match) visible++;
      }});
      document.getElementById('archiveFilterLabel').textContent = '「#' + tag + '」の関連記事（' + visible + '件）　';
      document.getElementById('archiveFilterBanner').style.display = 'block';
      document.getElementById('archiveFilterEmpty').style.display = visible === 0 ? 'block' : 'none';
    }})();
  </script>

  <footer class="footer">
    <p>{SITE_NAME_A}{SITE_NAME_B}は、公開データと報道をもとに毎営業日自動でまとめている市場概況です。特定の銘柄の売買を推奨するものではありません。
      ／ <a href="{esc(g_url)}">金融用語辞典</a>
      ／ <a href="{esc(privacy_url())}">プライバシーポリシー</a></p>
  </footer>
"""
    return page_shell(f"{SITE_NAME_A}{SITE_NAME_B} — バックナンバー", body,
                       description=f"{SITE_NAME_A}{SITE_NAME_B}のこれまでの配信一覧。日々の市場の動きをやさしい言葉で振り返れます。",
                       standalone=standalone, canonical_path=archive_url())


def build_glossary_html(terms: list[dict], standalone: bool = True) -> str:
    """terms: [{term, reading, category, definition}, ...] （db.list_glossary()の出力そのまま渡せる）
    クライアントサイドJSで検索フィルタする(サーバー不要、Artifact上で完結)。"""
    items = []
    for t in terms:
        term = esc(t["term"])
        reading = esc(t.get("reading", ""))
        category = esc(t.get("category", ""))
        definition = esc(t["definition"])
        haystack = esc(f"{t['term']} {t.get('reading','')} {t['definition']}".lower())
        items.append(f"""<div class="glossary-item" data-search="{haystack}">
        <div class="glossary-item-head">
          <a class="glossary-term" href="{esc(term_url(t["term"]))}">{term}</a>
          {f'<span class="glossary-reading">{reading}</span>' if reading else ''}
          {f'<span class="glossary-category">{category}</span>' if category else ''}
        </div>
        <p class="glossary-def">{definition}</p>
      </div>""")
    list_html = "\n      ".join(items)

    body = f"""
  {masthead("金融用語辞典", archive_url(), glossary_url(), page="glossary")}

  <section class="hero">
    <p class="eyebrow">Glossary</p>
    <h1 class="headline">金融用語辞典</h1>
    <p style="color:var(--ink-soft); max-width:66ch;">{SITE_NAME_A}{SITE_NAME_B}の記事に出てくる用語や、投資の基礎知識をまとめています。気になる言葉を検索してみてください。</p>
  </section>

  <div class="glossary-search-wrap">
    <input type="text" class="glossary-search" id="gsearch" placeholder="用語を検索（例：金利、決算、PER）" autocomplete="off">
    <p class="glossary-count" id="gcount">{len(terms)}件の用語</p>
  </div>

  <section class="glossary-list" id="glist">
    {list_html}
    <p class="glossary-empty" id="gempty">該当する用語が見つかりませんでした。</p>
  </section>

  <footer class="footer">
    <p>{SITE_NAME_A}{SITE_NAME_B}は、公開データと報道をもとに毎営業日自動でまとめている市場概況です。用語辞典は日々の記事をきっかけに少しずつ追加しています。
      ／ <a href="{esc(privacy_url())}">プライバシーポリシー</a></p>
  </footer>

  <script>
    (function() {{
      var input = document.getElementById('gsearch');
      var items = Array.prototype.slice.call(document.querySelectorAll('.glossary-item'));
      var count = document.getElementById('gcount');
      var empty = document.getElementById('gempty');
      input.addEventListener('input', function() {{
        var q = input.value.trim().toLowerCase();
        var visible = 0;
        items.forEach(function(el) {{
          var match = !q || el.getAttribute('data-search').indexOf(q) !== -1;
          el.style.display = match ? '' : 'none';
          if (match) visible++;
        }});
        count.textContent = visible + '件の用語';
        empty.style.display = visible === 0 ? 'block' : 'none';
      }});
    }})();
  </script>
"""
    return page_shell(f"{SITE_NAME_A}{SITE_NAME_B} — 金融用語辞典", body,
                       description=f"{SITE_NAME_A}{SITE_NAME_B}の記事に出てくる金融用語や投資の基礎知識をまとめた検索可能な用語辞典。",
                       standalone=standalone, canonical_path=glossary_url())


def _term_base(term: str) -> str:
    """"PER（株価収益率）" -> "PER"。記事本文中でこの用語が出てくるかの検索キーに使う。"""
    return re.split(r"[（(]", term, maxsplit=1)[0].strip()


def find_related_editions(term: str, editions: list[dict], limit: int = 5) -> list[dict]:
    """用語が本文に出てくる記事(新しい順)。editionsは db.get_edition() の辞書のリスト。"""
    base = _term_base(term)
    if len(base) < 2:
        return []
    hits = []
    for e in sorted(editions, key=lambda x: x["edition_date"], reverse=True):
        parts = [e.get("headline", ""), e.get("lesson_title", "")]
        parts += e.get("summary", []) or []
        parts += e.get("lesson_body_paragraphs", []) or []
        for sec in e.get("narrative", []) or []:
            parts += sec.get("paragraphs", []) or []
        if base in "".join(parts):
            hits.append(e)
        if len(hits) >= limit:
            break
    return hits


def build_term_html(term_row: dict, all_terms: list[dict], editions: list[dict],
                    standalone: bool = True) -> str:
    """用語1件ぶんの独立ページ。「<用語>とは」で検索されたときの入口にする。"""
    term = term_row["term"]
    reading = term_row.get("reading", "") or ""
    category = term_row.get("category", "") or ""
    definition = term_row["definition"]
    a_url, g_url = archive_url(), glossary_url()

    import glossary_extra
    related_eds = find_related_editions(term, editions)
    if related_eds:
        base = _term_base(term)
        li = "\n      ".join(
            f'<li><span class="term-date">{esc(e["edition_date"])}</span>'
            f'<a href="{esc(edition_url(e["edition_date"]))}">{esc(e["headline"])}</a>'
            + (f'<span class="term-ex">「{esc(glossary_extra.excerpt(base, e))}」</span>' if glossary_extra.excerpt(base, e) else "")
            + '</li>'
            for e in related_eds
        )
        related_ed_html = f"""<section class="term-section">
    <h2>この言葉が出てきた記事</h2>
    <ul>
      {li}
    </ul>
  </section>"""
    else:
        related_ed_html = ""

    same_cat = glossary_extra.related_terms(term, _term_base, all_terms, 6)
    if same_cat:
        li = "\n      ".join(f'<li><a href="{esc(term_url(t["term"]))}">{esc(t["term"])}</a></li>' for t in same_cat)
        related_term_html = f"""<section class="term-section">
    <h2>あわせて読みたい用語</h2>
    <ul>
      {li}
    </ul>
  </section>"""
    else:
        related_term_html = ""

    ex = glossary_extra.get(term)
    extra_html = ""
    if ex:
        cards = [f'<section class="term-card"><h2>かんたんに言うと</h2><p>{esc(ex["p"])}</p></section>']
        if ex.get("f"):
            cards.append('<section class="term-card formula"><h2>計算のしかた</h2>'
                         f'<p class="fm">{esc(ex["f"])}</p>' + (f'<p>{esc(ex["e"])}</p>' if ex.get("e") else "") + '</section>')
        cards.append(f'<section class="term-card"><h2>相場での見方</h2><p>{esc(ex["w"])}</p></section>')
        cards.append(f'<section class="term-card"><h2>よくある勘違い・注意</h2><p>{esc(ex["n"])}</p></section>')
        if ex.get("cta") in glossary_extra.CTA:
            cards.append(f'<section class="term-card cta"><p>{glossary_extra.CTA[ex["cta"]][0]}</p></section>')
        extra_html = '<div class="term-extra">' + "".join(cards) + '</div>'

    body = f"""
  {masthead("金融用語辞典", a_url, g_url, page="term")}

  <p class="term-crumb"><a href="{esc(g_url)}">金融用語辞典</a> ／ {esc(term)}</p>

  <section class="hero">
    <p class="eyebrow">Glossary</p>
    <h1 class="headline">{esc(term)}とは？</h1>
    <div class="term-meta">
      {f'<span class="glossary-reading">{esc(reading)}</span>' if reading else ''}
      {f'<span class="glossary-category">{esc(category)}</span>' if category else ''}
    </div>
    <p class="term-def">{esc(definition)}</p>
  </section>

  {extra_html}

  {related_ed_html}
  {related_term_html}

  <footer class="footer">
    <p>{SITE_NAME_A}{SITE_NAME_B}の用語解説は、一般的な金融知識の紹介であり、特定の銘柄・金融商品の売買を推奨するものではありません。
      ／ <a href="{esc(g_url)}">用語辞典トップ</a>
      ／ <a href="{esc(privacy_url())}">プライバシーポリシー</a></p>
  </footer>
"""
    desc = ((ex["p"] + " ") if ex else "") + definition
    desc = desc if len(desc) <= 120 else desc[:118] + "…"
    crumbs = json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "金融用語辞典", "item": SITE_PUBLIC_URL + g_url},
        {"@type": "ListItem", "position": 2, "name": term, "item": SITE_PUBLIC_URL + term_url(term)}]},
        ensure_ascii=False)
    # 説明が短く、どの記事にも出てこない用語は、中身の薄いページとして検索に出さない（サイト内のリンクはたどってもらう）
    robots = '  <meta name="robots" content="noindex, follow">\n' if is_thin_term(term_row, related_eds) else ""
    json_ld = json.dumps({
        "@context": "https://schema.org", "@type": "DefinedTerm",
        "name": term, "description": definition,
        "url": SITE_PUBLIC_URL + term_url(term),
        "inDefinedTermSet": {"@type": "DefinedTermSet",
                              "name": f"{SITE_NAME_A}{SITE_NAME_B} 金融用語辞典",
                              "url": SITE_PUBLIC_URL + g_url},
    }, ensure_ascii=False)
    # 同じ意味の用語が別名で2ページある場合は、先にできた方を正規のページにする（重複で「インデックス未登録」にならないように）
    canon = term_url(DUPLICATE_TERMS.get(term, term))
    return page_shell(f"{term}とは？意味・見方・よくある勘違い — {SITE_NAME_A}{SITE_NAME_B}", body,
                       description=desc, standalone=standalone, canonical_path=canon,
                       extra_head=robots + f'  <script type="application/ld+json">{json_ld}</script>\n'
                                  + f'  <script type="application/ld+json">{crumbs}</script>\n')


# 別名の用語 → 正規の用語（先にできた方）。別名のページは canonical を正規のページに向け、サイトマップから外す
DUPLICATE_TERMS = {
    "資本的支出（CAPEX）": "資本支出(CapEx)",        # 12/3 追加 ／ 正規は 10/30 追加
    "織り込み済み": "織り込み（プライシングイン）",  # 11/1 追加 ／ 正規は 9/13 追加
}


def is_thin_term(term_row: dict, related_eds: list) -> bool:
    """説明が短く（120字未満）、どの記事にも出てこない用語ページ。noindex にしてサイトマップからも外す。"""
    import glossary_extra
    return not related_eds and len(term_row.get("definition") or "") + glossary_extra.extra_len(term_row["term"]) < 200


# お問い合わせ用アドレス（2026-11-20 ユーザーの指定で、期間限定メニューのサイトと同じGmailを使う）
CONTACT_EMAIL = "gokimaru.poke@gmail.com"
# YouTubeチャンネルのURL（サイトについて・全ページ下のリンクに出す）。空なら出さない
YOUTUBE_URL = "https://www.youtube.com/@nazenazosouba"


def build_privacy_html(standalone: bool = True) -> str:
    a_url, g_url = archive_url(), glossary_url()
    contact_line = (
        f'<a href="mailto:{esc(CONTACT_EMAIL)}">{esc(CONTACT_EMAIL)}</a>' if CONTACT_EMAIL
        else "（お問い合わせ用アドレスを準備中です。近日中にこちらに掲載します。）"
    )
    body = f"""
  {masthead("プライバシーポリシー", a_url, g_url, page="privacy")}

  <section class="hero">
    <p class="eyebrow">Privacy Policy</p>
    <h1 class="headline">プライバシーポリシー</h1>
    <p style="color:var(--ink-soft); max-width:66ch;">制定日：2026年8月20日 ／ 改定日：2026年11月23日</p>
  </section>

  <section class="article">
    <p>「{SITE_NAME_A}{SITE_NAME_B}」（以下「当サイト」といいます）は、本ページにおいて、当サイトが取得する情報の取り扱いについて説明します。当サイトをご利用いただくことで、本ポリシーの内容に同意いただいたものとみなします。</p>

    <h3>運営者について</h3>
    <p>当サイトは個人が運営する情報発信サイトです。サイトの目的や記事の作り方は<a href="{esc(SITE_ROOT)}/about.html">サイトについて</a>をご覧ください。お問い合わせ先はメールのみとしています（<a href="{esc(SITE_ROOT)}/contact.html">お問い合わせ</a>）。</p>

    <h3>コンテンツの作成方法について</h3>
    <p>当サイトの記事は、公開されている株価データや報道をもとに、AI（人工知能）による自動処理を活用して作成・編集しています。データの解釈や文章化の過程でAIを利用していますが、内容の正確性や品質については可能な範囲で配慮しています。とはいえ誤りを含む可能性があるため、記載内容の正確性・完全性を保証するものではありません。重要な判断をされる際は、必ず一次情報（各社の公式発表・証券会社の情報など）をご確認ください。</p>

    <h3>投資に関する免責事項</h3>
    <p>当サイトの記事は、金融・経済に関する知識を深めていただくための情報提供を目的としており、特定の銘柄・金融商品の売買を推奨するものではありません。投資は必ずご自身の判断と責任において行ってください。当サイトの情報を利用したことにより生じたいかなる損害についても、運営者は責任を負いかねます。</p>

    <h3>アクセス解析ツール（Cookie）について</h3>
    <p>当サイトは、サイトの利用状況を把握するためにGoogleアナリティクス（Google Analytics）を利用しています。Googleアナリティクスは、Cookieを使用してユーザーの利用状況を収集しますが、氏名・住所・メールアドレスなど個人を特定する情報は含まれません。この機能はCookieを無効にすることで収集を拒否することが可能ですので、お使いのブラウザの設定をご確認ください。収集されたデータはGoogleのプライバシーポリシーに基づいて管理されます。詳細は
      <a href="https://policies.google.com/privacy?hl=ja" target="_blank" rel="noopener">Googleのプライバシーポリシー</a>
      をご確認ください。</p>

    <h3>広告について</h3>
    <p>当サイトは、第三者配信の広告サービス「Googleアドセンス」を利用しています（利用する予定のものを含みます）。Googleなどの第三者配信事業者は、ユーザーの興味に応じた広告を表示するためにCookie（氏名・住所・メールアドレス・電話番号は含まれません）を使用することがあります。Googleが広告Cookieを使用することにより、当サイトや他のサイトへのアクセス情報に基づいて、Googleやそのパートナーが適切な広告を表示できるようになります。ユーザーは
      <a href="https://adssettings.google.com/" target="_blank" rel="noopener">広告設定</a>
      にアクセスすることで、パーソナライズ広告を無効にできます。また、<a href="https://www.aboutads.info/choices/" target="_blank" rel="noopener">www.aboutads.info</a> にアクセスすれば、第三者配信事業者のCookieを無効にできます。Googleによる広告でのデータの扱いについては、<a href="https://policies.google.com/technologies/ads?hl=ja" target="_blank" rel="noopener">広告に関するGoogleのポリシー</a>をご覧ください。</p>

    <h3>アフィリエイトについて</h3>
    <p>当サイトは、株式会社ファンコミュニケーションズが運営するアフィリエイトプログラム「A8.net」に参加しています。記事ページの一部に、証券口座・FX口座・クレジットカード・家計相談などの広告を掲載しており、読者の方がリンク先で申し込みなどをされた場合に、当サイトが報酬を受け取ることがあります。</p>
    <p>アフィリエイト広告には、すべて「PR」と表示しています。広告は記事の内容とは別に掲載しているもので、記事の内容や値動きの解説が広告主の意向によって変わることはありません。当サイトが特定の商品・サービスの申し込みや、金融商品の売買をすすめるものではありません。申し込みの前に、リンク先で内容・手数料・リスクをご自身でご確認ください。</p>
    <p>A8.netでは、広告の成果を計測するためにCookieなどが使われることがあります。詳しくは<a href="https://www.a8.net/privacy.html" target="_blank" rel="noopener">A8.netのプライバシーポリシー</a>をご覧ください。</p>

    <h3>著作権について</h3>
    <p>当サイトの記事は、公開されている複数のデータ・報道を参照しつつ、独自の切り口でまとめたオリジナルコンテンツです。他サイトの文章や画像を許可なく転載することはありません。当サイトの文章・構成を許可なく転載することもご遠慮ください。引用を行う場合は、出典として当サイトへのリンクを明記してください。</p>

    <h3>個人情報の取り扱いについて</h3>
    <p>当サイトでは、お問い合わせいただいた際にメールアドレス等の情報をご提供いただく場合がありますが、これはお問い合わせへの対応以外の目的では使用しません。取得した情報を、ご本人の同意なく第三者に提供することはありません。</p>

    <h3>お問い合わせ</h3>
    <p>当サイトの内容やプライバシーポリシーに関するお問い合わせは、下記のメールアドレス（<a href="{esc(SITE_ROOT)}/contact.html">お問い合わせページ</a>）までお願いいたします。</p>
    <p>{contact_line}</p>

    <h3>プライバシーポリシーの変更について</h3>
    <p>当サイトは、法令の変更や運営方針の見直しに応じて、本ポリシーの内容を予告なく変更することがあります。変更後のプライバシーポリシーは、本ページに掲載した時点から効力を生じるものとします。</p>
  </section>

  <footer class="footer">
    <p>{SITE_NAME_A}{SITE_NAME_B}は、公開データと報道をもとに毎営業日自動でまとめている市場概況です。特定の銘柄の売買を推奨するものではありません。
      ／ <a href="{esc(g_url)}">金融用語辞典</a></p>
  </footer>
"""
    return page_shell(f"{SITE_NAME_A}{SITE_NAME_B} — プライバシーポリシー", body,
                       description=f"{SITE_NAME_A}{SITE_NAME_B}のプライバシーポリシー。Cookie・アクセス解析・広告・免責事項について説明しています。",
                       standalone=standalone, canonical_path=privacy_url())
