"""Renders the drawing sheets' views in Blender Cycles and projects their annotation points.

    blender -b -P showcase/sheets/render.py [-- 3_section_A ...]      # all sheets, or the ones named

For each sheet: the showcase scene (build_blender.build), the product turned to the sheet's angle, cut with an exact
boolean (cut faces get a hatch), a shadow catcher under it, a camera fitted to the sheet's layout box; then a
transparent PNG and <key>.json with every dimension / callout / path point in pixels. Details get their own close-up
render. The composer (compose.py) draws the sheet on top.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build_blender as B  # noqa: E402
import spec as S  # noqa: E402

OUT = HERE.parent / "render" / "sheets"
SAMPLES = int(os.environ.get("SH4D_SAMPLES", 192))
DETAIL_PX = 1400

TINTS = {   # showcase material -> hatch colour of its cut faces
    "pla": (0.86, 0.34, 0.22), "display_metal": (0.32, 0.34, 0.38), "glass_black": (0.10, 0.10, 0.12),
    "screen": (0.10, 0.10, 0.12), "steel": (0.55, 0.57, 0.60), "nickel": (0.62, 0.60, 0.56),
    "anodized_black": (0.20, 0.20, 0.22), "aluminium": (0.70, 0.71, 0.73), "black_oxide": (0.25, 0.25, 0.27),
    "zinc": (0.62, 0.63, 0.66), "pcb_green": (0.12, 0.42, 0.22), "pcb_blue": (0.12, 0.22, 0.55),
    "sd_card": (0.95, 0.62, 0.12),
}


def hatch_material(ref):
    m = bpy.data.materials.new("section_hatch")
    m.use_nodes = True
    nt = m.node_tree
    n, L = nt.nodes, nt.links
    bsdf = n["Principled BSDF"]
    tc = n.new("ShaderNodeTexCoord"); tc.object = ref                       # mm, in the CAD frame
    info = n.new("ShaderNodeObjectInfo")
    tint = n.new("ShaderNodeAttribute"); tint.attribute_type = "OBJECT"; tint.attribute_name = "hatch"
    sgn = n.new("ShaderNodeMath"); sgn.operation = "GREATER_THAN"; sgn.inputs[1].default_value = 0.5
    L.new(info.outputs["Random"], sgn.inputs[0])
    sgn2 = n.new("ShaderNodeMath"); sgn2.operation = "MULTIPLY_ADD"
    sgn2.inputs[1].default_value = 2.0; sgn2.inputs[2].default_value = -1.0
    L.new(sgn.outputs[0], sgn2.inputs[0])
    vec = n.new("ShaderNodeCombineXYZ"); vec.inputs[0].default_value = 1.0; vec.inputs[2].default_value = 1.0
    L.new(sgn2.outputs[0], vec.inputs[1])
    dot = n.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
    L.new(tc.outputs["Object"], dot.inputs[0]); L.new(vec.outputs[0], dot.inputs[1])
    div = n.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.inputs[1].default_value = 1.15
    L.new(dot.outputs["Value"], div.inputs[0])
    fr = n.new("ShaderNodeMath"); fr.operation = "FRACT"; L.new(div.outputs[0], fr.inputs[0])
    line = n.new("ShaderNodeMath"); line.operation = "LESS_THAN"; line.inputs[1].default_value = 0.22
    L.new(fr.outputs[0], line.inputs[0])
    dark = n.new("ShaderNodeMix"); dark.data_type = "RGBA"; dark.inputs["Factor"].default_value = 0.55
    L.new(tint.outputs["Color"], dark.inputs["A"]); dark.inputs["B"].default_value = (0.02, 0.02, 0.025, 1)
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"
    L.new(line.outputs[0], mix.inputs["Factor"])
    L.new(tint.outputs["Color"], mix.inputs["A"]); L.new(dark.outputs["Result"], mix.inputs["B"])
    L.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.75
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    return m


def setup(sheet):
    sc = B.build(save=False)
    for o in bpy.data.objects:
        o.animation_data_clear()
        if o.name.startswith("cyc"):
            o.hide_render = o.hide_viewport = True
    lift, turn = bpy.data.objects["lift"], bpy.data.objects["turntable"]
    turn.rotation_euler = (0, math.radians(sheet["ry"]), 0)
    groups = json.loads((B.BUILD / "scene.json").read_text())["groups"]
    for name, g in groups.items():
        bpy.data.objects[f"grp_{name}"].location = (0, 0, g["z"] * sheet.get("explode", 0.0)
                                                   if sheet["frame"] == "exploded" else 0)
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35   # a little fill: no cyc bounce
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = S.W, S.H
    sc.cycles.samples = SAMPLES
    sc.render.image_settings.color_mode = "RGBA"
    bpy.context.view_layer.update()

    meshes = [o for o in bpy.data.objects if o.type == "MESH" and not o.hide_render]
    for o in meshes:
        mat = o.data.materials[0].name if o.data.materials else "pla"
        o["hatch"] = TINTS.get(mat.split(".")[0], (0.5, 0.5, 0.5))
    if sheet["cut"]:
        axis, value, side = sheet["cut"]
        ref = bpy.data.objects.new("hatch_ref", None); sc.collection.objects.link(ref); ref.parent = lift
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        cutter = bpy.context.active_object
        cutter.name = "cutter"
        cutter.parent = lift
        i = "xyz".index(axis)
        loc = [0.0, 0.0, 0.0]; loc[i] = value + (500 if side == "above" else -500)
        cutter.location = loc
        cutter.scale = (1000, 1000, 1000)
        cutter.data.materials.append(hatch_material(ref))
        cutter.hide_render = True
        cutter.display_type = "WIRE"
        for o in meshes:
            m = o.modifiers.new("section", "BOOLEAN")
            m.operation, m.object = "DIFFERENCE", cutter
            m.solver = "EXACT"
            try:
                m.material_mode = "TRANSFER"
            except (AttributeError, TypeError):
                pass
    bpy.context.view_layer.update()
    return sc, meshes


def world_points(meshes, keep=None, step=5):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in meshes:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        mw = oe.matrix_world
        co = [0.0] * (len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        for i in range(0, len(me.vertices), step):
            p = mw @ Vector(co[3 * i:3 * i + 3])
            if keep is None or keep(p):
                pts.append(p)
        oe.to_mesh_clear()
    return pts


def frame_points(cam, sc, pts):
    uv = [world_to_camera_view(sc, cam, p) for p in pts]
    us, vs = [q.x for q in uv], [q.y for q in uv]
    return min(us), max(us), min(vs), max(vs)


def make_camera(sc, sheet, pts, box):
    """Camera along the sheet's elevation, fitted so `pts` fill `box` (x0, y0, x1, y1; 0..1, y down)."""
    hf = bpy.data.objects["houdini_frame"]
    el = math.radians(sheet["elev"])
    d = (hf.matrix_world.to_3x3() @ Vector((0.0, math.sin(el), math.cos(el)))).normalized()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centre = (lo + hi) / 2
    cd = bpy.data.cameras.new("sheet_cam")
    cd.lens, cd.sensor_width, cd.sensor_fit = sheet.get("lens", 85), 36, "HORIZONTAL"
    cd.clip_start, cd.clip_end = 0.01, 500
    cam = bpy.data.objects.new("sheet_cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    dist = 12.0
    x0, y0, x1, y1 = box
    aspect = sc.render.resolution_y / sc.render.resolution_x
    for _ in range(8):
        cam.location = centre + d * dist
        cam.rotation_euler = (-d).to_track_quat("-Z", "Z").to_euler()
        bpy.context.view_layer.update()
        u0, u1, v0, v1 = frame_points(cam, sc, pts)
        s = max((u1 - u0) / (x1 - x0), (v1 - v0) / (y1 - y0))
        dist *= s
        cam.location = centre + d * dist
        bpy.context.view_layer.update()
        u0, u1, v0, v1 = frame_points(cam, sc, pts)
        cd.shift_x += ((u0 + u1) / 2 - (x0 + x1) / 2)
        cd.shift_y += ((v0 + v1) / 2 - (1 - (y0 + y1) / 2)) * aspect
        bpy.context.view_layer.update()
    return cam


def shadow_floor(sc, pts):
    z = min(p.z for p in pts) - 0.004
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, z))
    fl = bpy.context.active_object
    fl.name = "floor"
    fl.is_shadow_catcher = True
    return fl


def to_px(sc, cam, p):
    q = world_to_camera_view(sc, cam, p)
    return [round(q.x * sc.render.resolution_x, 2), round((1 - q.y) * sc.render.resolution_y, 2)]


def cad(group, p):
    return bpy.data.objects[f"grp_{group}"].matrix_world @ Vector(p)


def project_dims(sc, cam, dims):
    out = []
    for dm in dims:
        p1, p2, off = Vector(dm["p1"]), Vector(dm["p2"]), Vector(dm["off"])
        pts = [p1, p2, p1 + off, p2 + off]
        out.append([to_px(sc, cam, cad(dm["group"], tuple(p))) for p in pts])
    return out


def render_sheet(sheet):
    sc, meshes = setup(sheet)
    pts = world_points(meshes)
    cam = make_camera(sc, sheet, pts, sheet["fit"])
    shadow_floor(sc, pts)
    OUT.mkdir(parents=True, exist_ok=True)
    data = {"image": str(OUT / f"{sheet['key']}.png"), "size": [S.W, S.H]}
    data["dims"] = project_dims(sc, cam, sheet["dims"])
    data["callouts"] = [to_px(sc, cam, cad(c["group"], c["at"])) for c in sheet["callouts"]]
    data["paths"] = [[to_px(sc, cam, cad(pa["group"], p)) for p in pa["pts"]] for pa in sheet.get("paths", [])]
    sc.render.filepath = data["image"]
    bpy.ops.render.render(write_still=True)
    print("rendered", sheet["key"], flush=True)

    data["details"] = {}
    for dt in sheet.get("details", []):
        c = cad(dt["group"], dt["centre"])
        h = dt["half"]
        edge = cad(dt["group"], (dt["centre"][0], dt["centre"][1] + h, dt["centre"][2]))
        main = {"centre": to_px(sc, cam, c), "edge": to_px(sc, cam, edge)}
        r = (edge - c).length
        box = [c + Vector((sx * r, sy * r, sz * r)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        sc.render.resolution_x = sc.render.resolution_y = DETAIL_PX
        dcam = make_camera(sc, sheet, box, (0.12, 0.12, 0.88, 0.88))
        img = str(OUT / f"{sheet['key']}_detail_{dt['key']}.png")
        sc.render.filepath = img
        bpy.ops.render.render(write_still=True)
        main.update(image=img, size=[DETAIL_PX, DETAIL_PX], dims=project_dims(sc, dcam, dt["dims"]))
        data["details"][dt["key"]] = main
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = S.W, S.H
        print("rendered detail", dt["key"], flush=True)
    (OUT / f"{sheet['key']}.json").write_text(json.dumps(data, indent=1))


if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for sheet in S.SHEETS:
        if not want or sheet["key"] in want:
            render_sheet(sheet)
