"""主要イベントカレンダーのデータ。**日付は公式サイトで確認したものだけ**を載せる（確認日: 2026-11-29）。

日付はすべて日本時間(JST)。米国の指標・会合は、日本では夜〜翌早朝に出るので、日本時間の日付で載せ、米国の日付は note に書く。
確認できていない予定（米GDP・PCEなど）は載せない。足すときは、公式の予定表を見て、source_url と一緒に追加する。

イベント: {date, time, title, short, category, importance, note, source, source_url}
  category   : cb(中央銀行) / us(米国の指標) / jp(日本の指標) / mk(市場の休みなど)
  importance : 3=特に大きい / 2=大きい / 1=参考
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

VERIFIED_ON = "2026-11-29"
HORIZON_END = "2027-03-31"  # ここまでの予定は公式で確認済み（これより先は未掲載）

CATEGORIES = {"cb": "中央銀行", "us": "米国の指標", "jp": "日本の指標", "mk": "市場の休み・SQ"}

SRC = {
    "fed": ("FRB（米連邦準備制度理事会）", "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"),
    "boj": ("日本銀行", "https://www.boj.or.jp/mopo/mpmsche_minu/index.htm"),
    "ecb": ("ECB（欧州中央銀行）", "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html"),
    "emp": ("米労働省(BLS)", "https://www.bls.gov/schedule/news_release/empsit.htm"),
    "cpi": ("米労働省(BLS)", "https://www.bls.gov/schedule/news_release/cpi.htm"),
    "jcpi": ("総務省統計局（e-Stat）", "https://www.e-stat.go.jp/release-calendar/statistics/00200573"),
    "gdp": ("内閣府（e-Stat）", "https://www.e-stat.go.jp/release-calendar/statistics/00100409"),
    "tankan": ("日本銀行（統計データの公表・掲載予定）", "https://www.boj.or.jp/statistics/outline/index.htm"),
    "jpx": ("日本取引所グループ", "https://www.jpx.co.jp/corporate/about-jpx/calendar/index.html"),
    "sq": ("日本取引所グループ（大阪取引所のルール：第2金曜日）", "https://www.jpx.co.jp/derivatives/rules/last-trading-day/index.html"),
    "nyse": ("NYSE", "https://www.nyse.com/trade/hours-calendars"),
}

# 東証の休業日（JPX公式。2026-12〜2027-03ぶり）
TSE_HOLIDAYS = {
    "2026-12-31": "年末休業", "2027-01-01": "元日", "2027-01-02": "年始休業", "2027-01-03": "年始休業",
    "2027-01-11": "成人の日", "2027-02-11": "建国記念の日", "2027-02-23": "天皇誕生日",
    "2027-03-21": "春分の日", "2027-03-22": "振替休日（春分の日）",
}

_E: list[dict] = []


def _add(d, title, short, cat, imp, src, time="", note="", end=None):
    name, url = SRC[src]
    _E.append({"date": d, "time": time, "title": title, "short": short, "category": cat, "importance": imp,
               "note": note, "source": name, "source_url": url})


# ---- 中央銀行（日本時間。FOMCは米東部時間14:00に声明、日本では翌朝）
_add("2026-12-10", "FOMC（米連邦公開市場委員会）の結果発表", "FOMC", "cb", 3, "fed", "04:00頃",
     "米国時間12/8〜9の会合。経済見通し（SEP）も公表。会見あり")
_add("2027-01-28", "FOMC（米連邦公開市場委員会）の結果発表", "FOMC", "cb", 3, "fed", "04:00頃", "米国時間1/26〜27の会合")
_add("2027-03-18", "FOMC（米連邦公開市場委員会）の結果発表", "FOMC", "cb", 3, "fed", "03:00頃",
     "米国時間3/16〜17の会合。経済見通し（SEP）も公表。米国は夏時間のため日本時間の3:00")
_add("2026-12-18", "日銀 金融政策決定会合の結果", "日銀会合", "cb", 3, "boj", "", "12/17〜18の会合。総裁の会見あり")
_add("2027-01-22", "日銀 金融政策決定会合の結果＋展望レポート", "日銀会合", "cb", 3, "boj", "",
     "1/21〜22の会合。経済・物価情勢の展望（展望レポート）も公表")
_add("2027-03-18", "日銀 金融政策決定会合の結果", "日銀会合", "cb", 3, "boj", "", "3/17〜18の会合")
_add("2026-12-17", "ECB（欧州中央銀行）の金融政策会合", "ECB", "cb", 2, "ecb", "夜", "12/16〜17の会合。2日目に結果と会見")
_add("2027-02-04", "ECB（欧州中央銀行）の金融政策会合", "ECB", "cb", 2, "ecb", "夜", "2/3〜4の会合。2日目に結果と会見")
_add("2027-03-18", "ECB（欧州中央銀行）の金融政策会合", "ECB", "cb", 2, "ecb", "夜", "3/17〜18の会合。2日目に結果と会見")

# ---- 米国の指標（米東部 8:30 → 日本時間 冬時間22:30 / 夏時間21:30。夏時間は2027-03-14から）
for d, ref, jst in [("2026-12-04", "11月分", "22:30"), ("2027-01-08", "12月分", "22:30"),
                    ("2027-02-05", "1月分", "22:30"), ("2027-03-05", "2月分", "22:30")]:
    _add(d, f"米雇用統計（{ref}）", "米雇用統計", "us", 3, "emp", jst, "非農業部門の雇用者数・失業率など。米国も同じ日付")
for d, ref, jst in [("2026-12-10", "11月分", "22:30"), ("2027-01-13", "12月分", "22:30"),
                    ("2027-02-11", "1月分", "22:30"), ("2027-03-10", "2月分", "22:30")]:
    _add(d, f"米消費者物価指数 CPI（{ref}）", "米CPI", "us", 3, "cpi", jst, "米国のインフレ（物価）の代表的な指標。米国も同じ日付")

# ---- 日本の指標
_add("2026-12-14", "日銀短観（12月調査）", "日銀短観", "jp", 3, "tankan", "08:50",
     "企業の景況感を調べる日銀の調査。大企業・製造業の業況判断DIなどが注目される。次回（3月調査）は2027/4/1")
_add("2026-12-08", "日本のGDP 2次速報（7〜9月期）", "日本GDP", "jp", 2, "gdp", "08:50")
_add("2027-02-15", "日本のGDP 1次速報（10〜12月期）", "日本GDP", "jp", 2, "gdp", "08:50")
_add("2027-03-09", "日本のGDP 2次速報（10〜12月期）", "日本GDP", "jp", 2, "gdp", "08:50")
for d, ref in [("2026-12-18", "11月分"), ("2027-01-22", "12月分・2026年平均"), ("2027-02-19", "1月分"), ("2027-03-19", "2月分")]:
    _add(d, f"全国消費者物価指数 CPI（{ref}）", "全国CPI", "jp", 2, "jcpi", "08:30")
for d, ref in [("2026-12-25", "12月分（中旬速報）"), ("2027-01-29", "1月分（中旬速報）"),
               ("2027-02-26", "2月分（中旬速報）"), ("2027-03-26", "3月分（中旬速報）")]:
    _add(d, f"東京都区部の消費者物価指数 CPI（{ref}）", "東京CPI", "jp", 1, "jcpi", "08:30", "全国CPIに先立って出る、物価の先行指標")

# ---- 市場の休みなど
for d, why in TSE_HOLIDAYS.items():
    if date.fromisoformat(d).weekday() >= 5:
        continue  # 土日は元から休みなので載せない
    _add(d, f"東証 休場（{why}）", "東証休場", "mk", 1, "jpx", "",
         "株式市場は休み。年始は1/3(日)まで休業、取引再開は1/4" if d == "2026-12-31" else "株式市場は休み")
_add("2026-12-30", "東証 年内最終の売買日（大納会）", "大納会", "mk", 1, "jpx", "", "12/31から年始は休業")
_add("2027-01-04", "東証 年明け最初の売買日（大発会）", "大発会", "mk", 1, "jpx", "")
for d, why, note in [("2026-12-24", "米国市場 短縮取引（13時で終了）", "日本時間では12/25の3:00に取引終了"),
                     ("2026-12-25", "米国市場 休場（クリスマス）", ""), ("2027-01-01", "米国市場 休場（元日）", ""),
                     ("2027-01-18", "米国市場 休場（キング牧師記念日）", ""), ("2027-02-15", "米国市場 休場（大統領の日）", ""),
                     ("2027-03-26", "米国市場 休場（聖金曜日）", "")]:
    _add(d, why, "米市場休み" if "休場" in why else "米市場短縮", "mk", 1, "nyse", "", note)


# ---- SQ（第2金曜日。その日が東証の休業日なら前営業日）
def _second_friday(y: int, m: int) -> date:
    d = date(y, m, 1)
    d += timedelta(days=(4 - d.weekday()) % 7)
    return d + timedelta(days=7)


def _sq_events():
    out = []
    for y, m in [(2026, 12), (2027, 1), (2027, 2), (2027, 3)]:
        d = _second_friday(y, m)
        while d.weekday() >= 5 or d.isoformat() in TSE_HOLIDAYS:
            d -= timedelta(days=1)
        major = m in (3, 6, 9, 12)
        name, url = SRC["sq"]
        out.append({"date": d.isoformat(), "time": "", "title": f"{m}月 {'メジャーSQ（先物・オプション）' if major else 'ミニSQ'}",
                    "short": "メジャーSQ" if major else "SQ", "category": "mk", "importance": 3 if major else 2,
                    "note": "日経平均先物・オプションの清算日（第2金曜日）。株価が荒れやすい日" if major else "日経平均ミニ先物などの清算日（第2金曜日）",
                    "source": name, "source_url": url})
    return out


def all_events() -> list[dict]:
    ev = _E + _sq_events()
    return sorted(ev, key=lambda e: (e["date"], -e["importance"], e["short"]))


# ------------------------------------------------------------------ 検査
def check() -> list[str]:
    """日付の整合を機械的に確認する（曜日・重複・出典・期間）。問題があれば文字列で返す。"""
    errs = []
    ev = all_events()
    for e in ev:
        d = date.fromisoformat(e["date"])
        if not e.get("source_url", "").startswith("https://"):
            errs.append(f"出典URLなし: {e['date']} {e['title']}")
        if not ("2026-11-30" <= e["date"] <= HORIZON_END):
            errs.append(f"期間外: {e['date']} {e['title']}")
        wd = d.weekday()
        if e["short"] == "米雇用統計" and wd != 4:
            errs.append(f"米雇用統計が金曜でない: {e['date']}")
        if e["short"] in ("日銀会合", "全国CPI", "東京CPI", "日本GDP", "日銀短観") and wd >= 5:
            errs.append(f"日本の予定が土日: {e['date']} {e['title']}")
        if e["short"] in ("日銀会合", "全国CPI", "東京CPI", "日本GDP", "SQ", "メジャーSQ", "FOMC", "ECB") and e["date"] in TSE_HOLIDAYS \
                and e["short"] not in ("FOMC", "ECB"):
            errs.append(f"東証休業日と重なる: {e['date']} {e['title']}")
        if e["short"] == "東証休場" and wd < 5 and e["date"] not in TSE_HOLIDAYS:
            errs.append(f"休場の日付が公式表と違う: {e['date']}")
    seen = set()
    for e in ev:
        k = (e["date"], e["title"])
        if k in seen:
            errs.append(f"重複: {k}")
        seen.add(k)
    for need in ["FOMC", "日銀会合", "米雇用統計", "米CPI", "メジャーSQ"]:
        if not any(e["short"] == need for e in ev):
            errs.append(f"{need} がない")
    return errs


def horizon_warning(today: date | None = None) -> str | None:
    """予定の最終日が近いとき、更新を促す文を返す。"""
    today = today or date.today()
    last = date.fromisoformat(HORIZON_END)
    if (last - today).days < 45:
        return f"events.py の予定は {HORIZON_END} まで。残り{(last - today).days}日なので、公式の予定表で延長してください。"
    return None


def jp_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.month}/{d.day}({'月火水木金土日'[d.weekday()]})"


# ------------------------------------------------------------------ ICS（Googleカレンダー等に取り込める）
def to_ics() -> str:
    def esc(s):
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//nazenazo-souba//market-events//JA", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:なぜなぞ相場 主要イベント", "X-WR-TIMEZONE:Asia/Tokyo"]
    for e in all_events():
        d = date.fromisoformat(e["date"])
        desc = (e["note"] + "\n" if e["note"] else "") + f"出典: {e['source']} {e['source_url']}"
        t = (e["time"] + "").strip()
        title = ("★" * e["importance"] + " " + e["title"] + (f"（日本時間{t}）" if t[:1].isdigit() else ""))
        lines += ["BEGIN:VEVENT", f"UID:{e['date']}-{abs(hash(e['title'])) % 10**8}@nazenazo-souba.com",
                  f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
                  f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}", f"DTEND;VALUE=DATE:{(d + timedelta(days=1)).strftime('%Y%m%d')}",
                  f"SUMMARY:{esc(title)}", f"DESCRIPTION:{esc(desc)}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


if __name__ == "__main__":
    es = check()
    print("events:", len(all_events()), "errors:", len(es))
    for x in es:
        print(" -", x)
    for e in all_events():
        print(e["date"], jp_date(e["date"]), "★" * e["importance"], e["time"], e["title"])
