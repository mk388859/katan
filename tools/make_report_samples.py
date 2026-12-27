#!/usr/bin/env python3
"""「レポートの見本」のページ（src/pages/samples.html）に入れる図と表の行を作ります。

立地分析と月次レポートの見本に出てくる数値は、すべて架空です。数値を変えるときは、
このファイルの上のほうの数字を直して、もう一度動かします。本文に書いた数字
（src/pages/samples.html）も、合わせて直してください。

  python tools/make_report_samples.py     src/partials/sample-*.html を作り直す

必要なもの: Python 3.11 以上（ほかのライブラリは使いません）
"""
import math
import random
import re
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "partials"


def n(v):
    return f"{v:,}"


def top_round(x, y, w, h, r=4):
    r = min(r, h, w / 2)
    return (f"M{x:.1f},{y+h:.1f}V{y+r:.1f}Q{x:.1f},{y:.1f} {x+r:.1f},{y:.1f}"
            f"H{x+w-r:.1f}Q{x+w:.1f},{y:.1f} {x+w:.1f},{y+r:.1f}V{y+h:.1f}Z")


def frame(W, H, L, R, T, B, ymax, ticks, fmt=n):
    """横の目盛り線と y 軸のラベル。y を返す関数も返す。"""
    def y(v):
        return B - (B - T) * v / ymax
    out = []
    for t in ticks:
        cls = "c-base" if t == 0 else "c-grid"
        out.append(f'<line class="{cls}" x1="{L}" x2="{R}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>')
        out.append(f'<text class="c-t" x="{L-8}" y="{y(t)+4:.1f}" text-anchor="end">{fmt(t)}</text>')
    return y, "\n".join(out)


# ---------------- 立地分析 ----------------
YEARS = [2025, 2030, 2035, 2040, 2045]
A7584 = [9900, 10900, 10300, 9500, 9500]
A85 = [4300, 5000, 6100, 6600, 6300]
NINTEI = [4900, 5500, 6100, 6400, 6300]
A75 = [a + b for a, b in zip(A7584, A85)]
assert A75 == [14200, 15900, 16400, 16100, 15800]


def chart_pop():
    W, H, L, R, T, B = 420, 250, 58, 410, 20, 210
    y, g = frame(W, H, L, R, T, B, 18000, [0, 6000, 12000, 18000])
    bw, step = 40, (R - L) / 5
    s = [g]
    for i, yr in enumerate(YEARS):
        x = L + step * i + (step - bw) / 2
        y1 = y(A7584[i])
        s.append(f'<rect class="m-0" x="{x:.1f}" y="{y1:.1f}" width="{bw}" height="{B-y1:.1f}"><title>{yr}年 75〜84歳：{n(A7584[i])}人</title></rect>')
        y2 = y(A75[i])
        s.append(f'<path class="m-2" d="{top_round(x, y2, bw, y1-y2-2)}"><title>{yr}年 85歳以上：{n(A85[i])}人</title></path>')
        s.append(f'<text class="c-t c-ink" x="{x+bw/2:.1f}" y="{y2-7:.1f}" text-anchor="middle">{n(A75[i])}</text>')
        s.append(f'<text class="c-t" x="{x+bw/2:.1f}" y="{B+18}" text-anchor="middle">{yr}年</text>')
    return (f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="半径5kmの中の75歳以上の人口の見通し。'
            f'2025年の14,200人から2035年に16,400人まで増え、2045年は15,800人。85歳以上は2040年の6,600人が最も多い。">' + "\n".join(s) + "</svg>")


def chart_nintei():
    W, H, L, R, T, B = 420, 250, 58, 410, 20, 210
    y, g = frame(W, H, L, R, T, B, 7500, [0, 2500, 5000, 7500])
    bw, step = 40, (R - L) / 5
    s = [g]
    for i, yr in enumerate(YEARS):
        x = L + step * i + (step - bw) / 2
        y1 = y(NINTEI[i])
        s.append(f'<path class="m-1" d="{top_round(x, y1, bw, B-y1)}"><title>{yr}年 認定を受けた人：{n(NINTEI[i])}人</title></path>')
        s.append(f'<text class="c-t c-ink" x="{x+bw/2:.1f}" y="{y1-7:.1f}" text-anchor="middle">{n(NINTEI[i])}</text>')
        s.append(f'<text class="c-t" x="{x+bw/2:.1f}" y="{B+18}" text-anchor="middle">{yr}年</text>')
    return (f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="半径5kmの中で要支援・要介護の認定を受けた人の見通し。'
            f'2025年の4,900人から2040年の6,400人まで増え、2045年は6,300人。">' + "\n".join(s) + "</svg>")


def chart_map(n_others=25):
    """n_others = ほかの種類の施設の数。判断レポートは、住宅型とサ高住（11件）を除く14件"""
    cx, cy, R5 = 160, 150, 112
    k = R5 / 5
    same = [(1.4, 40, 60), (2.8, 150, 54), (3.9, 262, 84), (4.5, 330, 50)]
    assert sum(c for _, _, c in same) == 248
    rnd = random.Random(7)
    pts = [(cx + d * k * math.cos(math.radians(a)), cy - d * k * math.sin(math.radians(a))) for d, a, _ in same]
    others = []
    while len(others) < n_others:
        d, a = 5 * math.sqrt(rnd.uniform(0.03, 0.97)), rnd.uniform(0, 360)
        p = (cx + d * k * math.cos(math.radians(a)), cy - d * k * math.sin(math.radians(a)))
        if all(math.dist(p, q) > 15 for q in pts + others + [(cx, cy)]) and not (cx - 70 < p[0] < cx + 10 and abs(p[1] - cy) < 12) \
                and not (abs(p[0] - cx) < 34 and p[1] < cy - R5 + 22):
            others.append(p)
    s = [f'<circle class="c-ring" cx="{cx}" cy="{cy}" r="{R5/2}"/>', f'<circle class="c-ring c-ring--outer" cx="{cx}" cy="{cy}" r="{R5}"/>']
    for p in others:
        s.append(f'<circle class="m-0 dot" cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="5"><title>ほかの種類の施設</title></circle>')
    for (d, a, cap), p in zip(same, pts):
        s.append(f'<circle class="m-1 dot" cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="6"><title>介護付き有料老人ホーム（{d}km、定員{cap}人）</title></circle>')
    s.append(f'<circle class="c-site-ring" cx="{cx}" cy="{cy}" r="11"/><circle class="c-site" cx="{cx}" cy="{cy}" r="5"><title>候補地</title></circle>')
    s.append(f'<text class="c-t c-ink" x="{cx-16}" y="{cy+4}" text-anchor="end">候補地</text>')
    s.append(f'<text class="c-t" x="{cx}" y="{cy-R5+15}" text-anchor="middle">半径5km</text>')
    return ('<svg class="chart chart--map" viewBox="0 0 320 300" role="img" aria-label="候補地から半径5kmの中の施設。'
            f'介護付き有料老人ホームが4件、ほかの種類の施設が{n_others}件ある。">' + "\n".join(s) + "</svg>")


PRICES = [("介護付き有料老人ホーム", 16.8, 31.5, 21.4, "m-1"),
          ("住宅型有料老人ホーム", 11.2, 19.8, 14.6, "m-0"),
          ("サービス付き高齢者向け住宅", 12.5, 22.0, 15.9, "m-0")]


def chart_price():
    W, L, R, T = 560, 30, 440, 30
    lo, hi = 10, 35
    def x(v):
        return L + (R - L) * (v - lo) / (hi - lo)
    rowh = 50
    B = T + rowh * len(PRICES)
    s = []
    for t in range(10, 36, 5):
        s.append(f'<line class="c-grid" x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{T-8}" y2="{B}"/>')
        s.append(f'<text class="c-t" x="{x(t):.1f}" y="{B+18}" text-anchor="middle">{t}万円</text>')
    for i, (name, a, b, med, cls) in enumerate(PRICES):
        yy = T + rowh * i + 30
        s.append(f'<text class="c-t c-ink" x="{x(a):.1f}" y="{yy-12}">{name}</text>')
        s.append(f'<rect class="{cls}" x="{x(a):.1f}" y="{yy-5}" width="{x(b)-x(a):.1f}" height="10" rx="5"><title>{name}：{a}万〜{b}万円、中央値 {med}万円</title></rect>')
        s.append(f'<circle class="c-med" cx="{x(med):.1f}" cy="{yy}" r="6"><title>中央値 {med}万円</title></circle>')
        s.append(f'<text class="c-t" x="{x(b)+8:.1f}" y="{yy+4}">{a}万〜{b}万円</text>')
    return (f'<svg class="chart" viewBox="0 0 {W} {B+26}" role="img" aria-label="半径5kmの中の施設の月額料金の幅。'
            '介護付き有料老人ホームは16.8万円から31.5万円で中央値21.4万円。住宅型有料老人ホームは11.2万円から19.8万円で中央値14.6万円。'
            'サービス付き高齢者向け住宅は12.5万円から22.0万円で中央値15.9万円。">' + "\n".join(s) + "</svg>")


# ---------------- 月次レポート ----------------
BANDS = ["0", "2", "4", "6", "8", "10", "12", "14", "16", "18", "20", "22"]
NOW = [3.0, 3.0, 3.0, 5.1, 9.8, 11.2, 10.4, 10.9, 8.6, 4.2, 3.2, 3.0]
PREV = [3.0, 3.0, 3.0, 5.4, 9.8, 11.3, 10.4, 10.9, 9.1, 5.0, 3.2, 3.0]


def chart_bands():
    W, H, L, R, T, B = 640, 270, 44, 630, 24, 226
    y, g = frame(W, H, L, R, T, B, 12, [0, 4, 8, 12], lambda v: f"{v}人")
    step = (R - L) / 12
    bw = 30
    s = [g]
    for i, b in enumerate(BANDS):
        x = L + step * i + (step - bw) / 2
        y1 = y(NOW[i])
        lab = f"{b}〜{int(b)+2}時"
        s.append(f'<path class="m-1" d="{top_round(x, y1, bw, B-y1)}"><title>{lab}：今月 {NOW[i]}人、前の月 {PREV[i]}人</title></path>')
        yp = y(PREV[i])
        s.append(f'<line class="c-prev-halo" x1="{x-5:.1f}" x2="{x+bw+5:.1f}" y1="{yp:.1f}" y2="{yp:.1f}"/>')
        s.append(f'<line class="c-prev" x1="{x-5:.1f}" x2="{x+bw+5:.1f}" y1="{yp:.1f}" y2="{yp:.1f}"><title>{lab}：前の月 {PREV[i]}人</title></line>')
        s.append(f'<text class="c-t" x="{L+step*i:.1f}" y="{B+18}" text-anchor="middle">{b}時</text>')
    s.append(f'<text class="c-t" x="{R:.1f}" y="{B+18}" text-anchor="end">24時</text>')
    xi = L + step * 9 + step / 2
    s.append(f'<text class="c-t c-ink c-b" x="{xi:.1f}" y="{y(5.0)-22:.1f}" text-anchor="middle">18〜20時</text>')
    s.append(f'<text class="c-t c-ink c-b" x="{xi:.1f}" y="{y(5.0)-8:.1f}" text-anchor="middle">0.8人減</text>')
    return (f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="時間帯ごとの平均の配置人数。今月と前の月。'
            '18時から20時は前の月の5.0人から4.2人に減った。16時から18時は9.1人から8.6人、6時から8時は5.4人から5.1人に減った。ほかの時間帯はほぼ同じ。">'
            + "\n".join(s) + "</svg>")


NIGHTS = {2: 4, 3: 5, 4: 5, 5: 4, 6: 2, 7: 1, 8: 1}
assert sum(NIGHTS.values()) == 22 and sum(k * v for k, v in NIGHTS.items()) == 90


def chart_nights():
    W, H, L, R, T, B = 360, 250, 40, 350, 24, 206
    y, g = frame(W, H, L, R, T, B, 6, [0, 2, 4, 6], lambda v: f"{v}人")
    step = (R - L) / 7
    bw = 28
    s = [g]
    for i, (k, v) in enumerate(NIGHTS.items()):
        x = L + step * i + (step - bw) / 2
        y1 = y(v)
        s.append(f'<path class="m-2" d="{top_round(x, y1, bw, B-y1)}"><title>夜勤 {k}回：{v}人</title></path>')
        s.append(f'<text class="c-t c-ink" x="{x+bw/2:.1f}" y="{y1-7:.1f}" text-anchor="middle">{v}</text>')
        s.append(f'<text class="c-t" x="{x+bw/2:.1f}" y="{B+18}" text-anchor="middle">{k}回</text>')
    s.append(f'<text class="c-t" x="{(L+R)/2}" y="{B+38}" text-anchor="middle">1か月の夜勤の回数</text>')
    return (f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="夜勤の回数ごとの職員の人数。2回が4人、3回が5人、4回が5人、5回が4人、6回が2人、7回が1人、8回が1人。">'
            + "\n".join(s) + "</svg>")


def th_row(cells):
    return "<tr>" + "".join(f"<td>{c}</td>" if i else f'<th scope="row">{c}</th>' for i, c in enumerate(cells)) + "</tr>"


def prefixed(svg: str) -> str:
    """図の class に、このページ用の頭の文字（rs-）を付ける。"""
    return re.sub(r'class="([^"]+)"', lambda m: 'class="' + " ".join("rs-" + c for c in m.group(1).split()) + '"', svg)


def main() -> None:
    pop_rows = "\n".join(th_row([f"{yr}年", n(A75[i]), n(A85[i]), n(NINTEI[i])]) for i, yr in enumerate(YEARS))
    band_rows = "\n".join(
        th_row([f"{b}〜{int(b)+2}時", f"{PREV[i]:.1f}", f"{NOW[i]:.1f}",
                "—" if NOW[i] == PREV[i] else f"{NOW[i]-PREV[i]:+.1f}".replace("-", "−")])
        for i, b in enumerate(BANDS))
    parts = {
        "sample-loc-pop": prefixed(chart_pop()), "sample-loc-nintei": prefixed(chart_nintei()),
        "sample-loc-map": prefixed(chart_map()), "sample-open-map": prefixed(chart_map(14)), "sample-loc-price": prefixed(chart_price()),
        "sample-mon-bands": prefixed(chart_bands()), "sample-mon-nights": prefixed(chart_nights()),
        "sample-loc-pop-rows": pop_rows, "sample-mon-band-rows": band_rows,
    }
    note = "{#- tools/make_report_samples.py が作ったファイルです。数値は架空。直すときは、スクリプトを直して作り直します。 -#}\n"
    for name, body in parts.items():
        (OUT / f"{name}.html").write_text(note + body + "\n", encoding="utf-8")
    print(f"{len(parts)} 個のファイルを {OUT} に作りました。")


if __name__ == "__main__":
    main()
