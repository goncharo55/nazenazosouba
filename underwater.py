"""含み損メーター（日経225）：保有株のうち、いくら分が含み損かの「推定」を毎日作る。

求め方（チップ分布）:
  1. 銘柄ごとに、過去5年の日足（高値・安値・終値・出来高）と発行済株式数を取る。
  2. 毎日、「出来高 ÷ 発行済株式数」の割合だけ保有者が入れ替わると考え、その日の売買価格（安値〜高値の三角分布）で買った人が増えるとする。
     古い保有者は同じ割合だけ薄まる。
  3. 今の株価より高い価格で買った分を「含み損」とみなす。日経225の223銘柄を時価総額で重みづけして合計する。
注意: 実際の保有者のデータではなく**推定**。人数ではなく**株数ベース**。持ち合い・配当・信用取引は織り込めていない。

使い方:
  python underwater.py [--date YYYY-MM-DD]      # data/underwater_latest.json と data/underwater_alerts.json を更新
出力:
  data/underwater_latest.json  : 最新日の値・1年分の推移・全銘柄の一覧
  data/underwater_alerts.json  : 前日比が大きく動いた日・過去1年の最高/最低を更新した日の記録（一度書いたら書き換えない）
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

BASE = Path(__file__).parent
DATA = BASE / "data"
LATEST = DATA / "underwater_latest.json"
ALERTS = DATA / "underwater_alerts.json"
SHARES = DATA / "underwater_shares.json"

NB = 240                 # 価格帯の数（対数で等間隔）
SERIES_DAYS = 330        # 推移として残す営業日数
MIN_STOCKS = 200         # これより少なければ更新しない（取得失敗とみなす）
ALERT_JUMP = 5.0         # 前日比(ポイント)がこれ以上なら「大きく動いた」


def load_codes() -> list[tuple[str, str]]:
    with open(BASE / "nikkei225_list.csv", encoding="utf-8-sig") as f:
        return [(r["code"], r["name"]) for r in csv.DictReader(f)]


def load_shares(tickers: list[str]) -> dict[str, float]:
    """発行済株式数。30日以内のキャッシュがあれば使い、無い銘柄・古い分だけ取り直す。"""
    cache = {}
    if SHARES.exists():
        j = json.loads(SHARES.read_text(encoding="utf-8"))
        cache = j.get("shares", {})
        fresh = (date.today() - date.fromisoformat(j.get("date", "2000-01-01"))).days <= 30
    else:
        fresh = False
    out = {}
    for tk in tickers:
        if fresh and tk in cache:
            out[tk] = cache[tk]
            continue
        try:
            sh = yf.Ticker(tk).fast_info.get("shares")
            if sh:
                out[tk] = float(sh)
                continue
        except Exception:  # noqa: BLE001
            pass
        if tk in cache:
            out[tk] = cache[tk]
    if out:
        SHARES.write_text(json.dumps({"date": date.today().isoformat(), "shares": out}, ensure_ascii=False), encoding="utf-8")
    return out


def chip(df: pd.DataFrame, shares: float):
    """戻り値: (日付→(含み損割合, 終値)の辞書(直近のみ), 最新の含み損割合, 推定平均取得価格, 初期分布の残り)"""
    df = df.dropna(subset=["Close", "High", "Low", "Volume"])
    df = df[df["Volume"] > 0]
    if len(df) < 200:
        return None
    lo, hi = float(df["Low"].min()) * 0.9, float(df["High"].max()) * 1.1
    edges = np.geomspace(lo, hi, NB + 1)
    mid = np.sqrt(edges[:-1] * edges[1:])
    first = df.iloc[0]
    dist = ((mid >= first["Low"]) & (mid <= first["High"])).astype(float)
    if dist.sum() == 0:
        dist = np.eye(NB)[np.argmin(abs(mid - first["Close"]))]
    dist = dist / dist.sum()
    unknown = 1.0
    series = {}
    n = len(df)
    for i in range(1, n):
        row = df.iloc[i]
        r = min(float(row["Volume"]) / shares, 1.0)
        l, h, c = float(row["Low"]), float(row["High"]), float(row["Close"])
        w = np.maximum(0.0, 1 - np.abs(mid - (l + h + c) / 3) / max((h - l) / 2 + 1e-9, 1e-9))
        w = w / w.sum() if w.sum() > 0 else np.eye(NB)[np.argmin(abs(mid - c))]
        dist = dist * (1 - r) + w * r
        unknown *= (1 - r)
        if i >= n - SERIES_DAYS:
            series[str(df.index[i].date())] = (float(dist[mid > c].sum() / dist.sum()), c)
    cur = float(df["Close"].iloc[-1])
    under = float(dist[mid > cur].sum() / dist.sum())
    avg_cost = float((dist * mid).sum() / dist.sum())
    return series, under, avg_cost, unknown, cur


def compute() -> dict:
    codes = load_codes()
    tickers = [c + ".T" for c, _ in codes]
    data = yf.download(tickers, period="5y", interval="1d", auto_adjust=False, progress=False, group_by="ticker", threads=True)
    shares = load_shares(tickers)
    stocks, SER = [], {}
    for (code, name), tk in zip(codes, tickers):
        try:
            res = chip(data[tk], shares[tk])
        except Exception:  # noqa: BLE001
            res = None
        if res is None:
            continue
        series, under, avg_cost, unknown, cur = res
        stocks.append({"code": code, "name": name, "under": round(under, 4), "avg_cost": round(avg_cost, 1), "price": round(cur, 1),
                       "mcap": cur * shares[tk], "unknown": unknown})
        SER[code] = (series, shares[tk])
    if len(stocks) < MIN_STOCKS:
        raise RuntimeError(f"取得できた銘柄が少なすぎます: {len(stocks)}/{len(codes)}")
    days = sorted({d for s, _ in SER.values() for d in s})
    series_out = []
    for d in days:
        num = den = 0.0
        cnt = 0
        for s, sh in SER.values():
            if d in s:
                u, p = s[d]
                num += u * p * sh
                den += p * sh
                cnt += 1
        if cnt >= MIN_STOCKS:
            series_out.append([d, round(num / den, 4)])
    # 最新日は、最新日に値がそろっている銘柄だけで集計した値（=series_out の最後）
    latest_day = series_out[-1][0]
    total = sum(s["mcap"] for s in stocks)
    cw = series_out[-1][1]
    out = {
        "date": latest_day,
        "generated_at_jst": datetime.now(timezone_jst()).strftime("%Y-%m-%d %H:%M JST"),
        "n": len(stocks),
        "under_cap_weighted": cw,
        "under_simple": round(float(np.mean([s["under"] for s in stocks])), 4),
        "n_over_half": int(sum(1 for s in stocks if s["under"] > 0.5)),
        "unknown_median": round(float(np.median([s["unknown"] for s in stocks])), 4),
        "series": series_out,
        "stocks": sorted(({k: v for k, v in s.items() if k not in ("mcap", "unknown")} | {"w": round(s["mcap"] / total, 5)}
                          for s in stocks), key=lambda x: -x["under"]),
    }
    return out


def timezone_jst():
    from datetime import timezone
    return timezone(timedelta(hours=9))


# ------------------------------------------------------------------ アラート（乱高下・1年の最高/最低）
def alert_for(series: list, idx: int) -> dict | None:
    """series[idx] の日が「大きく動いた」か「過去1年の最高/最低」かを判定する。"""
    if idx < 1:
        return None
    d, v = series[idx]
    prev = series[idx - 1][1]
    delta = round((v - prev) * 100, 1)
    window = [x[1] for x in series[max(0, idx - 249):idx + 1]]
    kinds = []
    if delta >= ALERT_JUMP:
        kinds.append("jump_up")
    if delta <= -ALERT_JUMP:
        kinds.append("jump_down")
    if len(window) >= 120 and v >= max(window):
        kinds.append("year_high")
    if len(window) >= 120 and v <= min(window):
        kinds.append("year_low")
    if not kinds:
        return None
    return {"date": d, "under": v, "prev": prev, "delta_pt": delta, "kinds": kinds}


def update_alerts(out: dict) -> dict | None:
    """最新日のアラートを記録する（一度書いた日は書き換えない）。最新日のアラートを返す。"""
    log = json.loads(ALERTS.read_text(encoding="utf-8")) if ALERTS.exists() else {"alerts": []}
    have = {a["date"] for a in log["alerts"]}
    series = out["series"]
    # 初回だけ、過去分も判定して記録する（直近の月ごとの記事・ひとことで使えるように）
    todo = range(1, len(series)) if not log["alerts"] else [len(series) - 1]
    for i in todo:
        a = alert_for(series, i)
        if a and a["date"] not in have:
            log["alerts"].append(a)
            have.add(a["date"])
    log["alerts"].sort(key=lambda a: a["date"])
    ALERTS.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    return alert_for(series, len(series) - 1)


# ------------------------------------------------------------------ 読み出し（render側が使う）
def load_latest() -> dict | None:
    if not LATEST.exists():
        return None
    return json.loads(LATEST.read_text(encoding="utf-8"))


def load_alerts() -> dict[str, dict]:
    if not ALERTS.exists():
        return {}
    return {a["date"]: a for a in json.loads(ALERTS.read_text(encoding="utf-8")).get("alerts", [])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="この日付の分がそろっていなければ失敗（YYYY-MM-DD）")
    a = ap.parse_args()
    if a.date and LATEST.exists() and load_latest().get("date") == a.date:
        print("すでに最新です:", a.date)
        return 0
    t = time.time()
    out = compute()
    if a.date and out["date"] < a.date:
        print(f"最新の日足が {out['date']} までしかありません（{a.date} ぶりが未反映）", file=sys.stderr)
        return 3
    al = update_alerts(out)
    out["alert"] = al
    LATEST.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"{out['date']} 含み損 {out['under_cap_weighted'] * 100:.1f}%（時価総額加重）/ 銘柄 {out['n']} / {time.time() - t:.0f}秒 / alert={al}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
