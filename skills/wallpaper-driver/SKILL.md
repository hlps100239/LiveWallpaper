---
name: wallpaper-driver
description: Put a photoreal driver in the car for the live-wallpaper pack - choose a professional rigged human scan (RenderPeople on Sketchfab), normalise the glb, seat it with IK on the car's seat, wheel and pedals, search natural wrist grips, wrap the fingers round the rim, add sunglasses and a 3-point seatbelt, grow real hair strands and make hair and shirt move in a looping wind, then bake to driver.blend. Use when the car needs a driver, or the driver looks wrong (hands, wrists, hair, clothes, belt).
---

# The driver

Files: `blender/driver.py` (build and pose), `blender/hair.py` (strands and wind), output `blender/driver.blend`.
`car.py` links every object in `driver.blend` under the car frame (`add_driver`). If the file is missing, the car
drives empty.

```sh
"$BLENDER" -b --factory-startup -P driver.py > logs/driver.log 2>&1     # about 1 min
# SUNGLASSES=0 leaves them off; WATCH=1 adds a steel watch (off by default, see below)
```

Rebuild `scene.blend` after every driver rebuild.

## 1. Who

Owners judge the person hard. A MakeHuman body was rejected ("badly modelled"), and so was an amateur scan ("ugly").
What passed is a professional photogrammetry scan with its own skeleton: RenderPeople "Eric Rigged 001 - Rigged 3D
Business Man" (free on Sketchfab, CC BY 4.0). He wears a white shirt, a pinstripe waistcoat and tie, dark trousers and
dress shoes, with 8K diffuse and normal maps and an 89-bone rig including fingers. Other RenderPeople free rigged scans
share the bone naming, so they should drop in with small changes. Ask the owner what look they want, then pick a
scan to match.

## 2. Normalising the glb (driver.py does this)

- The RenderPeople glb is in **centimetres** and ships a **non-rest pose** (bone offsets around 185). The fix: apply
  the Armature modifier, `pose.armature_apply`, scale by 0.01, `transform_apply` both objects, then add the Armature
  modifier back. If you skip this, the body tears as soon as bones are edited.
- A stray icosphere ships in the file. Take the mesh that has the Armature modifier and delete the others.
- glTF leaves bone tails arbitrary. In edit mode, move each chain bone's tail onto its child joint (safe while the pose
  is at identity).
- If the material comes in as Emission (unlit), replace it with Principled BSDF.

## 3. Seating (constants at the top of driver.py, in car-local metres) [car-specific]

| Constant | Reference value | Meaning |
| --- | --- | --- |
| `H_POINT` | (-0.36, -0.27, 0.395) | Hip-joint centre on the seat cushion (left-hand drive: driver at -x) |
| `TRUNK_TILT` | 6° | Trunk leans back onto the backrest |
| `WHEEL_C`, `WHEEL_N`, `WHEEL_R` | (-0.35, 0.255, 0.765) + pull, normal (0, -0.964, 0.266), 0.17 m | Steering wheel centre, rim plane normal, rim radius |
| `WHEEL_PULL` | 0.05 | Must equal `car.py`'s `WHEEL_PULL`: the wheel is slid out on its column for the arm reach |
| `ANKLE_L`, `ANKLE_R` | (-0.47, 0.50, 0.19), (-0.24, 0.47, 0.20) | Left foot on the dead pedal, right on the throttle |
| `ANCHOR_UP` | (-0.70, -0.52, 0.96) | Upper seatbelt anchor on the B-pillar |
| `DRIVER_SCALE` (env) | 1.0 | Eric is 1.86 m tall; below 1 for a low roof |

For a new car, measure these from the car model: render a top and side orthographic view of the cabin (`probe.py` with
`VIEW`, `ORTHO` and `HIDE`, see its docstring). The driver's arms are about 0.50 m long. If IK cannot reach the rim with
bent elbows, pull the wheel. The elbow and knee hints move with `H_POINT`.

**Closed roof:** the reference car is open, so a coupe can put his head through the headliner. `car.py` prints the gap when
it links the driver, and warns below 2 cm. Lower `H_POINT` z, then raise `TRUNK_TILT`, then set `DRIVER_SCALE`. (The M4 coupe
test needed 18° and 0.95 for a 2.4 cm gap.)

## 4. Hands and wrists

- IK pulls wrists and ankles to their targets. Each hand frame (d = wrist to knuckles, n = out of the palm, l = thumb
  side) is squared to the rim, and each finger is aimed joint by joint round the rim, about 2.7 cm from the rim's centre line.
- **Wrists:** for each hand the script grid-searches the grip: clock position 72-96° (a natural 9-and-3), knuckles round
  the front of the rim (gamma), and roll (phi). The cost targets **about 18° wrist extension and 4° ulnar deviation**,
  with hard penalties outside -5..40° and -8..18°. Forearm roll is shared a third each between lowerarm, the
  `lowerarm_twist` bone and the hand. A hand-picked orientation looked broken to the owner.
- **Watch:** the scan's shirt cuff covers the wrist up to 3 cm past the joint. A watch there renders as floating
  cubes or swallows the cuff, so it is off by default.

## 5. Accessories

- **Sunglasses:** modelled from the eye positions (superellipse lenses, frame tube). The lens centres sit wider than the
  eyes, to leave a 17 mm bridge, and the script slides the frame forward until it clears the skin. Check the printed
  `sunglasses: skin gap` (it should end at 2.5 mm) and the `face` close-up: a frame sunk into the brow looks like stray
  drops between the lenses.
- **Seatbelt (3-point):** a ribbon from the upper anchor across the chest to the buckle and across the lap. Find the
  body surface by casting back along the belt direction from 40 cm out, ignoring hits above shoulder height + 5 cm
  (the head, cap brims and unreliable scan normals pulled the belt inside the body).

## 6. Hair and wind (hair.py)

The scan's hair is a painted shell, which cannot move. In an open car, frozen hair and clothes looked wrong.
- `grow_hair`: about 60k Blender Curves strands, planted on hair-dark texels of the scalp and swept back (about 8 cm on
  top at the front, 6 cm at the crown, 2 cm at the sides and nape), with little lift and clumping. Too much lift made a
  "fur hat".
- `hair_material`: Principled Hair, melanin 0.9, redness 0.35. Light or orange read as fake.
- `wind_hair(ob, centre, lean=0.010, sway=0.030, flutter=0.012)`: a geometry-nodes deformer driven by **looping 4D
  noise** (a circle in the 4th dimension over the loop), so frame 970 equals frame 10 exactly. It has layers for
  locks, tips and gusts. Target motion: tips about 3 mm a frame on average (p95 8 mm). The seam step should equal a
  normal step.
- `shirt_wind(body, mask, amp=0.012)`: the shirt ripples along its normal where a mask allows (light, unsaturated
  texels, away from the belt and hands), with the same looping noise.

## 7. Output and checks

The posed scan is baked to static meshes in car-local coordinates (+y forward, z up, metres) with the hair and the
wind deformers, and saved to `driver.blend`. Check with close-ups (`tests_closeup.py`): hands on the rim from the
front, the side and above; the wrists; the face; the belt; the hair at frames 10, 16, 22, 28. Then check the main
camera at half size.
