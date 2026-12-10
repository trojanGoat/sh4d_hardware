# sh4d hardware

A custom-built Raspberry Pi 5 with a 7" touchscreen and five knobs, in a 3D-printed case, made to sit beside a
**Roland SH-4d** synthesizer. It extends what the SH-4d can do and runs as the server and host for custom music
software. This repo is the hardware: the case (print files, dimensioned drawings, parametric CAD), the knob module
and how to build one.

[![The case: turntable, exploded and back together](docs/media/sh4d_case_turntable_preview.webp)](docs/media/sh4d_case_turntable.mp4)

<sub>Click for the full 1080p video ([MP4](docs/media/sh4d_case_turntable.mp4)). Rendered in Blender Cycles from the CAD.</sub>

| The real unit | Exploded |
|---|---|
| ![The real unit](docs/images/real_unit.jpg) | ![Exploded](docs/images/showcase_exploded.jpg) |

### Drawing sheets

![Sheet 1: general arrangement](docs/sheets/1_general_arrangement.jpg)

| Sheet 2: exploded view, parts list | Sheet 3: section A-A, knob, display, Pi |
|---|---|
| ![Sheet 2](docs/sheets/2_exploded_parts_list.jpg) | ![Sheet 3](docs/sheets/3_section_A.jpg) |
| **Sheet 4: section B-B, screws from the back into front hex nuts** | **Sheet 5: section C-C, the microSD card out through the back** |
| ![Sheet 4](docs/sheets/4_section_B.jpg) | ![Sheet 5](docs/sheets/5_section_C.jpg) |

## What it is for

The SH-4d is a powerful synth with a small screen. This box gives it a big touch panel and a computer beside it:

- **The SH-4d panel.** The synth's front panel on the touchscreen: every part's sound, the knobs, the step
  sequencer, a sound monitor (scope, spectrum), recording. The five hardware knobs turn whatever is under them.
- **A host for other instruments.** It plays and records the SH-4d together with a digital piano, a keyboard
  controller and an audio interface over one powered USB hub, and serves the panel to phones and computers on the
  same network.
- **CASPER**, a browser MIDI app on the same box: a looper, a piano trainer with a mentor, a chord analyzer and
  a jam mode.

| The SH-4d panel | CASPER |
|---|---|
| ![SH-4d panel](docs/images/panel_ui.png) | ![CASPER](docs/images/casper_home.png) |
| ![CASPER studio](docs/images/casper_studio.jpg) | ![CASPER jam](docs/images/casper_jam.png) |

The software is not part of this repo. If you'd like to know more about it, [ask here](https://github.com/trojanGoat/sh4d_hardware/issues/new?template=software-inquiry.md).

## How it was made

1. **First version, in Houdini.** The original case was modelled in SideFX Houdini, mostly with mesh booleans, and
   printed. It worked, but it was hard to change: every edit meant redoing booleans by hand, and some screws ran
   through the port windows and could never hold. Those first STL files are kept in
   [`case/legacy_v004/`](case/legacy_v004/).
2. **Rebuilt as parametric CAD, with Claude.** The case was measured from the Houdini file and the printed parts,
   then rebuilt with [Claude Code](https://claude.com/claude-code) as clean solid CAD in
   [build123d](https://github.com/gumyr/build123d) (OpenCascade). Every size is a value in one
   [`params.toml`](case/params.toml); one command rebuilds every part, checks that nothing collides with the display,
   the Pi, the knobs, the screws or each other, and writes the print files, STEP files and dimensioned drawings. Along
   the way it gained screw bosses, worked-out screw lengths, rounded corners, an accurate Raspberry Pi 5 (from
   Raspberry Pi's own 3D model) and a hole to take the microSD card out without opening the case.
3. **Rendered for the showcase.** The CAD exports straight into a studio scene ([`showcase/`](showcase/README.md)):
   shaders, soft studio light and a turntable animation that explodes the case and puts it back together. It was set
   up in Houdini Solaris / Karma, then ported one to one to Blender Cycles, which renders the published stills and
   video. Both scene files are in the repo.
4. **Drawing sheets.** The same Blender scene renders each sheet's view (sections cut with an exact boolean, the cut
   faces hatched), and every dimension, callout and detail point is projected from CAD coordinates to the image.
   A second script draws the sheet over it as vector art: frame and zones, dimensions, numbered callouts, key plan,
   detail view, parts list, notes and title block ([`showcase/sheets/`](showcase/sheets/)).

## Build one

| | |
|---|---|
| Parts, knob module wiring, assembly | [docs/BUILD.md](docs/BUILD.md) |
| The case: parts, print orientation, changes, what is checked | [case/README.md](case/README.md) |
| Print files | [case/out/stl/](case/out/stl/) |
| Dimensioned drawings, A3 at 1:1 | [case/out/drawings/case_drawings.pdf](case/out/drawings/case_drawings.pdf) |
| CAD (STEP), each part and the assembly | [case/out/step/](case/out/step/) |
| Drawing sheets: arrangement, parts list, sections | [docs/sheets/](docs/sheets/), made by [showcase/sheets/](showcase/sheets/) |
| Change a size and rebuild | `cd case && uv run python build.py --set case__wall=8` |

The case: 181 × 140 × 37 mm, four printed layers (bezel, encoder strip, spacer, back shell), 14 M3 screws from the
back into hex nuts in the front, plus an optional desk stand.

## In this repo

```
case/        parametric CAD (build123d): params.toml, build.py, tests, the generated STL / STEP / drawings
showcase/    the product render scene, for Blender and Houdini (the .blend, the .hipnc, the scripts that make them),
             and sheets/ (the drawing sheets: spec.py, render.py, compose.py)
docs/        BUILD.md, the drawing sheets, the images and the video above
```

## Licence

- The case design, drawings, renders and images: [CC BY-SA 4.0](LICENSE-CC-BY-SA-4.0.txt). Build it, change it,
  share it, with credit, and share your changes under the same terms.
- The code (`case/*.py`, `case/zcase/`, `showcase/*.py`, `showcase/*.sh`, `showcase/sheets/*.py`): [MIT](LICENSE).
- Not included: Raspberry Pi Ltd's Raspberry Pi 5 3D model (MIT, a free download, see
  [showcase/README.md](showcase/README.md)).

Roland and SH-4d are trademarks of Roland Corporation. This project is not affiliated with or endorsed by Roland.
