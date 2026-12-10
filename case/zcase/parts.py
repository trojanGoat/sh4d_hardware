"""The printed parts, each built from params as clean solids (no mesh booleans).

Frame: you face the screen; X right, Y up, Z towards you. The front face is z = 0 and the case runs
back to z = -depth. The helpers take DEPTHS (positive, measured into the case from the front face),
the way params.toml gives them, and place the solid at z = -depth. Every part comes back in its
assembly position; build.py lays it flat for printing.
"""
from __future__ import annotations

import math
from typing import List, Tuple

from build123d import (Align, Axis, FontStyle, Box, Circle, Cylinder, Location, Locations, Mode, Plane, Polygon, Pos,
                       Rectangle, RectangleRounded, RegularPolygon, Rot, Sketch, Solid, Text, extrude, fillet,
                       make_face, Part)

from .params import Params

EPS = 0.01


# ---- small helpers ---------------------------------------------------------------------------

def _rect(x0: float, x1: float, y0: float, y1: float) -> Sketch:
    return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0, y1 - y0)


def _outline(p: Params, inset: float = 0.0) -> Sketch:
    w, h = p.width - 2 * inset, p.height - 2 * inset
    r = max(p.case.corner_radius - inset, 0.0)
    cx, cy = p.center
    shape = RectangleRounded(w, h, r) if r > 0.05 else Rectangle(w, h)
    return Pos(cx, cy) * shape


def _slab(sketch: Sketch, d0: float, d1: float) -> Part:
    """The sketch as a solid from depth d0 to depth d1 behind the front face."""
    return extrude(Plane.XY.offset(-d1) * sketch, amount=d1 - d0)


def _bore(points, dia: float, z0: float, z1: float) -> Part:
    out = None
    for x, y in points:
        c = Pos(x, y, -z1) * Cylinder(dia / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
        out = c if out is None else out + c
    return out


def _hex_pockets(points, across_corners: float, z0: float, z1: float) -> Part:
    out = None
    for x, y in points:
        hx = Pos(x, y, -z1) * extrude(RegularPolygon(across_corners / 2, 6, major_radius=True), amount=z1 - z0)
        out = hx if out is None else out + hx
    return out


def _opening_boxes(p: Params) -> List[Tuple[Part, str]]:
    """The two port windows, as solids to cut, with what each is for."""
    pi, c = p.pi, p.case
    x0, x1 = (p.left - 1, p.left + c.wall + 1) if pi.side_port_wall == "left" else (p.right - c.wall - 1, p.right + 1)
    side = _slab(_rect(x0, x1, pi.side_port_y[0], pi.side_port_y[1]), pi.side_port_z[0], pi.side_port_z[1])
    top = _slab(_rect(pi.top_port_x[0], pi.top_port_x[1], p.top - c.wall - 1, p.top + 1),
                pi.top_port_z[0], pi.top_port_z[1])
    return [(side, f"USB / Ethernet window, {pi.side_port_wall} wall"), (top, "USB-C / HDMI window, top wall")]


def _in_opening(p: Params, x: float, y: float, margin: float) -> bool:
    pi = p.pi
    r = margin
    at_wall = (x - r < p.left + p.case.wall) if pi.side_port_wall == "left" else (x + r > p.right - p.case.wall)
    in_side = at_wall and pi.side_port_y[0] - r < y < pi.side_port_y[1] + r
    in_top = y + r > p.top - p.case.wall and pi.top_port_x[0] - r < x < pi.top_port_x[1] + r
    return in_side or in_top


def screws(p: Params) -> List[Tuple[float, float]]:
    """Perimeter screws that actually hold: those whose boss would sit in a port window are left out."""
    m = p.boss_dia / 2
    return [(x, y) for x, y in p.screw_points() if not _in_opening(p, x, y, m)]


def skipped_screws(p: Params) -> List[Tuple[float, float]]:
    keep = set(screws(p))
    return [pt for pt in p.screw_points() if pt not in keep]


def nut_points(p: Params) -> List[Tuple[float, float]]:
    """Where the bezel has a nut: every screw position when all_pockets (the front looks even), else the
    screws that hold."""
    return p.screw_points() if p.fasteners.all_pockets else screws(p)


# ---- parts ---------------------------------------------------------------------------------

def bezel(p: Params) -> Part:
    """Front plate: display window, knob holes with recesses, nut pockets for the perimeter screws."""
    t, d, e = p.layers.bezel, p.display, p.encoders
    part = _slab(_outline(p), 0, t)
    part -= _slab(Rectangle(d.glass_w + 2 * d.fit, d.glass_h + 2 * d.fit), -EPS, t + EPS)
    part -= _bore(p.encoder_points(), e.bushing_hole, -EPS, t + EPS)
    part -= _bore(p.encoder_points(), e.knob_recess_dia, -EPS, e.knob_recess_depth)
    pts = nut_points(p)
    part -= _bore(pts, p.fasteners.hole, p.screw_hole_front - (EPS if p.screw_hole_front == 0 else 0), t + EPS)
    n0, n1 = p.nut_pocket
    part -= _hex_pockets(pts, p.nut_across_corners, n0 - (EPS if n0 == 0 else 0), n1 + (EPS if n1 == t else 0))
    return _soften(part, p, front=True)


def encoder_strip(p: Params) -> Part:
    """Knob plate: holds the encoders by their bushings, behind the bezel's bottom band."""
    z0, z1 = p.z_spacer, p.z_spacer + p.layers.encoder_strip
    top = p.strip_top - 0.5
    region = _outline(p) & _rect(p.left - 1, p.right + 1, p.bottom - 1, top)
    part = _slab(region, z0, z1)
    part -= _bore(p.encoder_points(), p.encoders.bushing_hole, z0 - EPS, z1 + EPS)
    part -= _bore([s for s in screws(p) if s[1] < top], p.fasteners.hole, z0 - EPS, z1 + EPS)
    return part


def spacer(p: Params) -> Part:
    """Frame between bezel and back: display pocket, clamp pads, knob-body room, module rails."""
    d, l, c, m = p.display, p.layers, p.case, p.module
    z0, z_strip, z_disp, z1 = p.z_spacer, p.z_spacer + l.encoder_strip, p.z_display_back, p.z_back
    pocket = Rectangle(d.glass_w + 2 * d.fit, d.glass_h + 2 * d.fit)
    strip_band = _rect(p.left - 1, p.right + 1, p.bottom - 1, p.strip_top - 0.5)

    part = _slab(_outline(p) - pocket - strip_band, z0, z_strip)          # U frame beside the strip
    part += _slab(_outline(p) - pocket - _outline(p, c.wall), z_strip, z_disp)  # frame round the display edge
    part += _slab(_outline(p) - _outline(p, c.wall), z_disp, z1)           # walls behind the display

    # pads that press the display's back into the bezel, round its standoffs
    pads = Sketch() + [Pos(x, y) * Rectangle(d.clamp_block, d.clamp_block) for x, y in p.display_standoffs()]
    part += _slab(pads & _outline(p), z_disp, z1)
    part -= _bore(p.display_standoffs(), d.standoff_dia + 0.5, z_disp - EPS, z1 + EPS)

    # rails for the knob-module board
    ys = sorted({y for _, y in p.module_holes()})
    if m.center_x < 0:      # rails reach from the nearer side wall to just past the far holes
        x0, x1 = p.left + c.wall - EPS, m.center_x + m.hole_pitch_x / 2 + m.rail_w / 2 + 2
    else:
        x0, x1 = m.center_x - m.hole_pitch_x / 2 - m.rail_w / 2 - 2, p.right - c.wall + EPS
    for y in ys:
        part += _slab(_rect(x0, x1, y - m.rail_w / 2, y + m.rail_w / 2), z1 - m.rail_h, z1)
    part -= _bore(p.module_holes(), m.pilot_hole, z1 - m.rail_h - EPS, z1 + EPS)

    if p.cable_notch.enabled:
        n = p.cable_notch
        part -= _slab(_rect(n.center_x - n.width / 2, n.center_x + n.width / 2, p.top - c.wall - 1, p.top + 1),
                      n.z[0], n.z[1])
    for box, _ in _opening_boxes(p):
        part -= box
    part -= _bore(screws(p), p.fasteners.hole, z0 - EPS, z1 + EPS)
    return part


def back(p: Params) -> Part:
    """Back shell: screw counterbores in bosses, port windows, vents over the Pi."""
    l, c, f, v = p.layers, p.case, p.fasteners, p.vents
    z0, z1 = p.z_back, p.depth
    z_skin = z1 - l.back_skin
    pts = screws(p)

    ring = _outline(p) - _outline(p, c.wall)
    bosses = Sketch() + [Pos(x, y) * Circle(p.boss_dia / 2) for x, y in pts]
    part = _slab(ring + (bosses & _outline(p)), z0, z_skin)
    part += _slab(_outline(p), z_skin, z1)

    part -= _bore(pts, f.hole, z0 - EPS, p.head_seat_z + EPS)
    part -= _bore(pts, f.head_dia, p.head_seat_z, z1 + EPS)
    for box, _ in _opening_boxes(p):
        part -= box

    # vents: plus-shaped slots through the skin, centred over the Pi
    cross = Rectangle(v.size, v.slot) + Rectangle(v.slot, v.size)
    cx, cy = p.pi.center_x, p.pi.center_y
    locs = [(cx + (i - (v.cols - 1) / 2) * v.pitch_x, cy + (j - (v.rows - 1) / 2) * v.pitch_y)
            for i in range(v.cols) for j in range(v.rows)]
    hole = sd_hole(p)
    if hole:
        hx0, hx1, hy0, hy1 = hole
        k = v.size / 2 + 1.5                                      # keep a rib between a vent and the hole
        locs = [(x, y) for x, y in locs if not (hx0 - k < x < hx1 + k and hy0 - k < y < hy1 + k)]
        r = min(p.sd_access.radius, (hx1 - hx0) / 2 - 0.1, (hy1 - hy0) / 2 - 0.1)
        part -= _slab(Pos((hx0 + hx1) / 2, (hy0 + hy1) / 2) * RectangleRounded(hx1 - hx0, hy1 - hy0, r)
                      if r > 0 else _rect(hx0, hx1, hy0, hy1), z_skin - EPS, z1 + EPS)
    grid = Sketch() + [Pos(x, y) * cross for x, y in locs]
    part -= _slab(grid, z_skin - EPS, z1 + EPS)
    return _soften(part, p, front=False)


def sd_hole(p: Params):
    """The microSD access hole in the back shell (x0, x1, y0, y1), or None."""
    from . import pi5
    return pi5.sd_opening(p) if p.sd_access.enabled else None


def pi_standoff(p: Params) -> Part:
    pi = p.pi
    tube = Cylinder(pi.standoff_od / 2, pi.standoff_len, align=(Align.CENTER, Align.CENTER, Align.MIN))  # stands on z = 0
    return tube - Cylinder(pi.standoff_id / 2, pi.standoff_len + 1, align=(Align.CENTER, Align.CENTER, Align.MIN))


def cradle(p: Params) -> Part:
    """Desk stand. Profile in the case's (Z depth, Y up) plane, extruded along X.

    The case's bottom edge drops into a channel between a front lip and a back wall; tilt leans the
    channel back about its front-bottom corner and a wedge fills under it.
    """
    k = p.cradle
    half_c = k.clearance / 2
    zf, zb = -half_c, p.depth + half_c                 # channel inner faces
    y0 = p.bottom                                       # channel floor = the case's bottom face
    r = min(k.gusset_r, k.tail, k.back_wall_h - 1)

    # channel pieces in (z, y), before tilt
    lip = [(zf - k.front_lip_t, y0 - k.base_t), (zf, y0 - k.base_t), (zf, y0 + k.front_lip_h),
           (zf - k.front_lip_t, y0 + k.front_lip_h)]
    wall = [(zb, y0 - k.base_t), (zb + k.back_wall_t, y0 - k.base_t), (zb + k.back_wall_t, y0 + k.back_wall_h),
            (zb, y0 + k.back_wall_h)]
    floor = [(zf - k.front_lip_t, y0 - k.base_t), (zb + k.back_wall_t, y0 - k.base_t), (zb + k.back_wall_t, y0),
             (zf - k.front_lip_t, y0)]
    a = math.radians(k.tilt_deg)
    pivot = (zf - k.front_lip_t, y0 - k.base_t)

    def tilt(pts):
        out = []
        for z, y in pts:
            dz, dy = z - pivot[0], y - pivot[1]
            out.append((pivot[0] + dz * math.cos(a) + dy * math.sin(a), pivot[1] - dz * math.sin(a) + dy * math.cos(a)))
        return out

    lip, wall, floor = tilt(lip), tilt(wall), tilt(floor)
    length = p.width + 2 * k.overhang

    def prism(pts):
        # pts are (depth, y); Plane.YZ maps a sketch's (u, v) to world (Y, Z), and z = -depth
        face = make_face(Polygon(*[(y, -d) for d, y in pts], align=None).edges())
        return extrude(Plane.YZ.offset(-length / 2) * face, amount=length)

    part = prism(lip) + prism(wall) + prism(floor)
    # flat base under a tilted channel, and the tail behind the wall
    base_y = min(y for _, y in floor)
    tail_z = max(z for z, _ in wall) + k.tail
    base = [(pivot[0], base_y), (tail_z, base_y), (tail_z, base_y + k.base_t), (pivot[0], base_y + k.base_t)]
    part += prism(base)
    if a > 0:
        part += prism(_hull(floor + base))
    # gusset: a concave curve from the back wall into the tail
    wz = max(z for z, _ in wall) if a == 0 else wall[1][0]
    if a == 0 and r > 1:
        g = _slab_yz(_rect(y0, y0 + r, -(wz + r), -wz) - Pos(y0 + r, -(wz + r)) * Circle(r), length)
        part += g
    # cable arches through the back wall
    if k.cable_arches > 0 and a == 0:
        n = k.cable_arches
        span = length - 2 * k.overhang
        for i in range(n):
            x = -span / 2 + span * (i + 0.5) / n
            arch = (Pos(x, y0 + k.arch_h / 2 - k.arch_w / 4) * Rectangle(k.arch_w, k.arch_h - k.arch_w / 2)
                    + Pos(x, y0 + k.arch_h - k.arch_w / 2) * Circle(k.arch_w / 2)) & _rect(x - k.arch_w, x + k.arch_w, y0 - EPS, y0 + k.arch_h)
            part -= extrude(Plane.XY.offset(-(zb - 1)) * arch, amount=-(k.back_wall_t + r + 2))
    # label engraved on the front face
    if k.label:
        face_z = pivot[0]
        txt = Text(k.label, font_size=k.label_size, font_style=FontStyle.BOLD, align=(Align.CENTER, Align.CENTER))
        mid_y = (y0 - k.base_t + y0 + k.front_lip_h) / 2
        part -= extrude(Plane.XY.offset(-face_z + EPS) * Pos(0, mid_y) * txt, amount=-(k.label_depth + EPS))
    try:
        part = fillet(part.edges().filter_by(Axis.X), radius=0.8)
    except Exception:
        pass
    return part


def _slab_yz(sk: Sketch, length: float) -> Part:
    """A sketch in world (Y, Z) extruded along X, centred."""
    return extrude(Plane.YZ.offset(-length / 2) * sk, amount=length)


def _hull(pts):
    pts = sorted(set(pts))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for q in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], q) <= 0:
            lower.pop()
        lower.append(q)
    for q in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], q) <= 0:
            upper.pop()
        upper.append(q)
    return lower[:-1] + upper[:-1]


def _soften(part: Part, p: Params, front: bool) -> Part:
    """Round the outside edge of the visible face (front of the bezel, back of the shell)."""
    r = min(1.0, p.case.corner_radius * 0.5) if p.case.corner_radius > 0 else 0.8
    z = 0.0 if front else -p.depth
    edges = part.edges().filter_by_position(Axis.Z, z - 0.01, z + 0.01)
    bb = part.bounding_box()
    outer = [e for e in edges if _on_outline(e, bb)]
    if not outer:
        return part
    try:
        return fillet(outer, radius=r)
    except Exception:
        return part


def _on_outline(edge, bb) -> bool:
    eb = edge.bounding_box()
    tol = 0.05
    return (abs(eb.min.X - bb.min.X) < tol or abs(eb.max.X - bb.max.X) < tol or abs(eb.min.Y - bb.min.Y) < tol
            or abs(eb.max.Y - bb.max.Y) < tol or (eb.max.X - eb.min.X < bb.size.X - 1 and _corner_arc(eb, bb)))


def _corner_arc(eb, bb) -> bool:
    near_x = min(abs(eb.min.X - bb.min.X), abs(eb.max.X - bb.max.X)) < 6
    near_y = min(abs(eb.min.Y - bb.min.Y), abs(eb.max.Y - bb.max.Y)) < 6
    return near_x and near_y


ALL = {
    "bezel": bezel,
    "encoder_strip": encoder_strip,
    "spacer": spacer,
    "back": back,
    "pi_standoff": pi_standoff,
    "cradle": cradle,
}
