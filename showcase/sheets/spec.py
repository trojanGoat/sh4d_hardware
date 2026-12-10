"""The drawing sheets: what each one shows, where its cut is, and every dimension and callout.

Pure data. Points are in the CAD frame, millimetres (front view: X right, Y up, Z out of the front face; the front
face is z = 0, the back z = -37), each on a showcase group so it follows the explode. Dimension texts are the CAD's
own numbers (params.toml); the renderer projects every point, the composer draws them.
"""

W, H = 2560, 1600                    # sheet size, px
DATE = "2026-12-10"
PROJECT = "SH4D RIG  ·  RASPBERRY PI 5 PANEL CASE"
DRAWING = "SH4D-CASE"
REV = "A"


def dim(p1, p2, off, text, group="spacer", tside="end"):
    """tside: where a short dimension's text goes, past its "start" (p1) or "end" (p2)."""
    return {"p1": p1, "p2": p2, "off": off, "text": text, "group": group, "tside": tside}


def callout(n, at, name, spec="", group="spacer", side="right", balloon=None):
    """balloon: (dx, dy) px from the anchor for a bare numbered balloon (exploded view); else a labelled leader."""
    return {"n": n, "at": at, "name": name, "spec": spec, "group": group, "side": side, "balloon": balloon}


BOM = [
    # item, qty, part, spec
    (1, 5, "KNOB", "KNURLED, Ø15 MAX, 6 mm D-SHAFT"),
    (2, 18, "HEX NUT M3", "ISO 4032 · 4 GLUED, NO SCREW"),
    (3, 1, "BEZEL", "PLA / PETG · 181 × 140 × 4"),
    (4, 1, "ENCODER STRIP", "PLA / PETG · 181 × 29.25 × 3"),
    (5, 5, "ROTARY ENCODER", "EC11 · M7 BUSHING · PUSH SWITCH"),
    (6, 1, "TOUCH DISPLAY 7\"", "RASPBERRY PI · 800 × 480 · DSI"),
    (7, 1, "SPACER", "PLA / PETG · 181 × 140 × 15"),
    (8, 1, "RASPBERRY PI 5", "8 GB · ACTIVE COOLER"),
    (9, 1, "KNOB MODULE", "MCP23017 · I²C 0x20"),
    (10, 1, "microSD", "128 GB · A2"),
    (11, 1, "BACK SHELL", "PLA / PETG · 181 × 140 × 18"),
    (12, 14, "SOCKET HEAD SCREW", "M3 × 20 · ISO 4762"),
    (13, 4, "PI STANDOFF", "PRINTED · Ø6 × 9 (NOT SHOWN)"),
]

SHEETS = [
    {
        "key": "1_general_arrangement", "number": 1, "title": "GENERAL ARRANGEMENT",
        "subtitle": "ASSEMBLED · 3/4 FRONT", "frame": "assembled",
        "ry": -32, "elev": 17, "lens": 85, "fit": (0.08, 0.14, 0.60, 0.76), "cut": None,
        "dims": [
            dim((-90.5, -81, 0), (90.5, -81, 0), (0, -16, 0), "181"),
            dim((-90.5, -81, 0), (-90.5, 59, 0), (-16, 0, 0), "140"),
            dim((90.5, 59, 0), (90.5, 59, -37), (0, 14, 0), "37"),
            dim((77, -66, 0), (77, -66, 13.55), (16, 0, 0), "13.6", "knobs", tside="start"),
        ],
        "callouts": [
            callout(1, (70, 55.5, 0), "BEZEL", "18 HEX POCKETS IN THE FRONT", "bezel"),
            callout(2, (55, 10, 0.2), "TOUCH DISPLAY 7\"", "800 × 480 · DSI", "front"),
            callout(3, (69.3, -66, 13.5), "KNOB × 5", "EC11 ENCODERS · PUSH TO CLICK", "knobs"),
            callout(4, (86, -76.5, 0), "HEX NUT M3 × 18", "SEATED FROM THE FRONT", "nuts"),
            callout(5, (-11, 59, -20), "USB-C / HDMI WINDOW", "TOP WALL", "back"),
            callout(6, (90.5, -6, -24), "USB / ETHERNET WINDOW", "RIGHT WALL", "back"),
            callout(7, (90.5, 42, -11.5), "SPACER", "DISPLAY POCKET · MODULE RAILS"),
            callout(8, (90.5, 42, -30), "BACK SHELL", "VENTS · microSD ACCESS", "back"),
        ],
        "notes": [
            "ALL DIMENSIONS IN mm, FROM case/params.toml (build123d).",
            "FOUR PRINTED LAYERS, 14 × M3 × 20 SCREWS FROM THE BACK INTO HEX NUTS IN THE BEZEL'S FRONT POCKETS.",
            "KNOBS STAND 13.6 PROUD OF THE FRONT FACE: 50.6 DEEP OVERALL.",
            "THE microSD CARD COMES OUT THROUGH THE BACK (SHEET 5).",
        ],
        "card": [("OVERALL", "181 × 140 × 37"), ("WITH KNOBS", "50.6 DEEP"), ("PRINTED", "≈ 210 cm³"),
                 ("FASTENERS", "14 × M3 × 20")],
    },
    {
        "key": "2_exploded_parts_list", "number": 2, "title": "EXPLODED VIEW · PARTS LIST",
        "subtitle": "ASSEMBLY ORDER, FRONT TO BACK", "frame": "exploded", "explode": 1.0,
        "ry": -62, "elev": 15, "lens": 85, "fit": (0.05, 0.14, 0.58, 0.78), "cut": None,
        "dims": [],
        "callouts": [
            callout(1, (69.3, -66, 7), "", "", "knobs", balloon=(-60, 95)),
            callout(2, (86, 54.5, -1.8), "", "", "nuts", balloon=(-10, -80)),
            callout(3, (90.5, 40, -2), "", "", "bezel", balloon=(20, -95)),
            callout(4, (90.5, -66, -5.5), "", "", "front", balloon=(60, 80)),
            callout(5, (69.3, -66, -10), "", "", "front", balloon=(-40, 110)),
            callout(6, (82.5, 30, -8), "", "", "front", balloon=(20, -150)),
            callout(7, (90.5, 40, -11.5), "", "", "spacer", balloon=(20, -120)),
            callout(8, (49.5, 10, -24), "", "", "pi", balloon=(40, -150)),
            callout(9, (-55.5, 10, -19.8), "", "", "pi", balloon=(-25, -205)),
            callout(10, (-40.7, -5, -14.7), "", "", "pi", balloon=(-90, 90)),
            callout(11, (90.5, 40, -28), "", "", "back", balloon=(30, -110)),
            callout(12, (86, 54.5, -12), "", "", "screws", balloon=(50, -70)),
        ],
        "bom": True, "notes_at": (0.615, 0.58),
        "notes": [
            "PRESS THE 18 NUTS INTO THE BEZEL'S FRONT POCKETS FIRST; GLUE THE 4 WITH NO SCREW.",
            "ENCODERS THROUGH THE STRIP AND THE BEZEL; THEIR M7 NUTS SIT IN THE FRONT RECESSES.",
            "DISPLAY FACE DOWN IN THE BEZEL, SPACER OVER IT; Pi 5 ON THE DISPLAY'S BACK.",
            "BACK SHELL ON, 14 SCREWS FROM THE BACK, HAND TIGHT.",
        ],
    },
    {
        "key": "3_section_A", "number": 3, "title": "SECTION A–A",
        "subtitle": "THROUGH THE MIDDLE KNOB, DISPLAY AND Pi 5 (x = 0)", "frame": "assembled",
        "ry": -56, "elev": 17, "lens": 85, "fit": (0.21, 0.13, 0.60, 0.78),
        "cut": ("x", 0.0, "above"), "section": {"letter": "A", "axis": "x", "value": 0.0, "look": -1},
        "dims": [
            dim((0, 59, 0), (0, 59, -4), (0, 12, 0), "4", tside="start"),
            dim((0, 59, -4), (0, 59, -19), (0, 12, 0), "15"),
            dim((0, 59, -19), (0, 59, -37), (0, 12, 0), "18"),
            dim((0, 59, 0), (0, 59, -37), (0, 27, 0), "37"),
            dim((0, -81, -37), (0, 59, -37), (0, 0, -16), "140"),
            dim((0, -81, 0), (0, -81, 13.55), (0, -9, 0), "13.6", "knobs", tside="start"),
        ],
        "callouts": [
            callout(1, (0, -66, 10), "KNOB", "6 mm D-SHAFT", "knobs", side="left"),
            callout(2, (0, -66, -9), "EC11 ENCODER", "M7 NUT IN THE BEZEL RECESS", "front", side="left"),
            callout(3, (0, -78, -5.5), "ENCODER STRIP", "3 THICK", "front", side="left"),
            callout(4, (0, 56, -2), "BEZEL", "4 THICK", "bezel"),
            callout(5, (0, 25, -8), "TOUCH DISPLAY", "16 DEEP · CLAMPED BY THE SPACER", "front"),
            callout(6, (0, 45, -12), "SPACER", "15 DEEP"),
            callout(7, (0, -12, -22), "RASPBERRY PI 5", "ON 4 STANDOFFS", "pi"),
            callout(8, (0, 10, -36), "BACK SHELL", "18 DEEP · 2 SKIN · VENTS", "back"),
        ],
        "notes": [
            "SECTION PLANE x = 0 THROUGH THE MIDDLE KNOB; VIEWED FROM +x.",
            "STACK, FRONT TO BACK: BEZEL 4 · SPACER 15 (ENCODER STRIP 3 INSIDE) · BACK SHELL 18 = 37.",
            "THE DISPLAY'S GLASS SITS FLUSH IN THE BEZEL WINDOW; THE SPACER'S PADS PRESS ON ITS BACK.",
        ],
    },
    {
        "key": "4_section_B", "number": 4, "title": "SECTION B–B",
        "subtitle": "THROUGH THE RIGHT SCREW COLUMN (x = 86)", "frame": "assembled",
        "ry": -62, "elev": 14, "lens": 85, "fit": (0.07, 0.12, 0.47, 0.80),
        "cut": ("x", 86.0, "above"), "section": {"letter": "B", "axis": "x", "value": 86.0, "look": -1},
        "dims": [
            dim((86, -76.5, -0.6), (86, -76.5, -20.6), (0, -16, 0), "20", "screws"),
            dim((86, -81, -19), (86, -81, -37), (0, -30, 0), "18", "back"),
            dim((86, -81, -37), (86, 59, -37), (0, 0, -16), "140", "back"),
        ],
        "callouts": [
            callout(1, (86, -43.75, -12), "SOCKET HEAD SCREW", "M3 × 20 · ISO 4762 · FROM THE BACK", "screws"),
            callout(2, (86, -43.75, -1.8), "HEX NUT M3", "ISO 4032 · IN THE FRONT POCKET", "nuts"),
            callout(3, (86, 21.75, -1.8), "GLUED NUT", "NO SCREW: BESIDE THE PORT WINDOW", "nuts"),
            callout(4, (86, -34, -24), "USB / ETHERNET WINDOW", "56 × 22", "back"),
            callout(5, (86, 54.5, -23.6), "COUNTERBORE", "Ø6.3 · HEAD SEATS 13.4 DEEP", "screws"),
        ],
        "details": [
            {"key": "D", "centre": (86, 54.5, -12), "half": 15.0, "group": "screws",
             "place": (0.80, 0.60, 0.205),
             "dims": [
                 dim((86, 54.5, -0.6), (86, 54.5, -20.6), (0, 9, 0), "20", "screws"),
                 dim((86, 54.5, 0), (86, 54.5, -0.6), (0, -7, 0), "0.6", "screws", tside="start"),
                 dim((86, 54.5, -0.6), (86, 54.5, -3.0), (0, -7, 0), "2.4", "screws"),
                 dim((86, 54.5, -20.6), (86, 54.5, -23.6), (0, -7, 0), "3", "screws"),
                 dim((86, 54.5, -23.6), (86, 54.5, -37), (0, -7, 0), "13.4", "screws"),
             ]},
        ],
        "notes": [
            "SECTION PLANE x = 86 THROUGH THE RIGHT SCREW COLUMN; VIEWED FROM +x.",
            "SCREWS GO IN FROM THE BACK; THE NUT SITS 0.6 BEHIND THE FRONT FACE.",
            "2 OF THE 5 NUTS IN THIS COLUMN HAVE NO SCREW (PORT WINDOW): GLUE THEM.",
        ],
    },
    {
        "key": "5_section_C", "number": 5, "title": "SECTION C–C",
        "subtitle": "microSD ACCESS THROUGH THE BACK (y = −5)", "frame": "assembled",
        "ry": 152, "elev": 50, "lens": 85, "fit": (0.06, 0.15, 0.58, 0.80),
        "cut": ("y", -5.0, "above"), "section": {"letter": "C", "axis": "y", "value": -5.0, "look": -1},
        "dims": [
            dim((-90.5, -5, -37), (-55.5, -5, -37), (0, 0, -24), "35", "back"),
            dim((-55.5, -5, -37), (-36.5, -5, -37), (0, 0, -24), "19", "back"),
        ],
        "callouts": [
            callout(1, (-33, -5, -14.7), "microSD CARD", "IN THE Pi 5 SOCKET", "pi"),
            callout(2, (-46, -5, -36), "ACCESS HOLE", "19 × 15 · R2 · IN THE BACK SHELL", "back"),
            callout(3, (20, -5, -15), "RASPBERRY PI 5", "ON 4 STANDOFFS", "pi"),
            callout(4, (-68, -5, -20), "KNOB MODULE", "MCP23017 ON THE SPACER RAILS", "pi"),
            callout(5, (60, -5, -36), "BACK SHELL", "18 DEEP · 2 SKIN", "back"),
        ],
        "paths": [
            {"pts": [(-33, -4.9, -14.7), (-46, -4.9, -14.7), (-46, -4.9, -44)], "group": "pi",
             "label": "TWEEZERS: SLIDE, THEN PULL OUT", "label_side": "left"},
        ],
        "notes": [
            "SECTION PLANE y = −5 THROUGH THE CARD; VIEWED FROM ABOVE.",
            "GRIP THE CARD'S END WITH TWEEZERS, SLIDE IT AWAY FROM THE Pi, PULL IT OUT THE BACK.",
            "NO NEED TO OPEN THE CASE.",
        ],
    },
]
