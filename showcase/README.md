# Product showcase (Blender Cycles, Houdini Solaris / Karma)

Studio renders of the case: two assembled stills, the exploded view, and a 16 s looping turntable. The case floats
over a white gradient, spins, explodes in the CAD order, holds, reassembles and spins back to where it started.
(`export_meshes.py --cradle` puts it on its desk stand.)

The same scene exists twice, built from the same data (`build/scene.json`) with the same timings, shaders and lights:

| | Blender (the published renders) | Houdini (where it was first made) |
|---|---|---|
| Script | `build_blender.py` | `build_scene.py` |
| Scene file | `sh4d_case_showcase.blend` (meshes inside) | `sh4d_case_showcase.hipnc` (reads `build/`: run `export_meshes.py` first) |
| Renderer | Cycles on the GPU, 160 samples, denoised | Karma XPU, 128 samples, OptiX denoiser |
| Output | 1920×1080 PNGs | EXR, 1280×720 with a logo on Houdini Apprentice |

Both tone-map with ACES 2.0 SDR (Rec.709). Blender uses it when its OCIO config has that view (Blender 5's
does), otherwise AgX.

The video and stills are made by `finish.sh` into `out/` (the published video is copied to `docs/media/`): `sh4d_case_turntable.mp4` /
`.webm` (30 fps, loops seamlessly), `assembled_front.png`, `assembled_back.png`, `exploded.png`.

## Rebuild

```bash
(cd case && uv run python ../showcase/export_meshes.py --pi-step <path>/rpi-5b_no_graphics.step)  # meshes -> showcase/build/

# Blender 5.x
blender -b -P showcase/build_blender.py                                # the .blend only
blender -b -P showcase/build_blender.py -- --render frames 1,81,240    # test frames -> showcase/render/blender_test/
blender -b -P showcase/build_blender.py -- --render anim               # 480 frames, ~80 min on an RTX A4500
bash showcase/finish.sh --blender                                      # MP4, WebM, stills -> showcase/out/

# Houdini 22
hython showcase/build_scene.py                           # the .hipnc only
hython showcase/build_scene.py --render frames 1,81,240  # test frames -> showcase/render/test/
hython showcase/build_scene.py --render anim             # 480 frames, ~2 h on an RTX A4500
bash showcase/finish.sh                                  # PNGs, MP4, WebM, stills -> showcase/out/
```

`export_meshes.py` re-reads the CAD, so a change in `params.toml` flows into the renders. The Pi 5's
STEP (Raspberry Pi Ltd, MIT licence) is a download, not in the repo:
https://datasheets.raspberrypi.com/rpi5/RaspberryPi5-step.zip. Its meshes are kept after the first run.

To save either scene file without your user, host or folder names in it:

```bash
HOME=/tmp/blender_home blender -b -P showcase/build_blender.py        # Blender keeps the last file dialog folder
HOUDINI_AUTHOR="sh4d@studio" HOUDINI_USER_PREF_DIR=/tmp/prefs/houdini__HVER__ JOB=$PWD hython showcase/build_scene.py
```

## What is in the scene

- **Geometry**: the four printed parts and the cradle straight from the CAD; show-quality bought parts
  (knurled knobs with a bright skirt and pointer line, socket-head screws with hex sockets, chamfered nuts,
  EC11 encoders); the Pi 5 from Raspberry Pi's model, coloured by component; the panel UI on the screen
  (`tex/screen_ui.png`, a capture of the real panel in Focus mode).
- **Shaders**: light grey PLA with a little subsurface, black glass, emissive screen under a clear coat, anodised
  aluminium, steel, nickel, zinc, gold, PCB with a lacquer coat (MaterialX standard surface in Houdini, Principled
  BSDF in Blender).
- **Light**: a large soft key high front-left, a soft top, two cool rim strips behind, a low fill, a sphere light
  making a pool on the sweep behind the product, a faint dome; a white studio sweep far below the floating case,
  so only a soft shadow reaches it.
- **Animation**: `turntable` (spin), `lift` (out of the cradle when it is shown), `grp_*` (one per layer, staggered
  so the outer parts move first). Timings are at the top of each script. The Blender scene is built in Houdini's
  frame (Y up, 1 unit = 100 mm) under one empty, so every number matches.

## Drawing sheets (`sheets/`)

The five sheets in [`docs/sheets/`](../docs/sheets/): general arrangement, exploded view with the parts list, and
sections A-A, B-B and C-C.

- `spec.py`: what each sheet shows, as data: camera angle, the section cut, dimensions, callouts, detail
  views, notes and the parts list, all in CAD millimetres.
- `render.py`: builds the Blender scene (`build_blender.build(save=False)`), cuts the section with an exact boolean
  (the cut faces get a hatched material tinted per part), frames the camera on the product, renders a transparent
  image and writes where every dimension end and callout point lands in it (`render/sheets/<key>.json`).
- `compose.py`: draws the sheet over the render as SVG and rasterises it with `rsvg-convert`: frame with zones,
  dimensions with extension lines and arrowheads, numbered leader callouts, the key plan with the section line,
  the enlarged detail circle, the parts list, notes and the title block.

```bash
blender -b -P showcase/sheets/render.py [-- 3_section_A ...]     # SH4D_SAMPLES=24 for drafts (default 192)
python showcase/sheets/compose.py /tmp/sheets                      # needs Pillow and rsvg-convert (librsvg)
```

All five sheets take about 4 minutes on an RTX A4500. The published JPEGs are re-saved with Pillow so they carry
no file metadata.
