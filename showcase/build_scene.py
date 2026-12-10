"""Builds the product showcase in Houdini Solaris / Karma from showcase/build/scene.json.

    hython showcase/build_scene.py            # writes showcase/sh4d_case_showcase.hipnc
    hython showcase/build_scene.py --render stills|anim|frames 1,60,240

/obj holds the animated objects (turntable, lift off the cradle, staggered explode along the case's Z,
then back together); /stage imports them, adds MaterialX shaders, a studio light rig and Karma XPU.
Units: 1 Houdini unit = 100 mm (the meshes are in mm under a 0.01 scale).
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import hou

HERE = Path(os.path.abspath(__file__)).parent      # not resolved: $HIP is the path you ran it from
BUILD = HERE / "build"
RENDER = HERE / "render"
FPS, F_END = 30, 480
S = 0.01                                     # mm -> Houdini units

# ---- timeline (frames) ---------------------------------------------------------------------
A = -35.0                                    # 3/4 view: front face turned to show the right side
SPIN = [(1, A, 90), (150, A + 335, 8), (330, A + 353, 8), (F_END, A + 720, 90)]   # frame, ry, slope °/s
LIFT = 0.0                                   # mm up before exploding (55 with the cradle; 0 when floating)
LIFT_KEYS = [(108, 0), (146, LIFT), (336, LIFT), (366, 0)]
EXPLODE = (150, 192)                         # start, end (+ each group's lag)
ASSEMBLE = (286, 330)                        # start, end (- each group's lag)


def key(parm, frame, value, slope=0.0):
    k = hou.Keyframe()
    k.setFrame(frame)
    k.setValue(value)
    k.setSlope(slope)
    k.setAccel(0.33 * FPS / 30)
    k.setExpression("bezier()", hou.exprLanguage.Hscript)
    parm.setKeyframe(k)


def obj_net(scene):
    obj = hou.node("/obj")
    for n in obj.children():
        n.destroy()
    world = obj.createNode("null", "world")
    world.parm("scale").set(S)
    cyc = obj.createNode("geo", "studio")
    cyc.setFirstInput(world)
    turn = obj.createNode("null", "turntable")
    turn.setFirstInput(world)
    for f, v, sl in SPIN:
        key(turn.parm("ry"), f, v, sl)
    pivot = obj.createNode("null", "pivot")            # rotate about the case's middle
    pivot.setFirstInput(turn)
    pivot.parm("tz").set(scene["frame"]["depth"] / 2)
    cradle = obj.createNode("geo", "cradle")
    cradle.setFirstInput(pivot)
    lift = obj.createNode("null", "lift")
    lift.setFirstInput(pivot)
    for f, v in LIFT_KEYS:
        key(lift.parm("ty"), f, v)

    groups = scene["groups"]
    maxlag = max(g["lag"] for g in groups.values())
    geos = {"studio": cyc}
    if any(it["group"] == "cradle" for it in scene["items"]):
        geos["cradle"] = cradle
    else:
        cradle.destroy()
    for name, g in groups.items():
        n = obj.createNode("geo", f"grp_{name}")
        n.setFirstInput(lift)
        z = g["z"]
        if z:
            e0, e1 = EXPLODE[0] + g["lag"], EXPLODE[1] + g["lag"]
            a0, a1 = ASSEMBLE[0] + (maxlag - g["lag"]), ASSEMBLE[1] + (maxlag - g["lag"])
            for f, v in ((e0, 0), (e1, z), (a0, z), (a1, 0)):
                key(n.parm("tz"), f, v)
        geos[name] = n

    for g in geos.values():
        for c in g.children():
            c.destroy()
    merges = {}
    for it in scene["items"]:
        geo = geos[it["group"]]
        f = geo.createNode("file", it["name"])
        f.parm("file").set("$HIP/build/" + it["obj"])           # relative: the .hipnc travels with the repo
        nm = geo.createNode("normal", f"{it['name']}_N")
        nm.setFirstInput(f)
        nm.parm("cuspangle").set(32)
        pa = geo.createNode("attribwrangle", f"{it['name']}_path")
        pa.setFirstInput(nm)
        pa.parm("class").set(1)                        # primitives
        pa.parm("snippet").set(f's@path = "{it["name"]}";')
        merges.setdefault(geo.path(), []).append(pa)
    for gp, ins in merges.items():
        geo = hou.node(gp)
        m = geo.createNode("merge", "all")
        for i, n in enumerate(ins):
            m.setInput(i, n)
        out = geo.createNode("output", "OUT")
        out.setFirstInput(m)
        out.setDisplayFlag(True)
        out.setRenderFlag(True)
        geo.layoutChildren()
    return turn


# ---- cameras -------------------------------------------------------------------------------

def place_cam(cam, frame, dist, target, elev):
    e = math.radians(elev)
    pos = (target[0], target[1] + dist * math.sin(e), target[2] + dist * math.cos(e))
    for i, ax in enumerate("xyz"):
        key(cam.parm("t" + ax), frame, pos[i])
    key(cam.parm("rx"), frame, -elev)
    key(cam.parm("focus"), frame, dist)                   # sharp on the product


def cameras(scene):
    obj = hou.node("/obj")
    fr = scene["frame"]
    floor, top = fr["floor"] * S, fr["top"] * S
    cam = obj.createNode("cam", "cam_anim")
    for c in (cam,):
        c.parm("focal").set(85)
        c.parm("aperture").set(36)
        c.parm("near").set(0.05)
        c.parm("fstop").set(16)
        c.parm("resx").set(1280)
        c.parm("resy").set(720)
    mid = (fr["bottom"] + fr["top"]) / 2 * S                     # the case's own middle: it floats
    t_a = (0, mid, 0)
    t_e = (0, mid + LIFT * S * 0.6, 0)
    d_a, d_e = 9.0, 12.0
    for f, d, t in ((1, d_a, t_a), (112, d_a, t_a), (168, d_e, t_e), (300, d_e, t_e), (352, d_a, t_a),
                    (F_END, d_a, t_a)):
        place_cam(cam, f, d, t, 11.0)
    return cam


# ---- stage: import, shaders, lights, render ------------------------------------------------

MATS = {
    # name: base colour, roughness, metalness, extras
    "pla":            ((0.58, 0.59, 0.60), 0.52, 0, {"specular": 0.45, "subsurface": 0.12}),
    "pla_dark":       ((0.045, 0.047, 0.05), 0.48, 0, {"specular": 0.5}),
    "display_metal":  ((0.30, 0.31, 0.33), 0.42, 1, {}),
    "glass_black":    ((0.004, 0.004, 0.005), 0.03, 0, {"specular": 1.0}),
    "screen":         ((0.0, 0.0, 0.0), 0.03, 0, {"coat": 1.0, "coat_roughness": 0.02, "emission": 1.0}),
    "steel":          ((0.72, 0.72, 0.74), 0.28, 1, {}),
    "nickel":         ((0.80, 0.78, 0.74), 0.22, 1, {}),
    "anodized_black": ((0.035, 0.035, 0.04), 0.30, 1, {}),
    "aluminium":      ((0.92, 0.92, 0.93), 0.14, 1, {}),
    "paint_white":    ((0.85, 0.85, 0.85), 0.5, 0, {}),
    "black_oxide":    ((0.07, 0.07, 0.075), 0.34, 1, {}),
    "zinc":           ((0.80, 0.81, 0.83), 0.24, 1, {}),
    "pcb_green":      ((0.02, 0.17, 0.07), 0.3, 0, {"coat": 0.6, "coat_roughness": 0.15}),
    "pcb_blue":       ((0.02, 0.06, 0.20), 0.3, 0, {"coat": 0.6, "coat_roughness": 0.15}),
    "chip":           ((0.025, 0.025, 0.028), 0.4, 0, {}),
    "passive":        ((0.30, 0.26, 0.20), 0.4, 0, {}),
    "plastic_black":  ((0.02, 0.02, 0.022), 0.45, 0, {}),
    "plastic_cream":  ((0.72, 0.67, 0.58), 0.5, 0, {}),
    "plastic_blue":   ((0.02, 0.12, 0.5), 0.4, 0, {}),
    "gold":           ((1.0, 0.77, 0.34), 0.2, 1, {}),
    "sd_card":        ((0.07, 0.07, 0.08), 0.4, 0, {}),
    "cyc":            ((0.9, 0.9, 0.91), 0.9, 0, {"specular": 0.1}),         # white sweep
}


def setp(node, name, value):
    p = node.parmTuple(name)
    if p is None:
        raise KeyError(f"{node.type().name()} has no parm {name}")
    p.set(value if isinstance(value, (tuple, list)) else (value,))


def materials(stage, prev, tex):
    lib = stage.createNode("materiallibrary", "shaders")
    lib.setFirstInput(prev)
    lib.parm("matpathprefix").set("/materials/")
    for name, (col, rough, metal, extra) in MATS.items():
        s = lib.createNode("mtlxstandard_surface", name)
        setp(s, "base_color", col)
        setp(s, "specular_roughness", rough)
        setp(s, "metalness", float(metal))
        for k, v in extra.items():
            setp(s, k, v)
        if name.startswith("pla"):
            setp(s, "subsurface_color", col)
            setp(s, "subsurface_scale", 0.03)
        if name == "screen":
            img = lib.createNode("mtlximage", "screen_ui")
            img.parm("signature").set("color3")
            img.parm("file").set(str(tex))
            s.setNamedInput("emission_color", img, 0)
    lib.layoutChildren()
    return lib


def light(stage, prev, name, kind, pos, size, exposure, look=(0, 0, 0), color=(1, 1, 1)):
    lt = stage.createNode("light::2.0", name)
    lt.setFirstInput(prev)
    lt.parm("primpath").set(f"/lights/{name}")
    lt.parm("lighttype").set(kind)                       # 4 rect, 5 sphere
    lt.parmTuple("t").set(pos)
    lt.parm("lookatenable").set(1)
    lt.parmTuple("lookatposition").set(look)
    lt.parm("xn__inputsexposure_vya").set(exposure)
    lt.parm("xn__inputscolor_ztar").set(color[0])
    lt.parm("xn__inputscolor_ztag").set(color[1])
    lt.parm("xn__inputscolor_ztab").set(color[2])
    if kind == 4:
        lt.parm("xn__inputswidth_zta").set(size[0])
        lt.parm("xn__inputsheight_mva").set(size[1])
    return lt


def stage_net(scene):
    stage = hou.node("/stage")
    for n in stage.children():
        n.destroy()
    si = stage.createNode("sceneimport::2.0", "product")
    si.parm("objects").set("/obj/*")
    lib = materials(stage, si, "$HIP/" + scene["texture"])
    am = stage.createNode("assignmaterial", "assign")
    am.setFirstInput(lib)
    items = scene["items"]
    am.parm("nummaterials").set(len(items))
    for i, it in enumerate(items, 1):
        am.parm(f"primpattern{i}").set(f"/world/**/{it['name']}")
        am.parm(f"matspecpath{i}").set(f"/materials/{it['material']}")
    # light rig: a big soft key high front-left, a soft top, two rim strips behind, a faint dome
    key_ = light(stage, am, "key", 4, (-6.5, 6.0, 7.0), (6.0, 4.0), 4.6, color=(1.0, 0.97, 0.93))
    top = light(stage, key_, "top", 4, (0.5, 9.0, 1.0), (6.0, 6.0), 2.6)
    rim_l = light(stage, top, "rim_left", 4, (-7.0, 2.5, -6.0), (0.8, 6.0), 5.8, color=(0.9, 0.95, 1.0))
    rim_r = light(stage, rim_l, "rim_right", 4, (7.5, 3.0, -5.0), (0.8, 6.0), 5.4, color=(0.9, 0.95, 1.0))
    fill = light(stage, rim_r, "fill", 4, (6.0, 1.5, 8.0), (5.0, 3.5), 1.2)
    # a soft pool of light on the sweep behind the product, so it stands out from the background
    # (a sphere light: a rect light's plane would draw a hard line where it cuts the sweep)
    fill = light(stage, fill, "backdrop", 5, (0.0, 1.6, -10.5), None, 5.0, color=(1.0, 1.0, 1.0))
    fill.parm("xn__inputsradius_m8a").set(1.2) if fill.parm("xn__inputsradius_m8a") else None
    dome = stage.createNode("domelight::3.0", "ambient")
    dome.setFirstInput(fill)
    dome.parm("xn__inputsintensity_i0a").set(0.04)
    ks = stage.createNode("karmarenderproperties", "karma_settings")
    ks.setFirstInput(dome)
    ks.parm("engine").set("xpu")
    ks.parm("pathtracedsamples").set(128)
    ks.parm("denoiser").set("optix")
    rop = stage.createNode("usdrender_rop", "render")
    rop.setFirstInput(ks)
    rop.parm("renderer").set("BRAY_HdKarmaXPU")
    rop.setDisplayFlag(True) if hasattr(rop, "setDisplayFlag") else None
    ks.setDisplayFlag(True)
    stage.layoutChildren()
    return si, ks, rop


def cam_prim(stage_node):
    st = stage_node.stage()
    for prim in st.Traverse():
        if prim.GetTypeName() == "Camera" and prim.GetName() == "cam_anim":
            return str(prim.GetPath())
    raise RuntimeError("camera not found in the stage")


def build():
    scene = json.loads((BUILD / "scene.json").read_text())
    hou.hipFile.clear(suppress_save_prompt=True)
    hou.hipFile.setName(str(HERE / "sh4d_case_showcase.hipnc"))   # so $HIP is this folder
    hou.setFps(FPS)
    hou.playbar.setFrameRange(1, F_END)
    hou.setFrame(1)
    obj_net(scene)
    cameras(scene)
    si, ks, rop = stage_net(scene)
    ks.parm("camera").set(cam_prim(ks))
    hou.hipFile.save(str(HERE / "sh4d_case_showcase.hipnc"))
    return ks, rop


def render(rop, ks, frames, out):
    (RENDER / "test").mkdir(parents=True, exist_ok=True)
    ks.parm("picture").set(out)
    for f in frames:
        rop.parm("trange").set(1)
        rop.parmTuple("f").deleteAllKeyframes()
        rop.parmTuple("f").set((f, f, 1))
        rop.render(verbose=False)
        print("rendered", f, flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    ks, rop = build()
    print("saved", HERE / "sh4d_case_showcase.hipnc")
    if args[:1] == ["--render"]:
        what = args[1]
        if what == "frames":
            render(rop, ks, [int(x) for x in args[2].split(",")], "$HIP/render/test/f.$F4.exr")
        elif what == "anim":
            ks.parm("picture").set("$HIP/render/anim/f.$F4.exr")
            (RENDER / "anim").mkdir(parents=True, exist_ok=True)
            first = int(args[2]) if len(args) > 2 else 1
            rop.parm("trange").set(1)
            rop.parmTuple("f").deleteAllKeyframes()
            rop.parmTuple("f").set((first, F_END, 1))
            rop.render(verbose=False)
