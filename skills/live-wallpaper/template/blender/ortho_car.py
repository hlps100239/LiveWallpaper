import bpy, math, sys
from mathutils import Matrix
OUT = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
import os; from pathlib import Path
bpy.ops.import_scene.gltf(filepath=os.environ.get("CAR_GLB", str(Path(__file__).resolve().parent.parent / "assets" / "model" / "car.glb")))
root = bpy.data.objects["Sketchfab_model"]
root.matrix_world = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Scale(100, 4) @ root.matrix_world
sc = bpy.context.scene
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.6, 0.6, 0.6, 1)
cd = bpy.data.cameras.new("c"); cd.type = "ORTHO"; cd.ortho_scale = 3.2
cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = "CYCLES"; sc.cycles.samples = 16; sc.cycles.device = "GPU"
p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices()
for d in p.devices: d.use = d.type == "OPTIX"
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
# side: camera on -X looking +X; image right = +Y? (looking +X with up Z: right = -Y)
cam.location = (-5, 0, 0.75); cam.rotation_euler = (math.radians(90), 0, math.radians(-90))
sc.render.filepath = f"{OUT}/ortho_side.png"; bpy.ops.render.render(write_still=True)
cam.location = (0, 0, 5); cam.rotation_euler = (0, 0, 0)
sc.render.filepath = f"{OUT}/ortho_top.png"; bpy.ops.render.render(write_still=True)
