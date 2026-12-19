#!/usr/bin/env python3
"""トップページの「全国の介護施設の分布図」を作り直すスクリプト。

使うデータ
  1. 厚生労働省「介護サービス情報公表システム」のオープンデータ（CC BY 4.0）
     https://www.mhlw.go.jp/stf/kaigo-kouhyou_opendata.html
     施設・居住系サービスの CSV を 1 つのフォルダに置く（ファイル名は自由、拡張子 .csv）。
  2. Natural Earth の国境データ（パブリックドメイン）。npm の world-atlas に入っている
     countries-10m.json を使う。 https://www.npmjs.com/package/world-atlas

作るもの
  src/assets/img/map-dots-1500.webp, map-dots-750.webp  施設の位置の点（背景は透明）
  src/partials/map-land.svg                             陸地の形（インライン SVG）
  src/data/map.json                                     件数やデータの時点（キャプションに使う）

使い方
  python tools/make_map.py --csv-dir <CSVのフォルダ> --countries <countries-10m.json> --as-of 2026年6月末

必要なもの: Python 3.11 以上、Pillow と NumPy（pip install pillow numpy）
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 図の範囲。本州など（main）と、沖縄・奄美の別枠（inset）。
MAIN = dict(lon0=128.4, lon1=146.4, lat0=30.0, lat1=45.8)
INSET = dict(lon0=122.8, lon1=131.4, lat0=24.0, lat1=29.95)
VIEW_W = 1000.0          # SVG の viewBox の幅
INSET_SCALE = 0.80       # 別枠は少し縮めて置く
INSET_POS = (22.0, 22.0)  # 別枠の左上（viewBox の座標）
DOT_COLOR = (184, 95, 34)  # #b85f22 明るい背景でも暗い背景でも見分けられる茶色
# 書き出す画像の幅ごとの、点の半径（ピクセル）と 1 点の濃さ
DOT_SIZES = ((1500, 1.35, 0.78), (750, 0.9, 0.8))


def frame_metrics():
    """viewBox 上の大きさと、緯度経度から座標への変換を用意する。"""
    cm = math.cos(math.radians((MAIN["lat0"] + MAIN["lat1"]) / 2))
    k = VIEW_W / ((MAIN["lon1"] - MAIN["lon0"]) * cm)  # 緯度 1 度あたりの長さ
    view_h = (MAIN["lat1"] - MAIN["lat0"]) * k
    ci = math.cos(math.radians((INSET["lat0"] + INSET["lat1"]) / 2))
    ki = k * INSET_SCALE
    inset_w = (INSET["lon1"] - INSET["lon0"]) * ci * ki
    inset_h = (INSET["lat1"] - INSET["lat0"]) * ki

    def main_xy(lon, lat):
        return ((lon - MAIN["lon0"]) * cm * k, (MAIN["lat1"] - lat) * k)

    def inset_xy(lon, lat):
        return (INSET_POS[0] + (lon - INSET["lon0"]) * ci * ki,
                INSET_POS[1] + (INSET["lat1"] - lat) * ki)

    return dict(view_h=view_h, inset_w=inset_w, inset_h=inset_h, main_xy=main_xy, inset_xy=inset_xy)


def in_frame(fr, lon, lat):
    return fr["lon0"] <= lon <= fr["lon1"] and fr["lat0"] <= lat <= fr["lat1"]


# ---------------------------------------------------------------- 陸地

def load_rings(countries_path):
    """日本（ISO 392）と、ロシアの形に含まれている北方領土の島の輪郭を取り出す。"""
    topo = json.load(open(countries_path, encoding="utf-8"))
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx
            y += dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def ring(ids):
        pts = []
        for a in ids:
            seg = arcs[a] if a >= 0 else arcs[~a][::-1]
            pts.extend(seg if not pts else seg[1:])
        return pts

    def polygons(geom):
        if geom["type"] == "Polygon":
            return [geom["arcs"]]
        if geom["type"] == "MultiPolygon":
            return geom["arcs"]
        return []

    rings = []
    for g in topo["objects"]["countries"]["geometries"]:
        gid = str(g.get("id"))
        if gid == "392":
            for poly in polygons(g):
                rings.append(ring(poly[0]))  # 外側の輪郭だけ使う
        elif gid == "643":
            for poly in polygons(g):
                r = ring(poly[0])
                lons = [p[0] for p in r]
                lats = [p[1] for p in r]
                if 145.3 <= min(lons) and max(lons) <= 149.2 and 43.3 <= min(lats) and max(lats) <= 45.7:
                    rings.append(r)
    return rings


def simplify(points, tol):
    """Douglas–Peucker 法で点を間引く。"""
    if len(points) < 4:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a]
        bx, by = points[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy)
        best, idx = 0.0, -1
        for i in range(a + 1, b):
            px, py = points[i]
            if norm < 1e-9:  # 輪郭の始点と終点が同じとき（閉じた輪）は、始点からの距離で比べる
                d = math.hypot(px - ax, py - ay)
            else:
                d = abs(dy * (px - ax) - dx * (py - ay)) / norm
            if d > best:
                best, idx = d, i
        if best > tol and idx > 0:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [p for p, k in zip(points, keep) if k]


def area(points):
    s = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def clip_ring(points, x0, y0, x1, y1):
    """Sutherland–Hodgman 法で、輪郭を四角の枠の中に切り取る。"""
    def clip(pts, inside, cross):
        out = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur))
        return out

    def cx(xc):
        return lambda p, q: (xc, p[1] + (q[1] - p[1]) * (xc - p[0]) / ((q[0] - p[0]) or 1e-12))

    def cy(yc):
        return lambda p, q: (p[0] + (q[0] - p[0]) * (yc - p[1]) / ((q[1] - p[1]) or 1e-12), yc)

    pts = points
    for inside, cross in (
        (lambda p: p[0] >= x0, cx(x0)), (lambda p: p[0] <= x1, cx(x1)),
        (lambda p: p[1] >= y0, cy(y0)), (lambda p: p[1] <= y1, cy(y1)),
    ):
        if not pts:
            break
        pts = clip(pts, inside, cross)
    return pts


def land_paths(rings, m):
    """本州などの枠と別枠の、それぞれの陸地の path データを作る。"""
    out = {"main": [], "inset": []}
    ix0, iy0 = INSET_POS
    boxes = {
        "main": (MAIN, m["main_xy"], (0.0, 0.0, VIEW_W, m["view_h"])),
        "inset": (INSET, m["inset_xy"], (ix0, iy0, ix0 + m["inset_w"], iy0 + m["inset_h"])),
    }
    for name, (fr, proj, box) in boxes.items():
        for r in rings:
            lons = [p[0] for p in r]
            lats = [p[1] for p in r]
            if max(lons) < fr["lon0"] or min(lons) > fr["lon1"] or max(lats) < fr["lat0"] or min(lats) > fr["lat1"]:
                continue
            pts = [proj(lon, lat) for lon, lat in r]
            pts = clip_ring(pts, *box)
            if len(pts) < 3 or area(pts) < 1.2:
                continue
            pts = simplify(pts + [pts[0]], 0.45)[:-1]
            if len(pts) < 3:
                continue
            d = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"
            out[name].append(d)
    return out


# ---------------------------------------------------------------- 施設の点

def load_points(csv_dir):
    pts = []
    rows = 0
    by_kind = {}
    for path in sorted(glob.glob(os.path.join(csv_dir, "*.csv"))):
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                rows += 1
                kind = row.get("サービスの種類", "")
                by_kind[kind] = by_kind.get(kind, 0) + 1
                try:
                    lat = float(row["緯度"])
                    lon = float(row["経度"])
                except (KeyError, ValueError):
                    continue
                pts.append((lon, lat))
    return pts, rows, by_kind


def land_mask(rings, m, grow=25):
    """陸地（とその近く）を白で塗った画像。陸から大きく離れた点（位置の誤りなど）を除くために使う。"""
    w, h = int(VIEW_W), int(math.ceil(m["view_h"]))
    img = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(img)
    for fr, proj in ((MAIN, m["main_xy"]), (INSET, m["inset_xy"])):
        for r in rings:
            lons = [p[0] for p in r]
            lats = [p[1] for p in r]
            if max(lons) < fr["lon0"] or min(lons) > fr["lon1"] or max(lats) < fr["lat0"] or min(lats) > fr["lat1"]:
                continue
            draw.polygon([proj(lon, lat) for lon, lat in r], fill=255)
    return np.asarray(img.filter(ImageFilter.MaxFilter(grow))) > 0


def place_points(points, m, mask):
    """緯度経度を図の上の座標にする。枠の外の点と、陸から大きく離れた点は除く。"""
    placed = []
    h, w = mask.shape
    for lon, lat in points:
        if in_frame(MAIN, lon, lat):
            x, y = m["main_xy"](lon, lat)
        elif in_frame(INSET, lon, lat):
            x, y = m["inset_xy"](lon, lat)
        else:
            continue
        xi, yi = int(x), int(y)
        if 0 <= xi < w and 0 <= yi < h and mask[yi, xi]:
            placed.append((x, y))
    return placed


def render_dots(placed, m, width, radius, opacity, ss=4):
    """点を透明な背景の画像にする。点が重なる所ほど濃くなる。ss 倍の大きさで描いてから縮める。"""
    scale = width / VIEW_W
    height = round(m["view_h"] * scale)
    W, H = width * ss, height * ss
    count = np.zeros((H, W), dtype=np.float32)
    r = radius * ss
    span = int(math.ceil(r))
    offs = [(dx, dy) for dy in range(-span, span + 1) for dx in range(-span, span + 1)
            if dx * dx + dy * dy <= r * r]
    ox = np.array([o[0] for o in offs])
    oy = np.array([o[1] for o in offs])
    xs = np.array([p[0] for p in placed]) * scale * ss
    ys = np.array([p[1] for p in placed]) * scale * ss
    px = (xs[:, None] + ox[None, :]).round().astype(np.int64).ravel()
    py = (ys[:, None] + oy[None, :]).round().astype(np.int64).ravel()
    ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
    np.add.at(count, (py[ok], px[ok]), 1.0)
    alpha = 1.0 - np.power(1.0 - opacity, count)          # 重なるほど不透明に近づく
    alpha = alpha.reshape(height, ss, width, ss).mean(axis=(1, 3))  # 縮める
    a8 = np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = DOT_COLOR
    rgba[..., 3] = a8
    return Image.fromarray(rgba, "RGBA")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv-dir", required=True)
    ap.add_argument("--countries", required=True)
    ap.add_argument("--as-of", required=True, help="データの時点。例: 2026年6月末")
    ap.add_argument("--out", default=ROOT)
    args = ap.parse_args()

    m = frame_metrics()
    rings = load_rings(args.countries)
    land = land_paths(rings, m)
    points, rows, by_kind = load_points(args.csv_dir)

    img_dir = os.path.join(args.out, "src", "assets", "img")
    os.makedirs(img_dir, exist_ok=True)
    placed = place_points(points, m, land_mask(rings, m))
    shown = len(placed)
    for width, radius, opacity in DOT_SIZES:
        img = render_dots(placed, m, width, radius, opacity)
        img.save(os.path.join(img_dir, f"map-dots-{width}.webp"), "WEBP", lossless=True, quality=100, method=6)

    vb_h = round(m["view_h"], 1)
    ix, iy = INSET_POS
    svg = (
        f'<svg class="map-land" viewBox="0 0 {VIEW_W:.0f} {vb_h}" aria-hidden="true" focusable="false">'
        f'<path class="land" d="{"".join(land["main"])}"/>'
        f'<rect class="inset-sea" x="{ix:.1f}" y="{iy:.1f}" width="{m["inset_w"]:.1f}" height="{m["inset_h"]:.1f}"/>'
        f'<path class="land" d="{"".join(land["inset"])}"/>'
        f'<rect class="inset-frame" x="{ix:.1f}" y="{iy:.1f}" width="{m["inset_w"]:.1f}" height="{m["inset_h"]:.1f}"/>'
        "</svg>\n"
    )
    os.makedirs(os.path.join(args.out, "src", "partials"), exist_ok=True)
    with open(os.path.join(args.out, "src", "partials", "map-land.svg"), "w", encoding="utf-8") as f:
        f.write(svg)

    meta = {
        "as_of": args.as_of,
        "rows": rows,
        "shown": shown,
        "not_shown": rows - shown,
        "width": int(VIEW_W),
        "height": vb_h,
        "kinds": dict(sorted(by_kind.items(), key=lambda kv: -kv[1])),
    }
    os.makedirs(os.path.join(args.out, "src", "data"), exist_ok=True)
    with open(os.path.join(args.out, "src", "data", "map.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({k: v for k, v in meta.items() if k != "kinds"}, ensure_ascii=False))
    print("land path bytes:", len(svg))


if __name__ == "__main__":
    main()
