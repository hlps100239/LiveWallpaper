"""Studio views of the car at the configurator angles, for checking against the PDF renders.
blender -b scene.blend -P gpu.py -P studio.py   (writes tests/studio/*.png; VIEWS=side,top picks views)
Car-agnostic: the views are in the car frame. REF598=1 adds the reference car's spec-photo camera."""
import math
import os
import bpy
from mathutils import Vector

sc = bpy.context.scene
for ob in sc.objects:                                   # only the car and its lights
    keep = ob.name.startswith(("Car", "Sketchfab", "spin_", "headlight", "SoftTop", "SideGlass", "Script")) or \
        any(p and p.name.startswith(("Car", "Sketchfab", "spin_")) for p in [ob.parent, ob.parent and ob.parent.parent])
    if ob.type in ("MESH", "LIGHT", "EMPTY", "CURVE", "FONT") and not keep and ob.name not in ("Drone",):
        ob.hide_render = True
for ob in sc.objects:                                   # everything under the car stays
    p = ob
    while p:
        if p.name == "Car":
            ob.hide_render = False
            break
        p = p.parent
w = sc.world.node_tree
bg = w.nodes["Background"]
for l in list(bg.inputs["Color"].links):
    w.links.remove(l)
# configurator-style studio (as x598): black surround, a big softbox overhead and two strip lights
bg.inputs["Color"].default_value = (0.5, 0.5, 0.52, 1)
bg.inputs["Strength"].default_value = 0.02
for name, size, energy, loc, rot in (("Softbox", (7.0, 3.5), 2600.0, (0, 0, 5.5), (0, 0, 0)),
                                     ("StripR", (0.6, 6.0), 900.0, (5.5, 0, 2.2), (0, math.radians(70), 0)),
                                     ("StripL", (0.6, 6.0), 900.0, (-5.5, 0, 2.2), (0, math.radians(-70), 0))):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape, (ld.size, ld.size_y), ld.energy = "RECTANGLE", size, energy
    lo = bpy.data.objects.new(name, ld)
    lo.location, lo.rotation_euler = loc, rot
    sc.collection.objects.link(lo)
me = bpy.data.meshes.new("floor")
me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
fm = bpy.data.materials.new("StudioFloor")
fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
me.materials.append(fm)
sc.collection.objects.link(bpy.data.objects.new("floor", me))
sc.view_settings.exposure = 0.0
sc.render.use_motion_blur = False
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1280, 720, 100
sc.frame_set(10)
car = bpy.data.objects["Car"]
C = car.matrix_world
cam = sc.camera
cam.constraints.clear()
cam.parent = None
cam.animation_data_clear()
cam.data.dof.use_dof = False
views = {   # name: (camera pos in car frame, look-at in car frame, lens)
    "side": ((-9.0, 0.0, 0.75), (0, 0.0, 0.55), 70),
    "front34": ((4.2, 5.0, 1.0), (0, 0.6, 0.55), 40),
    "rear34": ((-3.6, -5.2, 1.25), (0, -0.8, 0.6), 40),
    "top": ((-4.5, 5.5, 6.5), (0, 0.0, 0.4), 40),
    "wheel": ((-3.0, 1.6, 0.55), (-0.85, 1.25, 0.36), 50),
    "rear": ((0.0, -6.5, 0.9), (0, -2.0, 0.6), 50),
    "rwheel": ((3.0, 1.6, 0.55), (0.85, 1.25, 0.36), 50),
}
# ref598 [model]: the reference car's PDF side render (page 598) solved from its wheel centres in that image (px).
# For another car, measure the wheel centres in your own spec side view and replace the pixel numbers, or set VIEWS.
if os.environ.get("REF598") == "1":
    inv = C.inverted()
    (_, yr, zr), (_, yf, _) = (inv @ bpy.data.objects[n].matrix_world.translation for n in ("3DWheel Rear L", "3DWheel Front L"))
    kpx = (1419.0 - 518.5) / (yf - yr)                              # px per metre at the near flank
    D = 15.2
    views["ref598"] = ((0.9 + D, (yr + yf) / 2 - (968.75 - 960) / kpx, zr + (644.5 - 540) / kpx),
                       (0.0, (yr + yf) / 2 - (968.75 - 960) / kpx, zr + (644.5 - 540) / kpx), kpx * D / 1920 * 36)
out = bpy.path.abspath("//tests/studio/")
only = os.environ.get("VIEWS")
for name, (pos, at, lens) in views.items():
    if only and name not in only.split(","):
        continue
    p, a = C @ Vector(pos), C @ Vector(at)
    cam.location = p
    cam.rotation_euler = (a - p).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.sensor_width = 36.0
    cam.data.sensor_fit = "HORIZONTAL"
    sc.render.resolution_x, sc.render.resolution_y = (1920, 1080) if name == "ref598" else (1280, 720)
    sc.render.filepath = out + name + ".png"
    bpy.ops.render.render(write_still=True)
    print("wrote", name)
