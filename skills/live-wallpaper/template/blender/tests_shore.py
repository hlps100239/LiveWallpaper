"""Shore close-up for review: blender -b scene.blend -P gpu.py -P tests_shore.py  (env FRAME, OUT)"""
import bpy, os
from mathutils import Vector
sc = bpy.context.scene
sc.frame_set(int(os.environ.get("FRAME", 10)))
sc.render.use_motion_blur = False
sc.cycles.samples = 64
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 960, 540, 100
cd = bpy.data.cameras.new("Shore")
cd.lens, cd.clip_end = 30.0, 20000.0
cam = bpy.data.objects.new("Shore", cd)
sc.collection.objects.link(cam)
sc.camera = cam
p, t = Vector((6.3, -4.0, 3.0)), Vector((26.0, 22.0, -6.0))
cam.location = p
cam.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = os.environ.get("OUT", "//tests/shore.png")
bpy.ops.render.render(write_still=True)
