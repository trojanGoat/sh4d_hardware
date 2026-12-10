"""Dimensioned section views of the case, made in FreeCAD (run inside the FreeCAD GUI, 1.0 or newer).

    freecad case/freecad/sections.py            # opens a window and works through the views
    SH4D_STEP=/path/case_assembly.step SH4D_GRABS=/path/out freecad case/freecad/sections.py

It loads case/out/step/case_assembly.step, cuts each section with a half-space, paints the cut faces, adds Draft
dimensions on the cut plane, and saves each view as a PNG (2400x1500, white). The window stays open afterwards so
you can turn the model around. Coordinates: the CAD's front view (X right, Y up, Z out of the front face) turned so
FreeCAD's Front view looks at the case's front: FreeCAD X = right, Y = depth (front face 0, back 37), Z = up.
"""
import os
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Import
import Part
import Draft
from PySide import QtCore

HERE = Path(__file__).resolve().parent
STEP = Path(os.environ.get("SH4D_STEP", HERE.parent / "out" / "step" / "case_assembly.step"))
GRABS = Path(os.environ.get("SH4D_GRABS", HERE.parent / "out" / "sections"))
SIZE = (2400, 1500)
FONT = 10.0
PAUSE_MS = int(os.environ.get("SH4D_PAUSE_MS", 5000))

COLOURS = {                   # label prefix: body colour
    "bezel": (0.82, 0.83, 0.85), "encoder_strip": (0.70, 0.73, 0.77), "spacer": (0.66, 0.70, 0.76),
    "back": (0.80, 0.78, 0.74), "ref_display": (0.16, 0.17, 0.19), "ref_pi": (0.10, 0.45, 0.22),
    "ref_sd_card": (0.98, 0.55, 0.10), "ref_module": (0.12, 0.25, 0.60), "ref_encoders": (0.22, 0.22, 0.24),
    "ref_screws": (0.15, 0.15, 0.16), "ref_nuts": (0.78, 0.79, 0.81),
}
PRINTED = ("bezel", "encoder_strip", "spacer", "back")
CUT_PRINTED = (0.86, 0.33, 0.25)          # cut faces of printed parts
INK = (0.12, 0.13, 0.15)
BIG = 1000.0


def to_fc(shape):
    """CAD frame (Y up, Z out of the front) -> FreeCAD (Z up, Y into the case)."""
    s = shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), 90)
    return s


def load_parts():
    src = App.newDocument("step_src")
    Import.insert(str(STEP), src.Name)
    parts = []
    for o in src.Objects:
        if o.TypeId != "Part::Feature" or o.Label.startswith("cradle"):
            continue
        kind = next((k for k in COLOURS if o.Label.startswith(k)), None)
        if kind:
            parts.append((o.Label, kind, to_fc(Part.getShape(o, "", transform=True))))
    App.closeDocument(src.Name)
    return parts


def half_space(axis, value, keep_below):
    lo = [-BIG, -BIG, -BIG]
    size = [2 * BIG] * 3
    i = "xyz".index(axis)
    lo[i] = value - 2 * BIG if keep_below else value
    size[i] = 2 * BIG
    return Part.makeBox(*size, App.Vector(*lo))


def on_plane(face, axis, value):
    bb = face.BoundBox
    i = "xyz".index(axis)
    lo, hi = (bb.XMin, bb.XMax) if i == 0 else (bb.YMin, bb.YMax) if i == 1 else (bb.ZMin, bb.ZMax)
    return abs(lo - value) < 1e-3 and abs(hi - value) < 1e-3


def darker(c, k=0.55):
    return tuple(v * k for v in c)


class Views:
    def __init__(self):
        self.parts = load_parts()
        self.doc = App.newDocument("sh4d_case_sections")
        App.setActiveDocument(self.doc.Name)
        Gui.activeDocument().activeView()
        self.objs = []
        GRABS.mkdir(parents=True, exist_ok=True)
        self.view = Gui.ActiveDocument.ActiveView
        self.view.setCameraType("Orthographic")
        from draftutils import gui_utils                 # Draft asks for the focused 3D view: give it ours
        gui_utils.get3DView = lambda: self.view
        self.steps = [self.overview, self.section_a, self.section_b, self.section_c, self.closeup_screw]
        self.saved = []
        self.font = FONT
        self.normal = (0, 0, 1)

    # ---- scene ------------------------------------------------------------------------------
    def clear(self):
        for o in list(self.doc.Objects):
            self.doc.removeObject(o.Name)
        self.doc.recompute()

    def show(self, cut=None):
        """cut: (axis, value, keep_below) or None."""
        for label, kind, shape in self.parts:
            s = shape
            if cut:
                s = shape.common(half_space(*cut))
                if s.isNull() or s.Volume < 1e-6:
                    continue
            o = self.doc.addObject("Part::Feature", label)
            o.Shape = s
            vo = o.ViewObject
            body = COLOURS[kind]
            vo.LineColor = darker(body, 0.45)
            vo.LineWidth = 1.0
            if cut:
                capped = CUT_PRINTED if kind in PRINTED else darker(body, 0.7)
                vo.DiffuseColor = [capped if on_plane(f, cut[0], cut[1]) else body for f in s.Faces]
            else:
                vo.ShapeColor = body
        self.doc.recompute()

    def dim(self, p1, p2, at, decimals=1, normal=None):
        """A Draft dimension; `normal` (default self.normal) is the plane its text lies in, facing the camera."""
        d = Draft.make_linear_dimension(App.Vector(*p1), App.Vector(*p2), App.Vector(*at))
        d.Normal = App.Vector(*(normal or self.normal))
        vo = d.ViewObject
        for k, v in (("FontSize", self.font), ("ArrowSizeStart", self.font * 0.17), ("ArrowSizeEnd", self.font * 0.17),
                     ("ArrowTypeStart", "Arrow"), ("ArrowTypeEnd", "Arrow"), ("LineWidth", 1.6), ("LineColor", INK), ("TextColor", INK),
                     ("Decimals", decimals), ("ShowUnit", False), ("ExtOvershoot", 1.5), ("DimOvershoot", 0.0),
                     ("TextSpacing", self.font * 0.25)):
            try:
                setattr(vo, k, v)
            except Exception:
                pass                                      # property names differ between FreeCAD versions
        return d

    def label(self, text, at, normal):
        t = Draft.make_text([text], App.Vector(*at))
        try:
            t.ViewObject.FontSize = 4.2
            t.ViewObject.TextColor = INK
            t.ViewObject.Justification = "Left"
        except Exception:
            pass
        return t

    def look(self, towards_camera, up=(0, 0, 1)):
        d = -App.Vector(*towards_camera).normalize()            # view direction
        u = App.Vector(*up)
        r = d.cross(u).normalize()
        u = r.cross(d).normalize()
        m = App.Matrix(r.x, u.x, -d.x, 0, r.y, u.y, -d.y, 0, r.z, u.z, -d.z, 0, 0, 0, 0, 1)
        self.view.setCameraOrientation(App.Rotation(m))
        self.view.fitAll()

    def fit(self, labels, scale):
        """Fit the camera to the parts whose label starts with one of `labels`, then show `scale` times that."""
        shown = [o for o in self.doc.Objects if o.ViewObject.Visibility]
        for o in shown:
            o.ViewObject.Visibility = any(o.Label.startswith(l) for l in labels)
        self.view.fitAll()
        for o in shown:
            o.ViewObject.Visibility = True
        cam = self.view.getCameraNode()
        cam.height.setValue(cam.height.getValue() * scale)

    def centre(self, point):
        """Slide the camera sideways so `point` is in the middle of the picture."""
        from pivy import coin
        cam = self.view.getCameraNode()
        d = cam.orientation.getValue().multVec(coin.SbVec3f(0, 0, -1))
        p = coin.SbVec3f(*point)
        cam.position.setValue(p - d * (cam.position.getValue() - p).length())

    def grab(self, name, title):
        Gui.Selection.clearSelection()
        Gui.getMainWindow().setWindowTitle(f"sh4d case: {title}")
        Gui.getMainWindow().statusBar().showMessage(title)
        Gui.updateGui()
        path = GRABS / f"{name}.png"
        self.view.saveImage(str(path), SIZE[0], SIZE[1], "White")
        self.saved.append(path)
        App.Console.PrintMessage(f"SAVED {path}\n")

    # ---- the views --------------------------------------------------------------------------
    def overview(self):
        self.clear()
        self.font = FONT
        self.normal = (0, -1, 0)
        self.show()
        # FreeCAD frame: x -90.5..90.5, y (depth) 0..37, z -81..59 (knobs stand 13.6 proud of the front)
        self.dim((-90.5, -14, -81), (90.5, -14, -81), (0, -14, -95), 0)
        self.dim((90.5, -14, -81), (90.5, -14, 59), (104, -14, -11), 0)
        self.dim((90.5, 0, 59), (90.5, 37, 59), (104, 18.5, 59), 0, normal=(0, 0, 1))
        self.look((0.9, -1.25, 0.75))
        self.grab("0_overview", "Overview: 181 x 140 x 37 mm")

    def section_a(self):
        self.clear()
        self.font = 8.0
        self.normal = (1, 0, 0)
        self.show(("x", 0.0, True))
        x = 0.05
        self.dim((x, 0, 59), (x, 4, 59), (x, 2, 74), 0)
        self.dim((x, 4, 59), (x, 19, 59), (x, 11.5, 66), 0)
        self.dim((x, 19, 59), (x, 37, 59), (x, 28, 66), 0)
        self.dim((x, 0, 59), (x, 37, 59), (x, 18.5, 84), 0)
        self.dim((x, 37, -81), (x, 37, 59), (x, 49, -11), 0)
        self.dim((x, -13.55, -66), (x, 0, -66), (x, -6.8, -90))
        self.look((1, -0.3, 0.25))
        self.grab("1_section_A_knob_display_pi", "Section A-A: middle knob, display, Pi (x = 0)")

    def section_b(self):
        self.clear()
        self.font = 8.0
        self.normal = (1, 0, 0)
        self.show(("x", 86.0, True))
        x = 86.05
        self.dim((x, 0.6, 54.5), (x, 20.6, 54.5), (x, 10.6, 68))
        self.dim((x, 0.6, -76.5), (x, 3.0, -76.5), (x, 1.8, -94))
        self.dim((x, 19, -81), (x, 37, -81), (x, 28, -94), 0)
        self.dim((x, 37, -81), (x, 37, 59), (x, 49, -11), 0)
        self.look((1, -0.2, 0.15))
        self.grab("2_section_B_screws_nuts", "Section B-B: right screw column, M3 x 20 into front hex nuts (x = 86)")

    def section_c(self):
        self.clear()
        self.font = 5.5
        self.normal = (0, 0, 1)
        self.show(("z", -5.0, True))
        z = -4.95
        self.dim((-55.5, 37, z), (-36.5, 37, z), (-46, 47, z))
        self.dim((-28, 15.1, z), (-28, 37, z), (-18, 26, z))
        self.dim((-90.5, 37, z), (-55.5, 37, z), (-73, 47, z))
        self.look((0.12, -0.45, 1), up=(0, 1, 0))
        self.fit(("ref_sd_card", "ref_module", "ref_pi"), 1.0)
        self.view.getCameraNode().height.setValue(115)
        self.centre((-28, 22, -5))
        self.grab("3_section_C_microsd", "Section C-C: the microSD card and its access hole (y = -5)")

    def closeup_screw(self):
        self.clear()
        self.font = 2.6
        self.normal = (1, 0, 0)
        self.show(("x", 86.0, True))
        x = 86.05
        self.dim((x, 0.6, 54.5), (x, 20.6, 54.5), (x, 10.6, 60.5))
        self.dim((x, 0.6, 50.5), (x, 3.0, 50.5), (x, 1.8, 47.5))
        self.dim((x, 19, 44), (x, 37, 44), (x, 28, 41), 0)
        self.look((1, -0.2, 0.15))
        self.fit(("ref_screws", "ref_nuts"), 0.3)
        self.centre((86, 18, 50))                       # the top-right screw
        self.grab("4_closeup_screw_nut", "Close-up: screw from the back, nut in the front pocket")

    # ---- run, one step every PAUSE_MS so it can be watched ------------------------------------
    def run(self, i=0):
        if i < len(self.steps):
            try:
                self.steps[i]()
            except Exception as e:
                import traceback
                App.Console.PrintError(f"step {i}: {e}\n{traceback.format_exc()}\n")
            QtCore.QTimer.singleShot(PAUSE_MS, lambda: self.run(i + 1))
        else:
            App.Console.PrintMessage(f"DONE {len(self.saved)} views in {GRABS}\n")
            Gui.getMainWindow().statusBar().showMessage(f"Done: {len(self.saved)} views saved in {GRABS}")
            if os.environ.get("SH4D_QUIT"):
                os._exit(0)


views = Views()
QtCore.QTimer.singleShot(1500, views.run)
