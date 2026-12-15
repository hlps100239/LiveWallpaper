"""9:16 phone version of the same loop: 1080x1920, the same orbit pulled back and up so the whole car fits the
narrow frame, lens shifted so the car sits a little below centre (clock and widgets up top).

  blender -b scene.blend -P gpu.py -P vertical.py -o "//frames_v/v_####" -s 10 -e 969 -a
  VCHECK=1 blender -b scene.blend -P vertical.py            print how much of the frame width the car takes, no render
"""
import math
import os

import bpy
from bpy_extras.object_utils import world_to_camera_view

F = 960
CAR_X = 1.8
CONF = dict(KA=1.15, KB=0.9, DH=0.6, L0=20.0, L2=5.0, TY=0.1, SHIFT=0.07)   # orbit scale abeam / fore-aft, extra
# height, lens (36 mm sensor across the 1920 px height) = L0 + L2 cos 2th, aim point along the car, lens shift (+ = car lower)

sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
cam = sc.camera
cd = cam.data
cd.sensor_fit = "AUTO"
tgt = bpy.data.objects["CamTarget"]


def keys(KA, KB, DH, L0, L2, TY, SHIFT):
    cd.shift_y = SHIFT
    tgt.location.y = TY
    cam.animation_data_clear()
    cd.animation_data_clear()
    for fr in range(-2, F + 30):                                   # same keys as scene.py, reshaped
        u = ((fr - 10) % F) / F + 0.106
        th = 2 * math.pi * u - 0.15 * math.sin(4 * math.pi * u)
        a = KA * (4.45 + 0.35 * math.sin(th))
        b = KB * (7.3 + 0.3 * math.cos(th))
        h = 2.35 + DH + 1.15 * math.cos(th) + 0.1 * math.cos(2 * th)
        cam.location = (CAR_X - a * math.sin(th), -b * math.cos(th), h)
        cam.keyframe_insert("location", frame=fr)
        cd.lens = L0 + L2 * math.cos(2 * th)
        cd.keyframe_insert("lens", frame=fr)
    for ob in (cam, cd):
        act = ob.animation_data.action
        fcs = list(act.fcurves) if hasattr(act, "fcurves") else \
            [c for l in act.layers for st in l.strips for cb in st.channelbags for c in cb.fcurves]
        for fc in fcs:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


if not os.environ.get("VCHECK"):
    keys(**CONF)
else:                       # VCHECK="KA,KB,DH,L0,L2,TY,SHIFT;..." : car extent in the frame for each candidate
    car = bpy.data.objects["Car"]
    pts = []
    for o in car.children_recursive:
        if o.type == "MESH" and any(k in o.name for k in ("Paint_Geo", "Window_Geo", "Base_Geo")):
            pts += [o.matrix_world @ v.co for v in list(o.data.vertices)[::40]]
    for c in os.environ["VCHECK"].split(";"):
        keys(**dict(zip(CONF, map(float, c.split(",")))))
        rows = []
        for fr in range(10, 970, 40):
            sc.frame_set(fr)
            uv = [world_to_camera_view(sc, cam, p) for p in pts]
            xs, ys = [p.x for p in uv], [p.y for p in uv]
            rows.append(f"{fr}:{min(xs):.2f}-{max(xs):.2f}/{min(ys):.2f}-{max(ys):.2f}")
        print("CONF", c, "\n  " + "  ".join(rows))
    bpy.ops.wm.quit_blender()
