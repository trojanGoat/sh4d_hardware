"""Dimensioned drawings: A3 sheets at 1:1, third-angle projection, millimetres.

Every view is the exact projection of the built solid (build123d hidden-line removal); every dimension
is written from params, so the numbers and the geometry come from the same place. Print a sheet at
100 % and a part laid on it matches the outline.
"""
from __future__ import annotations

import datetime as dt
import warnings
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import PathPatch, Polygon as MPoly, Rectangle as MRect  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402

from build123d import Plane, Rectangle  # noqa: E402

from . import parts as P  # noqa: E402
from .params import Params  # noqa: E402

warnings.filterwarnings("ignore", category=DeprecationWarning)

A3 = (420.0, 297.0)
FRAME = 10.0
TXT = 9.5           # pt, about 3.3 mm
SMALL = 7.5
INK = "#111111"
DIM = "#1b4f9c"
HID = "#9a9a9a"
CUT = "#c0392b"

# view name -> (camera, up, mapping from world (x, y, z) to view (u, v))
VIEWS: Dict[str, Tuple[tuple, tuple, Callable]] = {
    "front": ((0, 0, 1000), (0, 1, 0), lambda x, y, z: (x, y)),
    "back": ((0, 0, -1000), (0, 1, 0), lambda x, y, z: (-x, y)),
    "right": ((1000, 0, 0), (0, 1, 0), lambda x, y, z: (-z, y)),
    "left": ((-1000, 0, 0), (0, 1, 0), lambda x, y, z: (z, y)),
    "top": ((0, 1000, 0), (0, 0, -1), lambda x, y, z: (x, -z)),
}


def fmt(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _polyline(edge) -> np.ndarray:
    n = 2 if edge.geom_type.name == "LINE" else 32
    pts = edge.positions(list(np.linspace(0, 1, n)))
    return np.array([(q.X, q.Y) for q in pts])


class View:
    def __init__(self, sheet: "Sheet", kind: str, origin: Tuple[float, float], scale: float = 1.0):
        self.sheet, self.kind, self.ox, self.oy, self.s = sheet, kind, origin[0], origin[1], scale
        self.ax = sheet.ax

    # model (u, v) -> paper
    def P(self, u: float, v: float) -> Tuple[float, float]:
        return self.ox + self.s * u, self.oy + self.s * v

    def w(self, x: float, y: float, z: float) -> Tuple[float, float]:
        """World point -> paper."""
        return self.P(*VIEWS[self.kind][2](x, y, z))

    def draw(self, solid, hidden: bool = True, lw: float = 0.5, color: str = INK):
        cam, up, _ = VIEWS[self.kind]
        vis, hid = solid.project_to_viewport(cam, up, (0, 0, 0))
        if hidden:
            for e in hid:
                xy = _polyline(e)
                self.ax.plot(self.ox + self.s * xy[:, 0], self.oy + self.s * xy[:, 1], color=HID, lw=0.25,
                             ls=(0, (3, 1.5)), solid_capstyle="butt")
        for e in vis:
            xy = _polyline(e)
            self.ax.plot(self.ox + self.s * xy[:, 0], self.oy + self.s * xy[:, 1], color=color, lw=lw,
                         solid_capstyle="round")
        return self

    def section(self, solid, plane_x: float, color: str, hatch: str = "////"):
        """Cut face of a solid by the plane x = plane_x, drawn in this view (must be a side view)."""
        cut = solid & (Plane.YZ.offset(plane_x) * Rectangle(1000, 1000))
        for face in cut.faces():
            verts, codes = [], []
            for wire in [face.outer_wire(), *face.inner_wires()]:
                pts = []
                for e in wire.order_edges():
                    xy = [self.w(q.X, q.Y, q.Z) for q in e.positions(list(np.linspace(0, 1, 2 if e.geom_type.name == "LINE" else 16)))]
                    pts += xy
                verts += pts + [pts[0]]
                codes += [MPath.MOVETO] + [MPath.LINETO] * (len(pts) - 1) + [MPath.CLOSEPOLY]
            self.ax.add_patch(PathPatch(MPath(verts, codes), fc=color, ec=INK, lw=0.4, hatch=hatch, alpha=0.9))

    # ---- annotations (all positions in model units of this view) ---------------------------
    def _arrow(self, tip, tail):
        tip, tail = np.array(tip), np.array(tail)
        d = tail - tip
        n = np.linalg.norm(d)
        if n < 1e-9:
            return
        d /= n
        perp = np.array([-d[1], d[0]])
        L, W = 2.6, 0.75
        self.ax.add_patch(MPoly([tip, tip + d * L + perp * W, tip + d * L - perp * W], closed=True, fc=DIM, ec=DIM, lw=0.2))

    def hdim(self, u1, u2, v1, v2, at, text=None, above=True, tside="right"):
        """Horizontal size between (u1, v1) and (u2, v2); the dimension line sits at v = at."""
        a, b = self.P(u1, v1), self.P(u2, v2)
        y = self.P(0, at)[1]
        for (px, py) in (a, b):
            sgn = 1 if y > py else -1
            self.ax.plot([px, px], [py + sgn * 1.0, y + sgn * 1.8], color=DIM, lw=0.25)
        xa, xb = sorted((a[0], b[0]))
        self.ax.plot([xa, xb], [y, y], color=DIM, lw=0.3)
        inside = xb - xa > 9
        if inside:
            self._arrow((xa, y), (xa + 1, y))
            self._arrow((xb, y), (xb - 1, y))
        else:
            self._arrow((xa, y), (xa - 1, y))
            self._arrow((xb, y), (xb + 1, y))
            self.ax.plot([xa - 5, xa], [y, y], color=DIM, lw=0.3)
            self.ax.plot([xb, xb + 5], [y, y], color=DIM, lw=0.3)
        label = text if text is not None else fmt(abs(u2 - u1))
        if inside:
            tx, ha = (xa + xb) / 2, "center"
        elif tside == "left":
            tx, ha = xa - 6, "right"
        else:
            tx, ha = xb + 6, "left"
        self.ax.text(tx, y + (1.0 if above else -1.0), label, ha=ha, va="bottom" if above else "top",
                     fontsize=SMALL, color=DIM)

    def vdim(self, v1, v2, u1, u2, at, text=None, left=True):
        a, b = self.P(u1, v1), self.P(u2, v2)
        x = self.P(at, 0)[0]
        for (px, py) in (a, b):
            sgn = 1 if x > px else -1
            self.ax.plot([px + sgn * 1.0, x + sgn * 1.8], [py, py], color=DIM, lw=0.25)
        ya, yb = sorted((a[1], b[1]))
        self.ax.plot([x, x], [ya, yb], color=DIM, lw=0.3)
        inside = yb - ya > 9
        if inside:
            self._arrow((x, ya), (x, ya + 1))
            self._arrow((x, yb), (x, yb - 1))
        else:
            self._arrow((x, ya), (x, ya - 1))
            self._arrow((x, yb), (x, yb + 1))
            self.ax.plot([x, x], [ya - 5, ya], color=DIM, lw=0.3)
            self.ax.plot([x, x], [yb, yb + 5], color=DIM, lw=0.3)
        label = text if text is not None else fmt(abs(v2 - v1))
        ty = (ya + yb) / 2 if inside else yb + 6
        if inside:
            self.ax.text(x + (-1.0 if left else 1.0), ty, label, rotation=90, ha="center",
                         va="bottom" if left else "top", rotation_mode="anchor", fontsize=SMALL, color=DIM)
        else:
            self.ax.text(x + (-1.0 if left else 1.0), ty, label, ha="right" if left else "left", va="center",
                         fontsize=SMALL, color=DIM)

    def leader(self, u, v, du, dv, text, ha="left"):
        """Arrow to (u, v), text du/dv paper-mm away."""
        tip = np.array(self.P(u, v))
        knee = tip + np.array([du, dv])
        self.ax.plot([tip[0], knee[0]], [tip[1], knee[1]], color=DIM, lw=0.3)
        end = knee + np.array([4 if ha == "left" else -4, 0])
        self.ax.plot([knee[0], end[0]], [knee[1], end[1]], color=DIM, lw=0.3)
        self._arrow(tip, knee)
        self.ax.text(end[0] + (1 if ha == "left" else -1), end[1], text, ha=ha, va="center", fontsize=SMALL,
                     color=DIM, linespacing=1.25)

    def centre_marks(self, pts, size=1.6):
        for u, v in pts:
            x, y = self.P(u, v)
            self.ax.plot([x - size, x + size], [y, y], color=DIM, lw=0.2)
            self.ax.plot([x, x], [y - size, y + size], color=DIM, lw=0.2)

    def label(self, text, u, v):
        x, y = self.P(u, v)
        self.ax.text(x, y, text, ha="center", va="top", fontsize=TXT, color=INK, weight="bold")


class Sheet:
    def __init__(self, title: str, subtitle: str, number: str, digest: str, material: str = "PLA / PETG"):
        self.fig = plt.figure(figsize=(A3[0] / 25.4, A3[1] / 25.4))
        ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, A3[0])
        ax.set_ylim(0, A3[1])
        ax.set_aspect("equal")
        ax.axis("off")
        self.ax = ax
        ax.add_patch(MRect((FRAME, FRAME), A3[0] - 2 * FRAME, A3[1] - 2 * FRAME, fill=False, lw=0.7, ec=INK))
        # title block, bottom right
        x0, y0, w, h = A3[0] - FRAME - 150, FRAME, 150, 34
        ax.add_patch(MRect((x0, y0), w, h, fill=False, lw=0.6, ec=INK))
        for yy in (y0 + 12, y0 + 22):
            ax.plot([x0, x0 + w], [yy, yy], color=INK, lw=0.3)
        ax.plot([x0 + 95, x0 + 95], [y0, y0 + 22], color=INK, lw=0.3)
        ax.text(x0 + 3, y0 + 28, title, fontsize=13, weight="bold", va="center")
        ax.text(x0 + 3, y0 + 17, subtitle, fontsize=SMALL + 0.5, va="center")
        ax.text(x0 + 3, y0 + 6, f"Units mm  ·  Scale 1:1 on A3  ·  Third-angle projection  ·  {material}",
                fontsize=SMALL - 1, va="center")
        ax.text(x0 + 98, y0 + 17, f"Sheet {number}", fontsize=SMALL + 0.5, va="center")
        ax.text(x0 + 98, y0 + 6, f"params {digest}  ·  {dt.date.today():%Y-%m-%d}", fontsize=SMALL - 1, va="center")
        ax.text(FRAME + 2, FRAME + 2, "sh4d rig case  ·  generated by case/build.py from params.toml  ·  "
                "general tolerance ±0.2 unless noted", fontsize=SMALL - 1.5, color="#555")

    def view(self, kind: str, origin: Tuple[float, float], scale: float = 1.0) -> View:
        return View(self, kind, origin, scale)

    def notes(self, lines: List[str], x: float, y: float, title: str = "NOTES"):
        self.ax.text(x, y, title, fontsize=TXT, weight="bold", va="top")
        self.ax.text(x, y - 5, "\n".join(lines), fontsize=SMALL, va="top", linespacing=1.45)

    def image(self, path: Path, x: float, y: float, w: float):
        if not path.exists():
            return
        img = plt.imread(str(path))
        h = w * img.shape[0] / img.shape[1]
        self.ax.imshow(img, extent=(x, x + w, y, y + h), zorder=0)

    def save(self, pdf: PdfPages, svg: Path):
        pdf.savefig(self.fig)
        self.fig.savefig(svg)
        plt.close(self.fig)


# ---- the sheets -------------------------------------------------------------------------------

def _outline_dims(v: View, p: Params, at_bottom: float, at_left: float, mirror: bool = False):
    L, R = (p.left, p.right) if not mirror else (-p.right, -p.left)
    v.hdim(L, R, p.bottom, p.bottom, at_bottom)
    v.vdim(p.bottom, p.top, L, L, at_left)


def sheet_bezel(p: Params, s, digest) -> Sheet:
    d, e, f = p.display, p.encoders, p.fasteners
    sh = Sheet("BEZEL (front plate)", f"{p.width:g} × {p.height:g} × {p.layers.bezel:g}  ·  print front face down",
               "1 / 6", digest)
    v = sh.view("front", (175, 165)).draw(s, hidden=True)
    _outline_dims(v, p, p.bottom - 14, p.left - 14)
    gw, gh = d.glass_w + 2 * d.fit, d.glass_h + 2 * d.fit
    v.hdim(-gw / 2, gw / 2, gh / 2, gh / 2, p.top + 9, f"{fmt(gw)} window")
    v.vdim(-gh / 2, gh / 2, gw / 2, gw / 2, p.right + 9, f"{fmt(gh)} window", left=False)
    v.vdim(gh / 2, p.top, p.right, p.right, p.right + 20, left=False)
    v.vdim(p.bottom, -gh / 2, p.right, gw / 2, p.right + 20, left=False)
    v.hdim(p.left, -gw / 2, p.top, gh / 2, p.top + 9, tside="left")
    ks = p.encoder_points()
    v.centre_marks(ks)
    for (u1, _), (u2, _) in zip(ks, ks[1:]):
        v.hdim(u1, u2, e.y, e.y, p.bottom - 6)
    v.hdim(p.left, ks[0][0], p.bottom, e.y, p.bottom - 6)
    v.vdim(p.bottom, e.y, ks[-1][0], ks[-1][0], p.right + 9, left=False)
    v.leader(ks[0][0] + e.knob_recess_dia / 2 * 0.7, e.y + e.knob_recess_dia / 2 * 0.7, 8, 14,
             f"{e.count}× Ø{fmt(e.bushing_hole)} THRU (M7 bushing)\nØ{fmt(e.knob_recess_dia)} × {fmt(e.knob_recess_depth)} deep from front")
    sc = P.nut_points(p)
    v.centre_marks(sc)
    top_row = sorted({x for x, y in sc if y > 0})
    tx = sorted({x for x, y in p.screw_points() if y > 0})
    v.hdim(tx[0], tx[1], p.top - f.inset, p.top - f.inset, p.top + 18, f"{fmt(tx[1] - tx[0])} pitch")
    v.hdim(p.left, tx[0], p.top, p.top - f.inset, p.top + 18, tside="left")
    ys = sorted({y for x, y in p.screw_points() if x < 0})
    v.vdim(ys[0], ys[1], p.left + f.inset, p.left + f.inset, p.left - 26, f"{fmt(ys[1] - ys[0])} pitch")
    hx = sc[0]
    pocket = (f"HEX {fmt(f.nut_af + f.nut_fit)} AF × {fmt(p.nut_pocket_depth)} deep "
              + ("from FRONT" if f.nut_side == "front" else "from BACK (captive nut)"))
    hole = f"Ø{fmt(f.hole)} " + ("THRU" if f.nut_side == "front" else f"from back, stops {fmt(f.front_skin)} before front")
    v.leader(top_row[-1], p.top - f.inset, 10, 22, f"{len(sc)}× {hole}\n{pocket}  (M3 nut)")
    if p.case.corner_radius > 0:
        v.leader(p.right - p.case.corner_radius * 0.3, p.bottom + p.case.corner_radius * 0.3, 8, -10,
                 f"4× R{fmt(p.case.corner_radius)}")
    side = sh.view("right", (330, 165)).draw(s, hidden=True)
    side.hdim(0, p.layers.bezel, p.bottom, p.bottom, p.bottom - 14)
    if f.nut_side == "back":
        side.hdim(0, p.nut_pocket[0], p.top, p.top, p.top + 9, f"{fmt(p.nut_pocket[0])}")
    side.label("RIGHT", p.layers.bezel / 2, p.bottom - 22)
    v.label("FRONT", 0, p.bottom - 26)
    sh.notes([f"Window = glass {fmt(d.glass_w)} × {fmt(d.glass_h)} + {fmt(d.fit)} each side.",
              f"Glass centre is the origin: window centred, {fmt(p.case.border_bottom)} band under it for the knobs.",
              f"Front outside edge rounded R1.", (f"No screw where a port window crosses the screw line (the pocket still gets a nut, glued):"
               if len(P.nut_points(p)) > len(P.screws(p)) else
               "Screws left out where a port window crosses the screw line:"),
              "  " + ", ".join(f"({fmt(x)}, {fmt(y)})" for x, y in P.skipped_screws(p))],
             FRAME + 6, 60)
    return sh


def sheet_strip(p: Params, s, digest) -> Sheet:
    e, f = p.encoders, p.fasteners
    top = p.strip_top - 0.5
    sh = Sheet("ENCODER STRIP (knob plate)", f"{p.width:g} × {fmt(top - p.bottom)} × {fmt(p.layers.encoder_strip)}  ·  print flat",
               "2 / 6", digest)
    v = sh.view("front", (190, 215)).draw(s, hidden=False)
    v.hdim(p.left, p.right, p.bottom, p.bottom, p.bottom - 22)
    v.vdim(p.bottom, top, p.left, p.left, p.left - 12)
    ks = p.encoder_points()
    v.centre_marks(ks)
    for (u1, _), (u2, _) in zip(ks, ks[1:]):
        v.hdim(u1, u2, e.y, e.y, top + 8)
    v.hdim(p.left, ks[0][0], top, e.y, top + 8, tside="left")
    v.vdim(p.bottom, e.y, ks[-1][0], ks[-1][0], p.right + 10, left=False)
    v.vdim(e.y, top, ks[-1][0], ks[-1][0], p.right + 10, left=False)
    bs = [q for q in P.screws(p) if q[1] < top]
    v.centre_marks(bs)
    for (u1, _), (u2, _) in zip(bs, bs[1:]):
        pass
    xs = sorted(x for x, _ in bs)
    v.hdim(xs[0], xs[1], p.bottom + f.inset, p.bottom + f.inset, p.bottom - 12, f"{fmt(xs[1] - xs[0])} pitch")
    v.hdim(p.left, xs[0], p.bottom, p.bottom + f.inset, p.bottom - 12, tside="left")
    v.leader(ks[-1][0] + 2.5, e.y + 2.5, 38, 22, f"{e.count}× Ø{fmt(e.bushing_hole)} THRU")
    v.leader(xs[-1] + 1, p.bottom + f.inset - 1, 16, -12, f"{len(bs)}× Ø{fmt(f.hole)} THRU")
    side = sh.view("right", (345, 215)).draw(s)
    side.hdim(p.z_spacer, p.z_spacer + p.layers.encoder_strip, p.bottom, p.bottom, p.bottom - 10)
    v.label("FRONT", 0, p.bottom - 34)
    sh.notes(["Sits in the spacer's bottom band, right behind the bezel.",
              "The encoders' M7 bushings pass through it and the bezel; their nuts tighten in the bezel recess.",
              f"Top edge {fmt(0.5)} below the display pocket."], FRAME + 6, 80)
    return sh


def sheet_spacer(p: Params, s, digest) -> Sheet:
    d, c, m, pi, n = p.display, p.case, p.module, p.pi, p.cable_notch
    sh = Sheet("SPACER (frame)", f"{p.width:g} × {p.height:g} × {fmt(p.layers.spacer)}  ·  print front face down",
               "3 / 6", digest)
    v = sh.view("back", (175, 165)).draw(s, hidden=False)
    # in the back view u = -x
    v.hdim(-p.right, -p.left, p.bottom, p.bottom, p.bottom - 14)
    v.vdim(p.bottom, p.top, -p.right, -p.right, -p.right - 14)
    v.hdim(-p.right, -p.right + c.wall, 0, 0, p.bottom + 20, f"wall {fmt(c.wall)}")
    sp = p.display_standoffs()
    v.centre_marks([(-x, y) for x, y in sp])
    v.hdim(-sp[2][0], -sp[0][0], sp[2][1], sp[0][1], p.top + 9, f"{fmt(d.standoff_pitch_x)}")
    v.vdim(-d.standoff_pitch_y / 2, d.standoff_pitch_y / 2, -sp[2][0], -sp[2][0], -p.left + 10,
           f"{fmt(d.standoff_pitch_y)}", left=False)
    v.leader(-sp[3][0] + 3, sp[3][1] + 3, 10, 14,
             f"4 pads {fmt(d.clamp_block)} sq, Ø{fmt(d.standoff_dia + 0.5)} THRU\n(display standoffs)")
    mh = p.module_holes()
    v.centre_marks([(-x, y) for x, y in mh])
    xs, ys = sorted({x for x, _ in mh}), sorted({y for _, y in mh})
    v.hdim(-xs[1], -xs[0], ys[1], ys[1], ys[1] + 9, fmt(m.hole_pitch_x))
    v.vdim(ys[0], ys[1], -xs[0], -xs[0], -xs[0] + 9, fmt(m.hole_pitch_y), left=False)
    v.leader(-xs[0], ys[0], 12, -16, f"4× Ø{fmt(m.pilot_hole)} × {fmt(m.rail_h)} (M2 self-tap)\nrails {fmt(m.rail_w)} wide")
    # port windows
    wx = p.right if pi.side_port_wall == "right" else p.left
    v.vdim(pi.side_port_y[0], pi.side_port_y[1], -wx, -wx, -wx + (-9 if pi.side_port_wall == "right" else 9),
           f"{fmt(pi.side_port_y[1] - pi.side_port_y[0])} port window")
    v.hdim(-pi.top_port_x[1], -pi.top_port_x[0], p.top, p.top, p.top + 18,
           f"{fmt(pi.top_port_x[1] - pi.top_port_x[0])} port window")
    if n.enabled:
        v.hdim(-(n.center_x + n.width / 2), -(n.center_x - n.width / 2), p.top, p.top, p.top + 9,
               f"notch {fmt(n.width)}")
    v.centre_marks([(-x, y) for x, y in P.screws(p)])
    v.label("BACK (as seen from behind)", 0, p.bottom - 26)
    side = sh.view("right", (330, 165)).draw(s, hidden=True)
    z0 = p.z_spacer
    side.hdim(z0, p.z_back, p.bottom, p.bottom, p.bottom - 14)
    side.hdim(z0, z0 + p.layers.encoder_strip, p.bottom, p.bottom, p.bottom - 6, fmt(p.layers.encoder_strip))
    side.hdim(z0, d.thickness, p.top, p.top, p.top + 9, f"{fmt(d.thickness - z0)}")
    side.hdim(pi.side_port_z[0], p.z_back, p.top, p.top, p.top + 18)
    side.label("RIGHT", (z0 + p.z_back) / 2, p.bottom - 22)
    sh.notes([f"Depths from the case's front face: this part spans {fmt(z0)} – {fmt(p.z_back)}.",
              f"Display pocket {fmt(d.glass_w + 2 * d.fit)} × {fmt(d.glass_h + 2 * d.fit)} from {fmt(z0)} to {fmt(d.thickness)} "
              "(the display's back face); the pads behind it press the display into the bezel.",
              f"Bottom band open for {fmt(p.layers.encoder_strip)} mm: the encoder strip sits there.",
              f"{len(P.screws(p))}× Ø{fmt(p.fasteners.hole)} THRU on the screw line (see bezel).",
              f"Port windows run {fmt(pi.side_port_z[0])} – {fmt(pi.side_port_z[1])} (side) and "
              f"{fmt(pi.top_port_z[0])} – {fmt(pi.top_port_z[1])} (top) deep, through spacer and back."],
             FRAME + 6, 60)
    return sh


def sheet_back(p: Params, s, digest) -> Sheet:
    f, vt, pi = p.fasteners, p.vents, p.pi
    sh = Sheet("BACK SHELL", f"{p.width:g} × {p.height:g} × {fmt(p.layers.back)}  ·  print back face down", "4 / 6", digest)
    v = sh.view("back", (175, 165)).draw(s, hidden=False)
    v.hdim(-p.right, -p.left, p.bottom, p.bottom, p.bottom - 14)
    v.vdim(p.bottom, p.top, -p.right, -p.right, -p.right - 14)
    cx, cy = pi.center_x, pi.center_y
    gx0 = cx - (vt.cols - 1) / 2 * vt.pitch_x
    gy0 = cy - (vt.rows - 1) / 2 * vt.pitch_y
    v.hdim(-(gx0 + vt.pitch_x), -gx0, gy0, gy0, gy0 - 12, f"{fmt(vt.pitch_x)}")
    v.vdim(gy0, gy0 + vt.pitch_y, -gx0, -gx0, -gx0 + 10, f"{fmt(vt.pitch_y)}", left=False)
    v.leader(-(gx0 + vt.pitch_x * (vt.cols - 1)), gy0 + vt.pitch_y * (vt.rows - 1), -8,
             p.top + 12 - (gy0 + vt.pitch_y * (vt.rows - 1)),
             f"{vt.cols} × {vt.rows} vents, + shape {fmt(vt.size)} × {fmt(vt.slot)} THRU\ncentred on the Pi "
             f"({fmt(cx)}, {fmt(cy)})", ha="right")
    sc = P.screws(p)
    v.centre_marks([(-x, y) for x, y in sc])
    cb = p.depth - p.head_seat_z
    v.leader(-sc[0][0], sc[0][1], -10, 16,
             f"{len(sc)}× Ø{fmt(f.hole)} THRU\nC'BORE Ø{fmt(f.head_dia)} × {fmt(cb)} deep from back", ha="right")
    hole = P.sd_hole(p)
    if hole:
        hx0, hx1, hy0, hy1 = hole
        v.hdim(-hx1, -hx0, hy1, hy1, hy1 + 7)
        v.vdim(hy0, hy1, -hx0, -hx0, -hx0 + 7, left=False)
        v.hdim(-hx0, -p.left, hy0, hy0, p.bottom + 10, tside="right")
        v.leader(-hx0, hy0 + 3, -p.left + hx0 + 8, -26,
                 f"microSD ACCESS {fmt(hx1 - hx0)} × {fmt(hy1 - hy0)}\nTHRU, R{fmt(p.sd_access.radius)}, centre\n"
                 f"({fmt((hx0 + hx1) / 2)}, {fmt((hy0 + hy1) / 2)}) from the\nglass centre")
    v.label("BACK (outside)", 0, p.bottom - 26)
    side = sh.view("right", (330, 165)).draw(s, hidden=True)
    side.hdim(p.z_back, p.depth, p.bottom, p.bottom, p.bottom - 14)
    side.hdim(p.depth - p.layers.back_skin, p.depth, p.top, p.top, p.top + 9, f"skin {fmt(p.layers.back_skin)}")
    side.hdim(p.z_back, p.head_seat_z, p.bottom, p.bottom, p.bottom - 6, fmt(p.head_floor))
    side.label("RIGHT", (p.z_back + p.depth) / 2, p.bottom - 22)
    sh.notes([f"Depths from the case's front face: this part spans {fmt(p.z_back)} – {fmt(p.depth)}.",
              f"Screw heads seat {fmt(p.head_seat_z)} behind the front face, on {fmt(p.head_floor)} mm of shell, "
              f"in Ø{fmt(p.boss_dia)} bosses where the counterbores meet the cavity.",
              f"Walls {fmt(p.case.wall)}; port windows as on the spacer sheet.",
              "Print back face down: the vents and counterbores open on the bed, no supports.",
              "microSD: the card's end shows at the hole's edge nearest the Pi; grip it with tweezers and",
              "slide it out away from the Pi, then lift it out. Vents near the hole are left out."], FRAME + 6, 60)
    return sh


def sheet_cradle(p: Params, s, standoff, digest) -> Sheet:
    k = p.cradle
    sh = Sheet("CRADLE (desk stand) + Pi STANDOFF", f"{fmt(p.width + 2 * k.overhang)} long  ·  print base down",
               "5 / 6", digest)
    v = sh.view("right", (95, 200)).draw(s, hidden=True)
    hc = k.clearance / 2
    zf, zb = -hc, p.depth + hc
    y0 = p.bottom
    v.hdim(zf, zb, y0, y0, y0 + k.back_wall_h + 8, f"{fmt(zb - zf)} channel")
    v.hdim(zf - k.front_lip_t, zf, y0 + k.front_lip_h, y0 + k.front_lip_h, y0 + k.front_lip_h + 6)
    v.hdim(zb, zb + k.back_wall_t, y0 + k.back_wall_h, y0 + k.back_wall_h, y0 + k.back_wall_h + 8)
    v.hdim(zb + k.back_wall_t, zb + k.back_wall_t + k.tail, y0 - k.base_t, y0 - k.base_t, y0 - k.base_t - 8)
    v.hdim(zf - k.front_lip_t, zb + k.back_wall_t + k.tail, y0 - k.base_t, y0 - k.base_t, y0 - k.base_t - 16)
    v.vdim(y0 - k.base_t, y0, zf - k.front_lip_t, zf - k.front_lip_t, zf - k.front_lip_t - 8)
    v.vdim(y0, y0 + k.front_lip_h, zf - k.front_lip_t, zf - k.front_lip_t, zf - k.front_lip_t - 17)
    v.vdim(y0, y0 + k.back_wall_h, zb + k.back_wall_t, zb + k.back_wall_t, zb + k.back_wall_t + k.tail + 10,
           left=False)
    r = min(k.gusset_r, k.tail, k.back_wall_h - 1)
    v.leader(zb + k.back_wall_t + r * 0.3, y0 + r * 0.3, 12, -22, f"R{fmt(r)}")
    v.label("RIGHT (profile)", (zf + zb) / 2, y0 - k.base_t - 24)
    fr = sh.view("front", (275, 205), scale=0.6).draw(s, hidden=False)
    L = p.width + 2 * k.overhang
    fr.hdim(-L / 2, L / 2, y0 - k.base_t, y0 - k.base_t, y0 - k.base_t - 14, fmt(L))
    if k.cable_arches:
        fr.leader(0, y0 + k.arch_h * 0.6, 10, 28, f"{k.cable_arches}× cable arch {fmt(k.arch_w)} × {fmt(k.arch_h)}\n"
                  "through the back wall")
    fr.label("FRONT  (scale 1:1.67)", 0, y0 - k.base_t - 24)
    st = sh.view("front", (55, 62), scale=3.0).draw(standoff, hidden=False)
    pi = p.pi
    st.hdim(-pi.standoff_od / 2, pi.standoff_od / 2, -pi.standoff_od / 2, -pi.standoff_od / 2, -pi.standoff_od / 2 - 4,
            f"Ø{fmt(pi.standoff_od)}")
    st.leader(pi.standoff_id / 2 * 0.7, pi.standoff_id / 2 * 0.7, 8, 10, f"Ø{fmt(pi.standoff_id)} THRU")
    st.label("Pi STANDOFF  (3:1)", 0, -pi.standoff_od / 2 - 10)
    sh.ax.text(72, 62, f"length {fmt(pi.standoff_len)}\nprint {p.print.standoffs}, upright", fontsize=SMALL, va="center")
    notes = [f"Channel = case depth {fmt(p.depth)} + {fmt(k.clearance)} clearance; the case's bottom edge drops in.",
             f"Tilt {fmt(k.tilt_deg)}°" + (" (upright)." if k.tilt_deg == 0 else "."),
             f"Label \"{k.label}\" engraved {fmt(k.label_depth)} deep in the front face." if k.label else "No label."]
    sh.notes(notes, 200, 105)
    return sh


def sheet_assembly(p: Params, built, hw, digest, renders: Path) -> Sheet:
    f = p.fasteners
    sh = Sheet("ASSEMBLY", f"{fmt(p.width)} × {fmt(p.height)} × {fmt(p.depth)}  ·  section through a screw column",
               "6 / 6", digest)
    xs = sorted({x for x, y in P.screws(p) if y > 0})
    cut_x = xs[1] if len(xs) > 1 else xs[0]
    v = sh.view("right", (70, 190))
    colors = {"bezel": "#e3a35f", "encoder_strip": "#7da7d1", "spacer": "#97c47f", "back": "#b3a6dc"}
    for n, c in colors.items():
        v.section(built[n], cut_x, c)
    v.section(hw["display"], cut_x, "#444444", hatch="")
    v.section(hw["screws"], cut_x, "#888888", hatch="")
    v.section(hw["nuts"], cut_x, "#5a5a5a", hatch="")
    v.hdim(0, p.layers.bezel, p.bottom, p.bottom, p.bottom - 8, tside="left")
    v.hdim(p.layers.bezel, p.z_back, p.bottom, p.bottom, p.bottom - 8)
    v.hdim(p.z_back, p.depth, p.bottom, p.bottom, p.bottom - 8)
    v.hdim(0, p.depth, p.bottom, p.bottom, p.bottom - 17, f"{fmt(p.depth)} overall")
    v.hdim(0, p.display.thickness, p.top, p.top, p.top + 8, f"display {fmt(p.display.thickness)}")
    v.hdim(p.screw_tip, p.head_seat_z, p.top, p.top, p.top + 17, f"M3 × {fmt(f.screw_length)}")
    v.vdim(p.bottom, p.top, 0, 0, -10)
    v.label(f"SECTION at x = {fmt(cut_x)}", p.depth / 2, p.bottom - 25)
    sh.image(renders / "exploded.png", 130, 105, 280)
    rows = [("Part", "Qty", "Notes"),
            ("bezel", "1", "printed, front face down"),
            ("encoder strip", "1", "printed, flat"),
            ("spacer", "1", "printed, front face down"),
            ("back shell", "1", "printed, back face down"),
            ("cradle", "1", "printed, base down (optional)"),
            ("Pi standoff", str(p.print.standoffs), "printed"),
            (f"M3 × {fmt(f.screw_length)} socket head (ISO 4762)", str(len(P.screws(p))), "from the back"),
            ("M3 hex nut (ISO 4032)", str(len(P.nut_points(p))), "captive in the bezel" if f.nut_side == "back" else
             "front pockets" + (f", {len(P.nut_points(p)) - len(P.screws(p))} glued (no screw)"
                                if len(P.nut_points(p)) > len(P.screws(p)) else "")),
            ("EC11 encoder + push, M7 bushing", str(p.encoders.count), "with nut and washer"),
            ("Knob, ≤ " + fmt(p.encoders.knob_recess_dia - 0.6) + " mm", str(p.encoders.count), "6 mm D shaft"),
            ("M2.5 screw for the Pi", str(p.print.standoffs), "through the standoffs"),
            ("M2 × 6 self-tapping", "4", "knob-module board"),
            ("Raspberry Pi Touch Display 7\" (v1)", "1", ""), ("Raspberry Pi 5", "1", "")]
    x0, y0 = 145, 98
    sh.ax.text(x0, y0 + 4, "BILL OF MATERIALS", fontsize=TXT, weight="bold")
    for i, (a, b, c) in enumerate(rows):
        yy = y0 - 4.6 * i
        kw = {"weight": "bold"} if i == 0 else {}
        sh.ax.text(x0, yy, a, fontsize=SMALL, va="top", **kw)
        sh.ax.text(x0 + 70, yy, b, fontsize=SMALL, va="top", **kw)
        sh.ax.text(x0 + 80, yy, c, fontsize=SMALL, va="top", **kw)
    nn, ns = len(P.nut_points(p)), len(P.screws(p))
    first = (f"1  Press the {nn} nuts into the bezel's back face." if f.nut_side == "back" else
             f"1  Press the {nn} nuts into the bezel's front pockets"
             + (f" (glue the {nn - ns} with no screw)." if nn > ns else "."))
    sh.notes([first,
              "2  Encoders through the strip and bezel; nuts on the front, in the recesses.",
              "3  Display face down into the bezel; spacer over it (pads on the display back).",
              "4  Knob-module board on the rails (M2); Pi on its standoffs.",
              f"5  Cables out through the port windows; back shell on; {ns} × M3 from the back.",
              "6  Snug the screws by hand: PLA cracks before an M3 strips."],
             FRAME + 6, 72, title="ASSEMBLY ORDER")
    return sh


def make_all(p: Params, built: dict, hw: dict, out: Path, digest: str) -> List[Path]:
    out.mkdir(parents=True, exist_ok=True)
    renders = out.parent / "renders"
    sheets = [
        ("1_bezel", lambda: sheet_bezel(p, built["bezel"], digest)),
        ("2_encoder_strip", lambda: sheet_strip(p, built["encoder_strip"], digest)),
        ("3_spacer", lambda: sheet_spacer(p, built["spacer"], digest)),
        ("4_back", lambda: sheet_back(p, built["back"], digest)),
        ("5_cradle_standoff", lambda: sheet_cradle(p, built["cradle"], built["pi_standoff"], digest)),
        ("6_assembly", lambda: sheet_assembly(p, built, hw, digest, renders)),
    ]
    paths = []
    with PdfPages(out / "case_drawings.pdf") as pdf:
        for name, make in sheets:
            sh = make()
            svg = out / f"{name}.svg"
            sh.save(pdf, svg)
            paths.append(svg)
    return paths
