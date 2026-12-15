"""Coast road at dusk just after the rain, a drone orbiting the open-top Viola 911 Targa 4 GTS like a launch film.

  blender -b --factory-startup -P scene.py            build scene.blend
Every visible thing is periodic: the world repeats every TILE metres = one loop at V, the wheels and the camera
orbit close on the loop.  Nothing repeats on screen within the 32 s.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).parent
PROJ = HERE.parent
FPS = 30
T = 32.0                    # loop, s: one slow orbit
F = round(T * FPS)          # 960 frames
V = 25.0                    # m/s (90 km/h)
LOOP = V * T                # 800 m per loop
TILE = LOOP                 # the world repeats once per loop (see env.py)
N_LAMPS = 16                # median lamp poles per tile: one every 50 m, off at dusk
CAR_X = 1.8                 # right lane centre
COOL = (0.78, 0.88, 1.0)    # ~6000 K LED
HDRI = PROJ / "assets" / "polyhaven" / "qwantani_sunset_puresky" / "qwantani_sunset_puresky_8k.hdr"
HDRI_SUN_AZ = -36.0         # the photo's sun (u = 0.600, 6.1 deg up), azimuth from +x
SUN_AZ, SUN_EL = -50.0, 6.1    # where we put it: low behind the car, 40 deg out over the sea (golden path)
SUN_DIR = Vector((math.cos(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)),
                  math.sin(math.radians(SUN_AZ)) * math.cos(math.radians(SUN_EL)), math.sin(math.radians(SUN_EL))))


# ---------------------------------------------------------------- helpers
def mat(name, color=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def node(nt, kind, loc=(0, 0), **inputs):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


# ---------------------------------------------------------------- sky and sun
def world():
    """Real dusk sky (Poly Haven qwantani_sunset_puresky, CC0): photographed clouds and glow, turned so its sun
    sits low behind the car.  The sun disc itself is clamped out of the map and carried by the Sun lamp, which
    samples cleanly and gives crisp shadows and highlights."""
    w = bpy.data.worlds.new("DuskSky")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    mp = node(nt, "ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(HDRI_SUN_AZ - SUN_AZ))
    nt.links.new(node(nt, "ShaderNodeTexCoord").outputs["Generated"], mp.inputs["Vector"])
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(HDRI), check_existing=True)
    nt.links.new(mp.outputs[0], env.inputs["Vector"])
    cl = nt.nodes.new("ShaderNodeVectorMath")
    cl.operation = "MINIMUM"
    cl.inputs[1].default_value = (100.0, 100.0, 100.0)
    nt.links.new(env.outputs["Color"], cl.inputs[0])
    nt.links.new(cl.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0


def sun():
    """The photo's sun disc (6.1 deg up): golden, a little stronger than in the photo so it reads on the paint."""
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy, ld.color, ld.angle = 7.0, (1.0, 0.60, 0.30), math.radians(0.6)
    ob = bpy.data.objects.new("Sun", ld)
    ob.rotation_euler = SUN_DIR.to_track_quat("Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(ob)


def place_world(tile):
    """The car stays at the origin and the world scrolls past: tiles hang off an anchor that slides back at V
    and hops forward one tile every TILE, so what the camera sees (down to the farthest lamp) repeats exactly."""
    wc = bpy.data.collections.new("World")
    bpy.context.scene.collection.children.link(wc)
    anchor = bpy.data.objects.new("WorldAnchor", None)
    wc.objects.link(anchor)
    step = TILE / V * FPS                                  # frames per tile
    start = 0.5 - step / 2
    sawtooth(anchor, "location", 1, -V / FPS * start, -V / FPS, step, start, int(2 * F / step) + 1)
    for k in range(-2, 3):                                 # >= 1.6 km each way: the far end hides in the haze
        inst = bpy.data.objects.new(f"tile_{k}", None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = tile
        inst.parent = anchor
        inst.location = (0, k * TILE, 0)
        wc.objects.link(inst)


# ---------------------------------------------------------------- rig, car, camera
def rig_and_camera():
    sc = bpy.context.scene
    rig = bpy.data.objects.new("Rig", None)
    sc.collection.objects.link(rig)
    rig.location = (0, 0, 0)                               # static: the world moves (place_world)

    tgt = bpy.data.objects.new("CamTarget", None)
    tgt.parent = rig
    tgt.location = (CAR_X, 0.35, 0.55)                     # the car, a little ahead of its middle
    sc.collection.objects.link(tgt)

    cd = bpy.data.cameras.new("Drone")
    cd.lens = 28.0
    cd.sensor_width = 36.0
    cd.dof.use_dof = False                                 # drone camera: everything sharp
    cd.clip_end = 20000.0
    cam = bpy.data.objects.new("Drone", cd)
    cam.parent = rig
    sc.collection.objects.link(cam)
    sc.camera = cam
    tr = cam.constraints.new("TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    for fr in range(-2, F + 30):                                   # keys past both ends: motion blur at the seam
        u = ((fr - 10) % F) / F + 0.106                            # one orbit per loop: rear-left 3/4, left flank,
        th = 2 * math.pi * u - 0.15 * math.sin(4 * math.pi * u)    # nose, right flank, tail.  Slow (0.7x) past the
        a = 4.45 + 0.35 * math.sin(th)                             # lit tail and nose, quick (1.3x) across the flanks.
        b = 7.3 + 0.3 * math.cos(th)                               # Lateral reach stays inside median / guardrail.
        h = 2.35 + 1.15 * math.cos(th) + 0.1 * math.cos(2 * th)    # 3.6 m behind, 2.05 m abeam, 1.3 m at the nose
        cam.location = (CAR_X - a * math.sin(th), -b * math.cos(th), h)
        cam.keyframe_insert("location", frame=fr)
        cd.lens = 27.0 + 3.0 * math.cos(2 * th)                    # 30 mm fore and aft, 24 mm abeam (closer)
        cd.keyframe_insert("lens", frame=fr)
    _linear(cam)                                                   # exact subframe values for the seam
    _linear(cd)
    return rig, cam


def _curves(ob):
    act = ob.animation_data.action
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    return [c for l in act.layers for st in l.strips for cb in st.channelbags for c in cb.fcurves]   # layered (4.4+)


def _linear(ob):
    for fc in _curves(ob):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def sawtooth(ob, path, index, v0, slope, period, start, count):
    """Ramp v0 + slope*(f - s) restarting every `period` frames at s = start + j*period (start on a half frame).
    Every period carries identical keys, so values one period apart match bit for bit (the car stays at the
    origin, no float drift); the jump sits in the quarter frame (s - 0.25, s) that no shutter sample hits."""
    for j in range(count):
        s = start + j * period
        for off in (0.0, period - 0.25):
            getattr(ob, path)[index] = v0 + slope * off
            ob.keyframe_insert(path, index=index, frame=s + off)
    for fc in _curves(ob):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR" if (kp.co.x - start) % period == 0 else "CONSTANT"


# ---------------------------------------------------------------- render settings
def render_settings():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 10, F + 9                       # start past 0: subframes before 0 get clamped
    sc.render.resolution_x, sc.render.resolution_y = 2560, 1440
    sc.render.resolution_percentage = 100
    sc.render.use_persistent_data = True               # keep BVH between frames
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    cy = sc.cycles
    cy.device = "GPU"
    cy.samples = 160
    cy.adaptive_threshold = 0.008
    cy.adaptive_min_samples = 48
    cy.use_denoising = True
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 4
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 16
    cy.sample_clamp_indirect = 6.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.use_light_tree = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = 0.2
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "8"
    sc.render.film_transparent = True                  # sky comes back from the Env pass, unhazed
    # the GPU itself is picked at render time by gpu.py (device preferences are not stored in the .blend)


def compositor():
    """Aerial haze on the scenery only (the photographed sky keeps its own), soft bloom round the sun and its
    reflections, faint lens fringing.  Film is transparent so haze can be weighted by coverage; the sky is added
    back from the Environment pass, which already carries the uncovered share of each pixel."""
    sc = bpy.context.scene
    vl = sc.view_layers[0]
    vl.use_pass_mist = True
    vl.use_pass_environment = True
    ms = sc.world.mist_settings
    ms.start, ms.depth, ms.falloff = 30.0, 6000.0, "LINEAR"
    ng = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, L = ng.nodes, ng.links.new
    rl, out = N.new("CompositorNodeRLayers"), N.new("NodeGroupOutput")
    print("RLayers outputs", [o.name for o in rl.outputs if o.enabled])
    env = next(o for o in rl.outputs if o.enabled and o.name in ("Env", "Environment"))

    def m(op, a, b=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]
    def opaque(sock):                                       # RGB as stored (premultiplied), alpha 1: plain sums
        sp, cb = N.new("CompositorNodeSeparateColor"), N.new("CompositorNodeCombineColor")
        L(sock, sp.inputs[0])
        for k in ("Red", "Green", "Blue"):
            L(sp.outputs[k], cb.inputs[k])
        cb.inputs["Alpha"].default_value = 1.0
        return cb.outputs[0]
    a = rl.outputs["Alpha"]
    cover = m("MAXIMUM", m("SUBTRACT", m("ADD", rl.outputs["Mist"], a), 1.0), 0.0)   # mist of the covered share
    f = m("MINIMUM", m("MULTIPLY", m("DIVIDE", cover, m("MAXIMUM", a, 0.001)), 0.8), 0.8)
    keep = N.new("ShaderNodeMix")                           # premultiplied: I*(1-f) + haze*a*f
    keep.data_type = "RGBA"
    keep.blend_type = "MULTIPLY"
    keep.inputs["Factor"].default_value = 1.0
    L(opaque(rl.outputs["Image"]), keep.inputs[6])
    L(m("SUBTRACT", 1.0, f), keep.inputs[7])                # float -> grey
    hz = N.new("ShaderNodeMix")                              # haze: blue-grey air in front of far land, * a*f
    hz.data_type, hz.blend_type = "RGBA", "MULTIPLY"
    hz.inputs["Factor"].default_value = 1.0
    hz.inputs[6].default_value = (0.50, 0.53, 0.60, 1.0)
    L(m("MULTIPLY", cover, 0.8), hz.inputs[7])
    add = N.new("ShaderNodeMix")
    add.data_type, add.blend_type = "RGBA", "ADD"
    add.inputs["Factor"].default_value = 1.0
    L(keep.outputs[2], add.inputs[6])
    L(hz.outputs[2], add.inputs[7])
    sky = N.new("ShaderNodeMix")
    sky.data_type, sky.blend_type = "RGBA", "ADD"
    sky.inputs["Factor"].default_value = 1.0
    L(add.outputs[2], sky.inputs[6])
    L(opaque(env), sky.inputs[7])
    ld = N.new("CompositorNodeLensdist")                   # faint colour fringing of a real lens
    ld.inputs["Dispersion"].default_value = 0.010
    L(sky.outputs[2], ld.inputs["Image"])
    gl = N.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Fog Glow"
    gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 1.5
    gl.inputs["Strength"].default_value = 0.30
    gl.inputs["Size"].default_value = 0.6
    L(ld.outputs["Image"], gl.inputs["Image"])
    L(gl.outputs["Image"], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True


def far_land(rig):
    """Static, at the car: open sea toward the sun (the tiles' own sea material on a disc to the horizon), land on
    the hill side (-x: a half disc under the tiles' hills and two hazy mountain ranges 3.5-7.5 km off, whose ends
    run out into the sea as headlands), so the tiles' far ends (>= 1.6 km) meet water or land, not sky."""
    import bmesh
    import env
    sc = bpy.context.scene
    m = bpy.data.materials.new("FarLand")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.020, 0.030, 0.018, 1)
    b.inputs["Roughness"].default_value = 0.9

    def obj(name, bm, mat):
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        ob.parent = rig
        sc.collection.objects.link(ob)

    bm = bmesh.new()                                        # sea to the horizon, a hair under the tiles' sea
    bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=20000.0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, env.SEA_Z - 0.25))
    obj("FarSea", bm, bpy.data.materials["Sea"])
    bm = bmesh.new()                                        # land half (x < 0), under the hills of the tiles
    bm.faces.new([bm.verts.new((9000 * math.cos(a_), 9000 * math.sin(a_), -2.2))
                  for a_ in (math.radians(90 + 180 * i / 48) for i in range(49))])
    obj("FarLand", bm, m)

    def ridge(az, terms):                                   # 0..1, sharp crests from many harmonics
        h = sum(a * (0.5 + 0.5 * math.sin(k * az + ph)) for a, k, ph in terms) / sum(a for a, *_ in terms)
        return h ** 1.4
    front = [(0.9, 3, 0.3), (0.6, 5, 2.9), (0.5, 7, 1.7), (0.3, 13, 4.1), (0.2, 23, 0.6), (0.12, 41, 2.2),
             (0.08, 67, 1.3), (0.05, 109, 3.7), (0.03, 173, 5.1)]
    back = [(0.9, 2, 1.9), (0.7, 4, 0.2), (0.5, 9, 3.3), (0.3, 15, 0.9), (0.2, 29, 5.5), (0.12, 47, 1.1),
            (0.08, 79, 4.4), (0.05, 131, 2.6), (0.03, 211, 0.4)]
    base = env.SEA_Z - 1.0
    radii = (3500.0, 4800.0, 5600.0, 7500.0)
    bm = bmesh.new()
    n = 1080
    rows = []
    for i in range(n):
        az = 2 * math.pi * i / n
        t = min(1.0, max(0.0, (0.45 - math.cos(az)) / 0.35))
        t = t * t * (3 - 2 * t)                             # land side only; ends taper into the sea
        hf = math.tan(math.radians(0.5 + 2.3 * ridge(az, front))) * radii[1] * t
        hb = math.tan(math.radians(1.0 + 3.6 * ridge(az, back))) * radii[3] * t
        zs = (base, base + hf, base + 0.35 * hf, base + hb)
        rows.append([bm.verts.new((r * math.cos(az), r * math.sin(az), z)) for r, z in zip(radii, zs)])
    for i in range(n):
        j = (i + 1) % n
        for k in range(3):
            bm.faces.new((rows[i][k], rows[j][k], rows[j][k + 1], rows[i][k + 1]))
    obj("FarHills", bm, m)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    world()
    sys.path.insert(0, str(HERE))
    import env
    tile = env.build_tile(TILE, N_LAMPS, COOL, SUN_DIR)
    sun()
    place_world(tile)
    rig, cam = rig_and_camera()
    far_land(rig)
    car_py = HERE / "car.py"
    if (PROJ / "assets" / "model" / "car.glb").exists() and car_py.exists():
        ns = {"__file__": str(car_py), "sawtooth": sawtooth}
        exec(compile(car_py.read_text(encoding="utf-8"), str(car_py), "exec"), ns)
        ns["build_car"](rig, CAR_X, V, T, F)
    render_settings()
    compositor()
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "scene.blend"))
    print("saved", HERE / "scene.blend")


main()
