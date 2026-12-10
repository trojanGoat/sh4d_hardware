"""Case parameters: params.toml as typed sections, the positions derived from them, and the checks.

Every other module asks this one for a number; none of them holds a dimension of its own.
"""
from __future__ import annotations

import math
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
from typing import List, Tuple

PARAMS_FILE = Path(__file__).resolve().parent.parent / "params.toml"

# ISO 4762 (socket head cap screw) M3 lengths, for the screw-length check.
M3_LENGTHS = (6, 8, 10, 12, 16, 20, 25, 30, 35, 40)


def _section(cls, raw: dict):
    known = {f.name for f in fields(cls)}
    extra = set(raw) - known
    if extra:
        raise ValueError(f"params.toml [{cls.__name__.lower()}]: unknown keys {sorted(extra)}")
    return cls(**{k: (tuple(v) if isinstance(v, list) else v) for k, v in raw.items()})


@dataclass(frozen=True)
class Case:
    border_side: float
    border_top: float
    border_bottom: float
    corner_radius: float
    wall: float


@dataclass(frozen=True)
class Layers:
    bezel: float
    encoder_strip: float
    spacer: float
    back: float
    back_skin: float


@dataclass(frozen=True)
class Display:
    glass_w: float
    glass_h: float
    thickness: float
    fit: float
    standoff_pitch_x: float
    standoff_pitch_y: float
    standoff_dia: float
    standoff_len: float
    clamp_block: float


@dataclass(frozen=True)
class Pi:
    board_w: float
    board_h: float
    center_x: float
    center_y: float
    standoff_len: float
    standoff_od: float
    standoff_id: float
    side_port_wall: str
    side_port_y: Tuple[float, float]
    side_port_z: Tuple[float, float]
    top_port_x: Tuple[float, float]
    top_port_z: Tuple[float, float]
    board_depth: float
    sd_stub: float


@dataclass(frozen=True)
class Encoders:
    count: int
    pitch: float
    y: float
    bushing_hole: float
    knob_recess_dia: float
    knob_recess_depth: float


@dataclass(frozen=True)
class Fasteners:
    inset: float
    count_x: int
    count_y: int
    hole: float
    head_dia: float
    nut_af: float
    nut_fit: float
    nut_h: float
    nut_side: str
    all_pockets: bool
    nut_recess: float
    front_skin: float
    screw_length: float
    min_floor: float
    boss_wall: float


@dataclass(frozen=True)
class Module:
    hole_pitch_x: float
    hole_pitch_y: float
    center_x: float
    center_y: float
    pilot_hole: float
    rail_w: float
    rail_h: float


@dataclass(frozen=True)
class Cable_notch:
    enabled: bool
    center_x: float
    width: float
    z: Tuple[float, float]


@dataclass(frozen=True)
class Vents:
    cols: int
    rows: int
    pitch_x: float
    pitch_y: float
    size: float
    slot: float


@dataclass(frozen=True)
class Sd_access:
    enabled: bool
    margin: float
    radius: float


@dataclass(frozen=True)
class Cradle:
    clearance: float
    base_t: float
    front_lip_h: float
    front_lip_t: float
    back_wall_h: float
    back_wall_t: float
    tail: float
    overhang: float
    gusset_r: float
    tilt_deg: float
    label: str
    label_size: float
    label_depth: float
    cable_arches: int
    arch_w: float
    arch_h: float


@dataclass(frozen=True)
class Print:
    standoffs: int


@dataclass(frozen=True)
class Params:
    case: Case
    layers: Layers
    display: Display
    pi: Pi
    encoders: Encoders
    fasteners: Fasteners
    module: Module
    cable_notch: Cable_notch
    vents: Vents
    sd_access: Sd_access
    cradle: Cradle
    print: Print

    # ---- outline -------------------------------------------------------------------------
    @property
    def width(self) -> float:
        return self.display.glass_w + 2 * self.case.border_side

    @property
    def height(self) -> float:
        return self.display.glass_h + self.case.border_top + self.case.border_bottom

    @property
    def left(self) -> float:
        return -self.display.glass_w / 2 - self.case.border_side

    @property
    def right(self) -> float:
        return self.display.glass_w / 2 + self.case.border_side

    @property
    def top(self) -> float:
        return self.display.glass_h / 2 + self.case.border_top

    @property
    def bottom(self) -> float:
        return -self.display.glass_h / 2 - self.case.border_bottom

    @property
    def center(self) -> Tuple[float, float]:
        """Centre of the outline (the glass is above it: the knob band is taller than the top border)."""
        return ((self.left + self.right) / 2, (self.top + self.bottom) / 2)

    @property
    def depth(self) -> float:
        return self.layers.bezel + self.layers.spacer + self.layers.back

    # ---- stack (z of each layer's front face) ---------------------------------------------
    @property
    def z_spacer(self) -> float:
        return self.layers.bezel

    @property
    def z_back(self) -> float:
        return self.layers.bezel + self.layers.spacer

    @property
    def z_display_back(self) -> float:
        return self.display.thickness

    @property
    def strip_top(self) -> float:
        """Top edge of the knob strip: the glass pocket's bottom edge."""
        return -self.display.glass_h / 2 - self.display.fit

    # ---- hole patterns --------------------------------------------------------------------
    def screw_points(self) -> List[Tuple[float, float]]:
        """Perimeter screws, corners shared, going round the outline."""
        f = self.fasteners
        x0, x1 = self.left + f.inset, self.right - f.inset
        y0, y1 = self.bottom + f.inset, self.top - f.inset
        pts = []
        for i in range(f.count_x):
            x = x0 + (x1 - x0) * i / (f.count_x - 1)
            pts += [(x, y1), (x, y0)]
        for j in range(1, f.count_y - 1):
            y = y0 + (y1 - y0) * j / (f.count_y - 1)
            pts += [(x0, y), (x1, y)]
        return pts

    def bottom_row_screws(self) -> List[Tuple[float, float]]:
        y0 = self.bottom + self.fasteners.inset
        return [p for p in self.screw_points() if abs(p[1] - y0) < 1e-6]

    def encoder_points(self) -> List[Tuple[float, float]]:
        e = self.encoders
        x0 = -e.pitch * (e.count - 1) / 2
        return [(x0 + i * e.pitch, e.y) for i in range(e.count)]

    def display_standoffs(self) -> List[Tuple[float, float]]:
        d = self.display
        return [(sx * d.standoff_pitch_x / 2, sy * d.standoff_pitch_y / 2) for sx in (-1, 1) for sy in (-1, 1)]

    def module_holes(self) -> List[Tuple[float, float]]:
        m = self.module
        return [(m.center_x + sx * m.hole_pitch_x / 2, m.center_y + sy * m.hole_pitch_y / 2)
                for sx in (-1, 1) for sy in (-1, 1)]

    # ---- fasteners -------------------------------------------------------------------------
    @property
    def nut_pocket(self) -> Tuple[float, float]:
        """Depth range of the nut pocket in the bezel."""
        f = self.fasteners
        if f.nut_side == "front":
            return (0.0, f.nut_h + f.nut_recess)
        return (self.layers.bezel - f.nut_h - 0.2, self.layers.bezel)

    @property
    def nut_pocket_depth(self) -> float:
        a, b = self.nut_pocket
        return b - a

    @property
    def screw_tip(self) -> float:
        """Depth of the screw tip: flush with the nut's face towards the front."""
        f = self.fasteners
        return f.nut_recess if f.nut_side == "front" else self.nut_pocket[0]

    @property
    def screw_hole_front(self) -> float:
        """Depth where the screw hole starts in the bezel (0 = through; blind when the nuts hide behind)."""
        return 0.0 if self.fasteners.nut_side == "front" else self.fasteners.front_skin

    @property
    def nut_across_corners(self) -> float:
        return (self.fasteners.nut_af + self.fasteners.nut_fit) / math.cos(math.radians(30))

    @property
    def head_seat_z(self) -> float:
        """Where a screw head rests: the tip ends flush with the nut's outer face."""
        return self.screw_tip + self.fasteners.screw_length

    @property
    def boss_dia(self) -> float:
        """Round pads inside the walls around each screw, so the counterbore never breaks into the cavity."""
        return self.fasteners.head_dia + 2 * self.fasteners.boss_wall

    @property
    def head_floor(self) -> float:
        """Material under the screw head, in the back shell."""
        return self.head_seat_z - self.z_back

    # ---- checks ----------------------------------------------------------------------------
    def problems(self) -> List[str]:
        out = []
        f, l, d, c, e = self.fasteners, self.layers, self.display, self.case, self.encoders
        if f.screw_length not in M3_LENGTHS:
            out.append(f"fasteners.screw_length {f.screw_length} is not a stock ISO 4762 M3 length {M3_LENGTHS}")
        if self.head_floor < f.min_floor:
            out.append(f"only {self.head_floor:.2f} mm under each screw head (min_floor {f.min_floor}): "
                       f"use a longer screw or a thicker back")
        if self.head_seat_z > self.depth - 1.0:
            out.append(f"screw head seat at z={self.head_seat_z:.2f} is outside the back shell: use a shorter screw")
        if f.nut_side not in ("front", "back"):
            out.append('fasteners.nut_side must be "front" or "back"')
        elif f.nut_side == "front" and self.nut_pocket_depth > l.bezel - 0.6:
            out.append(f"nut pocket {self.nut_pocket_depth:.2f} deep leaves under 0.6 mm in a {l.bezel} mm bezel")
        elif f.nut_side == "back" and self.nut_pocket[0] < f.front_skin + 0.4:
            out.append(f"a {l.bezel} mm bezel is too thin to hide the nuts behind a {f.front_skin} mm skin")
        if d.thickness <= l.bezel:
            out.append("display thinner than the bezel: it would not reach the spacer")
        if d.thickness >= l.bezel + l.spacer:
            out.append("display deeper than bezel + spacer")
        if f.boss_wall < 0.8:
            out.append("fasteners.boss_wall under 0.8 mm prints too thin around the counterbores")
        if e.y + e.knob_recess_dia / 2 > self.strip_top:
            out.append("knob recesses reach into the display window")
        for kx, ky in self.encoder_points():
            for sx, sy in self.screw_points():
                gap = math.hypot(kx - sx, ky - sy) - e.knob_recess_dia / 2 - self.nut_across_corners / 2
                if gap < 1.0:
                    out.append(f"knob at x={kx:.1f} is {gap:.2f} mm from the nut pocket at ({sx:.1f}, {sy:.1f})")
        if self.encoder_points()[0][0] - e.knob_recess_dia / 2 < self.left + c.wall:
            out.append("the knob row is wider than the space inside the side walls")
        if f.count_x < 2 or f.count_y < 2:
            out.append("at least 2 screws per edge (the corners)")
        if l.encoder_strip >= l.spacer:
            out.append("encoder strip thicker than the spacer")
        if self.pi.side_port_wall != "right":
            out.append('pi.side_port_wall must be "right": the Pi 5 sits USB / Ethernet to the right as you face '
                       'the screen and USB-C / HDMI up (turned the other way its USB-C would face down)')
        if l.back_skin >= l.back - 1:
            out.append("back skin leaves no room inside the back shell")
        return out


def load(path: Path | str | None = None, **overrides) -> Params:
    """Read params.toml; `overrides` like case__wall=8 replace single values (for tests and variants)."""
    raw = tomllib.loads(Path(path or PARAMS_FILE).read_text())
    for key, value in overrides.items():
        section, name = key.split("__", 1)
        raw.setdefault(section, {})[name] = value
    kw = {}
    for f in fields(Params):
        if f.name not in raw:
            raise ValueError(f"params.toml: missing section [{f.name}]")
        kw[f.name] = _section(globals()[f.type], raw[f.name])
    return Params(**kw)
