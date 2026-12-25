# Troubleshooting

Every problem met while building the reference wallpaper (Blender 5.2, Cycles, RTX 3080, Windows 11), grouped by
area: symptom, cause, fix.

## Rendering and devices

| Symptom | Cause | Fix |
| --- | --- | --- |
| Renders 7x slower than expected | GPU choice is not saved in the .blend; Cycles fell back to CPU | Always `-P gpu.py` |
| A stopped background job keeps the GPU busy | The harness stopped the shell, not `blender.exe` | Check the process list; stop only the Blender you started (`taskkill /F /PID <pid>`) |
| `OPEN_EXR_MULTILAYER` not in enum | Blender 5 moved it | Set `image_settings.media_type = "MULTI_LAYER_IMAGE"` first |
| Render log shows `HIPEW initialization failed` | Harmless on NVIDIA machines | Ignore |
| Frames written to `####` with no folder | A sed with `#` as delimiter mangled `-o "//frames/main_####"` | Write shell scripts with a heredoc; never sed paths that contain `#` |
| `cannot save: 'C:\smoke_0010.png'` from Git Bash | MSYS rewrites an argument `//name` that has no further `/` into a drive path | Always put a folder after `//` in `-o` (`//tests/smoke_####`), or run Blender from PowerShell |

## Seamless loop

| Symptom | Cause | Fix |
| --- | --- | --- |
| Jump at the seam | Subframes before frame 0 are clamped for motion blur | Start the loop at frame 10 (frames 10..969) |
| Jump at the seam | The car itself moved: float drift over hundreds of metres | Keep car and camera static at the origin; scroll the world on a sawtooth anchor (`scene.sawtooth`) |
| Texture seam once per tile | A non-periodic texture | Image textures repeat a whole number of times per tile; procedural noise reads y through a circle in 4D: Vector (x, z, R cos θ, ...), W = R sin θ, θ = 2π·y/TILE |
| Sea, hair or shirt not looping | Motion not periodic in the loop | Every motion uses whole cycles per loop: waves with integer periods per loop and integer wavelengths per tile; hair noise driven by a circle in 4D; keyed loop clock with linear extrapolation |
| Wheels wobble by a few mm at the seam | Turns per loop not whole | Round the rolling radius so the wheel makes a whole (even) number of turns per loop |

Check: `ffmpeg -i a.png -i b.png -filter_complex "blend=all_mode=difference,signalstats,metadata=print" -f null -`
and read YAVG. The pair (last frame -> first frame) must match ordinary neighbouring pairs (about 3-7 at full size).
Two renders of the same frame (frame 10 vs frame 970) should give about 0.

## Car

| Symptom | Cause | Fix |
| --- | --- | --- |
| Wheels wobble like a bent rim | The model's wheels carry 1-1.5° of camber; spinning about the car's x axis (or a PCA axis) runs out 9-14 mm | Axle = normal of a plane fitted to the outer tyre sidewall, centred by a circle fit of the tread (`car.axle_of`); runout 0 mm |
| Calipers spin with the wheels | They hang under the wheel nodes in the model | Re-parent them to the car body (`keep_world`) before keying the spin |
| Right-hand calipers render black | Mirrored copies (negative determinant) carry inverted custom normals | Clear custom split normals on objects with `matrix_world.determinant() < 0` |
| Brake disc white, caliper wrong colour | Material names lie (`gtsphong2` was the caliper face; the disc lives in the wheel atlas) | Probe by rendering each material in a flat colour before recolouring |
| Dashboard looks like a flat dark mirror | Interior atlas exported with metallic 0.64 | Metallic 0, roughness 0.55, add a normal-map relief |
| Windscreen goes white | A soft box mirrored in two glass layers (the glass material and a separate window material) | Exclude every glass and window object from the soft box's light-linking receivers |
| Mirrors are plain silver plates | Mirror glass selected by position missed part of it, or never got a mirror shader | Find the mirror glass as one UV island in the atlas; give its rear-facing faces metallic 1, roughness 0 |
| Driver's arms too short for the wheel | Model's wheel is far away | Slide the steering wheel islands a few cm out along the column normal (`car.pull_wheel`), like a reach adjustment |
| Decal (side script) wrong size or on the wrong side | Measured with whole-car scale; the reference photo showed the other flank | Anchor on the wheel centres of the reference photo; mirror the layout for the far flank |
| Paint looks lavender in a studio but right at night | Metallic paint depends on lighting | Judge paint in the final scene lighting only |

## World, lighting, water

| Symptom | Cause | Fix |
| --- | --- | --- |
| Far road shimmers, blurs, flickers when the camera lines up with it | Cycles has no texture mipmaps; sharp mirror puddles reflecting lamps get smeared by the denoiser; dense posts and foliage alias | Fade bump, cracks and roughness to their mean by Camera Data view distance (about 20-80 m); keep puddles out of the far road; sparse posts; more samples |
| Puddles read as black ink stains | Mirror puddles floating mid-lane | Only in the wheel ruts and on the shoulder, roughness about 0.05 |
| Lamps blow the frame white | Cycles uses raw IES candela × light energy, no normalisation | Write the IES with nadir = 1.0 (batwing peak 2.5 at 65°) and set the energy |
| Gaps of darkness between lamps, dark car flanks | Spot cones | Batwing IES point lights; lower flank camera height; ease the orbit fast across the flanks |
| Grey opaque slabs on the road | A volume box whose floor is coplanar with the road traps reflected rays | Sink the volume floor below the road |
| Tyre spray looks like smoke or grain | A shader-clock volume gets no motion blur and jumps 0.4 m a frame | Drop it |
| Bead "sparkle" or "signal noise" | Procedural Voronoi bump droplets alias per pixel; beads too small and dense | Real lens beads: Poisson-scattered mesh drops r 2.8-7.5 mm, IOR 1.33, invisible to shadow rays, only on upward-facing faces, sparse |
| Halos round edges after the haze composite | Premultiplied RGB summed with alpha | Pass RGB through Separate/Combine with alpha 1 (`opaque()` in `scene.compositor`) before the sums |
| Sea invisible | It was beyond the opposite carriageway, median and rail | Put the sea on the near side, past your own rail; put the sun over the sea for the golden path |
| Rocks look like pale rubble | Asset colour and placement | Darken, add a wet band near the waterline, tilt randomly, scatter only in a height band near the water (`env.wet_rock`, `scatter(zr=..., tilt=...)`) |
| Distant horizon is a smooth grey mound | Far land too simple | Two hazy ranges built from many sine harmonics raised to a power (`scene.far_land`) |
| Island trees only 3.4 m tall | Poly Haven scale | Scale 1.8-3.2x when scattering |

## Driver (rigged human scan)

| Symptom | Cause | Fix |
| --- | --- | --- |
| Body deforms when bones are edited | RenderPeople glb is in centimetres with a non-rest pose (bone offsets ~185) | Apply the Armature modifier, `pose.armature_apply`, scale 0.01, `transform_apply` both, add the Armature modifier back |
| Probe picks the wrong mesh | A stray icosphere ships in the file | Use the mesh that has an Armature modifier; delete the others |
| Scan looks unlit | Imported as Emission | Replace with Principled BSDF |
| Wrists bent unnaturally on the wheel | Grip orientation chosen by hand | Grid-search clock, gamma, phi per hand for about 18° extension and 4° ulnar deviation; share the forearm roll between lowerarm, twist bone and hand |
| Watch renders as floating cubes or swallows the cuff | The shirt cuff covers the wrist 3 cm past the joint | Leave the watch off (or place it outside the cuff) |
| Seatbelt disappears inside the body | Ray hits from the cap brim; unreliable scan normals | Cast against the body only and skip hits above shoulder height + 5 cm |
| Hair looks like a fur hat, orange, frizzy | Too much lift and jitter, low melanin | Less lift and frizz, more clumping, melanin 0.9, redness 0.35 |
| Hair and shirt hardly move | Wind amplitude too small (tips 0.8 mm a frame) | Layered locks, tips and gusts; aim for tips about 3 mm a frame mean, 8 mm p95; shirt about 4 mm |
| `Modifier cannot be applied to a mesh with shape keys` | Shape keys | Bake with `new_from_object(evaluated)` |
| `Bone.select` missing | Blender 5 API | `bpy.ops.pose.select_all(action="SELECT")` |

## Tools and environment (Windows)

| Symptom | Cause | Fix |
| --- | --- | --- |
| `UnicodeEncodeError` (cp950 etc.) printing from Python | Console code page | `PYTHONIOENCODING=utf-8` (ignored under `python -I`: call `sys.stdout.reconfigure(encoding="utf-8")` instead); open JSON with `encoding="utf-8"` |
| Downloaded file names end in `_` | Job list written with `\r\n` | Write files with `newline="\n"` |
| Git Bash `tar` cannot open a zip | GNU tar | Use `C:\Windows\System32\tar.exe` |
| Blender Python lacks scipy, cv2, PIL | Bundled Python | Use mathutils (KDTree, BVHTree) and numpy inside Blender; do image work with ffmpeg |
| Browser download "did nothing" | It landed as `.tmp` / `.crdownload` in Downloads, then the Desktop | Check Downloads and the Desktop before clicking again |
| ffmpeg `crop=1280x720` invalid | Syntax | `crop=w:h:x:y`; tiled single image from a sequence needs `-frames:v 1` (or `-update 1`) |

## Lively Wallpaper

| Symptom | Cause | Fix |
| --- | --- | --- |
| Apply script edits nothing | Run from a sandboxed agent shell where %LOCALAPPDATA% is virtualised | Run `apply_lively.ps1` in the user's own PowerShell / terminal tab |
| "screens pointing at it: 2" of 3 | Lively rewrote the layout file a moment later | Re-read `WallpaperLayout.json` after a few seconds |
| Only one player process | Only one monitor is connected right now (others off) | Normal; the layout file still names the new folder for every screen |
