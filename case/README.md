# The rig case: parametric CAD

The 3D-printed case of the Raspberry Pi rig (7" Touch Display, Pi 5, 5-knob module), rebuilt as clean
parametric CAD from the Houdini model it was first made in (`zyn_case_v005.01.hipnc`, 2025-09). Every
dimension is a value in [`params.toml`](params.toml); one command builds the parts, checks them, and writes
the print files, CAD files, dimensioned drawings and pictures.

![Exploded](out/renders/exploded.png)

![Exploded, from the back](out/renders/exploded_back.png)

| | |
|---|---|
| Print files | [`out/stl/`](out/stl/): every part laid flat the way it prints best |
| CAD files | [`out/step/`](out/step/): each part, and `case_assembly.step` with the display, Pi, encoders, screws and nuts |
| Drawings | [`out/drawings/case_drawings.pdf`](out/drawings/case_drawings.pdf): 6 A3 sheets at 1:1, every size dimensioned (SVG per sheet too) |
| Report | [`out/REPORT.md`](out/REPORT.md): sizes, bought parts, fastener geometry, check results |
| The old print | [`legacy_v004/`](legacy_v004/): the STLs exported from Houdini, for reference |

## Build

```bash
cd case
uv sync                                   # once: build123d (OpenCascade), trimesh, pyrender
uv run python build.py                    # everything into out/, about a minute
uv run python build.py --set case__wall=8 --set encoders__count=4   # try values without editing the file
uv run pytest                             # the checks below, plus variants
```

`build.py` exits non-zero when a check fails, and `out/REPORT.md` says which.

## The parts

| Part | Size (mm) | Prints | What it does |
|---|---|---|---|
| bezel | 181 × 140 × 4 | front face down | Display window, 5 knob holes with recesses, 18 hex nut pockets in its front face |
| encoder strip | 181 × 29.25 × 3 | flat | Holds the encoders by their M7 bushings behind the bezel's bottom band |
| spacer | 181 × 140 × 15 | front face down | Display pocket, 4 pads that press the display into the bezel, rails for the knob-module board, cable notch |
| back shell | 181 × 140 × 18 | back face down | Counterbores for the 14 screws (in bosses), USB/Ethernet and USB-C/HDMI windows, vents over the Pi, a hole to pull the microSD card out |
| Pi standoff | Ø6 × 9 | upright, print 4 | Between the display and the Pi |
| cradle | 206 × 64.5 × 51 | base down | Desk stand: the case's bottom edge drops into a channel |

Stack, front to back: bezel 4 + spacer 15 (the display and the encoder strip sit side by side right behind
the bezel) + back 18 = 37 mm. Fourteen M3 × 20 socket-head screws go in from the back and into hex nuts in
pockets in the bezel's front face. All 18 pockets get a nut so the front looks even; the 4 that cross a port
window have no screw behind them and are glued.

## Coordinates

You face the screen: X to the right, Y up, Z towards you. The front face is z = 0 and the case goes back
to z = −37. The origin is the centre of the display glass. In `params.toml` every depth is a positive number
counted into the case from the front face. (The Houdini model was built seen from the back, so its X runs
the other way: the port windows that were at its −X are on the right as you face the screen.)

## The microSD card

The Pi 5's microSD slot is on the underside of the board, at the end away from the USB and Ethernet
ports: on the left as you face the screen, on the right as you look at the back. A 19 × 15 hole in the
back shell sits over it. The card's end shows at the hole's edge nearest the Pi: grip it with tweezers,
slide it out away from the Pi, and lift it out. No need to open the case.

![microSD access](out/renders/sd_access_closeup.png)

The Pi is modelled from Raspberry Pi Ltd's own 3D model of the Pi 5 (`zcase/pi5.py`, MIT licence): the
board, its holes, every connector and the microSD socket. The build checks that the card's whole path, from
its slot to outside the back, is clear of every part, the knob module and the screws
(`[sd_access]` in params.toml).

## What is checked

- Parameters: a stock M3 length (ISO 4762) that leaves at least `min_floor` under each head, nut pockets that
  fit the bezel, knob recesses clear of every nut pocket and of the window, the knob row inside the walls.
- Every part is one valid closed solid.
- Nothing collides: the printed parts with each other; with the display, Pi, knob-module board, encoders and
  knobs, screws and nuts (`zcase/hardware.py`, outer envelopes); and the case in the cradle.
- Against the old print: same outline, hole positions, nut pocket size, 14 working screws, and the bezel,
  strip and standoff volumes within 3 %.

## Changes from the Houdini print

Same outside, same holes, same fit; built cleanly instead of by mesh booleans. On purpose:

- **Nuts** stay where they were, in hex pockets in the front face, at every position
  (`fasteners.nut_side = "front"`, `all_pockets = true`). `nut_side = "back"` hides them in the bezel's back
  face instead, with 1 mm of bezel in front of the screw tips.
- **Screw length worked out**: the counterbore depth follows from the screw (M3 × 20 by default), so the
  tip ends flush with the nut, leaving 1.6 mm under each head (checked against `min_floor`).
- **Bosses** round the counterbores where they used to break into the cavity. The four screw holes that ran
  through the port windows (they could never hold) are left out of the spacer and back (listed in the report).
- **Rounded corners** (R3) and a softened front edge; `case.corner_radius = 0` gives the square v004 look.
- **Cradle** rebuilt as a clean profile with a tilt option, cable arches and a label of your choice.

## Not modelled / to check on the real parts

- The display is modelled as the 165 × 102 × 9 block that sits in the window (the old model's size). Whether
  its glass rests on the bezel's front face has not been checked against the real display.
- The Pi's position in the case (`pi.center_x/y`, `pi.board_depth` = 15.5 from the front face) and the
  knob-module board's hole spacing come from the old model, not from measuring the real build. Measure the
  depth from the display's back to the Pi board before printing; the microSD hole follows it.
- How far a seated card sticks out past the board edge (`pi.sd_stub`, 2.2 mm) is typical, not measured.
- The knob-module board ends right at the hole's far edge (no clearance to spare); moving the module
  further in would make the build report a collision.
- The screws, print settings and filament of the old print weren't recorded.
