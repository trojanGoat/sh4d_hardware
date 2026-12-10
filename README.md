# sh4d hardware

A custom-built Raspberry Pi 5 with a 7" touchscreen and five knobs, in a 3D-printed case, made to sit beside a
**Roland SH-4d** synthesizer. It extends what the SH-4d can do and runs as the server and host for custom music
software. This repo is the hardware: the case (print files, dimensioned drawings, parametric CAD), the knob module
and how to build one.

![The real unit](docs/images/real_unit.jpg)

| Exploded (from the CAD) | The microSD card comes out through the back |
|---|---|
| ![Exploded](case/out/renders/exploded.png) | ![microSD access](case/out/renders/sd_access_closeup.png) |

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
3. **Rendered for the showcase, back in Houdini.** The CAD exports straight into a Houdini Solaris / Karma studio scene
   ([`showcase/`](showcase/README.md)): shaders, soft studio light and a turntable animation that explodes the case and
   puts it back together.

## Build one

| | |
|---|---|
| Parts, knob module wiring, assembly | [docs/BUILD.md](docs/BUILD.md) |
| The case: parts, print orientation, changes, what is checked | [case/README.md](case/README.md) |
| Print files | [case/out/stl/](case/out/stl/) |
| Dimensioned drawings, A3 at 1:1 | [case/out/drawings/case_drawings.pdf](case/out/drawings/case_drawings.pdf) |
| CAD (STEP), each part and the assembly | [case/out/step/](case/out/step/) |
| Change a size and rebuild | `cd case && uv run python build.py --set case__wall=8` |

The case: 181 × 140 × 37 mm, four printed layers (bezel, encoder strip, spacer, back shell), 14 M3 screws from the
back into hex nuts in the front, plus an optional desk stand.

## In this repo

```
case/        parametric CAD (build123d): params.toml, build.py, tests, and the generated STL / STEP / drawings
showcase/    Houdini Solaris scene for the product renders (the .hipnc and the scripts that make it)
docs/        BUILD.md and the images above
```

## Licence

- The case design, drawings, renders and images: [CC BY-SA 4.0](LICENSE-CC-BY-SA-4.0.txt). Build it, change it,
  share it, with credit, and share your changes under the same terms.
- The code (`case/*.py`, `case/zcase/`, `showcase/*.py`, `showcase/*.sh`): [MIT](LICENSE).
- Not included: Raspberry Pi Ltd's Raspberry Pi 5 3D model (MIT, a free download, see
  [showcase/README.md](showcase/README.md)).

Roland and SH-4d are trademarks of Roland Corporation. This project is not affiliated with or endorsed by Roland.
