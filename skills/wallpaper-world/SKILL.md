---
name: wallpaper-world
description: Build or change the seamlessly looping 3D road world of the live-wallpaper pack in Blender - the scrolling-tile loop math, tile-periodic textures, wet asphalt drying in stretches, barriers and rails, hills and grass, a coast with a looping sea, surf and wet rocks, far mountains, the dusk HDRI sky with its sun, and the compositor haze. Use when changing the scenery, time of day or mood, or fixing seams, flicker, shimmer or fake-looking backgrounds.
---

# The world

Files: `blender/env.py` (one road tile), `blender/scene.py` (sky, sun, tile instances, far land, compositor).
Reference preset: a coast road at dusk just after rain. The sea and the sun are on the right, past our own guardrail,
and green slopes with broadleaf trees rise to hazy ranges on the left.

## 1. How the loop works (do not break this)

- **The car and the camera rig stay at the origin; the world moves.** Moving the car hundreds of metres caused float
  drift, which broke the seam.
- Speed V = 25 m/s (90 km/h) and loop T = 32 s, so LOOP = 800 m. **TILE = LOOP**: one tile of world per loop, so nothing
  repeats on screen within the loop.
- `place_world` hangs 5 instances of the tile (k = -2..2, so 1.6 km each way, with the ends lost in haze) on an anchor
  that slides back at V and hops forward one tile per TILE. `sawtooth()` keys identical ramps every period and puts the
  jump in a quarter frame that no motion-blur sample hits.
- Frames are 10..969. Motion-blur subframes before frame 0 are clamped, so never start at 0.
- **Every texture repeats exactly once per tile in y.** Image textures repeat a whole number of times per tile (the asphalt
  repeats every 4 m, so 200 times). Procedural noise goes through `Periodic`: y is mapped onto a circle of circumference
  TILE and fed to 4D noise as Vector (x, z, R cos θ) and W = R sin θ, with θ = 2π·y/TILE and R = TILE/2π. That keeps
  the scale 1:1 with no seam.
- **Everything that moves on its own closes on the loop.** The sea's swells have whole cycles per tile along y and whole
  periods per loop in time (`SWELL`). The chop has whole cycles per tile, driven by the keyed `loop_clock`, which runs
  0..1 per loop with linear extrapolation. Hair and shirt wind use the same idea (see `wallpaper-driver`).

Check after any change: render frame 10 and frame 970 with the same camera (`tests_shore.py` with `FRAME=970`). The
ffmpeg difference (YAVG) should be about 0. Then render frame 11 and compare: that is the size of a normal step.

## 2. Look rules (from the owner's reviews)

- **Far road.** Cycles has no texture mipmaps, so fine detail far away shimmers. `road_mat` fades bump, cracks and
  roughness to their mean by Camera Data view distance (about 20-80 m). Large features (wet stretches, ruts,
  markings) carry the far road instead.
- **Wet road after rain.** Soaked and damp stretches are 100-200 m long and differ within the loop. Standing water
  appears only along the wheel ruts and on the shoulder, soft-edged, at roughness about 0.08. Mirror puddles mid-lane
  read as black ink stains.
- **Sparse furniture.** Lamp poles are on the median, 16 per 800 m (one every 50 m), and off at dusk. Guardrail posts are
  sparse. Dense repeats alias and read as fake.
- **Landscape.** Open and pleasant: sea, surf, rocks, grassy slopes, broadleaf trees, distant ranges. A wall of
  conifers on dark ground read as eerie swamp, and the owner hated it.
- **Rocks.** Scatter them only in a height band near the waterline (`scatter(..., zr=(SEA_Z-1.2, SEA_Z+2.2), tilt=0.6)`),
  then `wet_rock` darkens them and adds a wet band near the water. Asset colours alone looked like pale rubble.
- **Sea.** Base colour (0.004, 0.018, 0.024), IOR 1.333. Roughness rises 0.02 -> 0.09 from 60 to 900 m, and the bump
  fades out by 500 m (fine bump far away aliases). The sun over the sea makes the golden path.
- **The sky must have a source.** Use a real HDRI photo, rotated so its sun is where you want it (`HDRI_SUN_AZ` is where
  the sun is in the photo, `SUN_AZ, SUN_EL` is where it should be). Clamp the disc at 100 in the world shader and
  let a Sun lamp (energy 7, colour (1, .6, .3), angle 0.6°) carry it: clean sampling and crisp highlights. A painted
  procedural sky with no sun looked fake.
- **Haze** (`compositor`): Mist pass from 30 m with 6 km depth. Haze is added to the scenery only, weighted by coverage,
  and the sky comes back unhazed from the Environment pass, so `film_transparent = True`. Pass RGB through
  Separate/Combine with alpha 1 before summing, or edges halo.
- **The far ends of the tiles** (at 1.6 km or more) must meet water or land, never empty sky. `far_land` adds a sea disc
  to the horizon, a land half disc and two jagged mountain ranges. Ridge = several sine harmonics raised to the power 1.4.
  A smooth mound looked fake.

## 3. Changing the preset

Keep the loop machinery, and swap the content in `build_tile` and `far_land`:

| Change | Where |
| --- | --- |
| Which side the sea is on | `build_tile`: land and bank profiles (`ho/hz`, `bo/bz`), `coast()` push, the sea quad, the surf ribbon; `far_land` taper; `SUN_AZ` toward the sea |
| Time of day | `scene.HDRI` (a Poly Haven sky of that time), `HDRI_SUN_AZ` measured on the photo, Sun lamp energy and colour, `view_settings.exposure`; for night, light the lamps (`n_lamps`, batwing IES) and a soft box over the car linked to the car only |
| Rain | Avoid falling rain: it smears under the denoiser and reads as noise. "Just after rain" (wet road and beads) looked better |
| Scenery assets | `asset_collection(...)` lists and `scatter(...)` bands; add new Poly Haven ids to `tools/fetch_assets.py` |
| Road layout | `LANE`, `OPP`, `X_RAIL`, `X_RAIL_L`, `X_MED`, `ROAD_X`, and `CAR_X` in scene.py (keep the camera's lateral reach inside the barriers) |

Night, as used in earlier rounds: lamps on the median only, 3 per 128 m tile; a batwing IES written with nadir = 1.0,
because Cycles multiplies raw candela by light energy with no normalisation; a soft box over the car that lights only
the car (light linking), with every glass and window object excluded from its receivers; exposure about 1.2.

## 4. Review tools

- `tests_shore.py`: a fixed camera on the shore (env `FRAME`, `OUT`) for sea, surf and rocks, and the loop check.
- Half-size frames: `RES_PCT=50 blender -b scene.blend -P gpu.py -o //tests/x_#### -f N`.
- Flicker: compare the same far-road crop across consecutive frames, and swap the noise seed. If the swap changes the
  crop, it is sampling noise, not motion.
