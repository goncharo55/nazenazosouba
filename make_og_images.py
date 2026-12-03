"""記事ごとのシェア画像（1200x630）を docs/og/<日付>.jpg に作る。XやLINEで共有されたときに出る画像。

  python make_og_images.py            # まだ無い記事ぶんだけ作る
  python make_og_images.py --force    # 全記事を作り直す
  python make_og_images.py --date 2026-12-02

中身：テーマ別イラストを暗くした背景に、見出し・日経平均の終値と前日比（記事の指標カードの値）・ずんだもんとめたん（日経の動きで表情が変わる）。
日本語フォントが必要（Windows の游ゴシック、または Linux の Noto Sans CJK）。GitHub Actions（.github/workflows/og-images.yml）が、
新しい記事が増えたときに、足りない分を作ってコミットする。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import db
import visuals

BASE = Path(__file__).parent
OUT = BASE / "docs" / "og"
W, H = 1200, 630
NAVY = (22, 40, 66)

FONT_BOLD = [r"C:\Windows\Fonts\YuGothB.ttc", r"C:\Windows\Fonts\meiryob.ttc",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
             "/usr/share/fonts/opentype/noto/NotoSansCJKjp-Bold.otf"]
FONT_REG = [r"C:\Windows\Fonts\YuGothM.ttc", r"C:\Windows\Fonts\meiryo.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"]


def font(paths, size):
    for p in paths:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size, index=0)
            except OSError:
                continue
    raise SystemExit("日本語フォントが見つかりません（fonts-noto-cjk を入れてください）")


NO_START = set("、。，．・：；？！）」』】〕ー…")


def _alnum(c: str) -> bool:
    return c.isascii() and (c.isalnum() or c in ".,%&+-")


def _no_break(prev: str, ch: str) -> bool:
    """この位置で改行してはいけない（英数字や数字の途中、数字と単位の間、行頭に来てはいけない文字）。"""
    if ch in NO_START or ch in "円%％倍万億兆―—":
        return True
    if _alnum(prev) and _alnum(ch):
        return True
    if prev in "万億兆" and ch.isdigit():
        return True
    return False


def wrap(text: str, f, width: int, max_lines: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if f.getlength(cur + ch) > width and cur and not _no_break(cur[-1], ch):
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][:-1] + "…"
    return lines


def headline_text(ed: dict) -> str:
    base = (ed.get("headline") or "").strip()
    if len(base) > 44:
        first = re.split(r"\s*[―—]+\s*", base)[0].strip()
        if len(first) >= 16:
            base = first
    return re.sub(r"\s*([―—]+)\s*", lambda m: m.group(1), base)  # 「 ― 」の空白を詰める（行頭に来ないように）


def card(ed: dict, ticker: str):
    for i in ed.get("indices") or []:
        if i.get("ticker") == ticker:
            return i
    return None


def build(ed: dict, path: Path) -> None:
    im = Image.new("RGB", (W, H), NAVY)
    bf = visuals.banner_file(ed)
    if bf:
        bg = Image.open(bf).convert("RGB")
        s = max(W / bg.width, H / bg.height)
        bg = bg.resize((round(bg.width * s), round(bg.height * s)), Image.LANCZOS)
        x, y = (bg.width - W) // 2, (bg.height - H) // 2
        bg = bg.crop((x, y, x + W, y + H)).filter(ImageFilter.GaussianBlur(2))
        im.paste(bg)
    # 左から濃い紺で覆って、文字を読みやすくする
    ov = Image.new("RGBA", (W, H))
    px = ov.load()
    for xx in range(W):
        a = int(235 - 120 * min(1.0, xx / W))
        for yy in range(H):
            px[xx, yy] = NAVY + (a,)
    im = Image.alpha_composite(im.convert("RGBA"), ov)
    d = ImageDraw.Draw(im)
    f_site, f_date = font(FONT_BOLD, 34), font(FONT_BOLD, 28)
    f_head = font(FONT_BOLD, 58)
    f_num, f_small = font(FONT_BOLD, 38), font(FONT_REG, 16)
    # 上：サイト名と日付
    d.text((60, 44), "なぜなぞ相場", font=f_site, fill="white")
    ed_date = ed["edition_date"]
    label = f"{int(ed_date[5:7])}月{int(ed_date[8:])}日号"
    tw = f_date.getlength(label)
    x0 = 60 + f_site.getlength("なぜなぞ相場") + 22
    d.rounded_rectangle((x0, 46, x0 + tw + 28, 46 + 44), radius=22, fill=(224, 161, 43))
    d.text((x0 + 14, 50), label, font=f_date, fill=(30, 30, 30))
    # 見出し
    lines = wrap(headline_text(ed), f_head, 740, 4)
    y = 128
    for ln in lines:
        d.text((60, y), ln, font=f_head, fill="white")
        y += 76
    # 日経平均（記事の指標カードの値）
    n = card(ed, "^N225")
    if n:
        pct = float(n["pct"])
        sign = "+" if pct >= 0 else ""
        col = (255, 138, 128) if pct >= 0 else (144, 202, 249)
        d.text((60, H - 112), f"日経平均 {n['value_text'].split('.')[0]}円", font=f_num, fill="white")
        d.text((60 + f_num.getlength(f"日経平均 {n['value_text'].split('.')[0]}円") + 20, H - 112), f"{sign}{pct:.2f}%", font=f_num, fill=col)
        zf, mf = visuals._FACES[visuals.mood(pct)]
    else:
        zf, mf = "normal", "normal"
    # ずんだもん＆めたん
    for who, expr, x_, w_ in (("zunda", zf, 830, 300), ("metan", mf, 930, 290)):
        fp = BASE / "assets" / "chara_web" / f"{who}_{expr}_open.webp"
        if fp.exists():
            ch = Image.open(fp).convert("RGBA")
            ch = ch.resize((w_, round(ch.height * w_ / ch.width)), Image.LANCZOS)
            im.alpha_composite(ch, (x_, H - ch.height))
    d.text((W - 30 - f_small.getlength("VOICEVOX:ずんだもん / VOICEVOX:四国めたん  立ち絵：坂本アヒル様"), 22),
           "VOICEVOX:ずんだもん / VOICEVOX:四国めたん  立ち絵：坂本アヒル様", font=f_small, fill=(190, 205, 222))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(path, "JPEG", quality=84, optimize=True, progressive=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--date")
    a = ap.parse_args()
    n = 0
    for m in db.list_editions():
        d = m["edition_date"]
        if a.date and d != a.date:
            continue
        out = OUT / f"{d}.jpg"
        if out.exists() and not (a.force or a.date):
            continue
        build(db.get_edition(d), out)
        n += 1
    print("og images:", n, "->", OUT)


if __name__ == "__main__":
    sys.exit(main())
