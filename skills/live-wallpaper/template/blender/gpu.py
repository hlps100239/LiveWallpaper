"""Run with EVERY render (-P gpu.py).  Cycles device preferences live outside the .blend: without this script
Blender silently renders on the CPU (about 7x slower on an RTX 3080).
Picks the first available backend: OPTIX (NVIDIA RTX), CUDA, HIP (AMD), METAL (Apple), ONEAPI (Intel).
  GPU_BACKEND=CUDA   force a backend          RES_PCT=50   quick look at half size
"""
import os
import bpy

p = bpy.context.preferences.addons["cycles"].preferences
order = [os.environ["GPU_BACKEND"]] if os.environ.get("GPU_BACKEND") else ["OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"]
sc = bpy.context.scene
for kind in order:
    try:
        p.compute_device_type = kind
    except TypeError:
        continue
    p.get_devices()
    gpus = [d for d in p.devices if d.type == kind]
    if gpus:
        for d in p.devices:
            d.use = d.type == kind
        sc.cycles.device = "GPU"
        break
else:
    sc.cycles.device = "CPU"
if os.environ.get("RES_PCT"):
    sc.render.resolution_percentage = int(os.environ["RES_PCT"])
print("render device:", sc.cycles.device, [d.name for d in p.devices if d.use])
