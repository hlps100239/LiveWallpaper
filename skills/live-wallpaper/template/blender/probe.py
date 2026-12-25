"""Probe a new car model before adapting car.py: which material is what, and where, in the car frame.
Imports assets/model/car.glb (or CAR_GLB), normalises it (LENGTH metres long, nose to +y, centred, wheels on z 0),
prints each material's face count, box and texture links, then renders with Workbench (about a second an image):

  blender -b -P probe.py                                  every material in red on a grey car, 3 views each
                                                          -> tests/probe/<material>_<fl|rr|top>.png
  VIEW="-2.5,0.4,1.1;-0.4,0.3,0.9" blender -b -P probe.py one view, camera;target in the car frame -> OUT

Env: LENGTH  real car length in m from the spec (default 4.5); car.py must scale by the same factor
     FLIP=0  if the model's nose already points to +y (glTF cars usually face -y in Blender, hence the default 1)
     ORTHO=s orthographic VIEW of width s m (side: VIEW="-6,0,0.7;0,0,0.7" ORTHO=5.2, top: "0,0,6;0,0,0" ORTHO=5.2)
     COL="Material.028=1,0,0;..."  colours for VIEW (the rest grey);  HIDE="mat,..."  hide objects made of those
     GLASS="mat,..."  hidden in the sweep so the cabin shows (default: transmissive or alpha materials)
     OUT=tests/probe/view.png;  TEX=1 also saves every texture to tests/tex/ (to read UV atlases)
"""
import math
import os
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
GLB = os.environ.get("CAR_GLB", str(HERE.parent / "assets" / "model" / "car.glb"))
LENGTH = float(os.environ.get("LENGTH", "4.5"))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]


def bbox(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


lo, hi = bbox(meshes)
k = LENGTH / (hi.y - lo.y)
c = (lo + hi) / 2
T = (Matrix.Rotation(math.pi, 4, "Z") if os.environ.get("FLIP", "1") == "1" else Matrix()) @ Matrix.Scale(k, 4) \
    @ Matrix.Translation((-c.x, -c.y, -lo.z))
for o in bpy.data.objects:
    if o.parent is None:
        o.matrix_world = T @ o.matrix_world
bpy.context.view_layer.update()
lo, hi = bbox(meshes)
print(f"scale x{k:.5f}  box {tuple(round(v, 3) for v in lo)} .. {tuple(round(v, 3) for v in hi)}")
print("nose must be at +y: check tests/probe/*_fl.png shows the front-left corner; if not, rerun with FLIP=0")

users = {}
for o in meshes:
    for s in o.material_slots:
        if s.material and o not in users.setdefault(s.material.name, []):
            users[s.material.name].append(o)
for name, objs in sorted(users.items()):
    pts = []
    for o in objs:
        mi = {i for i, s in enumerate(o.material_slots) if s.material and s.material.name == name}
        pts += [o.matrix_world @ p.center for p in o.data.polygons if p.material_index in mi]
    if not pts:
        continue
    a = Vector([min(p[i] for p in pts) for i in range(3)])
    b = Vector([max(p[i] for p in pts) for i in range(3)])
    m = bpy.data.materials[name]
    tex = sorted({f"{l.from_node.image.name}->{l.to_socket.name}" for l in m.node_tree.links
                  if l.from_node.type == "TEX_IMAGE" and l.from_node.image}) if m.node_tree else []
    print(f"MAT {name[:28]:28s} faces {len(pts):7d} objs {len(objs):3d}  x {a.x:+.2f}..{b.x:+.2f}  "
          f"y {a.y:+.2f}..{b.y:+.2f}  z {a.z:+.2f}..{b.z:+.2f}  {tex}")


def see_through(m):
    b = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    return bool(b) and (b.inputs["Transmission Weight"].default_value > 0.5 or b.inputs["Alpha"].default_value < 0.9
                        or getattr(m, "surface_render_method", "") == "BLENDED")


GLASS = set(filter(None, os.environ.get("GLASS", "").split(","))) or {m.name for m in bpy.data.materials if see_through(m)}
print("glass (hidden in the sweep):", sorted(GLASS))
if os.environ.get("TEX") == "1":
    (HERE / "tests" / "tex").mkdir(parents=True, exist_ok=True)
    for im in bpy.data.images:
        im.filepath_raw, im.file_format = str(HERE / "tests" / "tex" / f"{im.name}.png"), "PNG"
        try:
            im.save()
        except RuntimeError as e:
            print("texture not saved:", im.name, e)

sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light, sc.display.shading.color_type = "STUDIO", "MATERIAL"
sc.display.shading.show_specular_highlight = False
sc.world = bpy.data.worlds.new("w")
sc.world.color = (1, 1, 1)
cd = bpy.data.cameras.new("c")
cd.clip_start = float(os.environ.get("CLIP", "0.01"))
cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam)
sc.camera = cam


def shoot(pos, at, path):
    cam.location = pos
    cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(HERE / path)
    bpy.ops.render.render(write_still=True)


if os.environ.get("VIEW"):
    col = {}
    for kv in filter(None, os.environ.get("COL", "").split(";")):
        n, rgb = kv.split("=")
        col[n] = (*(float(x) for x in rgb.split(",")), 1.0)
    hide = set(filter(None, os.environ.get("HIDE", "").split(",")))
    for m in bpy.data.materials:
        m.diffuse_color = col.get(m.name, (0.6, 0.6, 0.6, 1))
    for o in meshes:
        o.hide_render = all(s.material and s.material.name in hide for s in o.material_slots)
    if os.environ.get("ORTHO"):
        cd.type, cd.ortho_scale = "ORTHO", float(os.environ["ORTHO"])
    else:
        cd.lens = 50
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    pos, at = ([float(x) for x in s.split(",")] for s in os.environ["VIEW"].split(";"))
    shoot(pos, at, os.environ.get("OUT", "tests/probe/view.png"))
else:
    cd.lens = 40
    sc.render.resolution_x, sc.render.resolution_y = 560, 315
    L = LENGTH / 4.8                                         # framing scales with the car
    views = {"fl": ((-4.6 * L, 5.2 * L, 1.8), (0, 0.3, 0.6)), "rr": ((4.6 * L, -5.2 * L, 2.0), (0, -0.3, 0.6)),
             "top": ((0.0, 0.4, 6.5 * L), (0, 0.0, 0.5))}
    for name in sorted(users):
        for m in bpy.data.materials:
            m.diffuse_color = (0.85, 0.05, 0.05, 1) if m.name == name else (0.55, 0.55, 0.55, 1)
        for o in meshes:
            o.hide_render = all(s.material and s.material.name in GLASS for s in o.material_slots) and name not in GLASS
        for v, (pos, at) in views.items():
            shoot(pos, at, f"tests/probe/{bpy.path.clean_name(name)}_{v}.png")
    print("probe done:", len(users), "materials, 3 images each in tests/probe/")
