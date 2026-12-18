"""「不安なときに見るページ」と、記事の「安心材料／気をつけること」に使う、過去データの集計。

数字は yfinance の過去の終値（日経平均は1970年から、S&P500、VIX）だけから作る（research.py と同じ集計の方法）。
research.py と違い、data/research/index.json（動画のテーマ重複チェック）には記録しない。結果は data/anxiety.json に1つだけ。

  python anxiety.py        # data/anxiety.json を更新（GitHub Actions が毎日実行する）

中身:
  studies : 「1日で○%以上下がった日」「高値から○%下げた日」「VIXが30を超えた日」のあと、翌日〜1年後にどうなったか
  now     : いまの状態（直近の終値・前日比・52週高値からの下落・VIXの過去の中での位置）
  ※ 過去の結果であり、将来を保証しない。売買の推奨ではない。
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import research

BASE = Path(__file__).parent
OUT = BASE / "data" / "anxiety.json"
JST = timezone(timedelta(hours=9))
HZ = [("翌日", 1), ("1週間後", 5), ("1か月後", 21), ("3か月後", 63), ("6か月後", 126), ("1年後", 252)]
START = "1970-01-01"
WIN = 252  # 52週 ≒ 252営業日


def _closes(ticker: str) -> pd.Series:
    return research.load_closes(ticker, START, date.today().isoformat())


def _pick(mask: pd.Series, gap: int) -> list:
    return research.pick_dates(mask.fillna(False), gap)


def _stats(target: pd.Series, dates: list) -> tuple[list, dict]:
    idx = list(target.index)
    arr = np.array(idx, dtype=object)
    rows = []
    for d in dates:
        pos = int(np.searchsorted(arr, d))
        if pos >= len(idx):
            continue
        r = {"date": str(d)}
        for label, n in HZ:
            r[label] = round(float(target.iloc[pos + n] / target.iloc[pos] * 100 - 100), 2) if pos + n < len(idx) else None
        rows.append(r)
    summ = {}
    for label, _ in HZ:
        v = np.array([r[label] for r in rows if r[label] is not None])
        if len(v) >= 5:
            summ[label] = {"n": int(len(v)), "mean": round(float(v.mean()), 2), "median": round(float(np.median(v)), 2),
                           "win_rate": round(float((v > 0).mean() * 100), 1), "best": round(float(v.max()), 2),
                           "worst": round(float(v.min()), 2)}
    return rows, summ


def _baseline(target: pd.Series) -> dict:
    out = {}
    for label, n in HZ:
        f = (target.shift(-n) / target * 100 - 100).dropna()
        out[label] = {"win_rate": round(float((f > 0).mean() * 100), 1), "median": round(float(f.median()), 2)}
    return out


def _recovery(target: pd.Series, dates: list) -> dict:
    """各日の直前の52週高値を、その後の終値が取り戻すまでの営業日数。"""
    peak = target.rolling(WIN, min_periods=100).max()
    idx = list(target.index)
    days, open_n = [], 0
    for d in dates:
        pos = idx.index(d)
        p = peak.iloc[pos]
        hit = np.where(target.iloc[pos:].values >= p)[0]
        if len(hit):
            days.append(int(hit[0]))
        else:
            open_n += 1
    return {"n": len(dates), "recovered": len(days), "not_yet": open_n,
            "median_days": int(np.median(days)) if days else None,
            "within_3m": round(sum(1 for x in days if x <= 63) / len(dates) * 100, 1) if dates else None,
            "within_1y": round(sum(1 for x in days if x <= 252) / len(dates) * 100, 1) if dates else None}


def study(sid: str, group: str, title: str, cond: str, name: str, target: pd.Series, dates: list, extra: dict | None = None) -> dict:
    rows, summ = _stats(target, dates)
    s = {"id": sid, "group": group, "title": title, "condition": cond, "name": name, "n": len(rows),
         "data_from": str(target.index[0]), "data_until": str(target.index[-1]),
         "summary": summ, "baseline": _baseline(target), "latest_event": rows[-1]["date"] if rows else None}
    if extra:
        s.update(extra)
    return s


def build() -> dict:
    n225, spx, vix = _closes("^N225"), _closes("^GSPC"), _closes("^VIX")
    studies = []
    # ① 1日で大きく下がった日のあと
    for thr in (2, 3, 5):
        d = _pick((n225.pct_change() * 100) <= -thr, 20)
        studies.append(study(f"n225_drop{thr}", "drop", f"日経平均が1日で{thr}%以上下がった日", f"1日で{thr}%以上の下落", "日経平均", n225, d))
    for thr in (2, 3):
        d = _pick((spx.pct_change() * 100) <= -thr, 20)
        studies.append(study(f"spx_drop{thr}", "drop", f"S&P500が1日で{thr}%以上下がった日", f"1日で{thr}%以上の下落", "S&P500", spx, d))
    # ② 52週高値から下げた日（高値から○%下がった最初の日）のあと＋高値を取り戻すまで
    for nm, ser, key in (("日経平均", n225, "n225"), ("S&P500", spx, "spx")):
        dd = ser / ser.rolling(WIN, min_periods=100).max() - 1
        for thr in (10, 20):
            m = (dd <= -thr / 100) & (dd.shift(1) > -thr / 100)
            d = _pick(m, 60)
            studies.append(study(f"{key}_dd{thr}", "drawdown", f"{nm}が52週高値から{thr}%下がった日", f"52週高値から{thr}%の下落", nm, ser, d,
                                 {"recovery": _recovery(ser, d)}))
    # ③ VIXが30を超えた日（恐怖指数が跳ね上がった日）のあとのS&P500
    d = _pick((vix >= 30) & (vix.shift(1) < 30), 20)
    d = [x for x in d if x in set(spx.index)]
    studies.append(study("vix30", "vix", "VIX（恐怖指数）が30を超えた日", "VIXが30未満から30以上に上がった日", "S&P500", spx, d))

    def now_of(ser: pd.Series) -> dict:
        peak = ser.rolling(WIN, min_periods=100).max()
        return {"date": str(ser.index[-1]), "close": round(float(ser.iloc[-1]), 2),
                "pct": round(float(ser.pct_change().iloc[-1] * 100), 2),
                "dd52": round(float((ser.iloc[-1] / peak.iloc[-1] - 1) * 100), 2),
                "high52": round(float(peak.iloc[-1]), 2), "high52_date": str(ser[ser >= peak.iloc[-1] * 0.99999].index[-1])}

    v = vix.dropna()
    now = {"n225": now_of(n225), "spx": now_of(spx),
           "vix": {"date": str(v.index[-1]), "close": round(float(v.iloc[-1]), 2),
                   "rank": round(float((v < v.iloc[-1]).mean() * 100), 1)}}
    quant = [round(float(x), 2) for x in np.percentile(v.values, list(range(0, 101, 5)))]
    return {"generated_at_jst": datetime.now(JST).strftime("%Y-%m-%d %H:%M JST"), "data_until": str(n225.index[-1]),
            "note": "終値ベース。過去の結果であり将来を保証しない。売買の推奨ではない。",
            "studies": studies, "now": now, "vix_quantiles": quant}


def load() -> dict | None:
    return json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None


def main() -> int:
    d = build()
    # 取得失敗などで中身が空に近いときは、前のファイルを残す
    if len(d["studies"]) < 8 or any(s["n"] < 5 for s in d["studies"]):
        print("集計が不十分なので更新しません", file=sys.stderr)
        return 2
    OUT.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT, "| studies:", len(d["studies"]), "| until", d["data_until"])
    for s in d["studies"]:
        m = s["summary"].get("1か月後", {})
        print(f"  {s['id']:12s} n={s['n']:3d}  1か月後 上昇{m.get('win_rate')}% 中央値{m.get('median')}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
