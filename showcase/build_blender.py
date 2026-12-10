"""The product showcase in Blender / Cycles: the same scene as build_scene.py (Houdini), from showcase/build/scene.json.

    blender -b -P showcase/build_blender.py                                   # writes showcase/sh4d_case_showcase.blend
    blender -b -P showcase/build_blender.py -- --render frames 1,81,240       # test frames -> render/blender_test/
    blender -b -P showcase/build_blender.py -- --render anim [first]          # all frames -> render/blender/

Run export_meshes.py first (it writes build/). The scene is built in Houdini's own frame (Y up, 1 unit = 100 mm)
under one empty turned 90° about X, so every number here is the same as in build_scene.py.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
RENDER = HERE / "render"
FPS, F_END = 30, 480
S = 0.01                                      # mm -> scene units (100 mm)
RES = (1920, 1080)
SAMPLES = 160

A = -35.0
SPIN = [(1, A, 90), (150, A + 335, 8), (330, A + 353, 8), (F_END, A + 720, 90)]   # frame, ry °, slope °/s
EXPLODE = (150, 192)
ASSEMBLE = (286, 330)

MATS = {   # name: base colour, roughness, metallic, extras (as build_scene.py)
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
    "cyc":            ((0.9, 0.9, 0.91), 0.9, 0, {"specular": 0.1}),
}

# name, kind, position, size (rect w,h | sphere radius), exposure, colour   (as build_scene.py)
LIGHTS = [
    ("key", "rect", (-6.5, 6.0, 7.0), (6.0, 4.0), 4.6, (1.0, 0.97, 0.93)),
    ("top", "rect", (0.5, 9.0, 1.0), (6.0, 6.0), 2.6, (1, 1, 1)),
    ("rim_left", "rect", (-7.0, 2.5, -6.0), (0.8, 6.0), 5.8, (0.9, 0.95, 1.0)),
    ("rim_right", "rect", (7.5, 3.0, -5.0), (0.8, 6.0), 5.4, (0.9, 0.95, 1.0)),
    ("fill", "rect", (6.0, 1.5, 8.0), (5.0, 3.5), 1.2, (1, 1, 1)),
    ("backdrop", "sphere", (0.0, 1.6, -10.5), 1.2, 5.0, (1, 1, 1)),
]
DOME = 0.04
HANDLE = 0.33 * FPS                           # key handle length in frames
GAIN = 1.0                                    # overall light level vs Karma, tuned on test frames


def empty(name, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


def animate(obj, path, index, keys):
    """keys: (frame, value, slope per second). Bezier keys with handles 0.33 s long, as Houdini's accel 0.33."""
    for f, v, _ in keys:
        obj.keyframe_insert(path, index=index, frame=f)
        fc = _fcurve(obj, path, index)
        fc.keyframe_points[-1].co = (f, v)
    fc = _fcurve(obj, path, index)
    pts = sorted(fc.keyframe_points, key=lambda k: k.co[0])
    for i, (k, (f, v, s)) in enumerate(zip(pts, sorted(keys))):
        k.co = (f, v)
        k.interpolation = "BEZIER"
        k.handle_left_type = k.handle_right_type = "FREE"
        sl = s / FPS
        dl = min(HANDLE, (f - pts[i - 1].co[0]) / 2) if i else HANDLE
        dr = min(HANDLE, (pts[i + 1].co[0] - f) / 2) if i + 1 < len(pts) else HANDLE
        k.handle_left = (f - dl, v - sl * dl)
        k.handle_right = (f + dr, v + sl * dr)
    fc.update()


def _fcurve(obj, path, index):
    ad = obj.animation_data
    act = ad.action
    if hasattr(act, "fcurves"):
        fcs = act.fcurves
    else:                                     # layered actions (4.4+)
        fcs = act.layers[0].strips[0].channelbag(ad.action_slot).fcurves
    return next(fc for fc in fcs if fc.data_path == path and fc.array_index == index)


def material(name, spec, tex):
    col, rough, metal, extra = spec
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = float(metal)
    b.inputs["Specular IOR Level"].default_value = 0.5 * extra.get("specular", 1.0)
    if "subsurface" in extra:
        b.inputs["Subsurface Weight"].default_value = extra["subsurface"]
        b.inputs["Subsurface Scale"].default_value = 0.03
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.9, 0.8)
    if "coat" in extra:
        b.inputs["Coat Weight"].default_value = extra["coat"]
        b.inputs["Coat Roughness"].default_value = extra.get("coat_roughness", 0.03)
    if extra.get("emission"):
        img = m.node_tree.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(tex))
        m.node_tree.links.new(img.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = extra["emission"]
    return m


def build(save=True):
    scene_data = json.loads((BUILD / "scene.json").read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, F_END

    hou = empty("houdini_frame")                       # Houdini Y-up -> Blender Z-up
    hou.rotation_euler = (math.radians(90), 0, 0)
    world = empty("world", hou)
    world.scale = (S, S, S)
    turn = empty("turntable", world)
    animate(turn, "rotation_euler", 1, [(f, math.radians(v), math.radians(s)) for f, v, s in SPIN])
    pivot = empty("pivot", turn)
    pivot.location = (0, 0, scene_data["frame"]["depth"] / 2)
    lift = empty("lift", pivot)

    groups = scene_data["groups"]
    maxlag = max(g["lag"] for g in groups.values())
    parents = {"studio": world}
    for name, g in groups.items():
        e = empty(f"grp_{name}", lift)
        if g["z"]:
            z = g["z"]
            e0, e1 = EXPLODE[0] + g["lag"], EXPLODE[1] + g["lag"]
            a0, a1 = ASSEMBLE[0] + (maxlag - g["lag"]), ASSEMBLE[1] + (maxlag - g["lag"])
            animate(e, "location", 2, [(e0, 0, 0), (e1, z, 0), (a0, z, 0), (a1, 0, 0)])
        parents[name] = e

    tex = HERE / scene_data["texture"]
    mats = {n: material(n, s, tex) for n, s in MATS.items()}
    for it in scene_data["items"]:
        if it["group"] not in parents:
            continue
        before = set(bpy.data.objects)
        bpy.ops.wm.obj_import(filepath=str(BUILD / it["obj"]), forward_axis="Y", up_axis="Z")   # no axis change: raw coordinates
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            o.name = it["name"]
            o.parent = parents[it["group"]]
            o.data.materials.clear()
            o.data.materials.append(mats[it["material"]])
            if it["name"] != "display_screen":       # smooth, with sharp edges over 32° (plain mesh data, no node asset)
                o.data.shade_smooth()
                o.data.set_sharp_from_angle(angle=math.radians(32))

    # camera: the same keys as build_scene.py
    fr = scene_data["frame"]
    mid = (fr["bottom"] + fr["top"]) / 2 * S
    cd = bpy.data.cameras.new("cam_anim")
    cd.lens, cd.sensor_width, cd.sensor_fit = 85, 36, "HORIZONTAL"
    cd.clip_start = 0.05
    cam = bpy.data.objects.new("cam_anim", cd)
    sc.collection.objects.link(cam)
    cam.parent = hou
    cam.rotation_mode = "XYZ"
    d_a, d_e, elev = 9.0, 12.0, math.radians(11.0)
    for f, d in ((1, d_a), (112, d_a), (168, d_e), (300, d_e), (352, d_a), (F_END, d_a)):
        cam.location = (0, mid + d * math.sin(elev), d * math.cos(elev))
        cam.rotation_euler = (-elev, 0, 0)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
    sc.camera = cam

    # lights: Karma intensity 1 at exposure e = radiance 2^e; Blender area power = radiance * area * pi
    target = empty("look_at", hou)
    for name, kind, pos, size, exp, col in LIGHTS:
        rad = 2 ** exp * GAIN
        if kind == "rect":
            ld = bpy.data.lights.new(name, "AREA")
            ld.shape = "RECTANGLE"
            ld.size, ld.size_y = size
            ld.energy = rad * size[0] * size[1] * math.pi
        else:
            ld = bpy.data.lights.new(name, "POINT")
            ld.shadow_soft_size = size
            ld.energy = rad * 4 * math.pi ** 2 * size ** 2
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.parent = hou
        lo.location = pos
        c = lo.constraints.new("TRACK_TO")
        c.target, c.track_axis, c.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"
    w = bpy.data.worlds.new("dome")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = DOME * GAIN
    sc.world = w

    # Cycles on the GPU, colour as finish.sh (ACES 2.0 SDR when the OCIO config has it)
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == dev
                sc.cycles.device = "GPU"
                break
        except TypeError:
            continue
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.resolution_percentage = 100
    for view in ("ACES 2.0 - SDR 100 nits (Rec.709)", "AgX"):   # ACES 2.0 when the OCIO config has it
        try:
            sc.view_settings.view_transform = view
            break
        except TypeError:
            continue
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "8"
    sc.frame_set(1)
    if not save:
        return sc
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "sh4d_case_showcase.blend"), relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile()
    return sc


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sc = build()
    print("saved", HERE / "sh4d_case_showcase.blend", "view:", sc.view_settings.view_transform, flush=True)
    if args[:1] == ["--render"]:
        if args[1] == "frames":
            for f in (int(x) for x in args[2].split(",")):
                sc.frame_set(f)
                sc.render.filepath = str(RENDER / "blender_test" / f"f.{f:04d}.png")
                bpy.ops.render.render(write_still=True)
                print("rendered", f, flush=True)
        elif args[1] == "anim":
            sc.frame_start = int(args[2]) if len(args) > 2 else 1
            sc.render.filepath = str(RENDER / "blender" / "f.####")
            sc.render.use_overwrite = False
            bpy.ops.render.render(animation=True)
