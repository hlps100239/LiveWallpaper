#!/bin/sh
# 9:16 phone cut of the same loop (vertical.py): frames 10..969 at 1080x1920 into blender/frames_v/, then a 32 s
# x264 loop ../phone/wallpaper-9x16.mp4.  Resumable like render_all.sh (START=n).
B="${BLENDER:-blender}"
cd "$(dirname "$0")"
mkdir -p logs frames_v ../phone
"$B" -b scene.blend -P gpu.py -P vertical.py --python-expr "import bpy; bpy.context.scene.render.use_overwrite = False" \
  -o "//frames_v/v_####" -s ${START:-10} -e 969 -a > logs/vertical.log 2>&1
echo "done: $(ls frames_v/v_*.png | wc -l) frames"
ffmpeg -v error -y -framerate 30 -start_number 10 -i frames_v/v_%04d.png \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
  -c:v libx264 -preset slow -crf 19 -maxrate 12M -bufsize 24M -profile:v high -x264-params aq-mode=3 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart -an \
  ../phone/wallpaper-9x16.mp4 && echo encoded
