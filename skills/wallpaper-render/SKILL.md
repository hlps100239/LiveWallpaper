---
name: wallpaper-render
description: Camera, rendering and checking for the live-wallpaper pack - the launch-film orbit camera, look-development test frames and contact sheets, the long resumable Cycles render (pausing it when the user needs the GPU), the numeric loop-seam check, full-resolution crops, x264 encoding, and the 9:16 phone version. Use before and during any render of a wallpaper, when the user wants to game while it renders, or when checking a finished render.
---

# Camera, render, check

## 1. The camera (scene.py `rig_and_camera`)

It moves like a manufacturer's launch film. It makes **one** slow orbit per loop:
- rear 3/4 -> left flank -> nose -> right flank -> tail;
- eased by θ = 2πu - 0.15·sin 4πu, so it slows (0.7x) past the lit tail and nose and speeds up (1.3x) across the flanks;
- an ellipse a = 4.45 + 0.35 sin θ abeam, b = 7.3 + 0.3 cos θ fore-aft;
- height 2.35 + 1.15 cos θ + 0.1 cos 2θ: 3.6 m behind, 2.05 m abeam, 1.3 m at the nose. A low flank camera
  reflects sky in the paint, while a high one reflects dark road and the flanks go black;
- lens 27 + 3 cos 2θ: 30 mm fore and aft, 24 mm abeam;
- a Track To target slightly ahead of the car's middle, no depth of field.

Keys run from frame -2 to F+30 with linear interpolation, so motion blur closes at the seam. Never add shake, roll or
a second frequency: the owner felt dizzy with a wobbling camera. Keep its lateral reach inside the barriers.

## 2. Look development before the long render

```sh
RES_PCT=50 "$BLENDER" -b scene.blend -P gpu.py -o "//tests/lookA_####" -f 150 -f 388 -f 560 -f 880
cd tests && ffmpeg -y -i lookA_0150.png -i lookA_0388.png -i lookA_0560.png -i lookA_0880.png \
  -filter_complex "xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0,scale=1920:-1" lookA_sheet.jpg   # 2x2 sheet
```

- Pick frames that show the tail, each flank, the nose and the sun.
- Look at every sheet yourself, then show it to the user. Use close-ups for the driver (`tests_closeup.py`), mirrors
  (`tests_mirror.py`), the shore (`tests_shore.py`) and the car (`studio.py`).
- Crop at full size for details: `ffmpeg -i frame.png -vf "crop=w:h:x:y" out.jpg`.

## 3. The full render

```sh
cd blender && sh render_all.sh            # frames/main_0010..0969.png, log in logs/main.log
```

- Settings (scene.py `render_settings`): Cycles, 160 samples, adaptive threshold 0.008 (min 48), OIDN denoise, light
  tree, motion blur shutter 0.5, AgX, exposure 0.2, 2560x1440, 8-bit PNG.
- Time: about 40 s a frame on an RTX 3080, so about 11 h. Tell the user the finish time. Run it in the background and
  wait for completion; do not poll in a loop.
- **Resumable.** `use_overwrite = False` skips frames already on disk, and `START=n sh render_all.sh` begins at frame n.
- **The user needs the GPU** (for a game, say): stop the Blender process you started at once. Find the last saved frame
  (`ls frames | tail -1`) and tell the user. A frame being written when you stopped is not saved and will be redone.
  When the user says to go on, resume with `START=<last+1>`.
- One GPU render at a time. Check that no stray `blender.exe` is left from a stopped job.

## 4. Checks before anything is delivered

1. **Count:** 960 files, `main_0010.png` to `main_0969.png`. Check the log for `Error`. (`HIPEW initialization failed`
   is harmless on NVIDIA.)
2. **The seam:** the difference across the loop seam must look like a normal frame step:
   ```sh
   for p in "0967 0968" "0968 0969" "0969 0010" "0010 0011"; do set -- $p
     ffmpeg -hide_banner -i frames/main_$1.png -i frames/main_$2.png \
       -filter_complex "blend=all_mode=difference,signalstats,metadata=print" -f null - 2>&1 | grep -o "YAVG=[0-9.]*"
   done
   ```
   The reference result was 4.70, 4.75, **4.83**, 4.74. Check frames where a resumed render restarted the same way.
3. **The whole loop:** `ffmpeg -start_number 10 -i frames/main_%04d.png -vf "select='not(mod(n\,80))',scale=640:-1,tile=4x3" -frames:v 1 tests/final_sheet.jpg`.
   Read it for flicker, popping, black objects and framing.
4. **Details at full size:** the driver's hands and face, wheels and calipers, mirrors, badges, the far road.

## 5. Encode

`sh encode.sh` writes `../lively/wallpaper.mp4`: x264 slow, CRF 19, maxrate 16M, bt709, faststart, no audio, about
52 MB for 32 s. Higher bitrates (the first try was 47 Mbps) look the same and the owner disliked "abnormal" sizes.
Verify with `ffprobe` (2560x1440, 30 fps, 960 frames).

## 6. Phone version (9:16)

`vertical.py` re-keys the same orbit for 1080x1920:
- scaled abeam (KA 1.15) and fore-aft (KB 0.9), 0.6 m higher;
- lens 20 ± 5 mm, lens shift 0.07, so the car sits below centre and the clock and widgets keep the sky.

```sh
VCHECK=1 "$BLENDER" -b scene.blend -P vertical.py    # prints how much of the frame the car fills, no render
sh render_v.sh                                        # frames_v/ then ../phone/wallpaper-9x16.mp4 (~29 s a frame)
```

Run the same seam and contact-sheet checks on `frames_v/`. Centre the subject horizontally and fill the full height.
