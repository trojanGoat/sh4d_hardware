# Product showcase (Houdini Solaris / Karma)

Studio renders of the case for the website: two assembled stills, the exploded view, and a 16 s
looping turntable: the case floats over a white gradient, spins, explodes in the CAD order, holds,
reassembles and spins back to where it started. (`export_meshes.py --cradle` puts it on its desk stand.)

| | |
|---|---|
| Video and stills | made by `finish.sh` into `out/` (not kept in git): `sh4d_case_turntable.mp4` / `.webm`, 1280×720, 30 fps, loops seamlessly; `assembled_front.png`, `assembled_back.png`, `exploded.png` |
| Scene | `sh4d_case_showcase.hipnc` (written by `build_scene.py`; open it in Houdini to tweak). Its paths are relative to the file; run `export_meshes.py` first so `build/` holds the meshes it reads. |

Rendered with Houdini **Apprentice**: 1280×720 at most, a Houdini logo in the corner, and a
non-commercial licence. With an Indie or full licence, raise the resolution on `/stage/karma_settings`
and re-render: nothing else changes.

## Rebuild

```bash
(cd case && uv run python ../showcase/export_meshes.py --pi-step <path>/rpi-5b_no_graphics.step)  # meshes -> showcase/build/
hython showcase/build_scene.py                           # the .hipnc only
hython showcase/build_scene.py --render frames 1,81,240  # test frames -> showcase/render/test/
hython showcase/build_scene.py --render anim             # 480 frames, ~2 h on an RTX A4500
bash showcase/finish.sh                                  # PNGs, MP4, WebM, stills -> showcase/out/
```

`export_meshes.py` re-reads the CAD, so a change in `params.toml` flows into the renders. The Pi 5's
STEP (Raspberry Pi Ltd, MIT licence) is a download, not in the repo:
https://datasheets.raspberrypi.com/rpi5/RaspberryPi5-step.zip. Its meshes are kept after the first run.

## What is in the scene

- **Geometry**: the four printed parts and the cradle straight from the CAD; show-quality bought parts
  (knurled knobs with a bright skirt and pointer line, socket-head screws with hex sockets, chamfered nuts,
  EC11 encoders); the Pi 5 from Raspberry Pi's model, coloured by component; the panel UI on the screen
  (`tex/screen_ui.png`, a capture of the real panel in Focus mode).
- **Shaders**: MaterialX standard surface: light grey PLA with a little subsurface, charcoal PLA cradle (when shown),
  black glass, emissive screen under a clear coat, anodised aluminium, steel, nickel, zinc, gold, PCB
  with a lacquer coat.
- **Light**: a large soft key high front-left, a soft top, two cool rim strips behind, a low fill, a
  sphere light making a pool on the sweep behind the product, a faint dome; a white studio sweep far below
the floating case, so only a soft shadow reaches it.
- **Animation** (`/obj`): `turntable` (spin), `lift` (out of the cradle when it is shown), `grp_*` (one per layer,
  staggered so the outer parts move first). Timings are at the top of `build_scene.py`.
- **Render**: Karma XPU, 128 path-traced samples, OptiX denoiser; EXR, tone-mapped with ACES 2.0 SDR.

To save the scene without your user, host or folder names in it (every node records who made it):

```bash
HOUDINI_AUTHOR="sh4d@studio" HOUDINI_USER_PREF_DIR=/tmp/prefs/houdini__HVER__ JOB=$PWD hython showcase/build_scene.py
```
