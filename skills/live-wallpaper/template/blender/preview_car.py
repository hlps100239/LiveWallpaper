import bpy, math, sys
from mathutils import Vector
OUT = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
import os; from pathlib import Path
bpy.ops.import_scene.gltf(filepath=os.environ.get("CAR_GLB", str(Path(__file__).resolve().parent.parent / "assets" / "model" / "car.glb")))
root = bpy.data.objects["Sketchfab_model"]
root.scale = (100, 100, 100)
root.rotation_euler = (math.radians(90), 0, math.radians(180))   # glTF root already has +90X; keep, add 180 about Z
bpy.context.view_layer.update()
sc = bpy.context.scene
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.37, 0.4, 1)
ld = bpy.data.lights.new("key", "AREA"); ld.energy = 3000; ld.size = 6
lo = bpy.data.objects.new("key", ld); lo.location = (3, -2, 6); lo.rotation_euler = (math.radians(30), math.radians(20), 0); sc.collection.objects.link(lo)
fl = bpy.data.meshes.new("floor"); fl.from_pydata([(-20,-20,0),(20,-20,0),(20,20,0),(-20,20,0)], [], [(0,1,2,3)])
sc.collection.objects.link(bpy.data.objects.new("floor", fl))
cd = bpy.data.cameras.new("c"); cd.lens = 50; cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
t = bpy.data.objects.new("t", None); t.location = (0, 0, 0.6); sc.collection.objects.link(t)
tr = cam.constraints.new("TRACK_TO"); tr.target = t; tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.device = "GPU"
p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices()
for d in p.devices: d.use = d.type == "OPTIX"
sc.render.resolution_x, sc.render.resolution_y = 800, 450
views = {"front34": (5.5, 6.5, 2.2), "side": (8.5, 0, 1.0), "rear34": (-5.5, -6.5, 2.4), "top": (4.0, 3.0, 7.0)}
for name, loc in views.items():
    cam.location = loc
    sc.render.filepath = f"{OUT}/car_{name}.png"
    bpy.ops.render.render(write_still=True)
