#!/usr/bin/env bash
# Karma EXRs -> display-ready PNGs (ACES 2.0 SDR, sRGB), the website video (MP4 + WebM) and the stills.
#   bash showcase/finish.sh            (after build_scene.py --render anim)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
HFS="${HFS:-/opt/hfs22.0}"
EXR="$HERE/render/anim"
PNG="$HERE/render/png"
OUT="$HERE/out"
mkdir -p "$PNG" "$OUT"

ls "$EXR"/f.*.exr | xargs -P 16 -I{} sh -c '
  f="{}"; b=$(basename "$f" .exr)
  "'"$HFS"'/bin/hoiiotool" "$f" --ch R,G,B --ociodisplay "sRGB - Display" "ACES 2.0 - SDR 100 nits (Rec.709)" \
      -d uint8 -o "'"$PNG"'/$b.png"'

# website video: 16 s, 30 fps, loops seamlessly (the last frame leads into the first)
ffmpeg -y -loglevel error -framerate 30 -i "$PNG/f.%04d.png" -c:v libx264 -preset slow -crf 16 \
       -pix_fmt yuv420p -movflags +faststart "$OUT/sh4d_case_turntable.mp4"
ffmpeg -y -loglevel error -framerate 30 -i "$PNG/f.%04d.png" -c:v libvpx-vp9 -crf 30 -b:v 0 -row-mt 1 \
       -pix_fmt yuv420p "$OUT/sh4d_case_turntable.webm"

cp "$PNG/f.0001.png" "$OUT/assembled_front.png"     # 3/4 front, on the cradle (also the video poster)
cp "$PNG/f.0081.png" "$OUT/assembled_back.png"      # 3/4 back: vents, screw heads, microSD hole
cp "$PNG/f.0240.png" "$OUT/exploded.png"            # exploded, every layer in order
ls -la "$OUT"
