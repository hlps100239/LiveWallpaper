---
name: live-wallpaper
description: Make a photoreal 3D live wallpaper of a real car (the user's own make, model and colour) with Blender Cycles - a spec-matched car, an optional driver whose hair and shirt move in the wind, a coast road at dusk just after rain, a slow launch-film drone orbit, and a seamless 32 s loop - then check it, encode it, apply it on every screen with Lively Wallpaper and make a 9:16 phone version. Use for "make my car into a live/animated/dynamic wallpaper", 動態桌布, 3D 桌布, desktop or phone wallpaper of a car, or to change, fix or re-render one made with this pack. Start here; it routes to the wallpaper-* skills.
---

# Live Wallpaper 3D

This pack turns "my car as a moving wallpaper" into a real 3D film: a downloaded car model, recoloured and
detailed to the owner's exact spec, driving on a procedurally built road world in Blender Cycles. The camera
orbits like a manufacturer's launch film. Every motion closes on a 32 s loop, so the wallpaper plays forever with no
cut. Reference result: 2560x1440, 30 fps, 960 frames, about 40 s a frame on an RTX 3080 (about 11 h a loop).

Never fake it with AI video, an animated 2.5D still, or a parallax photo. Owners spot the morphing car, the wrong
badges and the flat background at once; that is why this pipeline exists (see `reference/quality-bar.md`).

## The skills in this pack

| Skill | Use it for |
| --- | --- |
| `live-wallpaper` (this) | The workflow, the interview, the quality bar, and the template every project starts from |
| `wallpaper-setup` | Blender, ffmpeg and Lively install, project folder, asset download, GPU check |
| `wallpaper-car` | Finding a licensed car model, inspecting it, matching paint, wheels, calipers, glass, lights, mirrors, interior, water beads |
| `wallpaper-world` | The looping road world: scrolling tiles, periodic textures, wet asphalt, coast, sea, hills, sky, sun, haze |
| `wallpaper-driver` | A professional human scan at the wheel: posing, grip, seatbelt, sunglasses, hair strands and wind |
| `wallpaper-render` | The orbit camera, test renders, the long render (pause and resume), the seam and frame checks, encoding, the phone cut |
| `wallpaper-lively` | Packaging for Lively Wallpaper, applying to every monitor, the credits file, the delivery folder |

Read each skill when its phase starts. The scripts are in `${CLAUDE_SKILL_DIR}/template/` (sibling skills reach
it as `../live-wallpaper/template/`).

## Workflow

1. **Interview** (one round of questions, then work):
   - the car: make, model, year, body (coupe, cabriolet, Targa...), paint name, wheels, caliper colour, interior colour,
     roof open or closed, badges; ask for the spec sheet or configurator PDF if they have one;
   - the mood: the reference is dusk after rain on a coast road, cool and moody, sun low over the sea; offer it as the
     default and ask what to change (time of day, scenery);
   - a driver or an empty car (an empty open car looks odd: recommend a driver);
   - screens: how many and their resolution; whether they want the phone version too;
   - whether you may apply the finished wallpaper to every screen without asking again.
2. **Setup** (`wallpaper-setup`): make the project from the template, install the tools into it, fetch the CC0 assets,
   and have the user download the car (and the driver) from Sketchfab in their own browser session.
3. **Car** (`wallpaper-car`): adapt `blender/car.py` to the model until stills match the spec. Show the user stills.
4. **World** (`wallpaper-world`): keep the coast preset or change it. Every texture and motion must loop.
5. **Driver** (`wallpaper-driver`): build `blender/driver.blend`; `car.py` links it in automatically.
6. **Look development** (`wallpaper-render`): build `scene.blend`, render test frames at half size and close-ups,
   look at them yourself, then show the user a contact sheet before the long render.
7. **Full render** (`wallpaper-render`): run it in the background; resumable. Stop at once if the user needs the GPU.
8. **Check** (`wallpaper-render`): 960 frames present, seam difference equal to a normal frame step, a contact
   sheet and full-resolution crops of the driver, wheels and mirrors.
9. **Deliver** (`wallpaper-lively`): encode, thumbnail, package, apply on every screen, then the phone cut.

## Project layout (made from the template)

```
<project>/
  assets/            polyhaven/ (fetched), model/car.glb, human/eric/eric.glb, decals/, ies/ (generated)
  blender/           scene.py env.py car.py driver.py hair.py vertical.py gpu.py, test and inspect scripts,
                     render_all.sh render_v.sh encode.sh, frames/ frames_v/ logs/ tests/
  tools/             fetch_assets.py (and the portable Blender, if installed here)
  lively/            index.html LivelyInfo.json thumbnail.jpg wallpaper.mp4 README.txt
  phone/             wallpaper-9x16.mp4
  apply_lively.ps1
```

Build order: `driver.py` -> `driver.blend`, then `scene.py` -> `scene.blend` (it calls `env.build_tile` and
`car.build_car`, which links the driver). Every render passes `-P gpu.py`.

## Working rules learned the hard way

- **Always render with `-P gpu.py`.** Device choice is not saved in the .blend; without it Cycles renders on the CPU, 7x slower.
- **Look before you show.** Render test frames, build contact sheets with ffmpeg `tile`, crop at full size, and read
  them yourself. A frame that "should" be right often is not (floating cubes, black calipers, mirrors that are plain
  silver). Tools that pass are not proof; dense frame sheets are.
- **One long render at a time on one GPU** (10 GB of VRAM is enough for one 2560x1440 job).
- **Long jobs run in the background and are resumable** (`START=n`, existing frames skipped). If the user says they
  want to play a game or needs the GPU, stop Blender immediately, report the last saved frame, and resume from the next
  frame only when they say so.
- **Credit every asset** (see `wallpaper-lively`). Sketchfab models are often CC BY-NC-SA: the wallpaper inherits it.
- **Never type the user's passwords and never create accounts.** Sketchfab downloads happen in the user's own signed-in
  browser; ask before downloading and say what, from where and how big.
- **Install into the project** (portable Blender in `tools/`), not system-wide, unless the user prefers otherwise.
- Reply in the user's language.

## Reference

- `reference/quality-bar.md`: what owners rejected in five rounds of reviews and what they wanted instead. Read it before the first test render.
- `reference/troubleshooting.md`: symptom -> cause -> fix for every problem met while building the reference wallpaper.
- `reference/pipeline-map.md`: every script and function, what it does, and which ones are tied to one car model.
