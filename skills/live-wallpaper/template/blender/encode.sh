#!/bin/sh
# Frames 10..969 -> 32 s seamless x264 loop at 30 fps (2560x1440, ~13-16 Mbps) for Lively: ../lively/wallpaper.mp4
cd "$(dirname "$0")"
ffmpeg -v error -y -framerate 30 -start_number 10 -i frames/main_%04d.png \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" \
  -c:v libx264 -preset slow -crf 19 -maxrate 16M -bufsize 32M -x264-params aq-mode=3 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart -an \
  ../lively/wallpaper.mp4
