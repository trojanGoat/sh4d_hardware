"""Meshes for the product renders: every printed part from the CAD, plus show-quality bought parts.

Writes showcase/build/meshes/*.obj (millimetres, case frame: X right, Y up, Z towards the viewer) and
showcase/build/scene.json: for each mesh its material and its explode group; for each group how far it
travels along Z in the exploded view (the same order as the CAD exploded view). build_scene.py reads it.

    cd case && uv run python ../showcase/export_meshes.py [--pi-step path/to/rpi-5b_no_graphics.step]

The Pi 5 comes from Raspberry Pi Ltd's STEP model (MIT licence, see zcase/pi5.py): download
https://datasheets.raspberrypi.com/rpi5/RaspberryPi5-step.zip and pass the .step inside. Without it the
Pi is drawn from the measured boxes in pi5.py.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "case"))
warnings.filterwarnings("ignore")

from build123d import (Align, Box, Cylinder, Part, Pos, RegularPolygon, Rot, chamfer, extrude,  # noqa: E402
                       import_step, Axis, GeomType)

from zcase import hardware, params, parts, pi5  # noqa: E402

MIN = (Align.CENTER, Align.CENTER, Align.MIN)
OUT = HERE / "build"
MESH = OUT / "meshes"

# explode travel along Z in mm, front (+) to back (-), centred on the spacer so the exploded stack
# stays in frame; "lag" staggers the groups (frames), outermost parts move first
GROUPS = {
    "knobs":   {"z": 135.0, "lag": 0},
    "nuts":    {"z": 112.0, "lag": 2},
    "bezel":   {"z": 90.0, "lag": 4},
    "front":   {"z": 45.0, "lag": 6},    # display, encoder strip and encoders: one plane behind the bezel
    "spacer":  {"z": 0.0, "lag": 8},
    "pi":      {"z": -32.0, "lag": 6},
    "back":    {"z": -66.0, "lag": 4},
    "screws":  {"z": -118.0, "lag": 0},
}


def mesh_of(shape, tol=0.02, ang=0.12) -> trimesh.Trimesh:
    verts, faces = shape.tessellate(tol, ang)
    v = np.array([(p.X, p.Y, p.Z) for p in verts], dtype=float)
    return trimesh.Trimesh(v, np.array(faces, dtype=np.int64), process=True)


class Scene:
    def __init__(self):
        self.items = []
        MESH.mkdir(parents=True, exist_ok=True)

    def add(self, name, shape_or_mesh, material, group, **kw):
        m = shape_or_mesh if isinstance(shape_or_mesh, trimesh.Trimesh) else mesh_of(shape_or_mesh, **kw)
        f = MESH / f"{name}.obj"
        m.export(f)
        self.items.append({"name": name, "obj": f"meshes/{f.name}", "material": material, "group": group})
        print(f"  {name:26s} {material:14s} {group:7s} {len(m.faces):8d} tris")

    def add_screen(self, name, w, h, z, material, group):
        """A quad with UVs for the UI texture."""
        f = MESH / f"{name}.obj"
        x0, x1, y0, y1 = -w / 2, w / 2, -h / 2, h / 2
        f.write_text(f"v {x0} {y0} {z}\nv {x1} {y0} {z}\nv {x1} {y1} {z}\nv {x0} {y1} {z}\n"
                     "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nf 1/1/1 2/2/1 3/3/1 4/4/1\n")
        self.items.append({"name": name, "obj": f"meshes/{f.name}", "material": material, "group": group})

    def save(self, p):
        data = {"frame": getattr(self, "frame", {}), "units": "mm", "groups": GROUPS, "items": self.items,
                "size": [p.width, p.height, p.depth], "texture": "tex/screen_ui.png"}
        (OUT / "scene.json").write_text(json.dumps(data, indent=1))


# ---- show-quality bought parts ---------------------------------------------------------------

def knob(p) -> tuple[Part, Part, Part]:
    """Knurled black aluminium knob, a bright skirt ring at its base and a white pointer line."""
    r, h = hardware.KNOB_DIA / 2, hardware.KNOB_H
    body = Pos(0, 0, 2.2) * Cylinder(r, h - 2.2, align=MIN)
    body = chamfer(body.edges().sort_by(Axis.Z)[-1], 0.8)
    n = 30
    for i in range(n):
        a = 2 * math.pi * i / n
        body -= Pos(r * math.cos(a), r * math.sin(a), 4.0) * Cylinder(0.42, h, align=MIN)
    ring = Cylinder(r + 0.25, 2.2, align=MIN) - Cylinder(r - 1.5, 2.2, align=MIN)
    line = Pos(0, r * 0.45, h - 0.15) * Box(0.7, r * 0.75, 0.3, align=MIN)
    return body, ring, line


def socket_screw(p) -> Part:
    """M3 socket head cap screw, head towards -Z (the back), tip at z = 0."""
    f = p.fasteners
    L = f.screw_length
    shank = Cylinder(1.5, L, align=MIN)
    head = Pos(0, 0, L) * Cylinder(hardware.M3_HEAD_DIA / 2, hardware.M3_HEAD_H, align=MIN)
    head = chamfer(head.edges().sort_by(Axis.Z)[-1], 0.35)
    sock = Pos(0, 0, L + hardware.M3_HEAD_H - 1.7) * extrude(RegularPolygon(2.5 / 2, 6, major_radius=False), 1.8)
    tip = chamfer((shank + head - sock).edges().sort_by(Axis.Z)[0], 0.3)
    return Rot(180, 0, 0) * tip            # head now at -Z


def hex_nut(p) -> Part:
    f = p.fasteners
    hexp = extrude(RegularPolygon(f.nut_af / 2, 6, major_radius=False), f.nut_h)
    ac = f.nut_af / math.cos(math.radians(30))
    rounder = Cylinder(ac / 2 * 0.97, f.nut_h, align=MIN)
    rounder = chamfer(rounder.edges().filter_by(GeomType.CIRCLE), 0.45)
    nut = hexp & rounder
    return nut - Cylinder(1.25, f.nut_h, align=MIN)


def place_all(shape: Part, pts, z) -> list[Part]:
    return [Pos(x, y, z) * shape for x, y in pts]


def union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def cyclorama(floor, x=6000.0, front=4000.0, back=1400.0, r=1200.0, top=5000.0, n=48) -> trimesh.Trimesh:
    """Studio sweep: floor towards the camera, curving up into a wall behind the product (static)."""
    prof = [(front, floor), (-back + r, floor)]
    for i in range(1, n + 1):
        a = math.pi / 2 * i / n
        prof.append((-back + r - r * math.sin(a), floor + r - r * math.cos(a)))
    prof.append((-back, floor + top))
    verts, faces = [], []
    for z, y in prof:
        verts += [(-x / 2, y, z), (x / 2, y, z)]
    for i in range(len(prof) - 1):
        a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
        faces += [(a, b, d), (a, d, c)]
    return trimesh.Trimesh(np.array(verts), np.array(faces), process=False)


# ---- the Pi 5, coloured by part, from Raspberry Pi's model -----------------------------------

def pi_meshes(p, step: Path | None) -> dict[str, trimesh.Trimesh]:
    loc = pi5.placement(p)
    if step is None or not step.exists():
        print("  (no Pi 5 STEP given: measured boxes only)")
        return {"pcb_green": mesh_of(loc * pi5.model_local(p, card=False))}
    print(f"  reading {step.name} (about two minutes)")
    asm = import_step(str(step))
    groups: dict[str, list] = {}
    boxes = {k: v for k, v in pi5.PARTS.items()}

    def where(b):
        c = ((b.min.X + b.max.X) / 2, (b.min.Y + b.max.Y) / 2, (b.min.Z + b.max.Z) / 2)
        for k, (x0, y0, z0, x1, y1, z1) in boxes.items():
            if x0 - 0.3 <= c[0] <= x1 + 0.3 and y0 - 0.3 <= c[1] <= y1 + 0.3 and z0 - 0.3 <= c[2] <= z1 + 0.3:
                return k
        return None

    sols = asm.solids()
    biggest: dict[str, float] = {}
    info = []
    for s in sols:
        b = s.bounding_box()
        k = where(b)
        vol = b.size.X * b.size.Y * b.size.Z
        info.append((s, b, k, vol))
        if k:
            biggest[k] = max(biggest.get(k, 0), vol)
    for s, b, k, vol in info:
        sx, sy, sz = b.size.X, b.size.Y, b.size.Z
        if max(sx, sy, sz) < 0.5:
            continue
        if sx > 80 and sy > 50:
            mat = "pcb_green"
        elif k in ("usb_a_lower", "usb_a_upper", "ethernet"):
            if vol >= biggest[k] * 0.5:
                mat = "steel"
            elif k == "usb_a_upper" and sz > 2:
                mat = "plastic_blue"
            else:
                mat = "plastic_black"
        elif k == "gpio_header":
            mat = "gold" if sx < 1.0 and sy < 1.0 else "plastic_black"
        elif k in ("usb_c_power", "micro_hdmi_0", "micro_hdmi_1", "microsd_socket"):
            mat = "steel"
        elif k == "soc":
            mat = "nickel"
        elif k in ("cam_disp_0", "cam_disp_1", "pcie_fpc"):
            mat = "plastic_cream" if sz > 2 else "plastic_black"
        elif sz < 0.9 and max(sx, sy) < 3.5:
            mat = "passive"
        else:
            mat = "chip"
        groups.setdefault(mat, []).append(s)
    out = {}
    for mat, ss in groups.items():
        ms = [mesh_of(loc * s, tol=0.03, ang=0.3) for s in ss]
        out[mat] = trimesh.util.concatenate(ms)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pi-step", type=Path)
    ap.add_argument("--cradle", action="store_true", help="show the desk stand under the case")
    ap.add_argument("--float-mm", type=float, default=170.0, help="gap under the floating case")
    a = ap.parse_args()
    p = params.load()
    sc = Scene()
    print("printed parts")
    for name, grp in (("bezel", "bezel"), ("encoder_strip", "front"), ("spacer", "spacer"), ("back", "back")):
        sc.add(name, parts.ALL[name](p), "pla", grp)

    print("display")
    d = p.display
    body = Pos(0, 0, -d.thickness) * Box(d.glass_w, d.glass_h, d.thickness - 0.8, align=MIN)
    for x, y in p.display_standoffs():
        body += Pos(x, y, -d.thickness - d.standoff_len) * Cylinder(d.standoff_dia / 2, d.standoff_len, align=MIN)
    sc.add("display_body", body, "display_metal", "front")
    sc.add("display_glass", Pos(0, 0, -0.8) * Box(d.glass_w, d.glass_h, 0.8, align=MIN), "glass_black", "front")
    sc.add_screen("display_screen", 154.08, 85.92, 0.02, "screen", "front")

    print("encoders and knobs")
    e = p.encoders
    z_mount = p.z_spacer + p.layers.encoder_strip
    w, h, dep = hardware.EC11_BODY
    bodies = place_all(Box(w, h, dep, align=MIN), p.encoder_points(), -z_mount - dep)
    sc.add("encoder_bodies", union(bodies), "steel", "front")
    bush = place_all(Cylinder(hardware.EC11_BUSHING / 2 - 0.05, z_mount - e.knob_recess_depth + 0.3, align=MIN),
                     p.encoder_points(), -z_mount)
    sc.add("encoder_bushings", union(bush), "nickel", "front")
    kb, kr, kl = knob(p)
    z0 = -e.knob_recess_depth + 0.3
    sc.add("knob_bodies", union(place_all(kb, p.encoder_points(), z0)), "anodized_black", "knobs")
    sc.add("knob_rings", union(place_all(kr, p.encoder_points(), z0)), "aluminium", "knobs")
    sc.add("knob_lines", union(place_all(kl, p.encoder_points(), z0)), "paint_white", "knobs")

    print("fasteners")
    scr = socket_screw(p)
    sc.add("screws", union(place_all(scr, parts.screws(p), -p.screw_tip)), "black_oxide", "screws")
    nut = hex_nut(p)
    sc.add("nuts", union(place_all(nut, parts.nut_points(p), -p.screw_tip - p.fasteners.nut_h)), "zinc", "nuts")

    print("Pi 5")
    cached = sorted(MESH.glob("pi_*.obj"))
    if cached and a.pi_step is None:
        for f in cached:                                  # meshes from an earlier run with the STEP
            mat = f.stem[3:]
            sc.items.append({"name": f.stem, "obj": f"meshes/{f.name}", "material": mat, "group": "pi"})
        print(f"  {len(cached)} Pi meshes kept from the last run")
    else:
        for mat, m in pi_meshes(p, a.pi_step).items():
            sc.add(f"pi_{mat}", m, mat, "pi")
    sc.add("sd_card", pi5.card(p), "sd_card", "pi")
    sc.add("module_board", hardware.module(p), "pcb_blue", "pi")
    print("studio")
    if a.cradle:
        sc.add("cradle", parts.ALL["cradle"](p), "pla_dark", "cradle")
        floor = p.bottom - p.cradle.base_t
    else:
        floor = p.bottom - a.float_mm                     # the case floats this far above the floor
    sc.add("cyc", cyclorama(floor), "cyc", "studio")
    sc.frame = {"bottom": p.bottom, "top": p.top, "floor": floor, "depth": p.depth,
                "cradle_h": p.cradle.back_wall_h}
    sc.save(p)
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
