import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import os; from pathlib import Path
bpy.ops.import_scene.gltf(filepath=os.environ.get("CAR_GLB", str(Path(__file__).resolve().parent.parent / "assets" / "model" / "car.glb")))
obs = [o for o in bpy.context.scene.objects]
print("NOBJ", len(obs))
lo = Vector((1e9,)*3); hi = Vector((-1e9,)*3)
for o in obs:
    if o.type != "MESH": 
        print("OBJ", o.type, o.name, o.parent.name if o.parent else "-")
        continue
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    l = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    h = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    lo = Vector(map(min, lo, l)); hi = Vector(map(max, hi, h))
    mats = ",".join(s.material.name for s in o.material_slots if s.material)
    print("MESH %-40s v=%6d c=(%.2f,%.2f,%.2f) size=(%.2f,%.2f,%.2f) mats=%s" % (o.name[:40], len(o.data.vertices),
          *( (l+h)/2 ), *(h-l), mats))
print("BBOX", tuple(round(c,3) for c in lo), tuple(round(c,3) for c in hi))
for m in bpy.data.materials:
    b = m.node_tree.nodes.get("Principled BSDF") if m.node_tree else None
    tex = [n.image.name for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] if m.node_tree else []
    if b:
        c = b.inputs["Base Color"].default_value
        print("MAT %-35s col=(%.2f,%.2f,%.2f) met=%.2f rough=%.2f alpha=%.2f tex=%s" % (m.name[:35], c[0], c[1], c[2],
              b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value, tex))
    else:
        print("MAT", m.name, "no principled", tex)
for im in bpy.data.images:
    print("IMG", im.name, tuple(im.size))
