"""Reference models of the bought parts, placed where they sit in the case.

They are envelopes (outer sizes), not detailed models: enough for the assembly renders, the
section drawing and the collision check. Same frame as parts.py (front face z = 0, Z towards you).
"""
from __future__ import annotations

from typing import Dict

from build123d import Align, Box, Cylinder, Part, Pos, RegularPolygon, extrude, Plane

from . import parts as P
from . import pi5
from .params import Params

MIN = (Align.CENTER, Align.CENTER, Align.MIN)

# EC11 encoder and knob envelopes (datasheet sizes)
EC11_BODY = (12.5, 13.5, 6.5)     # w, h, depth behind the mounting face
EC11_BUSHING = 7.0                # M7 thread
KNOB_DIA, KNOB_H = 15.0, 15.0
M3_HEAD_DIA, M3_HEAD_H, M3_SHANK = 5.5, 3.0, 3.0
PI_BOARD_T, PI_PARTS_H = 1.6, 16.0
MODULE_BOARD = (25.0, 49.0, 1.6)


def _at_depth(solid: Part, x: float, y: float, d_front: float) -> Part:
    """Place a solid whose local z runs 0..h so its FRONT is at depth d_front (it extends backwards)."""
    bb = solid.bounding_box()
    return Pos(x, y, -d_front - bb.max.Z) * solid


def display(p: Params) -> Part:
    d = p.display
    body = Pos(0, 0, -d.thickness) * Box(d.glass_w, d.glass_h, d.thickness, align=MIN)
    for x, y in p.display_standoffs():
        body += Pos(x, y, -d.thickness - d.standoff_len) * Cylinder(d.standoff_dia / 2, d.standoff_len, align=MIN)
    return body


def pi(p: Params) -> Part:
    """Raspberry Pi 5 with its microSD card, from Raspberry Pi Ltd's 3D model (see pi5.py)."""
    return pi5.model(p, card=False)


def keepouts(p: Params) -> Dict[str, Part]:
    """Space that must stay empty (checked like a part, never drawn or exported)."""
    return {"sd_access": pi5.sd_keepout(p)} if p.sd_access.enabled else {}


def module(p: Params) -> Part:
    m = p.module
    w, h, t = MODULE_BOARD
    return _at_depth(Box(w, h, t, align=MIN), m.center_x, m.center_y, p.z_back)


def encoders(p: Params) -> Part:
    out = None
    z_mount = p.z_spacer + p.layers.encoder_strip          # back face of the strip
    for x, y in p.encoder_points():
        w, h, dep = EC11_BODY
        body = _at_depth(Box(w, h, dep, align=MIN), x, y, z_mount)
        bush = Pos(x, y, -z_mount) * Cylinder(EC11_BUSHING / 2 - 0.05, z_mount + 1.0, align=MIN)
        knob = Pos(x, y, -p.encoders.knob_recess_depth + 0.3) * Cylinder(KNOB_DIA / 2, KNOB_H, align=MIN)
        one = body + bush + knob
        out = one if out is None else out + one
    return out


def screws(p: Params) -> Part:
    """M3 socket-head screws, in from the back: head in the back shell's counterbore, tip at the nut."""
    f = p.fasteners
    out = None
    for x, y in P.screws(p):
        shank = Pos(x, y, -p.head_seat_z) * Cylinder(M3_SHANK / 2, f.screw_length, align=MIN)
        head = Pos(x, y, -p.head_seat_z - M3_HEAD_H) * Cylinder(M3_HEAD_DIA / 2, M3_HEAD_H, align=MIN)
        one = shank + head
        out = one if out is None else out + one
    return out


def nuts(p: Params) -> Part:
    """M3 hex nuts in the bezel's pockets."""
    f = p.fasteners
    out = None
    for x, y in P.nut_points(p):
        z0 = -p.screw_tip - f.nut_h
        nut = Pos(x, y, z0) * extrude(RegularPolygon(f.nut_af / 2, 6, major_radius=False), amount=f.nut_h)
        nut -= Pos(x, y, z0) * Cylinder(M3_SHANK / 2, f.nut_h, align=MIN)
        out = nut if out is None else out + nut
    return out


def all_hardware(p: Params) -> Dict[str, Part]:
    return {"display": display(p), "pi": pi(p), "sd_card": pi5.card(p), "module": module(p), "encoders": encoders(p), "screws": screws(p),
            "nuts": nuts(p)}
