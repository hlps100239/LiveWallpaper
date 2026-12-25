# Live Wallpaper 3D

[繁體中文](README.md) | **English**

Turn your car into a **photoreal 3D live wallpaper** with Claude Code: the car painted and detailed to its factory
spec, a driver whose hair blows in the wind, a coast road at dusk just after rain, and a slow launch-film drone orbit.
The whole thing is a seamless 32-second loop, applied to every monitor, plus a 9:16 phone version.

<p align="center"><img src="docs/media/preview.webp" alt="Preview: a 911 Targa 4 GTS on a coast road at dusk after rain" width="800"></p>

https://github.com/user-attachments/assets/5fec76a0-9aa2-4e97-9fd0-a8b758823ec8

> This is a real result of the skill pack: a 2027 Porsche 911 Targa 4 GTS in Viola Metallic, rendered at
> 2560x1440, 30 fps. The full-size video and a ready-to-use Lively wallpaper are on the
> [Releases](https://github.com/hlps100239/LiveWallpaper/releases) page.

---

## What it is

A [Claude Code](https://claude.com/claude-code) plugin with 7 focused skills and a complete, battle-tested set of
Blender scripts. Tell Claude "make my car into a 3D live wallpaper" and it will:

1. Ask about your car (year, model, paint, wheels, calipers, interior, roof open or closed) and the mood you want.
2. Install Blender and ffmpeg into the project, then download free Poly Haven assets.
3. Have you sign in to Sketchfab in your own browser to download the car model (and the driver).
4. Make the model match your spec: paint, calipers, brake discs, glass, mirrors that really reflect, lights,
   interior, water beads after the rain.
5. Build an endlessly looping 3D world: wet road, guardrails, sea, surf, rocks, grassy slopes, mountains, sunset, haze.
6. Seat a professionally scanned driver at the wheel, with hair and shirt moving in the wind.
7. Show you test frames first, then render all 960 frames in the background. You can pause it at any time, for
   example to play a game.
8. Check the loop seam, read every-frame contact sheets, encode, apply it to all screens, and make the phone version.

**It is real 3D.** Not AI video, where the car morphs and the lettering melts. Not a still picture over a moving
background (2.5D).

## Results

| | |
| --- | --- |
| ![Main view](docs/images/hero.jpg) | ![Driver](docs/images/driver.jpg) |
| The low sun draws a golden path on the sea; paint and wet road reflect it | A professional scan at the wheel: sunglasses, seatbelt, natural grip |
| ![Mirrors](docs/images/mirrors.jpg) | ![Surf and rocks](docs/images/shore.jpg) |
| Door and rear-view mirrors really reflect | Looping swells, surf breaking on wet rocks |

**Hair in the wind** (one camera, four moments):

<img src="docs/images/hair-wind.jpg" alt="Hair at four moments" width="600">

**The whole loop** (every 80th frame; one orbit: tail, flank, nose, other flank, tail):

![Loop contact sheet](docs/images/loop-sheet.jpg)

**Phone version** (1080x1920, the same loop reframed):

![Phone contact sheet](docs/images/phone-sheet.jpg)

## How it got here

The workflow was settled through five rejected versions and the owner's notes on each:

| Version | Frame | Why it was rejected |
| --- | --- | --- |
| 2.5D | ![](docs/images/evolution/v1.jpg) | "Like a picture on a moving background"; too bright |
| 3D rainy night | ![](docs/images/evolution/r1.jpg) | Lamps too dense, warm grade, slanted rain, dry-looking road and car, a swaying camera that made the owner dizzy |
| 3D after rain | ![](docs/images/evolution/r2.jpg) | Tyre spray like smoke, flickering far road, beads like noise, wheels looked bent |
| Night after rain | ![](docs/images/evolution/r3.jpg) | Trees-only roadside felt eerie, painted-looking sky, empty car, no sense of speed |
| Dusk + driver | ![](docs/images/evolution/r4.jpg) | Wrists bent wrongly, frozen hair and clothes, mirrors were silver plates, swampy look |
| **Coast road (final)** | ![](docs/images/evolution/r5.jpg) | ✔ |

Every rejection and its fix is written into the skills (`reference/quality-bar.md`,
`reference/troubleshooting.md`), so a new wallpaper avoids them from the start.

## Requirements

| Item | Notes |
| --- | --- |
| Claude Code | Desktop app or CLI |
| GPU | NVIDIA RTX with 8 GB+ VRAM recommended (AMD, Apple and Intel GPUs also run Cycles; CPU only is about 7x slower) |
| OS | Rendering runs anywhere; [Lively Wallpaper](https://www.rocksdanister.com/lively/), used to apply it, is Windows only |
| Disk | About 9 GB per project (assets, scene files, frames) |
| Time | About 40 s a frame on an RTX 3080, so about 11 h for the loop and 7.5 h for the phone cut. Pause and resume any time |
| Account | A free Sketchfab account (you sign in yourself to download the car and person models) |

## Install

In Claude Code:

```
/plugin marketplace add hlps100239/LiveWallpaper
/plugin install live-wallpaper@livewallpaper
```

Or install by hand: copy the 7 folders under `skills/` into `~/.claude/skills/` (all projects) or a project's
`.claude/skills/`.

## Tutorial

1. **Open an empty folder** in Claude Code.
2. **Say what you want**, as specifically as you can, for example:
   > Make my car into a 3D live wallpaper. It's a 2024 BMW M4 Competition Coupe in Isle of Man Green, black wheels,
   > red calipers, black interior. I have three 1440p monitors, and I'd like a phone version too.

   If you have the configurator PDF, give it too; paint, wheels and badges will follow it.
3. **Answer its questions**: mood (default is a coast road at dusk after rain; time and scenery can change), driver
   or not, and whether it may apply the result without asking.
4. **Approve downloads**: it says what, from where and how big before each one (Blender about 400 MB, scene assets
   about 320 MB).
5. **Download the car**: it opens the Sketchfab page; you sign in and pick "glTF Binary (.glb)"; it moves the file into
   place. You always type your own passwords.
6. **Review test frames**: it renders a few test frames and a contact sheet. Say what you dislike, e.g. "the car is too
   dark", "camera too low", "too many street lamps".
7. **Full render**: about half a day in the background. Say "pause" before gaming; it stops and reports the last
   frame. Say "continue" and it resumes from there.
8. **Done**: it checks the seam and frames, encodes, applies to every screen, makes the phone version and tells you
   where everything is.

Changing a finished wallpaper is one sentence too: "the mirrors show nothing", "make it night", "the driver's hair
should move".

## The skills

| Skill | Role |
| --- | --- |
| `live-wallpaper` | The workflow, the interview, the quality bar, and the project template (all scripts) |
| `wallpaper-setup` | Install Blender / ffmpeg / Lively, create the project, fetch assets, check the GPU |
| `wallpaper-car` | Pick a model, inspect materials and UVs, match the spec (paint, calipers, true wheel axles, mirrors, lights, interior, beads) |
| `wallpaper-world` | The looping world: scrolling road tiles, periodic textures, wet road, sea, surf, rocks, hills, sky, sun, haze |
| `wallpaper-driver` | A scanned person at the wheel, wrist angles, sunglasses, seatbelt, hair strands and wind |
| `wallpaper-render` | Orbit camera, test frames, long render (pause and resume), seam check, encoding, phone cut |
| `wallpaper-lively` | Lively packaging, applying to every monitor, credits, delivery folder |

## FAQ

**Other cars?** Yes. Any car model you can find on Sketchfab. `wallpaper-car` teaches Claude to inspect a new model
and find its paint, glass, wheels and mirrors, then match your spec. This was tested once from an empty folder with a
BMW M4 (G82): Claude reached test stills using only this skill, in about an hour of work plus the waits for
downloads and answers. The problems it met are fixed in v1.0.1. Expect the car to need the most attention: every
model names and splits its parts differently.

**No NVIDIA card?** `gpu.py` picks CUDA, HIP (AMD), Metal (Apple) or oneAPI (Intel), else the CPU (slow; draft at
lower resolution or samples first).

**Without Lively?** Yes. The result is a plain mp4: use it with any video-wallpaper app (e.g. Wallpaper Engine) or
on a phone.

**Why so slow?** Every frame is fully path traced (reflections, refraction, aerial haze, motion blur); that is where
the realism comes from. Draft at half size first.

## License and credits

- Code and documentation in this repo: [MIT License](LICENSE), © 2026 hlps100239.
- The sample results (images, videos, the wallpaper in Releases) use Ddiaz Design's car model (CC BY-NC-SA 4.0), so
  the samples are also licensed **CC BY-NC-SA 4.0**, non-commercial use only.
- Full third-party credits: [CREDITS.md](CREDITS.md). This repo ships no third-party model files; users download them
  from the original sites.
- Car makers' names and logos belong to their owners; the sample is a fan render, not affiliated with any maker.

Author: [hlps100239](https://github.com/hlps100239)
