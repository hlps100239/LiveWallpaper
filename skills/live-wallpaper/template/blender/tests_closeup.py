"""Close-up stills of the driver for review: blender -b scene.blend -P gpu.py -P tests_closeup.py
The shots were framed on the reference car and follow the top of the driver's head (car.py driver_top), so they fit
another car's seat too.  Env: FRAME (10), SHOTS=face,hands (default all), OUTDIR (//tests/)."""
import os
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(bpy.data.filepath).parent
ns = {"__file__": str(HERE / "car.py"), "sawtooth": None}
exec(compile((HERE / "car.py").read_text(encoding="utf-8"), "car.py", "exec"), ns)
HEAD_REF = Vector((-0.333, -0.271, 1.291))          # head top (hair) in the reference car, car frame
sc = bpy.context.scene
sc.frame_set(int(os.environ.get("FRAME", 10)))
car = bpy.data.objects["Car"]
drv = bpy.data.collections.get("Driver")
top = ns["driver_top"](list(drv.objects)) if drv else None
shift = car.matrix_world.inverted() @ top - HEAD_REF if top else Vector()
print("close-ups shifted by", tuple(round(v, 3) for v in shift))
sc.render.use_motion_blur = False
sc.cycles.samples = 96
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
cam_d = bpy.data.cameras.new("Close")
cam = bpy.data.objects.new("Close", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
shots = {
    "front34": ((-1.55, 1.05, 1.30), (-0.36, -0.15, 0.95), 50),
    "side": ((-2.4, -0.25, 1.15), (-0.36, -0.15, 0.95), 40),
    "top": ((-0.30, -1.70, 2.20), (-0.36, -0.05, 0.85), 40),
    "watch": ((-1.00, 0.55, 1.05), (-0.58, 0.13, 0.81), 135),
    "face": ((-0.55, 0.55, 1.12), (-0.36, -0.20, 1.08), 85),
    "wrist": ((-0.80, -0.12, 1.12), (-0.60, 0.14, 0.82), 70),
    "hands": ((0.10, -0.40, 1.30), (-0.36, 0.16, 0.82), 32),
    "head": ((-1.30, 0.35, 1.42), (-0.35, -0.29, 1.12), 70),
}
only = os.environ.get("SHOTS")
out = os.environ.get("OUTDIR", "//tests/")
for name, (pos, look, lens) in shots.items():
    if only and name not in only.split(","):
        continue
    p = car.matrix_world @ (Vector(pos) + shift)
    t = car.matrix_world @ (Vector(look) + shift)
    cam.location = p
    cam.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler()
    cam_d.lens = lens
    cam_d.clip_start = 0.01
    sc.render.filepath = out + "close_" + name + ".png"
    bpy.ops.render.render(write_still=True)
    print("SHOT", name)
