"""Mirror glass check on the built scene: blender -b scene.blend -P gpu.py -P tests_mirror.py
APPLY=1 first runs car.py's mirror_glass on the loaded file (scene.blend built before it existed)."""
import os
from pathlib import Path
import bpy
from mathutils import Vector
HERE = Path(bpy.data.filepath).parent
sc = bpy.context.scene
car = bpy.data.objects["Car"]
if os.environ.get("APPLY"):
    ns = {"__file__": str(HERE / "car.py"), "sawtooth": None}
    exec(compile((HERE / "car.py").read_text(encoding="utf-8"), "car.py", "exec"), ns)
    ns["mirror_glass"](car, list(bpy.data.objects))
sc.frame_set(int(os.environ.get("FRAME", 850)))
sc.render.use_motion_blur = False
sc.cycles.samples = 64
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 540, 100
cd = bpy.data.cameras.new("Close")
cam = bpy.data.objects.new("Close", cd)
sc.collection.objects.link(cam)
sc.camera = cam
shots = {"mirror_l": ((-1.25, -1.3, 1.15), (-0.97, 0.36, 0.93), 55),
         "mirror_in": ((0.12, -0.45, 1.18), (-0.01, 0.27, 1.12), 40)}
for name, (pos, look, lens) in shots.items():
    p, t = car.matrix_world @ Vector(pos), car.matrix_world @ Vector(look)
    cam.location = p
    cam.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler()
    cd.lens, cd.clip_start = lens, 0.01
    sc.render.filepath = os.environ.get("OUT", "//tests/") + name + ".png"
    bpy.ops.render.render(write_still=True)
