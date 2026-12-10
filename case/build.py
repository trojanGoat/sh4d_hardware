#!/usr/bin/env python3
"""Build the sh4d rig case from params.toml.

    uv run python build.py                       # everything into out/
    uv run python build.py --set case__wall=8    # try a value without editing the file
    uv run python build.py --only bezel --no-render --no-drawings

Writes out/stl (print-ready, laid flat), out/step (each part + the assembly with the bought parts),
out/drawings (dimensioned sheets, A3 at 1:1, PDF + SVG), out/renders (PNG) and out/REPORT.md.
Exits 1 when a check fails (parameters, solids, collisions).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)

from build123d import Color, Compound, Pos, Rot, export_step, export_stl  # noqa: E402

from zcase import hardware, params, parts  # noqa: E402

HERE = Path(__file__).resolve().parent
CASE_PARTS = ("bezel", "encoder_strip", "spacer", "back")
CLASH_MM3 = 0.5          # overlaps under this are touching faces, not collisions


def print_pose(name: str, solid):
    """Lay a part flat the way it prints best (big flat face on the bed, holes opening downwards)."""
    if name in ("bezel", "encoder_strip", "spacer"):
        solid = Rot(180, 0, 0) * solid                  # front face on the bed
    elif name == "cradle":
        solid = Rot(90, 0, 0) * solid                   # base on the bed
    bb = solid.bounding_box()
    return Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * solid


def collisions(built: dict, hw: dict, keep: dict | None = None) -> list[str]:
    out = []
    names = list(CASE_PARTS)
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    pairs += [(a, h) for a in names for h in hw]
    if "cradle" in built:                                # the case must drop into the cradle's channel
        pairs += [("cradle", a) for a in names]
    keep = keep or {}
    for k in keep:                                       # empty space: no part and no hardware but the Pi
        pairs += [(a, k) for a in names] + [(h, k) for h in hw if h not in ("pi", "sd_card")]
    pool = {**built, **hw, **keep}
    for a, b in pairs:
        if a not in pool or b not in pool:              # only the parts that were built
            continue
        A, B = pool[a], pool[b]
        try:
            v = (A & B).volume
        except Exception as e:                           # pragma: no cover
            out.append(f"{a} / {b}: could not check ({e})")
            continue
        if v > CLASH_MM3:
            out.append(f"{a} / {b}: {v:.1f} mm³ overlap")
    return out


def params_digest() -> str:
    return hashlib.sha1(params.PARAMS_FILE.read_bytes()).hexdigest()[:8]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", default=[], metavar="SECTION__KEY=VALUE")
    ap.add_argument("--only", nargs="*", help="parts to build (default all)")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--no-drawings", action="store_true")
    ap.add_argument("--no-collisions", action="store_true")
    a = ap.parse_args(argv)

    over = {}
    for s in a.set:
        k, v = s.split("=", 1)
        try:
            over[k] = eval(v, {}, {})                    # numbers, lists, True/False, "strings"
        except Exception:
            over[k] = v
    p = params.load(**over)
    failures = [f"parameter: {m}" for m in p.problems()]
    for m in failures:
        print("!!", m)

    names = a.only or list(parts.ALL)
    built, t0 = {}, time.time()
    for n in names:
        t = time.time()
        s = parts.ALL[n](p)
        s.label = n
        built[n] = s
        ok = s.is_valid and len(s.solids()) == 1
        if not ok:
            failures.append(f"{n}: not one valid solid ({len(s.solids())} solids, valid={s.is_valid})")
        print(f"  {n:14s} {s.volume / 1000:7.1f} cm³  {'ok' if ok else 'BAD'}  {time.time() - t:4.1f}s")

    hw = hardware.all_hardware(p)
    clashes = []
    if not a.no_collisions and all(n in built for n in CASE_PARTS):
        clashes = collisions(built, hw, hardware.keepouts(p))
        for c in clashes:
            print("!! collision:", c)
        failures += [f"collision: {c}" for c in clashes]

    out = a.out
    for d in ("stl", "step", "renders", "drawings"):
        (out / d).mkdir(parents=True, exist_ok=True)
    for n, s in built.items():
        export_step(s, out / "step" / f"{n}.step")
        export_stl(print_pose(n, s), out / "stl" / f"{n}.stl", tolerance=0.01, angular_tolerance=0.1)
    if all(n in built for n in CASE_PARTS):
        kids = []
        for n in CASE_PARTS + ("cradle",):
            if n in built:
                c = built[n].moved(Pos(0, 0, 0))
                c.label, c.color = n, Color(*__import__("zcase.render", fromlist=["COLORS"]).COLORS[n])
                kids.append(c)
        for n, s in hw.items():
            s.label = f"ref_{n}"
            kids.append(s)
        export_step(Compound(children=kids, label="sh4d_case_assembly"), out / "step" / "case_assembly.step")

    if not a.no_render:
        _renders(p, built, hw, out / "renders")
    if not a.no_drawings and all(n in built for n in parts.ALL):
        from zcase import drawings
        drawings.make_all(p, built, hw, out / "drawings", digest=params_digest())
    _report(p, built, clashes, failures, out / "REPORT.md")
    print(f"built in {time.time() - t0:.0f}s -> {out}")
    if failures:
        print(f"{len(failures)} check(s) failed")
        return 1
    return 0


def _mesh(solid):
    import tempfile

    import trimesh
    with tempfile.NamedTemporaryFile(suffix=".stl") as f:
        export_stl(solid, f.name, tolerance=0.03, angular_tolerance=0.2)
        return trimesh.load(f.name)


def _renders(p, built, hw, out: Path):
    from zcase.render import render
    m = {n: _mesh(s) for n, s in built.items()}
    h = {n: _mesh(s) for n, s in hw.items()}
    case = [n for n in CASE_PARTS if n in m]
    if len(case) == 4:
        render([(n, m[n], (0, 0, 0)) for n in case] + [(k, h[k], (0, 0, 0)) for k in ("display", "encoders")],
               out / "assembly_front.png", direction=(-0.5, 0.3, 1.0))
        render([(n, m[n], (0, 0, 0)) for n in case], out / "assembly_back.png", direction=(0.6, 0.35, -1.0))
        # the microSD card (red) seen through its access hole in the back
        render([(n, m[n], (0, 0, 0)) for n in case] + [(k, h[k], (0, 0, 0)) for k in ("display", "pi", "sd_card", "module")],
               out / "sd_access.png", direction=(0.25, 0.2, -1.0))
        hole = parts.sd_hole(p)
        if hole:                                         # close-up, straight in: the card's end at the hole edge
            hx0, hx1, hy0, hy1 = hole
            render([(n, m[n], (0, 0, 0)) for n in case] + [(k, h[k], (0, 0, 0)) for k in ("display", "pi", "sd_card", "module")],
                   out / "sd_access_closeup.png", direction=(0.12, 0.1, -1.0), size=(1200, 900),
                   fit=((hx0 - 14, hy0 - 12, -p.depth), (hx1 + 14, hy1 + 12, -p.depth)))
        gap = 45
        # exploded along Z, in the order it goes together: nuts in front of their slots in the bezel; the
        # display and the encoder strip (with the encoders, knobs out the front) side by side on one plane
        # behind it; the spacer; the Pi and knob module; the back shell; the screws behind it, pointing in
        offs = {"bezel": 0, "encoder_strip": -gap, "spacer": -2 * gap, "back": -3.4 * gap}
        hw_offs = {"nuts": 0.6 * gap if p.fasteners.nut_side == "front" else 0, "display": -gap,
                   "encoders": -gap, "pi": -2.7 * gap, "sd_card": -2.7 * gap, "module": -2.7 * gap, "screws": -4.6 * gap}
        scene = [(n, m[n], (0, 0, offs[n])) for n in case] + [(k, h[k], (0, 0, o)) for k, o in hw_offs.items()]
        render(scene, out / "exploded.png", direction=(-1.0, 0.45, 0.55), size=(1800, 1100))
        render(scene, out / "exploded_back.png", direction=(-1.0, 0.45, -0.55), size=(1800, 1100))
        if "cradle" in m:
            render([(n, m[n], (0, 0, 0)) for n in case] + [("cradle", m["cradle"], (0, 0, 0)),
                                                         ("display", h["display"], (0, 0, 0)),
                                                         ("encoders", h["encoders"], (0, 0, 0))],
                   out / "on_cradle.png", direction=(-0.7, 0.25, 1.0))
    views = {"bezel": (-0.35, 0.3, 1), "encoder_strip": (-0.3, 0.6, 1), "spacer": (0.45, 0.5, -1),
             "back": (-0.45, 0.5, 1), "cradle": (-0.8, 0.5, 0.7), "pi_standoff": (-0.5, 0.6, 1)}
    for n, s in m.items():
        render([(n, s, (0, 0, 0))], out / f"part_{n}.png", direction=views.get(n, (-0.5, 0.4, 1)), size=(1400, 1000))
        if n == "spacer":
            render([(n, s, (0, 0, 0))], out / "part_spacer_front.png", direction=(-0.4, 0.45, 1), size=(1400, 1000))
        if n == "back":
            render([(n, s, (0, 0, 0))], out / "part_back_outside.png", direction=(0.5, 0.4, -1), size=(1400, 1000))


def _report(p, built, clashes, failures, path: Path):
    f = p.fasteners
    sk = parts.skipped_screws(p)
    lines = [
        "# Case build report", "",
        f"Built {dt.datetime.now():%Y-%m-%d %H:%M} from params.toml ({params_digest()}).", "",
        "## Size", "",
        f"- Outline {p.width:g} × {p.height:g} mm, depth {p.depth:g} mm "
        f"(bezel {p.layers.bezel:g} + spacer {p.layers.spacer:g} + back {p.layers.back:g})",
        f"- Display window {p.display.glass_w + 2 * p.display.fit:g} × {p.display.glass_h + 2 * p.display.fit:g} mm",
        f"- Knobs: {p.encoders.count} at {p.encoders.pitch:g} mm pitch, {abs(p.encoders.y) - p.display.glass_h / 2:g} mm "
        f"under the glass", "",
        "## Parts", "", "| Part | Volume | Print |", "|---|---|---|",
    ]
    how = {"bezel": "front face down", "encoder_strip": "flat", "spacer": "front face down",
           "back": "back face down", "pi_standoff": f"upright, print {p.print.standoffs}", "cradle": "base down"}
    for n, s in built.items():
        lines.append(f"| {n} | {s.volume / 1000:.1f} cm³ | {how.get(n, '')} |")
    lines += ["", "## Bought parts", "",
              f"- {len(parts.screws(p))} × M3 × {f.screw_length:g} socket head cap screw (ISO 4762), from the back",
              f"- {len(parts.nut_points(p))} × M3 hex nut ({f.nut_af:g} AF × {f.nut_h:g}, ISO 4032), in the bezel's pockets",
              f"- {p.encoders.count} × EC11 rotary encoder with push switch, M7 bushing, + knobs ≤ {p.encoders.knob_recess_dia - 0.6:.1f} mm",
              f"- {p.print.standoffs} × M2.5 screws for the Pi through the {p.pi.standoff_len:g} mm printed standoffs",
              "- 4 × M2 self-tapping screws for the knob-module board", "",
              "## Fastener geometry", "",
              f"- Nut pocket {p.nut_across_corners:.2f} mm across corners × {p.nut_pocket_depth:.2f} deep, "
              + ("opening in the front face" if f.nut_side == "front" else
                 f"in the bezel's back face (nuts trapped by the spacer, {f.front_skin:g} mm of bezel hides the screw tips)"),
              f"- Screw head seat {p.head_seat_z:.2f} mm behind the front face: {p.head_floor:.2f} mm of shell under "
              f"the head, counterbore Ø{f.head_dia:g} in Ø{p.boss_dia:g} bosses",
              f"- Screws left out where a port window crosses the screw line: "
              f"{', '.join(f'({x:.1f}, {y:.1f})' for x, y in sk) or 'none'}", "",
              "## Checks", ""]
    lines += [f"- FAIL {m}" for m in failures] or ["- All parameter checks pass, every part is one valid solid, "
                                                   "and nothing collides (printed parts with each other and with "
                                                   "the display, Pi, knob module, encoders, screws and nuts)."]
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    sys.exit(main())
