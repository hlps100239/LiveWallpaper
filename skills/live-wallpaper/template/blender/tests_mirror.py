"""Mirror glass check on the built scene: blender -b scene.blend -P gpu.py -P tests_mirror.py
The cameras aim at the faces car.py gave the "MirrorGlass" material (left door mirror, interior mirror), wherever
they sit on this car; a mirror with no MirrorGlass faces is skipped.
APPLY=1 first runs car.py's mirror_glass on the loaded file (scene.blend built before it existed)."""
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(bpy.data.filepath).parent
sc = bpy.context.scene
car = bpy.data.objects["Car"]
ns = {"__file__": str(HERE / "car.py"), "sawtooth": None}
exec(compile((HERE / "car.py").read_text(encoding="utf-8"), "car.py", "exec"), ns)
if os.environ.get("APPLY"):
    ns["mirror_glass"](car, list(bpy.data.objects))
inv = car.matrix_world.inverted()
pts = [c[m == "MirrorGlass"] for c, m in (ns["face_data"](o, inv @ o.matrix_world) for o in car.children_recursive
                                         if o.type == "MESH" and o.data.polygons)]
P = np.vstack(pts) if pts else np.zeros((0, 3))
sc.frame_set(int(os.environ.get("FRAME", 850)))
sc.render.use_motion_blur = False
sc.cycles.samples = 64
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 540, 100
cd = bpy.data.cameras.new("Close")
cam = bpy.data.objects.new("Close", cd)
sc.collection.objects.link(cam)
sc.camera = cam
# (camera, look-at, lens, which glass, that glass's centre on the reference car), car frame
shots = {"mirror_l": ((-1.25, -1.3, 1.15), (-0.97, 0.36, 0.93), 55, P[:, 0] < -0.5, (-0.923, 0.29, 0.926)),
         "mirror_in": ((0.12, -0.45, 1.18), (-0.01, 0.27, 1.12), 40, np.abs(P[:, 0]) < 0.3, (-0.009, 0.277, 1.119))}
for name, (pos, look, lens, sel, ref) in shots.items():
    if not sel.any():
        print("no MirrorGlass faces for", name, "- skipped")
        continue
    d = Vector(P[sel].mean(0)) - Vector(ref)
    p, t = car.matrix_world @ (Vector(pos) + d), car.matrix_world @ (Vector(look) + d)
    cam.location = p
    cam.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler()
    cd.lens, cd.clip_start = lens, 0.01
    sc.render.filepath = os.environ.get("OUT", "//tests/") + name + ".png"
    bpy.ops.render.render(write_still=True)
