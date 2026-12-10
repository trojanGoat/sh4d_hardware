"""Preview images (GPU, offscreen) of the parts and the assembly."""
from __future__ import annotations

import os

os.environ.setdefault("PYOPENGL_PLATFORM", "egl")

from pathlib import Path
from typing import Dict, Iterable, Tuple

import numpy as np

COLORS = {
    "bezel": (0.85, 0.51, 0.17), "encoder_strip": (0.24, 0.48, 0.72), "spacer": (0.42, 0.66, 0.31),
    "back": (0.56, 0.49, 0.76), "cradle": (0.62, 0.62, 0.64), "pi_standoff": (0.88, 0.40, 0.40),
    "display": (0.08, 0.08, 0.10), "pi": (0.10, 0.45, 0.20), "module": (0.15, 0.30, 0.55),
    "encoders": (0.75, 0.75, 0.78), "screws": (0.35, 0.35, 0.38), "nuts": (0.55, 0.55, 0.58),
    "sd_card": (0.85, 0.15, 0.15),
}


def _look(eye, target, up=(0, 1, 0)):
    eye, target, up = (np.array(v, dtype=float) for v in (eye, target, up))
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = r, u, -f, eye
    return m


def render(meshes: Iterable[Tuple[str, "object", Tuple[float, float, float]]], out: Path,
           direction=(-0.55, 0.35, 1.0), size=(1600, 1100), margin=1.08, fit=None):
    """meshes: (colour key, trimesh, offset). direction: from the target towards the camera.
    fit: ((x0, y0, z0), (x1, y1, z1)) to frame that box instead of everything (a close-up)."""
    import pyrender
    import imageio
    import trimesh

    scene = pyrender.Scene(bg_color=[28, 29, 33, 255], ambient_light=[0.28, 0.28, 0.30])
    pts = []
    for key, mesh, off in meshes:
        m = mesh.copy()
        m.apply_translation(off)
        pts.append(m.vertices)
        col = COLORS.get(key, (0.7, 0.7, 0.7))
        mat = pyrender.MetallicRoughnessMaterial(baseColorFactor=[*col, 1.0], metallicFactor=0.05,
                                                 roughnessFactor=0.55)
        scene.add(pyrender.Mesh.from_trimesh(m, material=mat, smooth=False))
    allp = np.vstack(pts)
    lo, hi = (allp.min(0), allp.max(0)) if fit is None else (np.array(fit[0], float), np.array(fit[1], float))
    c = (lo + hi) / 2
    d = np.array(direction, dtype=float)
    d /= np.linalg.norm(d)
    up = (0, 1, 0) if abs(d[1]) < 0.95 else (0, 0, -1)
    pose = _look(c + d * 1000, c, up)
    # fit: project the bounding box corners on the camera axes
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    rel = corners - c
    r_ax, u_ax = pose[:3, 0], pose[:3, 1]
    hw = np.abs(rel @ r_ax).max() * margin
    hh = np.abs(rel @ u_ax).max() * margin
    aspect = size[0] / size[1]
    hw, hh = max(hw, hh * aspect), max(hh, hw / aspect)
    scene.add(pyrender.OrthographicCamera(xmag=hw, ymag=hh, znear=1, zfar=5000), pose=pose)
    scene.add(pyrender.DirectionalLight(intensity=3.2), pose=_look(c + np.array([-200, 300, 250]), c))
    scene.add(pyrender.DirectionalLight(intensity=1.4), pose=_look(c + np.array([250, 80, 150]), c))
    scene.add(pyrender.DirectionalLight(intensity=0.8), pose=_look(c + np.array([0, -200, -250]), c))
    r = pyrender.OffscreenRenderer(*size)
    color, _ = r.render(scene)
    r.delete()
    out.parent.mkdir(parents=True, exist_ok=True)
    imageio.imwrite(out, color)
