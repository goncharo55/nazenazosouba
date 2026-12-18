"""
なぜなぞ相場: GitHub Pages用の静的サイト一式(docs/)をDBから生成する。

使い方:
  python build_site.py

出力:
  docs/index.html            … 最新記事のミラー(トップページ)
  docs/archive.html          … バックナンバー一覧
  docs/glossary.html         … 用語辞典(一覧・検索)
  docs/glossary/<用語>.html  … 用語1件ごとの独立ページ(SEO用)
  docs/editions/YYYY-MM-DD.html … 各日の記事の固定リンク
  docs/practice/             … 今週の実践（実際の売買の記録。data/practice/*.json から）
  docs/sitemap.xml           … 検索エンジン向けサイトマップ
  docs/robots.txt            … クロール許可 + サイトマップの場所

Artifactツールは使わない。生成後は git add / commit / push するだけで
GitHub Pages(mainブランチのdocs/を配信するよう設定済み)が自動的に反映する。
"""
import db
import render
from datetime import date as _date
from pathlib import Path

BASE = Path(__file__).parent
DOCS = BASE / "docs"
SITE = render.SITE_PUBLIC_URL + render.SITE_ROOT


def main():
    DOCS.mkdir(exist_ok=True)
    (DOCS / "editions").mkdir(exist_ok=True)
    (DOCS / ".nojekyll").touch()  # GitHub PagesにJekyll処理をスキップさせる(素のHTMLをそのまま配信)

    editions_meta = db.list_editions()
    if not editions_meta:
        print("no editions in DB yet, nothing to build")
        return

    latest_date = editions_meta[0]["edition_date"]  # list_editions は新しい順

    all_editions = [db.get_edition(meta["edition_date"]) for meta in editions_meta]
    import related
    related.init(all_editions, db.list_glossary())  # 記事どうしの関連づけ・記事に出てくる用語
    for edition in all_editions:
        d = edition["edition_date"]
        html = render.build_edition_html(edition)
        out = DOCS / "editions" / f"{d}.html"
        out.write_text(html, encoding="utf-8")
        print("wrote", out)

    latest_edition = db.get_edition(latest_date)
    index_html = render.build_edition_html(latest_edition, as_index=True, recent=all_editions[1:8])
    (DOCS / "index.html").write_text(index_html, encoding="utf-8")
    print("wrote", DOCS / "index.html", f"(mirrors {latest_date})")

    archive_html = render.build_archive_html(editions_meta)
    (DOCS / "archive.html").write_text(archive_html, encoding="utf-8")
    print("wrote", DOCS / "archive.html")

    terms = db.list_glossary()
    glossary_html = render.build_glossary_html(terms)
    (DOCS / "glossary.html").write_text(glossary_html, encoding="utf-8")
    print("wrote", DOCS / "glossary.html")

    build_term_pages(terms, all_editions)
    import glossary_extra
    miss, _stray = glossary_extra.coverage(terms)
    if miss:
        print("WARNING: 用語ページの追加説明(glossary_extra/part_auto.json)が無い用語:", "、".join(miss))

    privacy_html = render.build_privacy_html()
    (DOCS / "privacy.html").write_text(privacy_html, encoding="utf-8")
    print("wrote", DOCS / "privacy.html")

    # editions/ の永続URLもDBに記録しておく(将来の参照・整合性チェック用)
    for meta in editions_meta:
        d = meta["edition_date"]
        db.update_artifact_url(d, render.edition_url(d))

    import practice
    practice_urls = practice.build_all(DOCS)

    import site_pages
    info_urls = site_pages.build_all(DOCS)

    import guides  # 「どこで買える？」の案内ページ
    info_urls = list(info_urls) + guides.build_all(DOCS)

    # フォントは別ファイルで配る（全ページで共有してキャッシュさせる）
    import shutil
    (DOCS / "fonts").mkdir(exist_ok=True)
    for name in render.FONT_FILES:
        shutil.copyfile(render.FONTS / name, DOCS / "fonts" / name)

    # キャラ画像(顔〜肩のwebp。export_chara_web.py で作る)と、記事バナーなどの画像
    for src_dir, dst in ((BASE / "assets" / "chara_web", DOCS / "img" / "chara"),
                         (BASE / "assets" / "banners", DOCS / "img" / "banners")):
        if src_dir.exists():
            dst.mkdir(parents=True, exist_ok=True)
            for old in dst.glob("*.webp"):  # 元から無くなった画像は消す
                if not (src_dir / old.name).exists():
                    old.unlink()
            for f in src_dir.glob("*.webp"):
                shutil.copyfile(f, dst / f.name)

    # 経済カレンダー（予定は events.py：公式サイトで確認した日付だけ）
    import calendar_view
    import events
    errs = events.check()
    if errs:
        raise SystemExit("events.py の検査に失敗: " + " / ".join(errs))
    warn = events.horizon_warning()
    if warn:
        print("WARNING:", warn)
    (DOCS / "calendar.html").write_text(calendar_view.calendar_page_html(), encoding="utf-8")
    (DOCS / "calendar.ics").write_text(events.to_ics(), encoding="utf-8", newline="")
    print("wrote", DOCS / "calendar.html", "and calendar.ics")
    info_urls = list(info_urls) + [render.SITE_PUBLIC_URL + "/calendar.html"]

    # 不安なときに見るページ（データは anxiety.py が毎日作る。無ければ作らない）
    import anxiety_view
    if anxiety_view.available():
        (DOCS / "anshin.html").write_text(anxiety_view.page_html(), encoding="utf-8")
        info_urls.append(render.SITE_PUBLIC_URL + "/anshin.html")
        print("wrote", DOCS / "anshin.html")

    # 含み損メーター（データは underwater.py が毎日作る。無ければ作らない）
    import underwater_view
    if underwater_view.available():
        (DOCS / "underwater.html").write_text(underwater_view.page_html(), encoding="utf-8")
        info_urls.append(render.SITE_PUBLIC_URL + "/underwater.html")
        print("wrote", DOCS / "underwater.html")

    thin = {t["term"] for t in terms if render.is_thin_term(t, render.find_related_editions(t["term"], all_editions))}
    thin |= set(render.DUPLICATE_TERMS)  # 別名の用語ページもサイトマップに載せない（正規のページだけ）
    build_sitemap(editions_meta, latest_date, [t for t in terms if t["term"] not in thin], practice_urls, info_urls)
    build_robots()


def build_term_pages(terms, all_editions):
    """用語1件=1ページ(docs/glossary/<用語>.html)。「<用語>とは」の検索の入口にする。
    DBから消えた用語の古いページは削除する(孤児ページが残らないように)。"""
    out_dir = DOCS / "glossary"
    out_dir.mkdir(exist_ok=True)
    keep = set()
    for t in terms:
        name = render.term_slug(t["term"]) + ".html"
        if name in keep:
            print("WARNING: slug collision, skipped:", t["term"])
            continue
        keep.add(name)
        (out_dir / name).write_text(render.build_term_html(t, terms, all_editions), encoding="utf-8")
    for f in out_dir.glob("*.html"):
        if f.name not in keep:
            f.unlink()
    print("wrote", len(keep), "term pages in", out_dir)


def build_sitemap(editions_meta, latest_date, terms=(), practice_urls=(), info_urls=()):
    today = _date.today().isoformat()
    urls = [
        (f"{SITE}/", today, "daily", "1.0"),
        (f"{SITE}/archive.html", today, "daily", "0.6"),
        (f"{SITE}/glossary.html", today, "weekly", "0.5"),
        (f"{SITE}/privacy.html", today, "yearly", "0.2"),
    ]
    urls += [(u, today, "yearly", "0.3") for u in info_urls]
    for meta in editions_meta:
        d = meta["edition_date"]
        urls.append((render.SITE_PUBLIC_URL + render.edition_url(d), d, "monthly", "0.8"))
    for loc, d in practice_urls:
        urls.append((loc, d or today, "weekly", "0.7"))
    for t in terms:
        urls.append((render.SITE_PUBLIC_URL + render.term_url(t["term"]),
                     t.get("added_date") or today, "monthly", "0.5"))

    entries = "\n".join(
        f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod>"
        f"<changefreq>{freq}</changefreq><priority>{pri}</priority></url>"
        for loc, lastmod, freq, pri in urls
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )
    out = DOCS / "sitemap.xml"
    out.write_text(xml, encoding="utf-8")
    print("wrote", out)


def build_robots():
    text = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"
    out = DOCS / "robots.txt"
    out.write_text(text, encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
