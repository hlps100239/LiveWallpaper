# Quality bar

What a car owner rejected across five rounds of reviews of the reference wallpaper, and what they asked for
instead. Treat these as defaults. The owner you work for may want something else, and their words win.

## Rejected approaches

| Attempt | What the owner said was wrong |
| --- | --- |
| AI-generated video loop | Cuts every ~1.8 s; the car "melts" and changes between shots; garbled lettering; oil-paint road from AI upscaling |
| 2.5D: one car still over an animated background | "Looks like a picture on a moving background"; too bright |
| First Blender cut, rain at night | Street lamps far too dense (one every 16 m); warm grade; rain slanting backwards; car and road too dry and clean; an added soft top that did not join the body; a camera that kept wobbling (it made the owner dizzy) |
| After-rain cut | Tyre spray looked like smoke; dashboard flat; far road blurred and flickered when the camera lined up with it; bonnet beads read as "signal noise"; body too dark; wheels wobbled as if bent |
| Night after rain, round 3 | Black Targa bar looked like rubber; beads too small and dense ("scary"); far road flicker (biggest complaint); trees-only roadside eerie; sky like a painted backdrop with no light source; same wet pattern everywhere; guardrail posts too dense; empty car strange; no sense of speed |
| Driver from MakeHuman / MPFB | "The person is badly modelled": wants a professional scan |
| Amateur photogrammetry scan in a hoodie | "The person is ugly": wants a handsome, wealthy-looking man |
| Dusk, round 4 | Wrists bent wrongly on the wheel; hair and clothes frozen in an open car; mirrors were plain silver plates; scenery grew gloomy - forest on what looked like wetland |

## What they wanted

**Realism**
- Real 3D: a real car model matched to the spec sheet in every visible detail (paint, wheels, calipers, badges,
  lights, interior colour, roof state), a real 3D environment, parallax, a moving camera.
- Built from professional assets: Poly Haven PBR textures and scanned plants; a professional human scan.
- Nothing grainy, sparkling or flickering. If an effect cannot be made clean (spray, rain, droplets that alias), drop it.

**Mood**
- Moody and fairly dim, but bright enough to read the body lines and the cabin.
- Cool tone at night; at dusk the warm sun is the only warm thing.
- Reference final look: dusk just after rain, no rain falling. Wet road with patches drying at different rates,
  standing water only in the ruts and on the shoulder, sparse big water beads on the car with their own glints.
- An open, pleasant landscape: sea on one side with the sun making a golden path on the water, surf on dark wet rocks,
  green slopes and distant mountain ranges on the other side. Not dense forest, not swamp.
- Sparse street lamps (40 m or more apart), sparse guardrail posts.

**Motion**
- A manufacturer's launch-film drone: one smooth, slow orbit per loop that shows the tail, both flanks and the nose.
  No shake, no roll, no multi-frequency wobble.
- A sense of speed (the world scrolls at about 90 km/h) while staying calm.
- An open car must have a driver, and the driver's hair and shirt must move in the wind.

**Delivery**
- A seamless loop: no cut, no jump at the seam (check it numerically).
- High quality without an abnormal bitrate: x264 CRF 19, maxrate 16M at 2560x1440 (about 13-16 Mbps).
- Applied to every monitor. A 9:16 phone version of the same loop.

## How to apply it

- Show the owner test frames and contact sheets before the long render; describe the trade-offs (render time).
- When they reject something, fix the cause, not the symptom, and re-check the whole frame set, not one still.
- Keep the brightness they approved when they only ask to change the hue.
