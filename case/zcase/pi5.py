"""Raspberry Pi 5: the parts that matter for a case, measured on Raspberry Pi Ltd's own 3D model.

Source: rpi-5b_no_graphics.step from https://datasheets.raspberrypi.com/rpi5/RaspberryPi5-step.zip
(MIT licence) and the mechanical drawing raspberry-pi-5-mechanical-drawing.pdf. Each part is the
bounding box of the solids in that model, in the board's own frame:

    x 0..85 along the long edge, USB / Ethernet at x = 85, microSD at x = 0
    y 0..56, USB-C and the two micro HDMI on the y = 0 edge, the GPIO header on the y = 56 edge
    z up from the board's underside, components on +z, the microSD socket on -z

The microSD card itself is not in Raspberry Pi's model: it is a standard 11 x 15 x 0.76 card seated in
the socket, sticking out `pi.sd_stub` past the board edge (measure yours).
"""
from __future__ import annotations

from typing import Dict, Tuple

from build123d import Box, Cylinder, Location, Part, Pos, Rot, Align

from .params import Params

BOARD = (85.0, 56.0, 1.28)
HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]     # M2.5, Ø2.7
HOLE_DIA = 2.7

# name: (x0, y0, z0, x1, y1, z1), board frame
PARTS: Dict[str, Tuple[float, ...]] = {
    "usb_a_lower":   (70.47, 21.75, -0.16, 88.00, 36.25, 17.53),   # USB 2 stack
    "usb_a_upper":   (70.33, 39.75, -0.17, 87.78, 54.25, 17.36),   # USB 3 stack
    "ethernet":      (66.45, 2.28, -0.66, 88.05, 18.22, 14.64),
    "usb_c_power":   (6.73, -1.20, 0.34, 15.67, 6.12, 4.60),
    "micro_hdmi_0":  (22.05, -1.10, 1.28, 29.55, 6.50, 4.70),       # centre 25.8 (drawing)
    "micro_hdmi_1":  (35.45, -1.10, 1.28, 42.95, 6.50, 4.70),       # centre 39.2 (drawing)
    "gpio_header":   (7.10, 49.96, 1.28, 57.90, 55.04, 9.80),       # 2 x 20, pins 8.5 above the board
    "soc":           (24.70, 14.30, 1.28, 41.60, 31.20, 3.65),
    "rp1":           (52.50, 29.10, 1.28, 64.50, 41.10, 2.54),
    "cam_disp_0":    (47.10, 0.14, 1.28, 50.16, 16.85, 5.29),
    "cam_disp_1":    (53.30, 0.14, 1.28, 56.35, 16.85, 5.29),
    "pcie_fpc":      (1.10, 23.14, 1.28, 4.11, 36.85, 5.29),
    "power_button":  (0.40, 16.15, 0.89, 2.95, 20.65, 4.64),
    "microsd_socket": (2.25, 22.11, -1.42, 13.65, 34.06, 0.0),     # underside
}
SD_CARD = (11.0, 15.0, 0.76)          # w, length, thickness (SD Association microSD)
SD_Y = (22.11 + 34.06) / 2            # card centre = socket centre
SD_Z = (-1.20, -0.44)                 # card faces, inside the socket


def _box(x0, y0, z0, x1, y1, z1) -> Part:
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=Align.MIN)


def card_local(p: Params) -> Tuple[float, ...]:
    w, ln, _ = SD_CARD
    return (-p.pi.sd_stub, SD_Y - w / 2, SD_Z[0], ln - p.pi.sd_stub, SD_Y + w / 2, SD_Z[1])


def model_local(p: Params, card: bool = True) -> Part:
    board = _box(0, 0, 0, *BOARD)
    for x, y in HOLES:
        board -= Pos(x, y, -1) * Cylinder(HOLE_DIA / 2, BOARD[2] + 2, align=(Align.CENTER, Align.CENTER, Align.MIN))
    out = board
    for b in PARTS.values():
        out += _box(*b)
    return out + _box(*card_local(p)) if card else out


def placement(p: Params) -> Location:
    """Board frame -> case frame. Components face the back shell, the underside (microSD) the display;
    USB / Ethernet towards the side window (+X when it is on the right), USB-C / HDMI up to the top
    window. Board underside at depth pi.board_depth."""
    pi = p.pi
    return Pos(pi.center_x - BOARD[0] / 2, pi.center_y + BOARD[1] / 2, -pi.board_depth) * Rot(180, 0, 0)


def to_case(p: Params, x: float, y: float, z: float) -> Tuple[float, float, float]:
    """A board-frame point in case coordinates (x, y, depth)."""
    pi = p.pi
    return (pi.center_x - BOARD[0] / 2 + x, pi.center_y + BOARD[1] / 2 - y, pi.board_depth + z)


def model(p: Params, card: bool = True) -> Part:
    return placement(p) * model_local(p, card)


def card(p: Params) -> Part:
    return placement(p) * _box(*card_local(p))


def card_case(p: Params) -> Tuple[float, float, float, float, float, float]:
    """The seated card in case coordinates: x0, x1, y0, y1, depth0 (front), depth1."""
    x0, y0, z0, x1, y1, z1 = card_local(p)
    a, b = to_case(p, x0, y0, z0), to_case(p, x1, y1, z1)
    return (min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]), min(a[2], b[2]), max(a[2], b[2]))


def board_edge_x(p: Params) -> float:
    """Case X of the board's microSD edge."""
    return to_case(p, 0, 0, 0)[0]


def sd_opening(p: Params) -> Tuple[float, float, float, float]:
    """The access hole in the back shell (x0, x1, y0, y1): over the path the card slides out along,
    from the board edge to a full card length past it, plus room for tweezer tips all round."""
    m = p.sd_access.margin
    x0, x1, y0, y1, _, _ = card_case(p)
    edge = board_edge_x(p)
    ln = SD_CARD[1]
    return (edge - ln - m, edge + m, y0 - m, y1 + m)


def sd_keepout(p: Params) -> Part:
    """Space that must stay empty to take the card out: from just in front of the card back to the
    outside of the back shell, over the slide-out path (the hole's outline, up to the board edge).
    Checked against every part and the hardware."""
    from build123d import RectangleRounded, extrude, Plane
    ox0, ox1, oy0, oy1 = sd_opening(p)
    r = min(p.sd_access.radius, (ox1 - ox0) / 2 - 0.1, (oy1 - oy0) / 2 - 0.1)
    d0 = card_case(p)[4] - 1.0
    h = p.depth + 1 - d0
    prof = Pos((ox0 + ox1) / 2, (oy0 + oy1) / 2) * RectangleRounded(ox1 - ox0, oy1 - oy0, max(r, 0.01))
    prism = extrude(Plane.XY.offset(-p.depth - 1) * prof, amount=h)
    edge = board_edge_x(p)
    return prism & (Pos(ox0 - 1, oy0 - 1, -p.depth - 1) * Box(edge - ox0 + 1, oy1 - oy0 + 2, h, align=Align.MIN))
