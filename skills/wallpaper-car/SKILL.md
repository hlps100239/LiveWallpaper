---
name: wallpaper-car
description: Turn a downloaded 3D car model into the owner's exact car for the live-wallpaper pack - pick a licensed Sketchfab model, inspect its objects, materials and UV atlases, then adapt blender/car.py (paint, calipers, brake discs, wheels spinning about their true axles, glass, real mirror glass, lights, interior, badges, decals, water beads, steering-wheel reach) until studio stills match the spec sheet. Use when starting a wallpaper for a new car, or when the car in a render looks wrong.
---

# The car

The template's `blender/car.py` is the complete, working build for the reference car: a 2027 Porsche 911 Targa
4 GTS in Viola Metallic, with yellow PCCB calipers, a Bordeaux Red interior and the top open, made from the Sketchfab
model "2025 Porsche 911 Targa 4 GTS" by Ddiaz Design. The generic parts work for any car. The **selectors**
(material names, UV islands, position boxes) belong to that model and must be redone for another one. The method
below is how they were found.

## 1. Choose the model

- Search Sketchfab for the exact generation, body style and trim (search `"<year> <make> <model> <body>"`, with the
  "Downloadable" filter on). Prefer:
  - wheels that are separate objects (they must spin);
  - a modelled interior, real glass and separate calipers;
  - PBR materials;
  - correct proportions.
- Compare candidates without signing in through the public search API:
  `https://api.sketchfab.com/v3/search?type=models&downloadable=true&count=24&q=<words>` gives each model's `name`,
  `user.username`, `license.label`, `faceCount`, `thumbnails`, `viewerUrl`, `description` and, for most models,
  `archives.glb.size` and `textureMaxResolution`. When the size is missing, read it in the download dialog.
- Licence: CC BY or CC BY-NC(-SA) is fine for a personal wallpaper. The wallpaper inherits NC and SA, so state it in the
  credits. Read the description: if it says the model was extracted from or "based on" a game model, tell the owner
  that the uploader may not hold the rights, and prefer a model built from scratch. (The reference 911's internal
  object names contain "RewardRecycled", a hint that it may come from a game too.)
- The user downloads it in their own signed-in browser as "glTF Binary (.glb)". Find the new file as
  `wallpaper-setup` §4 says (Downloads or Desktop, newest, whole) and copy it to `assets/model/car.glb`.
- Ask the owner for the spec sheet or configurator PDF. Render its images to PNG and keep them in `assets/ref/`. They are the
  ground truth for paint, wheels, badges, lights and interior.

## 2. Inspect it (no guessing from names)

```sh
CAR_GLB=assets/model/car.glb "$BLENDER" -b -P blender/inspect_car.py   # objects, hierarchy, bounding box, scale
LENGTH=4.794 "$BLENDER" -b -P blender/probe.py                          # every material in red, 3 views each
LENGTH=4.794 VIEW="-6,0,0.7;0,0,0.7" ORTHO=5.2 "$BLENDER" -b -P blender/probe.py   # one view (see the docstring)
```

`probe.py` normalises the model (the spec's length, nose to +y, wheels on z 0) and prints every material's face
count, box and textures in that car frame; `car.py` must import with the same scale and flip, so the probe's
coordinates are `car.py`'s. Material names lie (`Material.024`, or `gtsphong2` for a caliper face), so look at the
red-material sweep in `tests/probe/` and write each finding as a comment next to its selector.
- Mirrored models often use two materials for one part, one per diagonal or side (the M4 test: rims FL+RR in one,
  FR+RL in another). Probe both sides before deleting a material as a duplicate.
- One material can also cover parts that need different treatment (the M4: the headlight material was on the door
  pulls, mirror indicators and interior mirror; the dark side-window glass was on the windscreen). Split such a
  material by position with `face_data` before making it glow or tinting it.
- If the four wheels are not separate objects (FBX exports cut per material), call
  `split_wheels(car, objs, tyre, rolling, hub_only)` after orienting the car; it names them like the reference wheel
  nodes, so the spin code runs unchanged. All four must report the same face count.

## 3. Adapt `car.py`

Work through `build_car()` top to bottom. For each step, keep the reference code's method and replace the selector:

| Step | Reference selector | What to find in the new model |
| --- | --- | --- |
| Import and orient | root `Sketchfab_model`, scale x100, flip if `3DWheel Front L` has y < 0 | Root name, unit scale (the car should be about 4.5 m long), which way is forward (+y must be forward) |
| Paint | material containing `Paint_Material` | The body paint material(s) |
| Glass | `gtsglass_Light` (and objects with `Window` in the name) | All glass layers. Every one must stay out of soft-box light linking |
| Calipers | `CallipersCallip_*`, `gtsphong2` | Caliper body and lettering materials |
| Disc colour | the `_Wheel1A` atlas: bright, unsaturated texels mapped to mid grey | Where the disc face is |
| Interior | `InteriorA_Material1` metallic 0.64 -> 0, plus a relief normal map; leather `InteriorTilling` tinted | Exported metallic values (a dark-mirror dashboard means metallic > 0) |
| Lights | `red_glass` -> emission (light bar); `LightA` atlas faces at y > 1.5 -> headlight emission | Tail-light and DRL faces |
| Badges | `BadgeA_Material`, `delete_gts`, `rear_badges` | Badges the spec deletes or recolours |
| Mirror housings | paint faces in a box (abs x > 0.86, 0.2 < y < 0.52, 0.855 < z < 1.0) | Housing faces, if the spec makes them gloss black |
| Mirror glass | UV island u 0.04-0.075, v 0.305-0.325 of the `Coloured` atlas, rear-facing faces | The glass of both door mirrors and the rear-view mirror. Select by UV island, not by position |
| Targa hoop | interior atlas faces with -0.95 < y < -0.53 and z > 0.98 | Any trim that renders like matte rubber but should be gloss |
| Wheels | objects `3DWheel Front L/R`, `3DWheel Rear L/R` (+ children) | The four wheel nodes. The axle comes from `axle_of()`, never from the car's x axis |
| Steering wheel | centre (-0.35, 0.255, 0.765), column normal `WHEEL_N`, pull 5 cm | The wheel centre and column, for the driver's reach (`pull_wheel`) |
| Side decals | `decals.py` drawn from spec-photo measurements, `REF_*` | Only if the spec has a side graphic. Missing decal files are skipped |

Set the owner's colours at the top: the paint as linear RGB, sampled from the spec renders' shadow, mid-tone and
highlight. The reference Viola is `(0.058, 0.038, 0.128)`, and calipers are `(0.91, 0.55, 0.0)`. Judge the paint only in
the final scene lighting: in a studio it looked lavender, and at dusk it read right.

## 4. Things that must be true (check each in a render)

- **Wheels spin about their own axles.** Models carry 1-1.5° of camber, and spinning about the car's x axis wobbles the
  rim by 9-14 mm. `axle_of` prints the sidewall runout for each wheel, which must be about 0 mm.
- **The wheels make a whole, even number of turns per loop.** `R_WHEEL` is rounded for this, or the seam jumps.
- **The calipers are pinned to the body,** not the spinning wheel. Mirrored calipers (negative determinant) need their
  custom normals cleared, or they render black.
- **The mirrors show the world** (`tests_mirror.py`). A uniform silver plate is wrong.
- **The interior colour reads** through the windscreen, and the dash is not a flat mirror.
- **The water beads are sparse, big lens drops** (r 2.8-7.5 mm, IOR 1.33, invisible to shadow rays), only on
  upward-facing paint, glass and gloss trim. Small dense beads read as noise.
- **The badges, lettering and plate match the spec.** Never invent a registration number: use a blank plate or the
  spec's plate graphic.

## 5. Compare with the spec

`blender -b scene.blend -P gpu.py -P studio.py` renders the car alone at configurator angles into `tests/studio/`.
Put each still next to the matching spec image (ffmpeg `hstack`), and check paint, wheels, calipers, badges and lights.
Then check it again in the real scene (`wallpaper-render`), because the scene lighting is what the owner sees.
