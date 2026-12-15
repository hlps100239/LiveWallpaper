"""Photoreal coast-road tile for scene.py at dusk just after the rain: PBR wet asphalt drying in long stretches,
worn markings, concrete median, W-beam rails, lamp poles (off).  Sea side (right, next to our lanes, toward the
low sun): a grass strip past the rail, a bank down to the sea 6 m below with coves and grassy headlands, rocks and
surf at the waterline, swells rolling in.  Land side (left, across the opposite lanes): green hills climbing
steeply, broadleaf groves and scrub (Poly Haven trees, shrubs, grass, boulders scattered by geometry nodes).

Everything in the tile repeats exactly every `tile` metres along +y and the tile is one whole loop long, so nothing
repeats on screen: image textures repeat an integer number of times per tile, and every procedural noise reads y
through a circle (x, z, R cos 2pi y/tile, R sin 2pi y/tile) in 4D, so no seam shows where one tile meets the next.
The tile spans y in [-tile/2, tile/2].
"""
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

PH = Path(__file__).parent.parent / "assets" / "polyhaven"
LANE = 3.6
OPP = -10.4                                  # centre line of the opposite carriageway
X_RAIL = 6.0                                 # right W-beam (traffic face)
X_RAIL_L = -15.2                             # far-left W-beam
X_MED = -5.0                                 # median barrier centre
ROAD_X = (-15.8, 6.6)
SEA_Z = -6.0                                 # sea level: the road runs along a low bank above the shore
LOOP_F, F0 = 960, 10                         # frames per loop and the loop's first frame (scene.py)
# swells: wavelength (m), whole cycles along y per tile (sets the heading), whole periods per loop (deep-water period
# for that wavelength: 4.5, 3.5, 2.7 s), amplitude (m), phase
SWELL = ((31.0, 4, 7, 0.22, 0.0), (19.0, -3, 9, 0.12, 1.7), (11.0, 2, 12, 0.06, 4.1))


# ------------------------------------------------------------------ small helpers
def newmat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def sk(sockets, name):
    """Socket by name among the enabled ones (multi-type nodes repeat names per data type)."""
    return next(x for x in sockets if x.name == name and x.enabled)


def node(nt, kind, loc=(0, 0), **inputs):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def math_(nt, op, a, b=None, c=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def maprange(nt, v, a, b, c=0.0, d=1.0):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a, b
    n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = c, d
    nt.links.new(v, n.inputs["Value"])
    return n.outputs["Result"]


def mix_col(nt, fac, a, b, blend="MIX"):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", blend
    for sock, v in ((n.inputs["Factor"], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return n.outputs[2]


def image(nt, path, vec, colour=False):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(str(path), check_existing=True)
    n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    nt.links.new(vec, n.inputs["Vector"])
    return n


class Periodic:
    """Object coords + the 4D circle mapping of y, shared by every procedural texture of a material."""

    def __init__(self, nt, tile):
        self.nt = nt
        tc = node(nt, "ShaderNodeTexCoord", (-1800, 0))
        self.obj = tc.outputs["Object"]
        sep = node(nt, "ShaderNodeSeparateXYZ", (-1600, 0))
        nt.links.new(self.obj, sep.inputs[0])
        self.x, self.y, self.z = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]
        th = math_(nt, "MULTIPLY", self.y, 2 * math.pi / tile)
        r = tile / (2 * math.pi)
        self.c, self.s = math_(nt, "MULTIPLY", math_(nt, "COSINE", th), r), math_(nt, "MULTIPLY", math_(nt, "SINE", th), r)

    def vec(self, zscale=1.0):
        v = node(self.nt, "ShaderNodeCombineXYZ")
        self.nt.links.new(self.x, v.inputs["X"])
        self.nt.links.new(math_(self.nt, "MULTIPLY", self.z, zscale) if zscale != 1.0 else self.z, v.inputs["Y"])
        self.nt.links.new(self.c, v.inputs["Z"])
        return v.outputs[0]

    def noise(self, scale, detail=2.0, rough=0.5, zscale=1.0):
        n = node(self.nt, "ShaderNodeTexNoise", Scale=scale, Detail=detail, Roughness=rough)
        n.noise_dimensions = "4D"
        self.nt.links.new(self.vec(zscale), n.inputs["Vector"])
        self.nt.links.new(self.s, n.inputs["W"])
        return n.outputs["Fac"]

    def voronoi(self, scale, feature="F1"):
        n = node(self.nt, "ShaderNodeTexVoronoi", Scale=scale)
        n.voronoi_dimensions = "4D"
        n.feature = feature
        self.nt.links.new(self.vec(), n.inputs["Vector"])
        self.nt.links.new(self.s, n.inputs["W"])
        return n


# ------------------------------------------------------------------ materials
def road_mat(tile):
    m = newmat("WetAsphalt")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    P = Periodic(nt, tile)
    tex = PH / "asphalt_02"
    uv = math_v(nt, "SCALE", P.obj, 1 / 4.0)                       # 4 m per repeat: 200 per tile
    diff = image(nt, tex / "asphalt_02_diff_4k.jpg", uv, True)
    rough = image(nt, tex / "asphalt_02_rough_4k.jpg", uv)
    disp = image(nt, tex / "asphalt_02_disp_4k.jpg", uv)
    sw = node(nt, "ShaderNodeCombineXYZ")                          # second sample, rotated 90 deg, 6.25 m repeat
    nt.links.new(math_(nt, "MULTIPLY", P.y, 1 / 6.25), sw.inputs["X"])
    nt.links.new(math_(nt, "MULTIPLY", P.x, 1 / 6.25), sw.inputs["Y"])
    diff2 = image(nt, tex / "asphalt_02_diff_4k.jpg", sw.outputs[0], True)
    col = mix_col(nt, maprange(nt, P.noise(0.09, 3), 0.42, 0.58), diff.outputs["Color"], diff2.outputs["Color"])
    # Cycles has no texture mipmaps: far away hundreds of 1 mm texels, cracks and bump bumps share one pixel and
    # shimmer from frame to frame.  Fade them to their average with distance (texture means measured offline);
    # the large features below (stretches, ruts, patches, markings) carry the far road instead.
    far = maprange(nt, node(nt, "ShaderNodeCameraData").outputs["View Distance"], 20.0, 80.0)
    near = math_(nt, "SUBTRACT", 1.0, far)
    col = mix_col(nt, math_(nt, "MULTIPLY", far, 0.85), col, (0.120, 0.118, 0.104, 1))
    tone = maprange(nt, P.noise(0.02, 2), 0.3, 0.7, 0.80, 1.12)   # older / newer surface, 50 m patches
    col = mix_col(nt, 1.0, col, tone_rgb(nt, tone), "MULTIPLY")
    # drying after the rain: soaked stretches and damp ones, 100-200 m long, none alike within the loop
    dry = maprange(nt, P.noise(0.007, 2, 0.5), 0.44, 0.60)
    col = mix_col(nt, 1.0, col, tone_rgb(nt, mix_f(nt, dry, 0.17, 0.33)), "MULTIPLY")

    # lane-local coordinate u (both carriageways share the pattern), wheel ruts and markings
    opp = math_(nt, "LESS_THAN", P.x, -5.0)
    u = math_(nt, "MULTIPLY_ADD", opp, -OPP, P.x)
    rut = math_(nt, "POWER", maprange(nt, math_(nt, "COSINE", math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", u, 0.9),
                                                                    2 * math.pi / 1.8)), -1, 1), 7.0)
    rut = math_(nt, "MULTIPLY", rut, math_(nt, "LESS_THAN", math_(nt, "ABSOLUTE", u), 3.45))
    au = math_(nt, "ABSOLUTE", u)
    edge = math_(nt, "LESS_THAN", math_(nt, "ABSOLUTE", math_(nt, "SUBTRACT", au, LANE)), 0.075)
    dash = math_(nt, "MULTIPLY", math_(nt, "LESS_THAN", au, 0.075),
                 math_(nt, "LESS_THAN", math_(nt, "FLOORED_MODULO", P.y, 16.0), 6.0))
    paint = math_(nt, "MAXIMUM", edge, dash)
    wear = maprange(nt, P.noise(2.2, 4, 0.6), 0.40, 0.56, 0.25, 1.0)          # paint worn through in places
    wear = math_(nt, "MULTIPLY", wear, maprange(nt, rut, 0.2, 0.9, 1.0, 0.55))
    paint = math_(nt, "MULTIPLY", paint, wear)

    # sealed cracks: thin glossy black lines, only in some areas
    vc = P.voronoi(0.32, "DISTANCE_TO_EDGE")
    crack = maprange(nt, vc.outputs["Distance"], 0.0, 0.018, 1.0, 0.0)
    crack = math_(nt, "MULTIPLY", crack, maprange(nt, P.noise(0.18, 2), 0.52, 0.6))
    crack = math_(nt, "MULTIPLY", crack, math_(nt, "SUBTRACT", 1.0, paint))
    crack = math_(nt, "MULTIPLY", crack, near)                                 # 2 cm lines alias far away
    # repair patches, scattered over the loop
    rnd = random.Random(7)
    patch = None
    for _ in range(14):
        lane = rnd.choice((0.0, 3.6, -10.4, -6.8))
        x0 = lane - 1.9 + rnd.uniform(0, 2.2)
        y0 = rnd.uniform(-tile / 2 + 5, tile / 2 - 25)
        r = rect(nt, P, x0, x0 + rnd.uniform(1.0, 3.2), y0, y0 + rnd.uniform(3.0, 18.0))
        patch = r if patch is None else math_(nt, "MAXIMUM", patch, r)

    # standing water where it really collects: broken films along the wheel ruts and pools on the shoulder by the
    # rail, only in the soaked stretches.  Soft-edged and not quite mirrors: no ink stains, no glints flickering.
    wet = maprange(nt, dry, 0.0, 1.0, 1.0, 0.15)
    pud = math_(nt, "MULTIPLY", maprange(nt, rut, 0.35, 0.8), maprange(nt, P.noise(0.35, 3, 0.55), 0.44, 0.60))
    shoulder = math_(nt, "MULTIPLY", maprange(nt, au, 3.8, 4.4), maprange(nt, P.noise(0.6, 2), 0.45, 0.60))
    pud = math_(nt, "MULTIPLY", math_(nt, "MAXIMUM", pud, shoulder), wet)

    col = mix_col(nt, math_(nt, "MULTIPLY", rut, 0.3), col, (0, 0, 0, 1))
    col = mix_col(nt, math_(nt, "MULTIPLY", patch, 0.35), col, (0, 0, 0, 1))
    col = mix_col(nt, paint, col, (0.30, 0.30, 0.285, 1))
    col = mix_col(nt, math_(nt, "MULTIPLY", crack, 0.75), col, (0.004, 0.004, 0.004, 1))
    col = mix_col(nt, math_(nt, "MULTIPLY", pud, 0.3), col, (0, 0, 0, 1))       # water darkens what it covers
    nt.links.new(col, b.inputs["Base Color"])

    r = maprange(nt, rough.outputs["Color"], 0.0, 1.0, 0.09, 0.26)
    r = mix_f(nt, far, r, 0.215)                                                 # mean of the mapped rough map
    r = math_(nt, "MULTIPLY", r, maprange(nt, dry, 0.0, 1.0, 1.0, 1.9))         # damp stretches go satin
    r = math_(nt, "MULTIPLY", r, maprange(nt, rut, 0.0, 1.0, 1.0, 0.55))
    r = math_(nt, "MULTIPLY", r, maprange(nt, patch, 0.0, 1.0, 1.0, 0.8))
    r = mix_f(nt, paint, r, 0.3)
    r = mix_f(nt, crack, r, 0.12)
    r = mix_f(nt, pud, r, 0.08)                                                  # still water: near mirror
    nt.links.new(r, b.inputs["Roughness"])

    # relief: aggregate, flattened where water stands
    b1 = node(nt, "ShaderNodeBump", Distance=0.012)
    nt.links.new(disp.outputs["Color"], b1.inputs["Height"])
    nt.links.new(math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", 1.0, pud), 0.45), near),
                 b1.inputs["Strength"])
    nt.links.new(b1.outputs["Normal"], b.inputs["Normal"])
    return m


def math_v(nt, op, a, s):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    nt.links.new(a, n.inputs[0])
    n.inputs["Scale"].default_value = s
    return n.outputs[0]


def tone_rgb(nt, v):
    c = node(nt, "ShaderNodeCombineColor")
    for k in ("Red", "Green", "Blue"):
        nt.links.new(v, c.inputs[k])
    return c.outputs[0]


def mix_f(nt, fac, a, b):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type = "FLOAT"
    nt.links.new(fac, n.inputs["Factor"])
    for sock, v in ((n.inputs["A"], a), (n.inputs["B"], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        else:
            nt.links.new(v, sock)
    return n.outputs["Result"]


def rect(nt, P, x0, x1, y0, y1):
    inx = math_(nt, "MULTIPLY", math_(nt, "GREATER_THAN", P.x, x0), math_(nt, "LESS_THAN", P.x, x1))
    iny = math_(nt, "MULTIPLY", math_(nt, "GREATER_THAN", P.y, y0), math_(nt, "LESS_THAN", P.y, y1))
    return math_(nt, "MULTIPLY", inx, iny)


def concrete_mat(tile):
    """Precast median barrier: wet concrete, road grime splashed up the foot, rain streaks, 4 m segment joints."""
    m = newmat("BarrierConcrete")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    P = Periodic(nt, tile)
    tex = PH / "concrete_wall_003"
    uvn = node(nt, "ShaderNodeUVMap")
    diff = image(nt, tex / "concrete_wall_003_diff_2k.jpg", uvn.outputs["UV"], True)
    rough = image(nt, tex / "concrete_wall_003_rough_2k.jpg", uvn.outputs["UV"])
    disp = image(nt, tex / "concrete_wall_003_disp_2k.jpg", uvn.outputs["UV"])
    col = mix_col(nt, 1.0, diff.outputs["Color"], (0.55, 0.55, 0.55, 1), "MULTIPLY")
    grime = maprange(nt, math_(nt, "ADD", P.z, math_(nt, "MULTIPLY", P.noise(1.5, 3), 0.25)), 0.15, 0.55, 1.0, 0.0)
    col = mix_col(nt, math_(nt, "MULTIPLY", grime, 0.7), col, (0.012, 0.011, 0.010, 1))
    streak = maprange(nt, P.noise(3.0, 3, 0.6, zscale=0.12), 0.5, 0.75)
    col = mix_col(nt, math_(nt, "MULTIPLY", streak, 0.45), col, (0.02, 0.02, 0.02, 1))
    joint = math_(nt, "LESS_THAN", math_(nt, "FLOORED_MODULO", P.y, 4.0), 0.012)
    col = mix_col(nt, joint, col, (0.005, 0.005, 0.005, 1))
    nt.links.new(col, b.inputs["Base Color"])
    r = maprange(nt, rough.outputs["Color"], 0, 1, 0.25, 0.6)
    nt.links.new(mix_f(nt, streak, r, 0.15), b.inputs["Roughness"])
    bp = node(nt, "ShaderNodeBump", Strength=0.5, Distance=0.006)
    nt.links.new(disp.outputs["Color"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def steel_mat(tile, name="Galvanised", base=(0.40, 0.41, 0.43)):
    m = newmat(name)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    P = Periodic(nt, tile)
    dirt = maprange(nt, P.noise(2.5, 4, 0.6), 0.4, 0.7)
    nt.links.new(mix_col(nt, math_(nt, "MULTIPLY", dirt, 0.6), (*base, 1), (0.05, 0.045, 0.04, 1)), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 1.0
    nt.links.new(maprange(nt, dirt, 0, 1, 0.36, 0.65), b.inputs["Roughness"])
    return m


def loop_clock(nt):
    """Shader-side loop clock tau: 0 at the loop's first frame, 1 one loop later (a keyframed Value, linear)."""
    v = node(nt, "ShaderNodeValue")
    s = v.outputs[0]
    for fr, val in ((F0, 0.0), (F0 + LOOP_F, 1.0)):
        s.default_value = val
        s.keyframe_insert("default_value", frame=fr)
    _linear_action(nt.animation_data)
    return s


def _linear_action(ad):
    """Linear keys and extrapolation on every fcurve of an animation (handles slotted / layered actions)."""
    act = ad.action
    curves = []
    if hasattr(act, "layers"):
        for ly in act.layers:
            for st in ly.strips:
                for cb in getattr(st, "channelbags", []):
                    curves += list(cb.fcurves)
    if hasattr(act, "fcurves"):
        curves += list(act.fcurves)
    for fc in curves:
        fc.extrapolation = "LINEAR"
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def greens(nt, P):
    """Coastal grassland in late light: lush and sun-dried grass in drifts, darker scrub patches."""
    g = mix_col(nt, maprange(nt, P.noise(0.05, 3, 0.55), 0.38, 0.62), (0.045, 0.080, 0.018, 1), (0.085, 0.090, 0.032, 1))
    g = mix_col(nt, maprange(nt, P.noise(0.6, 3), 0.35, 0.65, 0.0, 0.5), g, (0.030, 0.058, 0.014, 1))
    scrub = maprange(nt, P.noise(0.025, 3, 0.6), 0.52, 0.60)
    g = mix_col(nt, scrub, g, (0.016, 0.032, 0.010, 1))
    return mix_col(nt, 1.0, g, tone_rgb(nt, maprange(nt, P.noise(4.0, 2), 0.3, 0.7, 0.85, 1.12)), "MULTIPLY")


def ground_mat(tile):
    """Mown grass verges and grassy hillsides (no mud): a narrow gravel strip at the asphalt edge, green slopes,
    bare rock where the hills get steep."""
    m = newmat("Verge")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    P = Periodic(nt, tile)
    off = math_(nt, "MAXIMUM", math_(nt, "SUBTRACT", P.x, ROAD_X[1]), math_(nt, "SUBTRACT", ROAD_X[0], P.x))
    gravel = maprange(nt, off, 0.5, 1.3, 1.0, 0.0)
    gcol = mix_col(nt, maprange(nt, P.noise(6.0, 3), 0.3, 0.7), (0.10, 0.095, 0.085, 1), (0.16, 0.15, 0.13, 1))
    geo = node(nt, "ShaderNodeNewGeometry")
    nz = node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], nz.inputs[0])
    steep = math_(nt, "MULTIPLY", maprange(nt, nz.outputs["Z"], 0.80, 0.66), maprange(nt, P.noise(0.3, 3), 0.35, 0.6))
    rock = mix_col(nt, maprange(nt, P.noise(1.2, 4), 0.3, 0.7), (0.10, 0.095, 0.085, 1), (0.19, 0.17, 0.15, 1))
    col = mix_col(nt, steep, greens(nt, P), rock)
    col = mix_col(nt, gravel, col, gcol)
    nt.links.new(col, b.inputs["Base Color"])
    nt.links.new(mix_f(nt, gravel, 0.92, 0.75), b.inputs["Roughness"])
    bp = node(nt, "ShaderNodeBump", Strength=0.35, Distance=0.05)
    nt.links.new(P.noise(3.0, 4, 0.6), bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def shore_mat(tile):
    """The sea side: grass along the top of the bank, then a rocky slope down to the water, dark and glossy where
    the waves keep it wet."""
    m = newmat("Shore")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    P = Periodic(nt, tile)
    n1, n2 = P.noise(0.7, 4, 0.6), P.noise(5.0, 3)
    rock = mix_col(nt, maprange(nt, n1, 0.3, 0.7), (0.085, 0.080, 0.074, 1), (0.17, 0.155, 0.135, 1))
    rock = mix_col(nt, 1.0, rock, tone_rgb(nt, maprange(nt, n2, 0.3, 0.7, 0.75, 1.15)), "MULTIPLY")
    grass = maprange(nt, math_(nt, "ADD", P.z, math_(nt, "MULTIPLY", P.noise(0.4, 2), 0.8)), -3.9, -2.9)
    wet = maprange(nt, math_(nt, "ADD", P.z, math_(nt, "MULTIPLY", P.noise(0.25, 2), 0.6)), SEA_Z + 1.3, SEA_Z + 0.4)
    col = mix_col(nt, grass, rock, greens(nt, P))
    col = mix_col(nt, math_(nt, "MULTIPLY", wet, 0.6), col, (0.0, 0.0, 0.0, 1))
    nt.links.new(col, b.inputs["Base Color"])
    nt.links.new(mix_f(nt, wet, mix_f(nt, grass, 0.78, 0.92), 0.18), b.inputs["Roughness"])
    bp = node(nt, "ShaderNodeBump", Strength=0.8, Distance=0.12)
    nt.links.new(math_(nt, "ADD", n1, math_(nt, "MULTIPLY", n2, 0.3)), bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def chop_waves(tile, seed=11, n=10):
    """Short wind waves heading roughly shoreward, each seamless along y and periodic over the loop."""
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        lam = math.exp(rnd.uniform(math.log(1.6), math.log(7.0)))
        k = 2 * math.pi / lam
        m_ = round(k * math.sin(rnd.uniform(-1.1, 1.1)) * tile / (2 * math.pi))
        n_ = max(1, round(LOOP_F / 30.0 / math.sqrt(2 * math.pi * lam / 9.81)))
        out.append((lam, m_, n_, 0.025 / k, rnd.uniform(0, 2 * math.pi)))
    return out


def swell_height(nt, P, tau, tile, waves=SWELL):
    """Sum of waves rolling in to the shore (+x): whole cycles along y per tile (seamless) and whole periods per
    loop (close to the deep-water period for each wavelength)."""
    h = None
    for lam, m_, n_, a, ph in waves:
        k = 2 * math.pi / lam
        ky = 2 * math.pi * m_ / tile
        kx = math.sqrt(k * k - ky * ky)
        arg = math_(nt, "ADD", math_(nt, "MULTIPLY", P.x, kx), math_(nt, "MULTIPLY", P.y, ky))
        arg = math_(nt, "SUBTRACT", arg, math_(nt, "MULTIPLY", tau, 2 * math.pi * n_))
        term = math_(nt, "MULTIPLY", math_(nt, "SINE", math_(nt, "ADD", arg, ph)), a)
        h = term if h is None else math_(nt, "ADD", h, term)
    return h


def sea_mat(tile):
    """Deep, calm evening sea: dark blue-green water, a Fresnel mirror of the sky; swells and chop in the normals."""
    m = newmat("Sea")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    P = Periodic(nt, tile)
    tau = loop_clock(nt)
    dist = node(nt, "ShaderNodeCameraData").outputs["View Distance"]
    fade = maprange(nt, dist, 60.0, 500.0, 1.0, 0.0)            # sub-pixel ripples far off: leave them to roughness
    h = swell_height(nt, P, tau, tile)
    h = math_(nt, "ADD", h, math_(nt, "MULTIPLY", swell_height(nt, P, tau, tile, chop_waves(tile)), fade))
    b.inputs["Base Color"].default_value = (0.004, 0.018, 0.024, 1)
    b.inputs["IOR"].default_value = 1.333
    nt.links.new(maprange(nt, dist, 60.0, 900.0, 0.02, 0.09), b.inputs["Roughness"])   # sub-pixel waves far off
    bp = node(nt, "ShaderNodeBump", Strength=1.0, Distance=1.0)
    nt.links.new(h, bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def foam_mat(tile):
    """Surf on the rocks: white water along the shoreline, surging in with each swell crest and thinning out."""
    m = newmat("Surf")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    P = Periodic(nt, tile)
    tau = loop_clock(nt)
    uv = node(nt, "ShaderNodeUVMap")
    sep = node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    u = sep.outputs["X"]                                              # 0 at the waterline, 1 out at sea
    lam, m_, n_, a, ph = SWELL[0]
    k = 2 * math.pi / lam
    ky = 2 * math.pi * m_ / tile
    arg = math_(nt, "ADD", math_(nt, "MULTIPLY", P.x, math.sqrt(k * k - ky * ky)), math_(nt, "MULTIPLY", P.y, ky))
    arg = math_(nt, "SUBTRACT", arg, math_(nt, "MULTIPLY", tau, 2 * math.pi * n_))
    surge = maprange(nt, math_(nt, "SINE", math_(nt, "ADD", arg, ph + 1.2)), -0.2, 1.0, 0.25, 1.0)
    lace = maprange(nt, math_(nt, "ADD", P.noise(1.2, 4, 0.65), math_(nt, "MULTIPLY", P.noise(5.0, 2), 0.25)), 0.47, 0.62)
    band = maprange(nt, u, 0.0, 1.0, 1.0, 0.0)
    a_ = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", lace, surge), math_(nt, "POWER", band, 1.6))
    nt.links.new(math_(nt, "MINIMUM", math_(nt, "MULTIPLY", a_, 1.6), 1.0), b.inputs["Alpha"])
    b.inputs["Base Color"].default_value = (0.80, 0.83, 0.84, 1)
    b.inputs["Roughness"].default_value = 0.55
    return m


def shoreline_ribbon(name, coll, ground_me, nx, material, out=1.0, width=7.0):
    """A strip on the sea surface from the waterline (where the bank's rows first cross sea level going away from the
    road) out to sea; out = +1 for a bank on the +x side.  UV u: 0 at the waterline, 1 out at sea."""
    co = np.array([v.co[:] for v in ground_me.vertices]).reshape(-1, nx, 3)
    if out < 0:
        co = co[:, ::-1]                                  # road edge first
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    rows = []
    for row in co:
        xw = row[-1, 0]
        for i in range(1, nx):
            z0, z1 = row[i - 1, 2], row[i, 2]
            if (z0 - SEA_Z) * (z1 - SEA_Z) <= 0:
                xw = row[i - 1, 0] + (SEA_Z - z0) / (z1 - z0) * (row[i, 0] - row[i - 1, 0])
                break
        y = row[0, 1]
        rows.append((bm.verts.new((xw - 0.6 * out, y, SEA_Z + 0.015)), bm.verts.new((xw + width * out, y, SEA_Z + 0.015))))
    for j in range(len(rows) - 1):
        a, b_ = rows[j], rows[j + 1]
        quad, uvs = ((a[0], b_[0], b_[1], a[1]), (0.0, 0.0, 1.0, 1.0)) if out < 0 else \
                    ((a[0], a[1], b_[1], b_[0]), (0.0, 1.0, 1.0, 0.0))
        f = bm.faces.new(quad)
        for lp, uu in zip(f.loops, uvs):
            lp[uvl].uv = (uu, 0.0)
    return mesh_obj(name, coll, bm, material)


def batwing_ies():
    """LED road lantern photometry (LM-63): batwing peaking ~65 deg off nadir so light reaches along the road
    between lamps (and onto the flanks of passing cars), sharp cut-off above 80 deg."""
    path = Path(__file__).parent.parent / "assets" / "ies" / "batwing.ies"
    path.parent.mkdir(parents=True, exist_ok=True)
    ang = list(range(0, 95, 5))
    cd = [1.0, 1.02, 1.06, 1.12, 1.22, 1.35, 1.5, 1.68, 1.9, 2.1, 2.3, 2.45, 2.5, 2.3, 1.6, 0.6, 0.12, 0.02, 0.0]
    lines = ["IESNA:LM-63-2002", "[TEST] synthetic", "TILT=NONE",
             f"1 1000 1 {len(ang)} 1 1 2 0 0 0", "1 1 100",
             " ".join(map(str, ang)), "0", " ".join(f"{c:.3f}" for c in cd)]   # candela per 1 W of light energy
    path.write_text("\n".join(lines) + "\n")
    return path


def plain(name, color, rough, metal=0.0, emit=None, strength=0.0):
    m = newmat(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


# ------------------------------------------------------------------ geometry
def mesh_obj(name, coll, bm, material, smooth=False, uv=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if isinstance(material, (list, tuple)):
        for mm in material:
            me.materials.append(mm)
    else:
        me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def add_box(bm, c, s, mat_index=0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co = Vector((c[0] + v.co.x * s[0], c[1] + v.co.y * s[1], c[2] + v.co.z * s[2]))
    for f in {f for v in r["verts"] for f in v.link_faces}:
        f.material_index = mat_index


def extrude_profile(name, coll, prof, y0, y1, nseg, material, x0=0.0, uv_period=None, closed=False):
    """Sweep a 2D (x, z) profile along y; UV u = y / uv_period, v = arc length / uv_period."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows = []
    for j in range(nseg + 1):
        y = y0 + (y1 - y0) * j / nseg
        rows.append([bm.verts.new((x0 + px, y, pz)) for px, pz in prof])
    arc = [0.0]
    for (ax, az), (bx, bz) in zip(prof, prof[1:]):
        arc.append(arc[-1] + math.hypot(bx - ax, bz - az))
    n = len(prof)
    for j in range(nseg):
        for i in range(n - 1 + (1 if closed else 0)):
            i2 = (i + 1) % n
            f = bm.faces.new((rows[j][i], rows[j + 1][i], rows[j + 1][i2], rows[j][i2]))
            if uv_period:
                for lp in f.loops:
                    k = rows[j].index(lp.vert) if lp.vert in rows[j] else rows[j + 1].index(lp.vert)
                    lp[uvl].uv = (lp.vert.co.y / uv_period, arc[k] / uv_period if k < len(arc) else arc[-1] / uv_period)
    return mesh_obj(name, coll, bm, material, smooth=True)


def jersey_profile():
    half = [(0.305, 0.0), (0.305, 0.075), (0.23, 0.33), (0.085, 0.79), (0.07, 0.81)]
    return [(-x, z) for x, z in half] + [(x, z) for x, z in reversed(half)]


def wbeam_profile(face):
    """W-beam: two ridges towards traffic (direction `face` in x), 0.31 m tall, centred on 0."""
    pts = []
    for i in range(25):
        z = -0.155 + 0.31 * i / 24
        d = -0.042 * math.cos(2 * math.pi * z / 0.155)
        pts.append((face * d, z))
    return pts


def lamp_pole(bm, x, y, h, arm_to, r0=0.11, r1=0.065):
    """Tapered round pole, slim rising arm, flat LED head at arm_to (x).  Returns the head centre."""
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=r0, radius2=r1, depth=h)
    bmesh.ops.translate(bm, verts=r["verts"], vec=(x, y, h / 2))
    hz = h + 0.35
    dx = arm_to - x
    n = 10
    for i in range(n):                                             # arm: gentle curve up from the pole top
        a, b_ = i / n, (i + 1) / n
        xa, xb = x + dx * a, x + dx * b_
        za, zb = h - 0.2 + 0.55 * math.sin(math.pi * 0.5 * a), h - 0.2 + 0.55 * math.sin(math.pi * 0.5 * b_)
        L = math.hypot(xb - xa, zb - za)
        c = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.045, radius2=0.045, depth=L * 1.02)
        ang = math.atan2(zb - za, xb - xa)
        M = Matrix.Translation(((xa + xb) / 2, y, (za + zb) / 2)) @ Matrix.Rotation(math.pi / 2 - ang, 4, "Y")
        bmesh.ops.transform(bm, matrix=M, verts=c["verts"])
    return Vector((arm_to + math.copysign(0.25, dx), y, hz))


def lamp_head(bm_body, bm_lens, c, face):
    add_box(bm_body, (c.x, c.y, c.z), (0.78, 0.34, 0.085))           # die-cast housing
    add_box(bm_body, (c.x - face * 0.42, c.y, c.z + 0.01), (0.14, 0.16, 0.07))   # neck onto the arm
    add_box(bm_lens, (c.x, c.y, c.z - 0.046), (0.62, 0.24, 0.01))   # LED panel underneath


# ------------------------------------------------------------------ Poly Haven assets as instance collections
def asset_collection(name, files):
    """Import glTF(s); bake each mesh's transform and put its base at the origin; one collection, one object per variant."""
    coll = bpy.data.collections.get(name)
    if coll:
        return coll
    coll = bpy.data.collections.new(name)
    for gl in files:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(gl))
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            if o.type != "MESH":
                continue
            me = o.data
            me.transform(o.matrix_world)
            o.parent = None
            o.matrix_world = Matrix()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            base = Vector(((co[:, 0].min() + co[:, 0].max()) / 2, (co[:, 1].min() + co[:, 1].max()) / 2, co[:, 2].min()))
            me.transform(Matrix.Translation(-base))
            coll.objects.link(o)
    print("asset", name, len(coll.objects), "variants")
    return coll


def wet_rock(coll):
    """Darker weathered rock; dark and glossy below the splash line (world height), wet edge broken up by a noise
    fixed to each rock so it does not crawl as the world scrolls."""
    for ob in coll.objects:
        for slot in ob.material_slots:
            m = slot.material
            if not m or m.get("wet"):
                continue
            m["wet"] = 1
            nt = m.node_tree
            b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            geo = node(nt, "ShaderNodeNewGeometry")
            sep = node(nt, "ShaderNodeSeparateXYZ")
            nt.links.new(geo.outputs["Position"], sep.inputs[0])
            nz = node(nt, "ShaderNodeTexNoise", Scale=1.5, Detail=3.0)
            nt.links.new(node(nt, "ShaderNodeTexCoord").outputs["Object"], nz.inputs["Vector"])
            wet = maprange(nt, math_(nt, "ADD", sep.outputs["Z"], math_(nt, "MULTIPLY", nz.outputs["Fac"], 0.8)),
                           SEA_Z + 2.0, SEA_Z + 1.1)
            ins = b.inputs["Base Color"]
            src = ins.links[0].from_socket if ins.links else tuple(ins.default_value)
            col = mix_col(nt, 1.0, src, (0.62, 0.60, 0.58, 1), "MULTIPLY")
            nt.links.new(mix_col(nt, math_(nt, "MULTIPLY", wet, 0.55), col, (0, 0, 0, 1)), ins)
            ir = b.inputs["Roughness"]
            r = ir.links[0].from_socket if ir.links else ir.default_value
            nt.links.new(mix_f(nt, wet, r, 0.12), ir)


def scatter(name, coll, ground_me, assets, x0, x1, dist, density, scale, seed, sink=0.0, clump=None, tile=None,
            zr=None, tilt=0.0):
    """GN scatter of `assets` children on the ground mesh between x0 and x1 (tile-local), instances only.
    clump = (noise scale, lo, hi): density follows a periodic noise mapped lo..hi -> 0..1 (groves and clearings)."""
    ob = bpy.data.objects.new(name, ground_me)
    coll.objects.link(ob)
    g = bpy.data.node_groups.new(name + "GN", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = g.nodes.new("NodeGroupInput"), g.nodes.new("NodeGroupOutput")
    pos = g.nodes.new("GeometryNodeInputPosition")
    sep = g.nodes.new("ShaderNodeSeparateXYZ")
    g.links.new(pos.outputs[0], sep.inputs[0])

    def cmp(op, v):
        c = g.nodes.new("FunctionNodeCompare")
        c.data_type, c.operation = "FLOAT", op
        g.links.new(sep.outputs["X"], c.inputs[0])
        c.inputs[1].default_value = v
        return c.outputs[0]
    both = g.nodes.new("FunctionNodeBooleanMath")
    both.operation = "AND"
    g.links.new(cmp("GREATER_THAN", x0), both.inputs[0])
    g.links.new(cmp("LESS_THAN", x1), both.inputs[1])
    if zr:                                                   # only between heights zr[0] and zr[1]
        for op, v in (("GREATER_THAN", zr[0]), ("LESS_THAN", zr[1])):
            c = g.nodes.new("FunctionNodeCompare")
            c.data_type, c.operation = "FLOAT", op
            g.links.new(sep.outputs["Z"], c.inputs[0])
            c.inputs[1].default_value = v
            a_ = g.nodes.new("FunctionNodeBooleanMath")
            a_.operation = "AND"
            g.links.new(both.outputs[0], a_.inputs[0])
            g.links.new(c.outputs[0], a_.inputs[1])
            both = a_
    dp = g.nodes.new("GeometryNodeDistributePointsOnFaces")
    dp.distribute_method = "POISSON"
    g.links.new(gi.outputs[0], dp.inputs["Mesh"])
    g.links.new(both.outputs[0], dp.inputs["Selection"])
    dp.inputs["Distance Min"].default_value = dist
    dp.inputs["Density Max"].default_value = density
    dp.inputs["Seed"].default_value = seed
    if clump:
        th = g.nodes.new("ShaderNodeMath")
        th.operation = "MULTIPLY"
        g.links.new(sep.outputs["Y"], th.inputs[0])
        th.inputs[1].default_value = 2 * math.pi / tile
        R = tile / (2 * math.pi)
        cz, sz = (g.nodes.new("ShaderNodeMath") for _ in range(2))
        for n_, op in ((cz, "COSINE"), (sz, "SINE")):
            n_.operation = op
            g.links.new(th.outputs[0], n_.inputs[0])
        cv = g.nodes.new("ShaderNodeCombineXYZ")
        g.links.new(sep.outputs["X"], cv.inputs["X"])
        cR = g.nodes.new("ShaderNodeMath")
        cR.operation = "MULTIPLY"
        g.links.new(cz.outputs[0], cR.inputs[0])
        cR.inputs[1].default_value = R
        g.links.new(cR.outputs[0], cv.inputs["Z"])
        sR = g.nodes.new("ShaderNodeMath")
        sR.operation = "MULTIPLY"
        g.links.new(sz.outputs[0], sR.inputs[0])
        sR.inputs[1].default_value = R
        nz = g.nodes.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "4D"
        nz.inputs["Scale"].default_value = clump[0]
        nz.inputs["Detail"].default_value = 2.0
        nz.inputs["W"].default_value = seed * 0.37
        g.links.new(cv.outputs[0], nz.inputs["Vector"])
        wadd = g.nodes.new("ShaderNodeMath")
        wadd.operation = "ADD"
        g.links.new(sR.outputs[0], wadd.inputs[0])
        wadd.inputs[1].default_value = seed * 13.0
        g.links.new(wadd.outputs[0], nz.inputs["W"])
        mr_ = g.nodes.new("ShaderNodeMapRange")
        mr_.inputs["From Min"].default_value, mr_.inputs["From Max"].default_value = clump[1], clump[2]
        g.links.new(nz.outputs["Fac"], mr_.inputs["Value"])
        g.links.new(mr_.outputs["Result"], dp.inputs["Density Factor"])
    ci = g.nodes.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = assets
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ri = g.nodes.new("FunctionNodeRandomValue")
    ri.data_type = "INT"
    sk(ri.inputs, "Min").default_value, sk(ri.inputs, "Max").default_value = 0, len(assets.objects) - 1
    sk(ri.inputs, "Seed").default_value = seed + 1
    rz = g.nodes.new("FunctionNodeRandomValue")
    rz.data_type = "FLOAT"
    sk(rz.inputs, "Min").default_value, sk(rz.inputs, "Max").default_value = 0.0, 2 * math.pi
    sk(rz.inputs, "Seed").default_value = seed + 2
    rs = g.nodes.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    sk(rs.inputs, "Min").default_value, sk(rs.inputs, "Max").default_value = scale
    sk(rs.inputs, "Seed").default_value = seed + 3
    rot = g.nodes.new("ShaderNodeCombineXYZ")
    g.links.new(sk(rz.outputs, "Value"), rot.inputs["Z"])
    for k, ax in enumerate("XY") if tilt else ():           # rocks: show different faces of the one scan
        rt = g.nodes.new("FunctionNodeRandomValue")
        rt.data_type = "FLOAT"
        sk(rt.inputs, "Min").default_value, sk(rt.inputs, "Max").default_value = -tilt, tilt
        sk(rt.inputs, "Seed").default_value = seed + 4 + k
        g.links.new(sk(rt.outputs, "Value"), rot.inputs[ax])
    iop = g.nodes.new("GeometryNodeInstanceOnPoints")
    g.links.new(dp.outputs["Points"], iop.inputs["Points"])
    g.links.new(ci.outputs[0], iop.inputs["Instance"])
    iop.inputs["Pick Instance"].default_value = True
    g.links.new(sk(ri.outputs, "Value"), iop.inputs["Instance Index"])
    g.links.new(rot.outputs[0], iop.inputs["Rotation"])
    g.links.new(sk(rs.outputs, "Value"), iop.inputs["Scale"])
    out = iop.outputs[0]
    if sink:
        tr = g.nodes.new("GeometryNodeTranslateInstances")
        g.links.new(out, tr.inputs["Instances"])
        tr.inputs["Translation"].default_value = (0, 0, -sink)
        out = tr.outputs[0]
    g.links.new(out, go.inputs[0])
    ob.modifiers.new("scatter", "NODES").node_group = g
    return ob


def terrain_mesh(tile, xs, zs, amp, seed, dy=8.0, dx=None):
    """Ground strip: columns at xs with base heights zs, rows every 8 m over y in [-tile/2, tile/2], plus rolling
    ground of height amp(x) made of sines whose periods divide the tile (seamless where tiles meet)."""
    rnd = random.Random(seed)
    waves = [(k, rnd.uniform(0.002, 0.03) * rnd.choice((-1, 1)), rnd.uniform(0, 2 * math.pi), w)
             for k, w in ((1, 1.0), (2, 0.8), (3, 0.6), (5, 0.45), (8, 0.3), (13, 0.18))]
    wsum = sum(w for *_, w in waves)
    bm = bmesh.new()
    ny = int(tile / dy)
    rows = []
    for j in range(ny + 1):
        y = -tile / 2 + tile * j / ny
        row = []
        for x, z in zip(xs, zs):
            h = sum(w * math.sin(2 * math.pi * k * y / tile + c * x + ph) for k, c, ph, w in waves) / wsum
            row.append(bm.verts.new((x + (dx(x, y) if dx else 0.0), y, z + amp(x) * (0.5 + 0.5 * h))))
        rows.append(row)
    for j in range(ny):
        for i in range(len(xs) - 1):
            a = (rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i])
            f = bm.faces.new(a if xs[1] > xs[0] else tuple(reversed(a)))
            f.smooth = True
    me = bpy.data.meshes.new("terrain")
    bm.to_mesh(me)
    bm.free()
    return me


def ramp(pts):
    """Piecewise-linear function of |x| through (x, value) points."""
    def f(x):
        x = abs(x)
        for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
            if x <= x1:
                return v0 + (v1 - v0) * max(0.0, x - x0) / (x1 - x0)
        return pts[-1][1]
    return f


# ------------------------------------------------------------------ the tile
def build_tile(tile, n_lamps, cool, sun_dir):
    coll = bpy.data.collections.new("Tile")
    M = dict(road=road_mat(tile), concrete=concrete_mat(tile), steel=steel_mat(tile),
             pole=steel_mat(tile, "PoleSteel", (0.30, 0.31, 0.32)), ground=ground_mat(tile),
             shore=shore_mat(tile), sea=sea_mat(tile), foam=foam_mat(tile),
             head=plain("LampHousing", (0.05, 0.052, 0.055), 0.35, 0.8),
             lens=plain("LedPanel", (0.9, 0.9, 0.9), 0.2, emit=cool, strength=3.0),
             refl=plain("Reflector", (0.6, 0.42, 0.12), 0.3),
             white=plain("PostWhite", (0.62, 0.62, 0.60), 0.45),
             green=plain("SignGreen", (0.010, 0.085, 0.040), 0.35))
    M["lens"].cycles.emission_sampling = "NONE"      # a faint glow, not a light source
    y0, y1 = -tile / 2, tile / 2

    # road surface (one quad; UV not needed, textures read object coords)
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((ROAD_X[0], y0, 0), (ROAD_X[1], y0, 0), (ROAD_X[1], y1, 0), (ROAD_X[0], y1, 0))]
    bm.faces.new(vs)
    mesh_obj("road", coll, bm, M["road"])

    # verges.  Sea side (right, past our rail, toward the low sun): a grass strip, then a bank down to the sea with
    # coves and grassy headlands.  Land side (left, past the opposite lanes): a ditch, then green hills climbing
    # steeply, as on a mountain coast road.  Profiles are offsets from the road edge.
    ho = [0.0, 1.9, 5.4, 7.4, 11.4, 17.4, 25.4, 37.4, 53.4, 73.4, 98.4, 128.4, 163.4, 208.4, 263.4, 333.4, 413.4,
          513.4, 633.4, 773.4]
    hz = [0.0, -0.25, -1.0, -0.9, -0.3, 0.8, 2.6, 6.0, 11.0, 18.0, 27.0, 38.0, 52.0, 70.0, 92.0, 118.0, 145.0, 175.0,
          205.0, 235.0]
    land = terrain_mesh(tile, [ROAD_X[0] - o for o in reversed(ho)], list(reversed(hz)),
                        ramp([(25.2, 0.0), (35.2, 1.0), (69.2, 4.0), (159.2, 14.0), (409.2, 40.0), (789.2, 70.0)]), 3)
    bo = [0.0, 1.4, 3.2, 4.7, 6.7, 9.2, 12.2, 16.2, 20.2, 24.2, 30.2, 44.2, 74.2]
    bz = [0.0, -0.2, -0.45, -0.9, -1.8, -3.0, -4.3, -5.6, -6.6, -7.4, -8.6, -10.5, -12.0]
    rnd = random.Random(17)
    cw = [(k, w, rnd.uniform(0, 2 * math.pi)) for k, w in ((3, 0.5), (5, 0.35), (8, 0.25), (13, 0.15))]
    x_top = ROAD_X[1] + 4.7

    def coast(x, y):            # headlands: the bank top (past x_top) runs out to sea by up to 75 m
        s_ = sum(w * math.sin(2 * math.pi * k * y / tile + ph) for k, w, ph in cw) / 1.25
        d = 85.0 * max(0.0, (s_ + 0.15) / 1.15) ** 1.6
        return d * min(1.0, max(0.0, (x - x_top) / 2.0))
    bank = terrain_mesh(tile, [ROAD_X[1] + o for o in bo], bz,
                        ramp([(7.8, 0.0), (10.8, 0.3), (14.8, 1.2), (22.8, 2.2), (36.8, 2.6), (80.8, 2.0)]), 5,
                        dy=4.0, dx=coast)
    land.materials.append(M["ground"])
    bank.materials.append(M["shore"])
    for me in (land, bank):
        coll.objects.link(bpy.data.objects.new("verge", me))
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(v) for v in ((ROAD_X[1] + 2.0, y0, SEA_Z), (4000.0, y0, SEA_Z), (4000.0, y1, SEA_Z),
                                            (ROAD_X[1] + 2.0, y1, SEA_Z))])
    mesh_obj("sea", coll, bm, M["sea"])
    shoreline_ribbon("surf", coll, bank, len(bo), M["foam"], out=1.0)

    # median: precast New Jersey barrier with segment joints, amber delineators on top every 25 m
    extrude_profile("barrier", coll, jersey_profile(), y0, y1, int(tile / 4), M["concrete"], X_MED, uv_period=2.0)
    bm = bmesh.new()
    for k in range(int(tile / 25)):
        add_box(bm, (X_MED, y0 + k * 25.0 + 3.0, 0.86), (0.06, 0.012, 0.09))
    mesh_obj("delineators", coll, bm, M["refl"])

    # W-beam guardrails (right of our lanes, far left of the opposite lanes): rail, posts every 4 m, blockouts
    for xr, face in ((X_RAIL, -1), (X_RAIL_L, 1)):
        extrude_profile("wbeam", coll, wbeam_profile(face), y0, y1, int(tile / 4), M["steel"], xr).location.z = 0.62
        bm = bmesh.new()
        bmr = bmesh.new()
        for k in range(int(tile / 4)):
            y = y0 + k * 4.0 + 1.0
            add_box(bm, (xr - face * 0.24, y, 0.36), (0.10, 0.15, 0.95))
            add_box(bm, (xr - face * 0.12, y, 0.62), (0.13, 0.12, 0.30))
            if k % 5 == 0:
                add_box(bmr, (xr + face * 0.05, y, 0.82), (0.012, 0.07, 0.05))
        mesh_obj("posts", coll, bm, M["steel"])
        mesh_obj("rail_reflectors", coll, bmr, M["refl"])

    # distance markers every 100 m on the right verge: white post, green plate
    bm, bmg = bmesh.new(), bmesh.new()
    for k in range(int(tile / 100)):
        y = y0 + k * 100.0 + 40.0
        add_box(bm, (6.95, y, 0.55), (0.10, 0.10, 1.1))
        add_box(bmg, (6.95, y - 0.06, 1.0), (0.32, 0.015, 0.22))
    mesh_obj("km_posts", coll, bm, M["white"])
    mesh_obj("km_plates", coll, bmg, M["green"])

    # lamp poles in the median every 50 m, double LED heads (just glowing at dusk, no light objects)
    bm_pole, bm_head, bm_lens = bmesh.new(), bmesh.new(), bmesh.new()
    for k in range(n_lamps):
        y = y0 + (k + 0.5) * tile / n_lamps
        for side in (1, -1):
            c = lamp_pole(bm_pole, X_MED, y, 10.0, X_MED + side * 2.6)
            lamp_head(bm_head, bm_lens, c, side)
    mesh_obj("poles", coll, bm_pole, M["pole"], smooth=True)
    mesh_obj("heads", coll, bm_head, M["head"])
    mesh_obj("leds", coll, bm_lens, M["lens"])

    # vegetation (Poly Haven, CC0): coastal grassland, scrub and broadleaf groves -- no dark conifer forest
    broad = asset_collection("AssetBroadleaf", [PH / "island_tree_02" / "island_tree_02.gltf"])
    small = asset_collection("AssetTreeSmall", [PH / "tree_small_02" / "tree_small_02.gltf"])
    shrubs = asset_collection("AssetShrub", [PH / "shrub_01" / "shrub_01.gltf", PH / "shrub_02" / "shrub_02.gltf",
                                             PH / "shrub_04" / "shrub_04.gltf"])
    grass = asset_collection("AssetGrass", [PH / "grass_medium_01" / "grass_medium_01.gltf",
                                            PH / "grass_medium_02" / "grass_medium_02.gltf"])
    rocks = asset_collection("AssetRock", [PH / "boulder_01" / "boulder_01.gltf"])
    wet_rock(rocks)
    T = dict(tile=tile)
    L = ROAD_X[0]
    # land side: grass verge, scrub past the ditch, broadleaf groves on the hillsides, open grass between
    scatter("grass_h", coll, land, grass, L - 7.4, L - 0.2, 0.28, 5.0, (1.8, 3.4), 11, clump=(0.08, 0.2, 0.55), **T)
    scatter("mgrass_h", coll, land, grass, L - 53.4, L - 7.4, 0.6, 1.2, (2.2, 4.0), 13, clump=(0.03, 0.3, 0.6), **T)
    scatter("shrub_h", coll, land, shrubs, L - 33.4, L - 2.4, 1.1, 0.35, (1.0, 1.9), 21, sink=0.1, clump=(0.04, 0.35, 0.6), **T)
    scatter("rock_h", coll, land, rocks, L - 53.4, L - 5.4, 9.0, 0.004, (0.3, 0.9), 51, sink=0.25, clump=(0.03, 0.5, 0.75), **T)
    scatter("small_h", coll, land, small, L - 83.4, L - 11.4, 3.5, 0.03, (1.0, 1.7), 31, clump=(0.02, 0.45, 0.65), **T)
    scatter("broad_h", coll, land, broad, L - 193.4, L - 19.4, 7.0, 0.008, (2.4, 3.4), 61, clump=(0.015, 0.45, 0.65), **T)
    scatter("shrub_hb", coll, land, shrubs, L - 393.4, L - 33.4, 3.0, 0.04, (2.0, 3.2), 23, sink=0.2, clump=(0.01, 0.4, 0.62), **T)
    scatter("broad_hb", coll, land, broad, L - 693.4, L - 193.4, 9.0, 0.006, (2.6, 3.8), 63, clump=(0.006, 0.42, 0.6), **T)
    scatter("small_hb", coll, land, small, L - 593.4, L - 133.4, 7.0, 0.008, (1.2, 2.0), 33, clump=(0.006, 0.45, 0.65), **T)
    # sea side: grass on the strip past the rail and over the headlands, scrub along the top of the bank, boulders
    # only down at the waterline
    R = ROAD_X[1]
    scatter("grass_s", coll, bank, grass, R + 0.1, R + 5.2, 0.22, 8.0, (1.6, 3.0), 12, clump=(0.08, 0.15, 0.6), **T)
    scatter("hgrass_s", coll, bank, grass, R + 5.2, R + 95.0, 0.35, 3.5, (1.8, 3.2), 14, clump=(0.05, 0.2, 0.6),
            zr=(-2.6, 9.0), **T)
    scatter("shrub_s", coll, bank, shrubs, R + 2.7, R + 95.0, 1.6, 0.06, (0.8, 1.4), 22, sink=0.1, clump=(0.04, 0.4, 0.7),
            zr=(-2.4, 9.0), **T)
    scatter("rock_s", coll, bank, rocks, R + 8.0, R + 160.0, 1.4, 0.35, (0.5, 2.4), 52, sink=0.35,
            clump=(0.05, 0.25, 0.6), zr=(SEA_Z - 1.2, SEA_Z + 2.2), tilt=0.6, **T)
    return coll
