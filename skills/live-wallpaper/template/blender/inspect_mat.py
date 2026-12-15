import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
import os; from pathlib import Path
bpy.ops.import_scene.gltf(filepath=os.environ.get("CAR_GLB", str(Path(__file__).resolve().parent.parent / "assets" / "model" / "car.glb")))
users = {}
for o in bpy.data.objects:
    if o.type == "MESH":
        for s in o.material_slots:
            if s.material: users.setdefault(s.material.name, []).append(o.name.split("_Geo")[0].replace("gts:", "")[:22])
for m in bpy.data.materials:
    short = m.name.replace("gtsPorsche_911Targa4GTSRewardRecycled_2025", "")
    links = []
    for l in m.node_tree.links:
        if l.from_node.type == "TEX_IMAGE":
            links.append(f"{l.from_node.image.name}.{l.from_socket.name}->{l.to_node.type}.{l.to_socket.name}")
    print("MAT", short, "| users:", sorted(set(users.get(m.name, []))), "|", m.blend_method if hasattr(m,'blend_method') else '', "|", links)
for im in bpy.data.images:
    im.filepath_raw = f"//tests/tex/{im.name}.png"; im.file_format = "PNG"
    try: im.save()
    except Exception as e: print("save fail", im.name, e)
