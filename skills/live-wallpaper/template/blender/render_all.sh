#!/bin/sh
# Full loop: frames 10..969 (= one seamless 32 s loop at 30 fps) into blender/frames/.
# Resumable: frames already on disk are skipped; START=n begins at frame n.  Stop it any time (Ctrl-C / kill).
B="${BLENDER:-blender}"                   # set BLENDER to your blender(.exe) if it is not on PATH
cd "$(dirname "$0")"
mkdir -p logs frames
"$B" -b scene.blend -P gpu.py --python-expr "import bpy; bpy.context.scene.render.use_overwrite = False" \
  -o "//frames/main_####" -s ${START:-10} -e 969 -a > logs/main.log 2>&1
echo "done: $(ls frames/main_*.png | wc -l) frames"
