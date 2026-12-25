# Pipeline map

All scripts live in `template/blender/` and run inside Blender 5.2 (`blender -b ... -P script.py`). Coordinates:
metres, +y is the direction of travel, z up, our car at x = `CAR_X` = 1.8 (right-hand lane). **[model]** marks code
tied to the reference car model or its owner's spec; adapt it for another car (see `wallpaper-car`).

## Build and render order

```
blender -b --factory-startup -P driver.py      -> driver.blend   (optional; needs assets/human/eric/eric.glb)
blender -b --factory-startup -P scene.py       -> scene.blend    (world + car + driver + camera + compositor)
blender -b scene.blend -P gpu.py -f 10         one test frame
sh render_all.sh                               frames/main_0010..0969.png  (resumable, START=n)
sh encode.sh                                   ../lively/wallpaper.mp4
sh render_v.sh                                 frames_v/ + ../phone/wallpaper-9x16.mp4
```

## scene.py: the film

| Name | What it does |
| --- | --- |
| `FPS, T, F, V, LOOP, TILE` | 30 fps, 32 s, 960 frames, 25 m/s, 800 m a loop; the world repeats once per loop (TILE = LOOP) |
| `HDRI, HDRI_SUN_AZ, SUN_AZ, SUN_EL` | Sky photo, where its sun is in the photo, where we want the sun (az -50°, el 6.1°: low, behind-right, over the sea) |
| `world()` | HDRI rotated so its sun sits at `SUN_AZ`; sun disc clamped at 100 (the Sun lamp carries it) |
| `sun()` | Sun lamp: energy 7, colour (1, .6, .3), angle 0.6° |
| `place_world(tile)` | Static car; the world anchor slides back at V and hops one tile per TILE (sawtooth); 5 tile instances k = -2..2 |
| `rig_and_camera()` | The launch-film orbit: one eased revolution per loop, slow past tail and nose, quick across the flanks; height 1.3-3.6 m; lens 24-30 mm; linear keys past both ends so motion blur closes at the seam |
| `sawtooth(...)` | Ramp keys repeating every period with the jump in a quarter frame no shutter sample hits |
| `render_settings()` | Cycles 160 samples, adaptive 0.008, denoise, motion blur 0.5, AgX, exposure 0.2, 2560x1440, frames 10..969, transparent film |
| `compositor()` | Aerial haze from Mist on the scenery only, sky added back from the Environment pass, lens dispersion, fog glow |
| `far_land(rig)` | Sea disc to the horizon, land half disc, two jagged hazy ranges 3.5-7.5 km off on the land side |
| `main()` | Builds everything, runs `car.py` if `assets/model/car.glb` exists, saves `scene.blend` |

## env.py: one road tile (repeats every TILE)

| Name | What it does |
| --- | --- |
| Layout constants | `LANE` 3.6, `OPP` -10.4 opposite carriageway, `X_RAIL` 6.0, `X_RAIL_L` -15.2, `X_MED` -5.0, `ROAD_X` (-15.8, 6.6), `SEA_Z` -6.0 |
| `SWELL` | Sea swells: (wavelength, whole cycles along y per tile, whole periods per loop, amplitude, phase) |
| `Periodic(nt, tile)` | Procedural noise and Voronoi that repeat exactly every `tile` metres along y: y is mapped onto a circle of radius tile/2π and fed to the 4D textures as (x, z, cos, W = sin). Every procedural texture on scrolling ground must go through it, or the loop seam jumps |
| `road_mat(tile)` | asphalt_02 PBR, worn markings, wet stretches drying at different rates, standing water only in ruts and shoulder, detail faded by view distance |
| `concrete_mat`, `steel_mat` | Median barrier (concrete_wall_003), galvanised W-beam |
| `loop_clock`, `_linear_action` | A keyframed Value node 0..1 per loop with linear extrapolation (Blender 5 layered actions handled) |
| `greens`, `ground_mat`, `shore_mat` | Grass drifts, gravel strip, rock on steep slopes, shore darkening and wetting toward the water |
| `chop_waves`, `swell_height`, `sea_mat` | Sea: sum of sines that loop in space and time; roughness and bump faded with distance |
| `foam_mat`, `shoreline_ribbon` | Surf: a 7 m strip along the first crossing of sea level, foam lace pulsing with the main swell |
| `batwing_ies()` | Writes `assets/ies/batwing.ies` (normalised: nadir 1.0, peak 2.5 at 65°) |
| `extrude_profile`, `jersey_profile`, `wbeam_profile`, `lamp_pole`, `lamp_head` | Barrier, guardrail and lamp geometry |
| `asset_collection`, `scatter` | Poly Haven glTF plants and rocks scattered by geometry nodes (band in x, optional height band `zr`, random `tilt`) |
| `wet_rock` | Darkens rocks and adds a wet band near the waterline |
| `terrain_mesh`, `ramp` | Hills and banks: rows of heights with tile-periodic noise and an optional seaward push (`dx`) |
| `build_tile(...)` | Assembles the tile: road, barriers, rails, lamps (off at dusk), land side hills, sea side bank, sea, surf, vegetation |

## car.py: the car **[model]** almost everywhere

| Name | What it does |
| --- | --- |
| `GLB, DECALS, VIOLA, YELLOW` | Model path, decal folder, paint and caliper colours (linear RGB) |
| `REF_*` | Where the side decal sits in the owner's spec-sheet photo [model] |
| `R_WHEEL` | Rolling radius, rounded so the wheel makes whole, even turns per loop |
| `paint_mat(car)` | Metallic paint: metallic 0.9, clear coat (roughness 0.025), Voronoi flake normals under the coat, road grime on the sills and behind the wheels |
| `glass_mat`, `water_mat`, `water_beads` | Glass; real lens water beads scattered on upward-facing faces |
| `recolour(materials)` | Per-material fixes by name: calipers, wheel atlas disc, interior metallic, leather colour, light bar emission, badge deletion [model] |
| `relief` | Normal-map relief for interior leather and plastics |
| `delete_gts`, `side_stripe`, `plate_911`, `red_reflectors`, `rear_badges` | Spec details for the reference car [model] |
| `gloss_black_mirrors`, `mirror_glass` | Mirror housings and real mirror glass (one UV island) [model selectors] |
| `targa_bar`, `headlights` | Gloss-black Targa hoop with beads; emissive matrix LED faces [model selectors] |
| `axle_of(P, name)` | Wheel axle from a sidewall plane fit + tread circle fit (generic) |
| `keep_world` | Re-parent keeping the world transform (generic) |
| `face_data(o, M)` | Centre and material name of every face, for selecting faces by position (generic) |
| `split_wheels(car, objs, tyre, rolling, hub_only)` | Cuts four wheel objects out of a model that is split by material only (generic; not called for the reference car) |
| `WHEEL_N, WHEEL_PULL, pull_wheel` | Slide the steering wheel along its column for the driver's reach [model] |
| `add_driver(car)` | Links `driver.blend` objects under the car frame (generic) |
| `driver_top`, `head_clearance` | Top of the driver's head, and its gap to the headliner; `add_driver` warns below 2 cm (generic) |
| `build_car(rig, car_x, v, t, frames)` | Import, orient, scale, apply all of the above, pin calipers, spin wheels about their own axles |

`decals.py` draws the side stripe and plate textures from measurements of the spec photo [model, needs opencv].
`inspect_car.py` (objects, bounding boxes, hierarchy) and `probe.py` (every material in red from three sides, or one
view with `VIEW`, `ORTHO`, `HIDE`, `COL`): probes for a new model. Set `CAR_GLB` to point them at another file, and
`LENGTH` / `FLIP` to normalise it.

## driver.py and hair.py: the driver

| Name | What it does |
| --- | --- |
| `MODEL` | `assets/human/eric/eric.glb` (RenderPeople "Eric Rigged 001") |
| `H_POINT, TRUNK_TILT, WHEEL_C, WHEEL_N, WHEEL_R, ANKLE_L, ANKLE_R, ANCHOR_UP` | Seat, controls and upper belt anchor, in car-local metres [model] |
| `DRIVER_SCALE` (env) | Shrinks the driver when his head meets the roof (1.0 = 1.86 m) |
| Import block | Applies the imported pose as rest, cm -> m, removes stray meshes |
| `grip_frame`, `wrist_angles`, grip search | Chooses each hand's grip on the rim for natural wrist angles; fingers wrap the rim joint by joint |
| Sunglasses, seatbelt (`belt_path`, `ribbon`), optional watch (`WATCH=1`) | Accessories modelled in code |
| `hair.grow_hair` | About 60k strands planted on the hair-dark texels of the scan, combed back, clumped |
| `hair.hair_material` | Principled Hair, melanin 0.9, redness 0.35 |
| `hair.wind_hair`, `hair.shirt_wind` | Geometry-node deformers driven by looping 4D noise (lean, sway, flutter; shirt billow) |
| Output | Static posed meshes in car-local coordinates saved to `driver.blend` |

## vertical.py: the phone cut

Re-keys the same orbit for 1080x1920: scaled abeam (KA 1.15) and fore-aft (KB 0.9), +0.6 m higher, lens 20±5 mm,
lens shift 0.07 so the car sits below centre. `VCHECK=1` prints how much of the frame the car fills without rendering.

## QA scripts

`tests_closeup.py` (driver and cabin close-ups), `tests_mirror.py` (mirror reflections), `tests_shore.py` (shore
close-up; env FRAME, OUT). Run them with `-P gpu.py -P tests_x.py` on `scene.blend`. The first two aim themselves at
the driver's head and at the `MirrorGlass` faces, so they need no new coordinates for another car. `studio.py` renders
the car alone; `REF598=1` adds the reference car's spec-photo angle.
