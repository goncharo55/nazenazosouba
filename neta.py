"""ネタ帳：みんなが注目している「お金・経済」の言葉やニュースを毎日1枚にまとめる（data/neta/）。

ショート動画・本編・毎日の記事の話題選びに使う。ここに出た数字や話はそのまま使わず、
記事・動画にするときは今までどおりマスタ（market_*.json）や一次情報で確かめる。

材料
1. Googleトレンドの急上昇ワード（日本）：公式のRSS。その時点の上位10件しか出ないので、
   GitHub Actions（neta.yml）で1日に何度も取り、data/neta/trends_<日付>.json にためる。
2. PosTopic（postopic.jp）が毎日集めているXの人気投稿のうち、お金・経済の話題：/neta/money.json
   （AIの一行要約と話題名だけ。投稿の本文は無い）
3. サイトのマスタ：その日に大きく動いた銘柄（market_<日付>.json の movers）

使い方
  python neta.py trends            # Googleトレンドを取ってためる（Actionsが2時間ごと）
  python neta.py build [日付]       # data/neta/<日付>.md を作る（日付を省くと今日・日本時間）
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path

BASE = Path(__file__).parent
OUT = BASE / "data" / "neta"
JST = timezone(timedelta(hours=9))
TRENDS_RSS = "https://trends.google.co.jp/trending/rss?geo=JP"
POSTOPIC_JSON = "https://postopic.jp/neta/money.json"
UA = {"User-Agent": "Mozilla/5.0 (nazenazo-souba neta)"}
SHORT_X_LIKES = 20000   # ショート候補にするXのいいね数（12/7の「高校生の時給」は62,895いいね→1,274再生で歴代2位）
SHORT_TRENDS = 2000     # ショート候補にするGoogleの検索数（approx_traffic）

# お金・経済の話題とみなす言葉（ワード本体か、関連ニュースの見出しに出たら）
ECON = ("株", "円安", "円高", "ドル", "為替", "金利", "日銀", "FRB", "利上げ", "利下げ", "決算", "上場", "IPO", "買収",
        "合併", "経営統合", "業績", "売上", "赤字", "黒字", "倒産", "破綻", "値上げ", "値下げ", "価格", "物価", "インフレ",
        "給付", "減税", "増税", "税", "年金", "NISA", "iDeCo", "賃上げ", "最低賃金", "ボーナス", "手取り", "年収", "景気",
        "GDP", "関税", "原油", "ガソリン", "電気代", "米価", "コメ", "金価格", "ビットコイン", "暗号資産", "仮想通貨",
        "日経平均", "ダウ", "ナスダック", "S&P", "経済", "市場", "投資", "銀行", "証券", "保険", "ローン", "住宅",
        "相続", "ふるさと納税", "宝くじ", "株主", "配当", "時価総額", "リストラ", "人員削減", "ストライキ", "円")


def _today() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d")


def _get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _traffic(s: str) -> int:
    return int(re.sub(r"[^0-9]", "", s) or 0)


def is_econ(*texts) -> bool:
    t = " ".join(texts)
    for w in ECON:
        if w == "円":  # 「円」は金額（1000万円・500円）のときだけ
            if re.search(r"[0-9０-９万億千]円", t):
                return True
            continue
        if w in t:
            return True
    return False


def fetch_trends() -> list[dict]:
    xml = _get(TRENDS_RSS).decode("utf-8")
    items = []
    for it in re.findall(r"<item>(.*?)</item>", xml, re.S):
        title = unescape(re.search(r"<title>(.*?)</title>", it, re.S).group(1)).strip()
        traffic = re.search(r"<ht:approx_traffic>(.*?)</ht:approx_traffic>", it)
        news = [{"title": unescape(t).strip(), "url": unescape(u).strip(), "source": unescape(s).strip()}
                for t, u, s in re.findall(r"<ht:news_item_title>(.*?)</ht:news_item_title>.*?"
                                          r"<ht:news_item_url>(.*?)</ht:news_item_url>.*?"
                                          r"<ht:news_item_source>(.*?)</ht:news_item_source>", it, re.S)]
        items.append({"word": title, "traffic": traffic.group(1) if traffic else "", "news": news[:3]})
    return items


def cmd_trends() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    day = _today()
    path = OUT / f"trends_{day}.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"date": day, "words": {}}
    now = datetime.now(JST).strftime("%H:%M")
    for it in fetch_trends():
        w = saved["words"].get(it["word"])
        if w is None:
            saved["words"][it["word"]] = {**it, "first_seen": now, "last_seen": now}
        else:
            w["last_seen"] = now
            if _traffic(it["traffic"]) > _traffic(w["traffic"]):
                w["traffic"] = it["traffic"]
            known = {n["title"] for n in w["news"]}
            w["news"] += [n for n in it["news"] if n["title"] not in known][: max(0, 3 - len(w["news"]))]
    path.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"trends {day} {now}: {len(saved['words'])}語")


def _postopic(day: str) -> list[dict]:
    try:
        d = json.loads(_get(POSTOPIC_JSON))
    except Exception as e:  # まだ公開前・一時的に読めない日は、無しで作る
        print("[neta] postopic を読めませんでした:", e)
        return []
    keep = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=2)).strftime("%Y-%m-%d")
    rows = [x for x in d.get("items", []) if keep <= x["date"] <= day]
    rows = [x for x in rows if x.get("genre") in ("経済・マネー", "政治", "ニュース・社会") or is_econ(x["line"], x["topic"])]
    return sorted(rows, key=lambda x: -x["likes"])


def _movers(day: str) -> tuple[str, list[str]]:
    files = sorted(p for p in (BASE / "data").glob("market_*.json") if p.stem[7:] <= day)
    if not files:
        return "", []
    m = json.loads(files[-1].read_text(encoding="utf-8"))
    out = []
    for i in m.get("indices", []):
        tag = []
        if i.get("is_1y_high"):
            tag.append("1年ぶり高値")
        if i.get("is_1y_low"):
            tag.append("1年ぶり安値")
        ph = (i.get("streak") or {}).get("phrase", "")
        if abs(i.get("pct") or 0) >= 2 or tag:
            out.append(f"{i['name']} {i['value_text']}（{i['pct']:+.2f}%）{' '.join(tag + ([ph] if ph else []))}")
    for area, label in (("JP", "日本株"), ("US", "米国株")):
        rows = [r for r in (m.get("movers") or {}).get(area, []) if r.get("pct") is not None]
        rows.sort(key=lambda r: -abs(r["pct"]))
        for r in rows[:4]:
            out.append(f"{label}：{r['name']}（{r['ticker']}）{r['pct']:+.2f}%")
    return files[-1].stem[7:], out


def cmd_build(day: str | None = None) -> Path:
    day = day or _today()
    OUT.mkdir(parents=True, exist_ok=True)
    tp = OUT / f"trends_{day}.json"
    words = list(json.loads(tp.read_text(encoding="utf-8"))["words"].values()) if tp.exists() else []
    words.sort(key=lambda w: -_traffic(w["traffic"]))
    econ = [w for w in words if is_econ(w["word"], *[n["title"] for n in w["news"]])]
    other = [w["word"] for w in words if w not in econ]
    xs = _postopic(day)
    mday, movers = _movers(day)

    L = [f"# ネタ帳 {day}", "",
         "みんなが注目しているお金・経済の話題。**ここの数字や話はそのまま使わない**：記事・動画にするときは、マスタ（market_*.json）や一次情報（会社・官公庁の発表、報道）で確かめてから。", ""]
    L.append(f"## Googleで急に検索が増えた言葉（お金・経済に関係しそうなもの：{len(econ)}語）")
    if econ:
        for w in econ:
            L.append(f"- **{w['word']}**（検索 {w['traffic'] or '?'}・{w['first_seen']}〜{w['last_seen']}に上位）")
            for n in w["news"]:
                L.append(f"  - {n['title']}（{n['source']}）{n['url']}")
    else:
        L.append("- なし")
    if other:
        L.append(f"- そのほかの急上昇（経済以外）：{'、'.join(other[:30])}")
    L.append("")
    L.append(f"## Xで話題のお金の話（PosTopic・直近3日、いいね順：{len(xs)}件）")
    for x in xs[:20]:
        L.append(f"- {x['date'][5:]} {x['likes']:,}いいね［{x['genre']}］{x['line']}{('（話題：' + x['topic'] + '）') if x['topic'] else ''} {x['url']}")
    if not xs:
        L.append("- なし")
    L.append("")
    L.append(f"## 大きく動いたもの（マスタ {mday}）")
    L += [f"- {s}" for s in movers] or ["- なし"]
    L.append("")
    # ショート候補：たくさんの人が反応しているお金の話題だけ（機械のふるい。強いかどうかの最終判断は人とAIで）
    since = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    cand = [f"X {x['likes']:,}いいね（{x['date'][5:]}）：{x['line']}{('（話題：' + x['topic'] + '）') if x['topic'] else ''} {x['url']}"
            for x in xs if x["likes"] >= SHORT_X_LIKES and x["date"] >= since]
    cand += [f"Google 検索{w['traffic']}：{w['word']}（{w['news'][0]['title'] if w['news'] else ''}）"
             for w in econ if _traffic(w["traffic"]) >= SHORT_TRENDS]
    L.append(f"## ショート候補（Xで{SHORT_X_LIKES:,}いいね以上・Googleで検索{SHORT_TRENDS:,}以上のお金の話題：{len(cand)}件）")
    L.append("ショートにするのは、①多くの人が自分ごとにできる ②意見が割れる・直感とずれる問いが立つ ③数字や制度で答えられる（一次情報で確かめられる）の3つがそろうものだけ。")
    L += [f"- {c}" for c in cand] or ["- なし（今日は無理に作らない）"]
    L.append("")
    L.append("## 使い方のメモ")
    L.append("- ショート：Xで話題（共感・議論）× 数字で答えられるもの（例：給付額を今の制度と比べる、値上げを物価の推移と比べる）が作りやすい")
    L.append("- 毎日の記事：その日の値動きの説明と関係する言葉だけを、見出し・まとめ・用語解説に使う。関係しない話題を無理に入れない")
    path = OUT / f"{day}.md"
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    (OUT / "latest.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", path)
    return path


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "trends":
        cmd_trends()
    elif len(sys.argv) > 1 and sys.argv[1] == "build":
        cmd_build(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        print(__doc__)
