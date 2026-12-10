"""Draws the drawing sheets over the Blender renders: frame and zones, dimensions, callouts, detail views, key plan,
parts list, notes and title block. SVG, rasterised with rsvg-convert.

    python showcase/sheets/compose.py [out_dir]          # needs Pillow; reads render/sheets/*.json from render.py
"""
from __future__ import annotations

import base64
import io
import json
import math
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec as S  # noqa: E402

RENDER = HERE.parent / "render" / "sheets"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else RENDER / "final"
W, H = S.W, S.H

INK = "#15181c"
INK2 = "#5b636d"
RULE = "#c9ced4"
ACCENT = "#e4572e"
FONT = "Inter, 'DejaVu Sans', sans-serif"
M_OUT, M_IN = 22, 46                                  # outer / inner frame insets
TB_W, TB_H = 920, 168                                 # title block


# ---- helpers -----------------------------------------------------------------------------------

def png_uri(path, fade_shadow=True):
    im = Image.open(path).convert("RGBA")
    if fade_shadow:                                   # keep the product opaque, soften the catcher's shadow
        r, g, b, a = im.split()
        a = a.point(lambda v: v if v > 245 else int(v * 0.42))
        im = Image.merge("RGBA", (r, g, b, a))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=False)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def text(x, y, s, size=20, weight=500, fill=INK, anchor="start", rotate=None, spacing=0.0, halo=False, extra=""):
    t = f' transform="rotate({rotate:.2f} {x:.1f} {y:.1f})"' if rotate else ""
    h = ' stroke="#ffffff" stroke-width="7" stroke-linejoin="round" paint-order="stroke"' if halo else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" letter-spacing="{spacing}"{t}{h} {extra}>{escape(s)}</text>')


def line(a, b, w=1.6, color=INK, dash=None, op=1.0, cap="butt"):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{color}" '
            f'stroke-width="{w}" stroke-opacity="{op}" stroke-linecap="{cap}"{d}/>')


def arrowhead(tip, toward, size=17, width=5.2, color=INK):
    """A slender filled arrowhead with its tip at `tip`, pointing away from `toward`."""
    dx, dy = tip[0] - toward[0], tip[1] - toward[1]
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    bx, by = tip[0] - ux * size, tip[1] - uy * size
    px, py = -uy * width, ux * width
    return (f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {bx + px:.1f},{by + py:.1f} {bx - px:.1f},{by - py:.1f}" '
            f'fill="{color}"/>')


def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1
    return dx / n, dy / n


def dimension(p1, p2, q1, q2, label, size=27, tside="end"):
    """p1, p2 on the part; q1, q2 the dimension line's ends (all px)."""
    out = []
    for p, q in ((p1, q1), (p2, q2)):                  # extension lines: a gap at the part, a little past the line
        ux, uy = unit(p, q)
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L > 4:
            out.append(line((p[0] + ux * 7, p[1] + uy * 7), (q[0] + ux * 11, q[1] + uy * 11), 1.1, INK, op=0.75))
    L = math.hypot(q2[0] - q1[0], q2[1] - q1[1])
    ux, uy = unit(q1, q2)
    tw = 0.62 * size * len(label) + 18
    if L > 2 * 17 + 8:
        out.append(line(q1, q2, 1.7))
        out.append(arrowhead(q1, q2)); out.append(arrowhead(q2, q1))
    else:                                              # too short: arrows outside, pointing in
        out.append(line((q1[0] - ux * 30, q1[1] - uy * 30), (q2[0] + ux * 30, q2[1] + uy * 30), 1.7))
        out.append(arrowhead(q1, (q1[0] - ux * 20, q1[1] - uy * 20)))
        out.append(arrowhead(q2, (q2[0] + ux * 20, q2[1] + uy * 20)))
    mx, my = (q1[0] + q2[0]) / 2, (q1[1] + q2[1]) / 2
    pm = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
    ox, oy = unit(pm, (mx, my))                        # away from the part
    if math.hypot(mx - pm[0], my - pm[1]) < 1:
        ox, oy = -uy, ux
    ang = math.degrees(math.atan2(uy, ux))
    if ang > 90:
        ang -= 180
    if ang <= -90:
        ang += 180
    gap = 0.5 * size + 4
    if L <= 2 * 17 + 8 and L < tw:                     # short: the text beside the line, past the second arrow
        if tside == "start":
            tx, ty = q1[0] - ux * (36 + tw / 2), q1[1] - uy * (36 + tw / 2)
        else:
            tx, ty = q2[0] + ux * (36 + tw / 2), q2[1] + uy * (36 + tw / 2)
    else:
        tx, ty = mx + ox * gap, my + oy * gap
    out.append(text(tx, ty + 0.36 * size, label, size, 600, INK, "middle", rotate=ang, halo=True))
    return "\n".join(out)


def balloon(x, y, n, r=23):
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#ffffff" stroke="{ACCENT}" stroke-width="3"/>'
            + text(x, y + 8.5, str(n), 23, 700, ACCENT, "middle"))


def anchor_dot(p):
    return f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="5.5" fill="{ACCENT}" stroke="#ffffff" stroke-width="2.2"/>'


def callouts(sheet, pts, region):
    """Labelled leaders in a column on each side; bare balloons where the sheet asks for them."""
    out = []
    sides = {"left": [], "right": []}
    for c, p in zip(sheet["callouts"], pts):
        if c["balloon"]:
            bx, by = p[0] + c["balloon"][0], p[1] + c["balloon"][1]
            ux, uy = unit((bx, by), p)
            out.append(line((bx + ux * 23, by + uy * 23), p, 1.5, INK))
            out.append(anchor_dot(p))
            out.append(balloon(bx, by, c["n"]))
        else:
            sides[c["side"]].append((p, c))
    top, bottom = region
    for side, items in sides.items():
        if not items:
            continue
        items.sort(key=lambda it: it[0][1])
        n = len(items)
        span = min(bottom - top, 128 * (n - 1)) if n > 1 else 0
        mid = (sum(it[0][1] for it in items) / n)
        y0 = max(top, min(mid - span / 2, bottom - span))
        ys = [y0 + i * (span / (n - 1) if n > 1 else 0) for i in range(n)]
        for (p, c), y in zip(items, ys):
            if side == "right":
                bx = region_x(side)
                elbow = (bx - 70, y)
                out.append(line(p, elbow, 1.5) + line(elbow, (bx - 23, y), 1.5))
                out.append(balloon(bx, y, c["n"]))
                out.append(text(bx + 38, y + 1, c["name"], 23, 650, INK, spacing=0.6))
                if c["spec"]:
                    out.append(text(bx + 38, y + 27, c["spec"], 17, 500, INK2, spacing=0.4))
            else:
                bx = region_x(side)
                elbow = (bx + 70, y)
                out.append(line(p, elbow, 1.5) + line(elbow, (bx + 23, y), 1.5))
                out.append(balloon(bx, y, c["n"]))
                out.append(text(bx - 38, y + 1, c["name"], 23, 650, INK, "end", spacing=0.6))
                if c["spec"]:
                    out.append(text(bx - 38, y + 27, c["spec"], 17, 500, INK2, "end", spacing=0.4))
            out.append(anchor_dot(p))
    return "\n".join(out)


_COLS = {}


def region_x(side):
    return _COLS[side]


# ---- sheet furniture ---------------------------------------------------------------------------

def frame():
    o, i = M_OUT, M_IN
    out = [f'<rect x="{o}" y="{o}" width="{W - 2 * o}" height="{H - 2 * o}" fill="none" stroke="{INK}" stroke-width="2.4"/>',
           f'<rect x="{i}" y="{i}" width="{W - 2 * i}" height="{H - 2 * i}" fill="none" stroke="{INK}" stroke-width="1.2"/>']
    cols, rows = 8, 5
    for k in range(1, cols):
        x = i + (W - 2 * i) * k / cols
        out += [line((x, o), (x, i), 1.2), line((x, H - i), (x, H - o), 1.2)]
    for k in range(1, rows):
        y = i + (H - 2 * i) * k / rows
        out += [line((o, y), (i, y), 1.2), line((W - i, y), (W - o, y), 1.2)]
    for k in range(cols):
        x = i + (W - 2 * i) * (k + 0.5) / cols
        out += [text(x, o + 18, str(k + 1), 14, 600, INK, "middle"), text(x, H - o - 6, str(k + 1), 14, 600, INK, "middle")]
    for k in range(rows):
        y = i + (H - 2 * i) * (k + 0.5) / rows + 5
        L = "ABCDE"[k]
        out += [text(o + 12, y, L, 14, 600, INK, "middle"), text(W - o - 12, y, L, 14, 600, INK, "middle")]
    # centring marks
    for x, y, a, b in ((W / 2, o, W / 2, i + 14), (W / 2, H - o, W / 2, H - i - 14),
                       (o, H / 2, i + 14, H / 2), (W - o, H / 2, W - i - 14, H / 2)):
        out.append(line((x, y), (a, b), 2.4))
    return "\n".join(out)


def title_block(sheet):
    x0, y0 = W - M_IN - TB_W, H - M_IN - TB_H
    out = [f'<rect x="{x0}" y="{y0}" width="{TB_W}" height="{TB_H}" fill="#ffffff" stroke="{INK}" stroke-width="1.6"/>']
    split = x0 + 500
    out.append(line((split, y0), (split, y0 + TB_H), 1.2))
    out.append(line((x0, y0 + 44), (split, y0 + 44), 1.2))
    out.append(text(x0 + 18, y0 + 29, S.PROJECT, 17, 700, INK, spacing=1.2))
    tsize = min(36, 455 / (0.66 * len(sheet["title"])))          # long titles shrink to fit
    out.append(text(x0 + 18, y0 + 92, sheet["title"], tsize, 750, INK, spacing=0.5))
    out.append(text(x0 + 18, y0 + 124, sheet["subtitle"], 16, 550, INK2, spacing=0.6))
    out.append(text(x0 + 18, y0 + 152, "case/params.toml → build123d → Blender Cycles", 14, 500, INK2, spacing=0.3))
    cells = [("DRAWING", f"{S.DRAWING}-{sheet['number']:02d}"), ("SHEET", f"{sheet['number']} / {len(S.SHEETS)}"),
             ("SCALE", "NTS"), ("UNITS", "mm"), ("REV", S.REV), ("DATE", S.DATE)]
    cw, ch = (TB_W - 500) / 2, TB_H / 3
    for k, (lab, val) in enumerate(cells):
        cx, cy = split + (k % 2) * cw, y0 + (k // 2) * ch
        if k % 2:
            out.append(line((cx, cy), (cx, cy + ch), 1.0))
        if k // 2:
            out.append(line((split, cy), (split + 2 * cw, cy), 1.0))
        out.append(text(cx + 12, cy + 18, lab, 12, 600, INK2, spacing=1.2))
        out.append(text(cx + 12, cy + 44, val, 19, 650, INK, spacing=0.4))
    return "\n".join(out)


def notes(sheet, x, y, width=1000):
    out = [text(x, y, "NOTES", 15, 750, INK, spacing=2)]
    out.append(line((x, y + 9), (x + 80, y + 9), 2, ACCENT))
    yy = y + 38
    for k, n in enumerate(sheet.get("notes", []), 1):
        out.append(text(x, yy, f"{k}.", 15, 650, INK))
        out.append(text(x + 26, yy, n, 15, 500, INK, spacing=0.3))
        yy += 25
    return "\n".join(out)


def key_plan(sec, x, y, w=330):
    """The front view, small, with the section line and its viewing arrows."""
    s = w / 181.0
    h = 140 * s
    X = lambda cx: x + (cx + 90.5) * s
    Y = lambda cy: y + (59 - cy) * s
    out = [text(x, y - 62, "KEY PLAN · FRONT VIEW", 13, 700, INK2, spacing=1.6)]
    out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{3 * s:.1f}" fill="#ffffff" '
               f'stroke="{INK}" stroke-width="1.6"/>')
    out.append(f'<rect x="{X(-82.5):.1f}" y="{Y(51):.1f}" width="{165 * s:.1f}" height="{102 * s:.1f}" '
               f'fill="#e9ecef" stroke="{INK}" stroke-width="1"/>')
    for k in range(5):
        out.append(f'<circle cx="{X((k - 2) * 34.65):.1f}" cy="{Y(-66):.1f}" r="{7.5 * s:.1f}" fill="none" '
                   f'stroke="{INK}" stroke-width="1"/>')
    for (px, py) in [(-86, 54.5), (-51.6, 54.5), (-17.2, 54.5), (17.2, 54.5), (51.6, 54.5), (86, 54.5),
                     (-86, -76.5), (-51.6, -76.5), (-17.2, -76.5), (17.2, -76.5), (51.6, -76.5), (86, -76.5),
                     (-86, 21.75), (-86, -11), (-86, -43.75), (86, 21.75), (86, -11), (86, -43.75)]:
        out.append(f'<circle cx="{X(px):.1f}" cy="{Y(py):.1f}" r="{1.6 * s:.1f}" fill="{INK}"/>')
    L = sec["letter"]
    if sec["axis"] == "x":
        a, b = (X(sec["value"]), y - 22), (X(sec["value"]), y + h + 22)
        dirv = (-1, 0) if sec["look"] < 0 else (1, 0)
    else:
        a, b = (x - 22, Y(sec["value"])), (x + w + 22, Y(sec["value"]))
        dirv = (0, 1) if sec["look"] < 0 else (0, -1)
    out.append(line(a, b, 2.2, ACCENT, dash="22 6 4 6"))
    for e in (a, b):
        tip = (e[0] + dirv[0] * 34, e[1] + dirv[1] * 34)
        out.append(line(e, tip, 2.6, ACCENT))
        out.append(arrowhead((tip[0] + dirv[0] * 6, tip[1] + dirv[1] * 6), e, 16, 6, ACCENT))
        out.append(text(tip[0] + dirv[0] * 22, tip[1] + dirv[1] * 22 + 9, L, 26, 750, ACCENT, "middle"))
    return "\n".join(out)


def spec_card(rows, x, y):
    out = []
    for k, (lab, val) in enumerate(rows):
        yy = y + k * 58
        out.append(text(x, yy, lab, 13, 700, INK2, spacing=1.6))
        out.append(text(x, yy + 28, val, 26, 650, INK, spacing=0.3))
        out.append(line((x, yy + 40), (x + 300, yy + 40), 1, RULE))
    return "\n".join(out)


def bom(x, y, w=900):
    cols = [(0, "ITEM", "middle", 34), (70, "QTY", "middle", 104), (140, "PART", "start", 150),
            (420, "SPEC", "start", 430)]
    rh = 44
    out = [text(x, y - 20, "PARTS LIST", 15, 750, INK, spacing=2), line((x, y - 11), (x + 110, y - 11), 2, ACCENT)]
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{rh * (len(S.BOM) + 1)}" fill="#ffffff" '
               f'stroke="{INK}" stroke-width="1.6"/>')
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{rh}" fill="{INK}"/>')
    for cx, lab, anc, tx in cols:
        out.append(text(x + tx, y + 28, lab, 14, 700, "#ffffff", anc, spacing=1.6))
        if cx:
            out.append(line((x + cx, y), (x + cx, y + rh * (len(S.BOM) + 1)), 1.0))
    for k, (item, qty, part, sp) in enumerate(S.BOM, 1):
        yy = y + k * rh
        if k > 1:
            out.append(line((x, yy), (x + w, yy), 0.8, RULE))
        out.append(f'<circle cx="{x + 35}" cy="{yy + rh / 2:.1f}" r="15" fill="#ffffff" stroke="{ACCENT}" stroke-width="2.2"/>')
        out.append(text(x + 35, yy + rh / 2 + 6, str(item), 16, 700, ACCENT, "middle"))
        out.append(text(x + 104, yy + 29, str(qty), 18, 600, INK, "middle"))
        out.append(text(x + 150, yy + 29, part, 18, 650, INK, spacing=0.4))
        out.append(text(x + 430, yy + 29, sp, 15, 500, INK2, spacing=0.3))
    return "\n".join(out)


def detail(dt, key, data):
    """The detail circle on the main view and its enlarged view."""
    out = []
    cx, cy = data["centre"]
    r = math.hypot(data["edge"][0] - cx, data["edge"][1] - cy) * 1.1
    out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{ACCENT}" stroke-width="2.6" '
               f'stroke-dasharray="14 7"/>')
    lx, ly = cx - r * 0.75, cy - r * 0.95
    out.append(balloon(lx, ly, key, 22))
    px, py, pr = dt["place"][0] * W, dt["place"][1] * H, dt["place"][2] * H
    k = (2 * pr) / (data["size"][0] * 0.82)              # the middle 82 % of the close-up fills the circle
    ox, oy = px - data["size"][0] * k / 2, py - data["size"][1] * k / 2
    out.append(f'<defs><clipPath id="clip{key}"><circle cx="{px:.1f}" cy="{py:.1f}" r="{pr:.1f}"/></clipPath></defs>')
    out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pr:.1f}" fill="#ffffff"/>')
    out.append(f'<image href="{png_uri(data["image"])}" x="{ox:.1f}" y="{oy:.1f}" width="{data["size"][0] * k:.1f}" '
               f'height="{data["size"][1] * k:.1f}" clip-path="url(#clip{key})"/>')
    out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pr:.1f}" fill="none" stroke="{INK}" stroke-width="2.4"/>')
    out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{pr + 9:.1f}" fill="none" stroke="{INK}" stroke-width="0.9"/>')
    tr = lambda q: (ox + q[0] * k, oy + q[1] * k)
    for dm, (p1, p2, q1, q2) in zip(dt["dims"], data["dims"]):
        out.append(dimension(tr(p1), tr(p2), tr(q1), tr(q2), dm["text"], 24, dm.get("tside", "end")))
    out.append(text(px, py + pr + 52, f"DETAIL {key}", 26, 750, INK, "middle", spacing=1.5))
    out.append(text(px, py + pr + 80, f"ENLARGED ×{round(pr / r)}", 15, 600, INK2, "middle", spacing=1.2))
    return "\n".join(out)


def paths(sheet, data):
    out = []
    for pa, pts in zip(sheet.get("paths", []), data["paths"]):
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        out.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="9" stroke-linejoin="round" opacity="0.8"/>')
        out.append(f'<path d="{d}" fill="none" stroke="{ACCENT}" stroke-width="3.6" stroke-dasharray="16 9" '
                   f'stroke-linejoin="round"/>')
        out.append(arrowhead(pts[-1], pts[-2], 26, 10, ACCENT))
        x, y = pts[-1]
        if pa.get("label_side") == "left":
            out.append(text(x - 24, y + 30, pa["label"], 20, 700, ACCENT, "end", spacing=0.8, halo=True))
        else:
            out.append(text(x + 24, y + 8, pa["label"], 20, 700, ACCENT, spacing=0.8, halo=True))
    return "\n".join(out)


# ---- a sheet ------------------------------------------------------------------------------------

def compose(sheet):
    data = json.loads((RENDER / f"{sheet['key']}.json").read_text())
    x0, y0, x1, y1 = sheet["fit"]
    _COLS["right"] = W * (x1 + 0.045)
    _COLS["left"] = W * max(0.17, x0 - 0.04)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" '
             f'height="{H}" viewBox="0 0 {W} {H}">',
             '<defs><radialGradient id="paper" cx="40%" cy="42%" r="75%"><stop offset="0" stop-color="#ffffff"/>'
             '<stop offset="1" stop-color="#eceef1"/></radialGradient>'
             '<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">'
             '<path d="M 40 0 L 0 0 0 40" fill="none" stroke="#dfe3e8" stroke-width="0.6"/></pattern></defs>',
             f'<rect width="{W}" height="{H}" fill="url(#paper)"/>',
             f'<rect x="{M_IN}" y="{M_IN}" width="{W - 2 * M_IN}" height="{H - 2 * M_IN}" fill="url(#grid)" opacity="0.75"/>',
             f'<image href="{png_uri(data["image"])}" x="0" y="0" width="{W}" height="{H}"/>']
    for dm, (p1, p2, q1, q2) in zip(sheet["dims"], data["dims"]):
        parts.append(dimension(p1, p2, q1, q2, dm["text"], tside=dm.get("tside", "end")))
    parts.append(paths(sheet, data))
    parts.append(callouts(sheet, data["callouts"], (H * 0.14, H * 0.78)))
    for dt in sheet.get("details", []):
        parts.append(detail(dt, dt["key"], data["details"][dt["key"]]))
    if sheet.get("section"):
        parts.append(key_plan(sheet["section"], W - M_IN - 400, M_IN + 120))
    if sheet.get("card"):
        parts.append(spec_card(sheet["card"], W - M_IN - 400, M_IN + 90))
    if sheet.get("bom"):
        parts.append(bom(W - M_IN - 940, M_IN + 110))
    nx, ny = sheet.get("notes_at", (None, None))
    parts.append(notes(sheet, W * nx if nx else M_IN + 34, H * ny if ny else H - M_IN - TB_H + 18))
    parts.append(frame())
    parts.append(title_block(sheet))
    parts.append("</svg>")
    svg = "\n".join(parts)
    OUT.mkdir(parents=True, exist_ok=True)
    svg_path = RENDER / f"{sheet['key']}.svg"
    svg_path.write_text(svg)
    png = OUT / f"{sheet['key']}.png"
    subprocess.run(["rsvg-convert", "-w", str(W), "-h", str(H), "-o", str(png), str(svg_path)], check=True)
    print("composed", png)


if __name__ == "__main__":
    for sh in S.SHEETS:
        if (RENDER / f"{sh['key']}.json").exists():
            compose(sh)
