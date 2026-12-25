"""Import the 992.2 Targa 4 GTS model and turn it into the user's car (spec: 911 Targa 4 GTS.pdf).

Viola Metallic, yellow PCCB calipers, silver PORSCHE side stripe (AMJ), GTS script deleted, Targa top open and
windows down (as the model ships), Bordeaux interior leather, glowing light bar and headlights.
Just after the rain: water beads (real little lenses) in loose drifts on the paint, the gloss-black Targa hoop and
the lamp glass, road grime on the sills.
Called from scene.py: build_car(rig, car_x, v, t, frames).
"""
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

GLB = Path(__file__).parent.parent / "assets" / "model" / "car.glb"
DECALS = Path(__file__).parent.parent / "assets" / "decals"       # drawn by decals.py
VIOLA = (0.058, 0.038, 0.128)          # linear RGB, Viola Metallic (sampled from the PDF renders)
YELLOW = (0.91, 0.55, 0.0)              # PCCB caliper yellow
# side stripe texture layout (must match decals.py) and where it sits in the PDF side render x598
S0, S1, H0, H1, LM = -10.0, 1245.0, -50.0, 50.0, 1235.0           # texture extent (tex mm), mirror axis
REF_K = 0.3475                                                     # px per tex mm in x598
REF_WHEELS = ((518.5, 644.5), (1419.0, 652.5))                     # rear / front wheel centres in x598 (px)
REF_TIP = (834.0, 648.57)                                          # stripe rear tip, letter centre line (px)
REF_SLOPE = 0.035                                                  # centre line drops towards the front (px/px)
R_WHEEL = 0.3453                        # rolling radius, m: rounded to whole, even turns per loop


def P(m):
    return m.node_tree.nodes.get("Principled BSDF")


def node(nt, kind, loc=(0, 0), **inputs):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def unlink_input(m, sock):
    for l in list(m.node_tree.links):
        if l.to_socket == sock:
            m.node_tree.links.remove(l)


# ------------------------------------------------------------------ materials
def water_mat():
    """A water bead: a clear lens (IOR 1.33).  Shadow rays pass straight through, so the paint under a bead is not
    left in a dark spot (no caustics to bring that light back)."""
    m = bpy.data.materials.get("WaterBead")
    if m:
        return m
    m = new_mat("WaterBead")
    nt = m.node_tree
    nt.nodes.remove(P(m))
    gl = node(nt, "ShaderNodeBsdfGlass", IOR=1.33, Roughness=0.0)
    mx = node(nt, "ShaderNodeMixShader")
    nt.links.new(node(nt, "ShaderNodeLightPath").outputs["Is Shadow Ray"], mx.inputs[0])
    nt.links.new(gl.outputs[0], mx.inputs[1])
    nt.links.new(node(nt, "ShaderNodeBsdfTransparent").outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


def water_beads(obj, on_mat, dmin, dmax, r0, r1, side, seed):
    """Beads left by the rain as real little water lenses on obj's faces that use on_mat: Poisson-spaced so they
    never merge, in loose drifts (a noise field over the body) rather than an even carpet, on upward faces, sparse on
    the flanks, none underneath.  Each a slightly irregular flat dome (contact angle ~70 deg on waxed paint).
    Sizes in metres (object scale 1)."""
    up = obj.matrix_world.to_3x3().inverted() @ Vector((0, 0, 1))
    up.normalize()
    s = obj.matrix_world.to_scale()[0]                             # metres -> object units
    dmin, dmax, r0, r1 = dmin / s, dmax * s * s, r0 / s, r1 / s
    ng = bpy.data.node_groups.new("Beads_" + on_mat.name, "GeometryNodeTree")
    if hasattr(ng, "is_modifier"):
        ng.is_modifier = True
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links.new

    def mt(op, a, b, c=None):
        n = N.new("ShaderNodeMath")
        n.operation = op
        for i_, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i_].default_value = v
            else:
                L(v, n.inputs[i_])
        return n.outputs[0]

    def rand(k):
        r = N.new("FunctionNodeRandomValue")
        r.inputs["Seed"].default_value = seed * 7 + k
        return r.outputs["Value"]

    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L(N.new("GeometryNodeInputNormal").outputs["Normal"], dot.inputs[0])
    dot.inputs[1].default_value = up
    fac = N.new("ShaderNodeMapRange")                              # facing -> density factor side..1
    fac.inputs["From Min"].default_value, fac.inputs["From Max"].default_value = 0.0, 0.75
    fac.inputs["To Min"].default_value, fac.inputs["To Max"].default_value = side, 1.0
    L(dot.outputs["Value"], fac.inputs["Value"])
    drift = N.new("ShaderNodeTexNoise")                             # drifts ~25 cm across
    drift.noise_dimensions = "4D"
    drift.inputs["Scale"].default_value = s / 0.25
    drift.inputs["Detail"].default_value = 2.0
    drift.inputs["W"].default_value = seed
    dm = N.new("ShaderNodeMapRange")
    dm.inputs["From Min"].default_value, dm.inputs["From Max"].default_value = 0.38, 0.66
    dm.inputs["To Min"].default_value, dm.inputs["To Max"].default_value = 0.08, 1.0
    L(drift.outputs["Fac"], dm.inputs["Value"])
    above = mt("GREATER_THAN", dot.outputs["Value"], -0.3)
    ms = N.new("GeometryNodeMaterialSelection")
    ms.inputs["Material"].default_value = on_mat
    sel = N.new("FunctionNodeBooleanMath")
    sel.operation = "AND"
    L(ms.outputs[0], sel.inputs[0])
    L(above, sel.inputs[1])
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "POISSON"
    dist.inputs["Distance Min"].default_value = dmin
    dist.inputs["Density Max"].default_value = dmax
    dist.inputs["Seed"].default_value = seed
    L(gi.outputs[0], dist.inputs["Mesh"])
    L(sel.outputs[0], dist.inputs["Selection"])
    L(mt("MULTIPLY", fac.outputs["Result"], dm.outputs["Result"]), dist.inputs["Density Factor"])
    sph = N.new("GeometryNodeMeshUVSphere")
    sph.inputs["Segments"].default_value, sph.inputs["Rings"].default_value = 20, 10
    sm = N.new("GeometryNodeSetShadeSmooth")
    L(sph.outputs["Mesh"], sm.inputs["Mesh"])
    setm = N.new("GeometryNodeSetMaterial")
    setm.inputs["Material"].default_value = water_mat()
    L(sm.outputs[0], setm.inputs["Geometry"])
    rad = mt("MULTIPLY_ADD", mt("POWER", rand(1), 1.4), r1 - r0, r0)   # radius r0..r1, mid sizes most common
    scl = N.new("ShaderNodeCombineXYZ")                            # a little out of round, flat domes
    L(mt("MULTIPLY", rad, mt("MULTIPLY_ADD", rand(2), 0.35, 0.83)), scl.inputs["X"])
    L(mt("MULTIPLY", rad, mt("MULTIPLY_ADD", rand(3), 0.35, 0.83)), scl.inputs["Y"])
    L(mt("MULTIPLY", rad, 0.48), scl.inputs["Z"])
    ins = N.new("GeometryNodeInstanceOnPoints")
    L(dist.outputs["Points"], ins.inputs["Points"])
    L(setm.outputs[0], ins.inputs["Instance"])
    L(dist.outputs["Rotation"], ins.inputs["Rotation"])
    L(scl.outputs[0], ins.inputs["Scale"])
    spin = N.new("GeometryNodeRotateInstances")                    # random turn about the surface normal
    L(ins.outputs[0], spin.inputs["Instances"])
    rz = N.new("ShaderNodeCombineXYZ")
    L(mt("MULTIPLY", rand(4), 6.2832), rz.inputs["Z"])
    L(rz.outputs[0], spin.inputs["Rotation"])
    spin.inputs["Local Space"].default_value = True
    join = N.new("GeometryNodeJoinGeometry")
    L(spin.outputs[0], join.inputs[0])
    L(gi.outputs[0], join.inputs[0])
    L(join.outputs[0], go.inputs[0])
    mod = obj.modifiers.new("WaterBeads", "NODES")
    mod.node_group = ng


def mth(nt, op, a, b=None, c=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def mr(nt, v, a, b, c=0.0, d=1.0):
    n = nt.nodes.new("ShaderNodeMapRange")
    n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = a, b
    n.inputs["To Min"].default_value, n.inputs["To Max"].default_value = c, d
    nt.links.new(v, n.inputs["Value"])
    return n.outputs["Result"]


def paint_mat(car):
    m = new_mat("ViolaMetallic")
    nt = m.node_tree
    b = P(m)
    b.inputs["Metallic"].default_value = 0.9
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.025
    b.inputs["Coat IOR"].default_value = 1.5
    tc = node(nt, "ShaderNodeTexCoord", (-1100, 0))
    # metallic flake: tiny random normals under the clear coat
    fl = node(nt, "ShaderNodeTexVoronoi", (-850, -150), Scale=2600.0)
    nt.links.new(tc.outputs["Object"], fl.inputs["Vector"])
    fb = node(nt, "ShaderNodeBump", (-600, -150), Strength=0.12, Distance=0.0002)
    nt.links.new(fl.outputs["Color"], fb.inputs["Height"])
    nt.links.new(fb.outputs["Normal"], b.inputs["Normal"])
    # road grime thrown up on the sills and behind the wheels after a wet drive
    tcc = node(nt, "ShaderNodeTexCoord")
    tcc.object = car
    zs = node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tcc.outputs["Object"], zs.inputs[0])
    gn = node(nt, "ShaderNodeTexNoise", Scale=9.0, Detail=4.0, Roughness=0.6)
    nt.links.new(tcc.outputs["Object"], gn.inputs["Vector"])
    grime = mr(nt, mth(nt, "MULTIPLY_ADD", gn.outputs["Fac"], 0.22, zs.outputs["Z"]), 0.50, 0.30)
    col = node(nt, "ShaderNodeMix")
    col.data_type = "RGBA"
    col.inputs[6].default_value = (*VIOLA, 1)
    col.inputs[7].default_value = (VIOLA[0] * 0.35, VIOLA[1] * 0.33, VIOLA[2] * 0.28, 1)
    nt.links.new(mth(nt, "MULTIPLY", grime, 0.8), col.inputs["Factor"])
    nt.links.new(col.outputs[2], b.inputs["Base Color"])
    nt.links.new(mr(nt, grime, 0.0, 1.0, 0.30, 0.55), b.inputs["Roughness"])
    return m


def glass_mat(name, tint=0.30, rough=0.015):
    """Thin automotive glass: Fresnel mix of tinted see-through and a sharp mirror (no refraction cost)."""
    m = new_mat(name)
    nt = m.node_tree
    out = nt.nodes["Material Output"]
    nt.nodes.remove(P(m))
    fr = node(nt, "ShaderNodeFresnel", (-400, 200), IOR=1.52)
    tr = node(nt, "ShaderNodeBsdfTransparent", (-400, 0), Color=(tint, tint, tint * 1.04, 1))
    gl = node(nt, "ShaderNodeBsdfGlossy", (-400, -150), Roughness=rough, Color=(1, 1, 1, 1))
    mx = node(nt, "ShaderNodeMixShader", (-150, 0))
    nt.links.new(fr.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def recolour(materials):
    for m in materials:
        n = m.name
        b = P(m)
        if "Paint_Material" in n:
            continue
        if "CallipersCallip_e3019f3" in n and b:                      # caliper body
            unlink_input(m, b.inputs["Base Color"])
            b.inputs["Base Color"].default_value = (*YELLOW, 1)
            b.inputs["Metallic"].default_value = 0.0
            b.inputs["Roughness"].default_value = 0.3
            b.inputs["Coat Weight"].default_value = 0.6
        elif "CallipersCallip_48b0333" in n and b:                    # caliper lettering: black on yellow
            for l in list(m.node_tree.links):
                if l.to_socket == b.inputs["Base Color"]:
                    m.node_tree.links.remove(l)
            b.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1)
        elif "_Wheel1A" in n and b:                                    # disc face lives in the wheel atlas: near-white
            nt = m.node_tree                                           # -> mid grey; black rim and crest untouched
            l = next(l for l in nt.links if l.to_socket == b.inputs["Base Color"])
            hsv = nt.nodes.new("ShaderNodeSeparateColor")
            hsv.mode = "HSV"
            nt.links.new(l.from_socket, hsv.inputs[0])
            bright = node(nt, "ShaderNodeMapRange", (0, 0))
            bright.inputs["From Min"].default_value, bright.inputs["From Max"].default_value = 0.45, 0.75
            nt.links.new(hsv.outputs[2], bright.inputs["Value"])
            grey = node(nt, "ShaderNodeMapRange", (0, 0))
            grey.inputs["From Min"].default_value, grey.inputs["From Max"].default_value = 0.25, 0.08
            nt.links.new(hsv.outputs[1], grey.inputs["Value"])
            fac = node(nt, "ShaderNodeMath", (0, 0))
            fac.operation = "MULTIPLY"
            nt.links.new(bright.outputs["Result"], fac.inputs[0])
            nt.links.new(grey.outputs["Result"], fac.inputs[1])
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs[7].default_value = (0.42, 0.42, 0.42, 1)
            nt.links.new(fac.outputs[0], mix.inputs["Factor"])
            nt.links.new(l.from_socket, mix.inputs[6])
            dark = nt.nodes.new("ShaderNodeMix")                       # rims and tyres a shade deeper (PDF: black)
            dark.data_type, dark.blend_type = "RGBA", "MULTIPLY"
            dark.inputs["Factor"].default_value = 1.0
            dark.inputs[7].default_value = (0.6, 0.6, 0.6, 1)
            nt.links.new(mix.outputs[2], dark.inputs[6])
            nt.links.new(dark.outputs[2], b.inputs["Base Color"])
        elif n == "gtsphong2" and b:                                   # caliper body face (sits beside the yellow trim)
            unlink_input(m, b.inputs["Base Color"])
            b.inputs["Base Color"].default_value = (*YELLOW, 1)
            b.inputs["Metallic"].default_value = 0.0
            b.inputs["Roughness"].default_value = 0.3
            b.inputs["Coat Weight"].default_value = 0.6
        elif "InteriorA_Material1" in n and b:                         # dash, door cards, console: exported 64 %
            b.inputs["Metallic"].default_value = 0.0                   # metallic, which read as a flat dark mirror ->
            b.inputs["Roughness"].default_value = 0.55                 # matte leather / soft-touch with relief
            relief(m, b, 2.2)
        elif "InteriorTilling" in n and b:                             # Bordeaux Red leather
            relief(m, b, 1.6)
            mix = m.node_tree.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (0.42, 0.03, 0.045, 1)
            for l in list(m.node_tree.links):
                if l.to_socket == b.inputs["Base Color"]:
                    m.node_tree.links.new(l.from_socket, mix.inputs[6])
                    m.node_tree.links.remove(l)
            m.node_tree.links.new(mix.outputs[2], b.inputs["Base Color"])
        elif n == "red_glass":                                         # full-width light bar
            m.node_tree.nodes.remove(b)
            em = node(m.node_tree, "ShaderNodeEmission", (0, 0), Color=(1.0, 0.03, 0.02, 1), Strength=9.0)
            m.node_tree.links.new(em.outputs[0], m.node_tree.nodes["Material Output"].inputs["Surface"])
        elif "BadgeA_Material" in n:
            delete_gts(m)


def relief(m, b, nm_strength):
    """Stronger baked normal map plus soft padding undulations (~4 cm), so stitched panels and the cluster hood
    read as shapes.  Nothing finer than a few pixels at the camera distance, or it would sparkle."""
    nt = m.node_tree
    nm = next((nd for nd in nt.nodes if nd.type == "NORMAL_MAP"), None)
    if nm:
        nm.inputs["Strength"].default_value = nm_strength
    nz = node(nt, "ShaderNodeTexNoise", Scale=25.0, Detail=2.0, Roughness=0.5)
    nt.links.new(node(nt, "ShaderNodeTexCoord").outputs["Object"], nz.inputs["Vector"])
    bp = node(nt, "ShaderNodeBump", Strength=0.35, Distance=0.004)
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    if nm:
        nt.links.new(nm.outputs["Normal"], bp.inputs["Normal"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])


def delete_gts(m):
    """Side 'GTS' lettering deleted (6F0): clear the door lettering from the badge atlas, keep the crests."""
    img = next(nd.image for nd in m.node_tree.nodes if nd.type == "TEX_IMAGE" and nd.image and nd.image.size[0] == 512)
    w, h = img.size
    px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)
    a = px[..., 3] > 0.5
    # connected column bands of opaque pixels left of the crest: [PORSCHE script] [GTS]
    cols = a[:, : int(w * 0.42)].any(axis=0)
    bands, start = [], None
    for x, c in enumerate(list(cols) + [False]):
        if c and start is None:
            start = x
        elif not c and start is not None:
            bands.append((start, x))
            start = None
    print("badge bands", bands)
    for x0, x1 in bands:                                               # both are door lettering (side GTS): option 6F0
        px[:, x0:x1, 3] = 0.0
        img.pixels[:] = px.ravel()
        img.pack()


def decal_tex(nt, name, vec, loc):
    im = node(nt, "ShaderNodeTexImage", loc)
    im.image = bpy.data.images.load(str(DECALS / name), check_existing=True)
    im.image.colorspace_settings.name = "Non-Color"
    im.extension = "CLIP"
    nt.links.new(vec, im.inputs["Vector"])
    return im


def side_stripe(m, car):
    """AMJ silver stripe in the paint shader, projected from the side in the car frame (no extra geometry).

    The PDF side render is anchored on the wheel centres (same depth as the door skin), which also fixes its scale."""
    assert car.matrix_world.to_3x3().is_identity, "normal mask assumes the car frame is world-aligned"
    inv = car.matrix_world.inverted()
    (_, yr, zr) = inv @ bpy.data.objects["3DWheel Rear L"].matrix_world.translation
    (_, yf, _) = inv @ bpy.data.objects["3DWheel Front L"].matrix_world.translation
    (rx, ry), (fx, _) = REF_WHEELS
    kpx = (fx - rx) / (yf - yr)                                    # x598 px per metre at the door skin
    yt = yr + (REF_TIP[0] - rx) / kpx
    zt = zr + (ry - REF_TIP[1]) / kpx
    th = math.atan(REF_SLOPE)
    k = kpx / REF_K                                                # tex mm per metre
    a, b = k * math.cos(th), -k * math.sin(th)                     # s_tex = a*y + b*z + c
    d, e = k * math.sin(th), k * math.cos(th)                      # h_tex = d*y + e*z + f
    c, f = -(a * yt + b * zt), -(d * yt + e * zt)
    W, Hh = S1 - S0, H1 - H0
    print(f"stripe tip y={yt:.3f} z={zt:.3f}, scale {1000 / k:.3f} real mm per tex mm")

    nt = m.node_tree
    paint = P(m)
    tc = node(nt, "ShaderNodeTexCoord", (-1400, 600))
    tc.object = car
    sep = node(nt, "ShaderNodeSeparateXYZ", (-1200, 600))
    nt.links.new(tc.outputs["Object"], sep.inputs[0])

    def lin(src_y, src_z, ky, kz, k0, loc):                        # ky*y + kz*z + k0
        m1 = node(nt, "ShaderNodeMath", loc)
        m1.operation = "MULTIPLY_ADD"
        nt.links.new(src_y, m1.inputs[0])
        m1.inputs[1].default_value, m1.inputs[2].default_value = ky, k0
        m2 = node(nt, "ShaderNodeMath", (loc[0] + 170, loc[1]))
        m2.operation = "MULTIPLY_ADD"
        nt.links.new(src_z, m2.inputs[0])
        m2.inputs[1].default_value = kz
        nt.links.new(m1.outputs[0], m2.inputs[2])
        return m2.outputs[0]
    uL = lin(sep.outputs["Y"], sep.outputs["Z"], a / W, b / W, (c - S0) / W, (-1000, 700))
    v = lin(sep.outputs["Y"], sep.outputs["Z"], d / Hh, e / Hh, (f - H0) / Hh, (-1000, 500))
    uR = node(nt, "ShaderNodeMath", (-650, 800))                   # right side: mirrored layout
    uR.operation = "SUBTRACT"
    uR.inputs[0].default_value = (LM - 2 * S0) / W
    nt.links.new(uL, uR.inputs[1])
    alphas = []
    # x598 shows the right flank: its layout runs rear->front along +y (uL); the left flank is the mirror (uR)
    for i, (u, name) in enumerate(((uR.outputs[0], "side_left.png"), (uL, "side_right.png"))):
        cv = node(nt, "ShaderNodeCombineXYZ", (-480, 700 - 200 * i))
        nt.links.new(u, cv.inputs["X"])
        nt.links.new(v, cv.inputs["Y"])
        alphas.append(decal_tex(nt, name, cv.outputs[0], (-300, 700 - 260 * i)).outputs["Alpha"])
    right = node(nt, "ShaderNodeMath", (-300, 1000))
    right.operation = "GREATER_THAN"
    nt.links.new(sep.outputs["X"], right.inputs[0])
    pick = node(nt, "ShaderNodeMix", (-60, 800))
    pick.data_type = "FLOAT"
    nt.links.new(right.outputs[0], pick.inputs["Factor"])
    nt.links.new(alphas[0], pick.inputs["A"])
    nt.links.new(alphas[1], pick.inputs["B"])
    geo = node(nt, "ShaderNodeNewGeometry", (-480, 1150))          # only the flanks, no smearing on sills
    gs = node(nt, "ShaderNodeSeparateXYZ", (-300, 1150))
    nt.links.new(geo.outputs["Normal"], gs.inputs[0])
    nx = node(nt, "ShaderNodeMath", (-120, 1150))
    nx.operation = "ABSOLUTE"
    nt.links.new(gs.outputs["X"], nx.inputs[0])
    side = node(nt, "ShaderNodeMapRange", (60, 1150))
    side.inputs["From Min"].default_value, side.inputs["From Max"].default_value = 0.25, 0.45
    nt.links.new(nx.outputs[0], side.inputs["Value"])
    fac = node(nt, "ShaderNodeMath", (200, 900))
    fac.operation = "MULTIPLY"
    nt.links.new(pick.outputs["Result"], fac.inputs[0])
    nt.links.new(side.outputs["Result"], fac.inputs[1])
    silver = node(nt, "ShaderNodeBsdfPrincipled", (200, 400))
    silver.inputs["Base Color"].default_value = (0.60, 0.61, 0.62, 1)
    silver.inputs["Metallic"].default_value = 1.0
    silver.inputs["Roughness"].default_value = 0.30
    mix = node(nt, "ShaderNodeMixShader", (450, 300))
    nt.links.new(fac.outputs[0], mix.inputs[0])
    nt.links.new(paint.outputs[0], mix.inputs[1])
    nt.links.new(silver.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])


def plate_911(car, objs):
    """No plate in the PDF: body-colour recess with a silver '911' (plate mesh UVs span 0..1)."""
    o = next(o for o in objs if o.type == "MESH" and any(s.material and "ManufacturerPlat" in s.material.name for s in o.material_slots))
    M = car.matrix_world.inverted() @ o.matrix_world
    me = o.data
    uv = me.uv_layers.active.data
    pos = np.array([tuple(M @ me.vertices[l.vertex_index].co) for l in me.loops])
    u = np.array([uv[i].uv[:] for i in range(len(me.loops))])
    cx, cz = np.corrcoef(u[:, 0], pos[:, 0])[0, 1], np.corrcoef(u[:, 1], pos[:, 2])[0, 1]
    assert abs(cx) > 0.7 and abs(cz) > 0.7, f"plate UVs not aligned with x/z: {cx:.2f} {cz:.2f}"
    m = new_mat("Plate911")
    nt = m.node_tree
    b = P(m)
    b.inputs["Base Color"].default_value = (*VIOLA, 1)
    b.inputs["Metallic"].default_value = 0.75
    b.inputs["Roughness"].default_value = 0.30
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.03
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    mp = node(nt, "ShaderNodeMapping", (-700, 0))                  # viewer's right = car +x, up = +z
    mp.inputs["Scale"].default_value = (1 if cx > 0 else -1, 1 if cz > 0 else -1, 1)
    mp.inputs["Location"].default_value = (0 if cx > 0 else 1, 0 if cz > 0 else 1, 0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    im = decal_tex(nt, "plate_911.png", mp.outputs[0], (-500, 0))
    silver = node(nt, "ShaderNodeBsdfPrincipled", (-200, -300))
    silver.inputs["Base Color"].default_value = (0.80, 0.81, 0.82, 1)
    silver.inputs["Metallic"].default_value = 1.0
    silver.inputs["Roughness"].default_value = 0.12
    mix = node(nt, "ShaderNodeMixShader", (200, 0))
    nt.links.new(im.outputs["Alpha"], mix.inputs[0])
    nt.links.new(b.outputs[0], mix.inputs[1])
    nt.links.new(silver.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    for s in o.material_slots:
        if s.material and "ManufacturerPlat" in s.material.name:
            s.material = m


def red_reflectors(car, objs):
    """Only the full-width bar glows; the lower bumper reflectors stay plain red."""
    m = new_mat("RedReflector")
    b = P(m)
    b.inputs["Base Color"].default_value = (0.30, 0.004, 0.004, 1)
    b.inputs["Roughness"].default_value = 0.12
    b.inputs["Emission Color"].default_value = (1.0, 0.02, 0.01, 1)
    b.inputs["Emission Strength"].default_value = 0.2
    inv = car.matrix_world.inverted()
    n = 0
    for o in objs:
        if o.type != "MESH" or not any(s.material and s.material.name == "red_glass" for s in o.material_slots):
            continue
        red = next(i for i, s in enumerate(o.material_slots) if s.material and s.material.name == "red_glass")
        o.data.materials.append(m)
        idx = len(o.data.materials) - 1
        M = inv @ o.matrix_world
        for p in o.data.polygons:
            if p.material_index == red and (M @ p.center).z < 0.6:
                p.material_index = idx
                n += 1
    print("reflector faces", n)


def rear_badges(car, objs):
    """Rear model designation and PORSCHE lettering stay standard matte black: the trim-atlas swatch (2,1) behind the car."""
    m = new_mat("MatteBlackBadge")
    b = P(m)
    b.inputs["Base Color"].default_value = (0.012, 0.012, 0.013, 1)
    b.inputs["Roughness"].default_value = 0.55
    inv = car.matrix_world.inverted()
    n = 0
    for o in objs:
        if o.type != "MESH" or not any(s.material and "Coloured_Material" in s.material.name for s in o.material_slots):
            continue
        M = inv @ o.matrix_world
        uvl = o.data.uv_layers.active.data
        o.data.materials.append(m)
        idx = len(o.data.materials) - 1
        for p in o.data.polygons:
            q = M @ p.center
            if q.y < -2.05 and 0.55 < q.z < 0.85:
                u = sum(uvl[i].uv.x for i in p.loop_indices) / p.loop_total
                v = sum(uvl[i].uv.y for i in p.loop_indices) / p.loop_total
                if int(u * 8) == 2 and int(v * 8) == 1:
                    p.material_index = idx
                    n += 1
    print("rear badge faces", n)


def gloss_black_mirrors(car, paint_obj):
    """High-gloss black package (2D5): the mirror housings are black in the PDF renders, not body colour."""
    m = new_mat("GlossBlack")
    b = P(m)
    b.inputs["Base Color"].default_value = (0.008, 0.008, 0.009, 1)
    b.inputs["Roughness"].default_value = 0.1
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.02
    paint_obj.data.materials.append(m)
    idx = len(paint_obj.data.materials) - 1
    M = car.matrix_world.inverted() @ paint_obj.matrix_world
    n = 0
    for p in paint_obj.data.polygons:
        q = M @ p.center
        if abs(q.x) > 0.86 and 0.2 < q.y < 0.52 and 0.855 < q.z < 1.0:
            p.material_index = idx
            n += 1
    print("mirror faces", n)


def mirror_glass(car, objs):
    """The door and rear-view mirror glass sits in the 'Coloured' atlas (metallic 0.66, roughness 0.38), so it
    rendered as a blurred silver plate.  All three glasses (both doors, the rear-view mirror) are one UV island of
    that atlas, u 0.04-0.075, v 0.305-0.325; its rear-facing faces get a real silvered-glass mirror."""
    m = new_mat("MirrorGlass")
    b = P(m)
    b.inputs["Base Color"].default_value = (0.80, 0.82, 0.84, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.0
    inv = car.matrix_world.inverted()
    n = 0
    for o in objs:
        if o.type != "MESH" or not any(s.material and "Coloured" in s.material.name for s in o.material_slots):
            continue
        M = inv @ o.matrix_world
        N = M.to_3x3().inverted().transposed()
        o.data.materials.append(m)
        idx = len(o.data.materials) - 1
        uv = o.data.uv_layers.active.data
        for p in o.data.polygons:
            pm = o.material_slots[p.material_index].material
            if not pm or "Coloured" not in pm.name:
                continue
            u = sum(uv[i].uv.x for i in p.loop_indices) / p.loop_total
            v = sum(uv[i].uv.y for i in p.loop_indices) / p.loop_total
            q, d = M @ p.center, (N @ p.normal).normalized()
            if 0.04 < u < 0.075 and 0.305 < v < 0.325 and d.y < -0.5 and q.z > 0.8:
                p.material_index = idx
                n += 1
    print("mirror glass faces", n)


def targa_bar(car, objs):
    """The Targa hoop lives in the interior atlas mesh (InteriorTilling) and rendered like matte rubber.  It is
    high-gloss black: wet clear coat over the atlas colour (keeps the silver 'targa' script), no leather grain."""
    src = next(m for m in bpy.data.materials if "InteriorTilling" in m.name)
    m = src.copy()
    m.name = "TargaBarGloss"
    b = P(m)
    for k in ("Roughness", "Metallic", "Normal"):
        unlink_input(m, b.inputs[k])
    b.inputs["Roughness"].default_value = 0.16
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.02
    inv = car.matrix_world.inverted()
    o = next(o for o in objs if o.type == "MESH" and any(sl.material is src for sl in o.material_slots))
    o.data.materials.append(m)
    idx = len(o.data.materials) - 1
    M = inv @ o.matrix_world
    pts = []
    for p in o.data.polygons:
        q = M @ p.center
        if -0.95 < q.y < -0.53 and q.z > 0.98:
            p.material_index = idx
            pts.append(q[:])
    pts = np.array(pts)
    print("targa hoop faces", len(pts), "bbox", pts.min(0).round(3), pts.max(0).round(3))
    return o, m


def headlights(car, objs):
    """Front lamp units lit (smoked matrix LED, 8JU): the bright parts of the lamp atlas glow cool white."""
    src = next(m for m in bpy.data.materials if m.name.endswith("LightA_Material1"))
    m = src.copy()
    m.name = "HeadlightLit"
    nt = m.node_tree
    b = P(m)
    l = next(l for l in nt.links if l.to_socket == b.inputs["Base Color"])
    bw = node(nt, "ShaderNodeRGBToBW")
    nt.links.new(l.from_socket, bw.inputs[0])
    b.inputs["Emission Color"].default_value = (0.86, 0.93, 1.0, 1)
    nt.links.new(mr(nt, bw.outputs[0], 0.45, 0.85, 0.0, 30.0), b.inputs["Emission Strength"])
    inv = car.matrix_world.inverted()
    n = 0
    for o in objs:
        if o.type != "MESH" or not any(s.material is src for s in o.material_slots):
            continue
        si = next(i for i, s in enumerate(o.material_slots) if s.material is src)
        o.data.materials.append(m)
        idx = len(o.data.materials) - 1
        M = inv @ o.matrix_world
        for p in o.data.polygons:
            if p.material_index == si and (M @ p.center).y > 1.5:
                p.material_index = idx
                n += 1
    print("headlight faces", n)


WHEEL_NAMES = {"3DWheel Front L": (-1, 1), "3DWheel Front R": (1, 1), "3DWheel Rear L": (-1, -1), "3DWheel Rear R": (1, -1)}


def face_data(o, M):
    """Face centres (transformed by M) and the material name of every face of mesh object o, as numpy arrays."""
    n = len(o.data.polygons)
    c = np.empty(n * 3)
    o.data.polygons.foreach_get("center", c)
    mi = np.empty(n, np.int32)
    o.data.polygons.foreach_get("material_index", mi)
    M = np.array(M)
    names = np.array([s.material.name if s.material else "" for s in o.material_slots] or [""])
    return c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3], names[mi]


def split_wheels(car, objs, tyre, rolling, hub_only=()):
    """For models whose four wheels come merged (FBX exports cut per material, 65k-vertex chunks): build one object
    per wheel, named like the reference model's wheel nodes (WHEEL_NAMES) so build_car's spin code runs unchanged.
    tyre: the tyre material; its faces fix each wheel's centre and radius (one wheel per x/y quadrant).
    rolling: every material that turns with the wheel, tyre included. Mirrored models often use a second rim
    material on one diagonal (FL+RR vs FR+RL): probe both sides before leaving one out.
    hub_only: rolling materials that also occur off the wheel (a logo on rim and caliper alike); they count only
    within 12 cm of the wheel centre. Calipers, caliper bolts, pads and shields stay with the body.
    Call it after the car is oriented and parented to `car`; check that all four wheels get the same face count."""
    inv = car.matrix_world.inverted()
    meshes = [o for o in objs if o.type == "MESH"]
    data = {o: face_data(o, inv @ o.matrix_world) for o in meshes}
    tc = np.vstack([c[m == tyre] for c, m in data.values()])
    cyl = {}
    for name, (sx, sy) in WHEEL_NAMES.items():
        q = tc[(np.sign(tc[:, 0]) == sx) & (np.sign(tc[:, 1]) == sy)]
        lo, hi = q.min(0), q.max(0)
        x0, x1 = (lo[0] - 0.01, hi[0] + 0.06) if sx < 0 else (lo[0] - 0.06, hi[0] + 0.01)   # 6 cm inboard: hub
        cyl[name] = ((lo + hi) / 2, (hi[2] - lo[2]) / 2 + 0.012, x0, x1)
    pieces = {name: [] for name in WHEEL_NAMES}
    for o in meshes:
        for name, (cen, r, x0, x1) in cyl.items():
            c, m = data[o]
            d = np.hypot(c[:, 1] - cen[1], c[:, 2] - cen[2])
            sel = np.isin(m, list(rolling)) & (d < r) & (c[:, 0] > x0) & (c[:, 0] < x1) & \
                (~np.isin(m, list(hub_only)) | (d < 0.12))
            if not sel.any():
                continue
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.faces.ensure_lookup_table()
            for f in bm.faces:
                f.select_set(False)
            for i in np.flatnonzero(sel):
                bm.faces[int(i)].select_set(True)
            bm.to_mesh(o.data)
            bm.free()
            before = set(bpy.data.objects)
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            with bpy.context.temp_override(active_object=o, object=o, selected_objects=[o], selected_editable_objects=[o]):
                bpy.ops.object.mode_set(mode="EDIT")
                bpy.ops.mesh.separate(type="SELECTED")
                bpy.ops.object.mode_set(mode="OBJECT")
            pieces[name] += [x for x in bpy.data.objects if x not in before]
            data[o] = face_data(o, inv @ o.matrix_world)               # o lost those faces
    out = []
    for name, ps in pieces.items():
        bpy.ops.object.select_all(action="DESELECT")
        for x in ps:
            x.select_set(True)
        bpy.context.view_layer.objects.active = ps[0]
        with bpy.context.temp_override(active_object=ps[0], object=ps[0], selected_objects=ps, selected_editable_objects=ps):
            bpy.ops.object.join()
        ps[0].name = name
        out.append(ps[0])
        print(f"{name}: {len(ps)} pieces, {len(ps[0].data.polygons)} faces")
    return out


def axle_of(P, name):
    """True axle of a wheel mesh (points in the car frame; the wheels carry 1-1.5 deg of modelled camber): the
    outer tyre sidewall is a surface of revolution, so the normal of a plane fitted to an annulus of it is the
    axle; the centre comes from a circle fit of the tread.  Iterated from the car's x axis.  Prints the sidewall
    runout about the result (0 = no wobble)."""
    a, c = np.array((1.0, 0.0, 0.0)), (P.min(0) + P.max(0)) / 2

    def polar(a, c):
        u = np.cross(a, (0.0, 0.0, 1.0))
        u /= np.linalg.norm(u)
        v = np.cross(a, u)
        d = P - c
        X, Y, Z = d @ u, d @ v, d @ a
        return u, v, X, Y, Z, np.hypot(X, Y)
    for _ in range(5):
        u, v, X, Y, Z, r = polar(a, c)
        t = r > r.max() * 0.96                                     # tread ring: Kasa circle fit in the wheel plane
        sol = np.linalg.lstsq(np.c_[X[t], Y[t], np.ones(t.sum())], X[t] ** 2 + Y[t] ** 2, rcond=None)[0]
        c = c + sol[0] / 2 * u + sol[1] / 2 * v
        u, v, X, Y, Z, r = polar(a, c)
        side = (r > r.max() * 0.80) & (r < r.max() * 0.94) & (Z > 0)          # outer tyre sidewall annulus
        Q = P[side]
        vec = np.linalg.eigh(np.cov((Q - Q.mean(0)).T))[1]
        a = vec[:, 0] * np.sign(vec[0, 0])
    u, v, X, Y, Z, r = polar(a, c)
    side = (r > r.max() * 0.80) & (r < r.max() * 0.94) & (Z > 0)
    ang = np.arctan2(Y, X)
    bins = [Z[side & (ang >= b) & (ang < b + 0.5236)].max() for b in np.arange(-math.pi, math.pi - 0.1, 0.5236)]
    print(f"{name}: axle tilt {math.degrees(math.acos(abs(a[0]))):.2f} deg, sidewall runout {1000 * (max(bins) - min(bins)):.1f} mm")
    return Vector(a), Vector(c)


def keep_world(ob, parent):
    mw = ob.matrix_world.copy()
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()
    ob.matrix_world = mw


# ------------------------------------------------------------------ main entry
DRIVER = Path(__file__).parent / "driver.blend"
WHEEL_N = Vector((0.0, -0.964, 0.266)).normalized()   # rim plane normal, toward the driver
WHEEL_PULL = 0.05                                     # driver.py seats the driver for this column setting


def pull_wheel(car, objs):
    """Slide the steering wheel out on its column (the reach adjustment), so a driver with his back on the seat
    holds it with bent arms: every mesh island lying wholly inside the wheel's disc moves; dash and column stay."""
    inv = car.matrix_world.inverted()
    C = Vector((-0.35, 0.255, 0.765))
    for o in objs:
        if o.type != "MESH":
            continue
        M = inv @ o.matrix_world
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        inside = []
        for v in bm.verts:
            d = M @ v.co - C
            h = d.dot(WHEEL_N)
            inside.append((d - h * WHEEL_N).length < 0.215 and -0.11 < h < 0.07)
        seen, sel = [False] * len(bm.verts), []
        for v in bm.verts:
            if seen[v.index]:
                continue
            stack, isl = [v], []
            seen[v.index] = True
            while stack:
                x = stack.pop()
                isl.append(x)
                for e in x.link_edges:
                    y = e.other_vert(x)
                    if not seen[y.index]:
                        seen[y.index] = True
                        stack.append(y)
            if all(inside[x.index] for x in isl):
                sel += isl
        if sel:
            bmesh.ops.translate(bm, vec=M.to_3x3().inverted() @ (WHEEL_N * WHEEL_PULL), verts=sel)
            bm.to_mesh(o.data)
            print("wheel pull:", o.name[:60], len(sel), "of", len(bm.verts), "verts")
        bm.free()


def add_driver(car):
    """Link the posed driver (driver.py) under the car frame; his meshes are already in car-local metres."""
    if not DRIVER.exists():
        print("no driver.blend: the car drives itself")
        return
    with bpy.data.libraries.load(str(DRIVER), link=False) as (src, dst):
        dst.objects = list(src.objects)
    coll = bpy.data.collections.new("Driver")
    bpy.context.scene.collection.children.link(coll)
    for o in dst.objects:
        coll.objects.link(o)
        o.parent = car
        o.matrix_parent_inverse = Matrix()
    print("driver:", len(dst.objects), "objects")
    head_clearance(car, list(dst.objects))


def driver_top(objs):
    """Highest point of the seated driver, hair strands included, in world coordinates."""
    dg = bpy.context.evaluated_depsgraph_get()
    best = None
    for o in objs:
        if o.hide_render or o.type not in ("MESH", "CURVES"):
            continue
        e = o.evaluated_get(dg)
        if o.type == "MESH":
            me = e.to_mesh()
            co = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get("co", co)
            e.to_mesh_clear()
        else:
            pos = e.data.attributes["position"].data
            co = np.empty(len(pos) * 3)
            pos.foreach_get("vector", co)
        if not len(co):
            continue
        M = np.array(e.matrix_world)
        w = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        i = int(np.argmax(w[:, 2]))
        if best is None or w[i, 2] > best.z:
            best = Vector(w[i])
    return best


def head_clearance(car, drv):
    """Gap between the top of the driver's head (hair included) and the headliner: a ray straight up from 25 cm
    below the head top, against the car's meshes only.  A hard-top car with a different seat can push the head
    through the roof while every IK target still reports 0 miss.  Negative = through the roof; no hit = open top."""
    top = driver_top(drv)
    if top is None:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    origin, liner = top - Vector((0, 0, 0.25)), None
    for o in car.children_recursive:
        if o.type != "MESH" or o in drv:
            continue
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if not (min(p.x for p in bb) <= top.x <= max(p.x for p in bb) and min(p.y for p in bb) <= top.y <= max(p.y for p in bb)
                and max(p.z for p in bb) > origin.z):
            continue
        Mi = o.matrix_world.inverted()
        hit = BVHTree.FromObject(o, dg).ray_cast(Mi @ origin, (Mi.to_3x3() @ Vector((0, 0, 1))).normalized())[0]
        if hit is not None:
            z = (o.matrix_world @ hit).z
            liner = z if liner is None else min(liner, z)
    if liner is None:
        print(f"driver head clearance: open above (head top z {top.z:.3f})")
        return
    gap = liner - top.z
    print(f"driver head clearance {100 * gap:+.1f} cm (head top z {top.z:.3f}, headliner z {liner:.3f})")
    if gap < 0.02:
        print("WARNING: the driver's head touches or pokes through the roof. In driver.py lower H_POINT z, lean back "
              "(TRUNK_TILT) or set DRIVER_SCALE below 1, then rebuild driver.blend and scene.blend.")


def build_car(rig, car_x, v, t, frames):
    sc = bpy.context.scene
    sc.frame_set(0)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    imported = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects["Sketchfab_model"]
    bpy.context.view_layer.update()
    flip = Matrix.Rotation(math.pi, 4, "Z") if bpy.data.objects["3DWheel Front L"].matrix_world.translation.y < 0 else Matrix()
    root.matrix_world = Matrix.Translation((car_x, 0, 0)) @ flip @ Matrix.Scale(100, 4) @ root.matrix_world
    bpy.context.view_layer.update()

    car = bpy.data.objects.new("Car", None)                          # axis-aligned car frame riding the rig
    sc.collection.objects.link(car)
    car.parent = rig
    car.location = (car_x, 0, 0)
    bpy.context.view_layer.update()
    keep_world(root, car)
    bpy.context.view_layer.update()
    pull_wheel(car, imported)

    paint = paint_mat(car)
    paint_obj = None
    glass_objs = set()
    for o in imported:
        if o.type != "MESH":
            continue
        for s in o.material_slots:
            if s.material and "Paint_Material" in s.material.name:
                s.material = paint
                paint_obj = o
            elif s.material and s.material.name in ("gtsglass_Light",):
                s.material = bpy.data.materials.get("CarGlass") or glass_mat("CarGlass", tint=0.32)
                glass_objs.add(o)
    water_beads(paint_obj, paint, 0.055, 100.0, 0.0045, 0.0110, 0.08, 3)
    for i, o in enumerate(sorted(glass_objs, key=lambda o: o.name)):
        print("beads on glass", o.name, len(o.data.polygons))
        water_beads(o, bpy.data.materials["CarGlass"], 0.040, 120.0, 0.0030, 0.0070, 0.1, 9 + i)
    bar_obj, bar_mat = targa_bar(car, imported)
    water_beads(bar_obj, bar_mat, 0.050, 90.0, 0.0040, 0.0095, 0.08, 17)
    recolour(list(bpy.data.materials))
    rear_badges(car, imported)
    red_reflectors(car, imported)
    if (DECALS / "plate_911.png").exists():                     # decals.py draws these for the 911 spec;
        plate_911(car, imported)                                   # another car simply goes without
    if (DECALS / "side_left.png").exists():
        side_stripe(paint, car)
    gloss_black_mirrors(car, paint_obj)
    mirror_glass(car, imported)
    headlights(car, imported)

    # calipers hang under the wheel nodes in the model: pin them to the body so they don't spin
    for o in imported:
        if o.type == "MESH" and any(s.material and ("Callip" in s.material.name or s.material.name == "gtsphong2") for s in o.material_slots):
            keep_world(o, car)
            if o.matrix_world.determinant() < 0:                   # mirrored right-hand copies: their custom
                with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):   # normals point in
                    bpy.ops.mesh.customdata_custom_splitnormals_clear()
    # wheels: spin about each wheel's own axle (the model's wheels sit ~1.2 deg off the car's x axis, so spinning
    # them about x made the rims wobble 9-14 mm like a bent wheel); a whole number of turns per loop
    turns = 2 * round(v * t / (4 * math.pi * R_WHEEL))           # whole, even turns per loop
    print(f"wheels: {turns} turns per loop, rolling radius {v * t / (2 * math.pi * turns):.4f} m")
    ang = -2 * math.pi * turns
    inv = car.matrix_world.inverted()
    for name in ("3DWheel Front L", "3DWheel Front R", "3DWheel Rear L", "3DWheel Rear R"):
        wh = bpy.data.objects[name]
        pts = []
        for o in [wh, *wh.children_recursive]:
            if o.type == "MESH":
                M = np.array(inv @ o.matrix_world)
                co = np.array([v.co[:] for v in o.data.vertices])
                pts.append((np.c_[co, np.ones(len(co))] @ M.T)[:, :3])
        a, c = axle_of(np.vstack(pts), name)
        axle = bpy.data.objects.new("axle_" + name, None)
        sc.collection.objects.link(axle)
        axle.parent = car
        axle.location = c
        axle.rotation_mode = "QUATERNION"
        axle.rotation_quaternion = Vector((1, 0, 0)).rotation_difference(a)
        spin = bpy.data.objects.new("spin_" + name, None)
        sc.collection.objects.link(spin)
        spin.parent = axle
        bpy.context.view_layer.update()
        keep_world(wh, spin)
        spin.rotation_euler = (0, 0, 0)
        half = frames // 2                                         # turns even: whole turns every half loop
        sawtooth(spin, "rotation_euler", 0, 0.0, ang / frames, half, 0.5 - half, 6)

    # headlight beams (the lenses face away from camera; the beams light the road ahead)
    for side in (-1, 1):
        ld = bpy.data.lights.new("headlight", "SPOT")
        ld.energy = 420.0                                          # low beam: a long throw down the road,
        ld.color = (0.88, 0.93, 1.0)                               # not a hot pool at the bumper
        ld.spot_size = math.radians(36)
        ld.spot_blend = 1.0
        ld.shadow_soft_size = 0.05
        lo = bpy.data.objects.new("headlight", ld)
        sc.collection.objects.link(lo)
        lo.parent = car
        lo.location = (side * 0.62, 2.08, 0.68)
        lo.rotation_euler = (math.radians(88.5), 0, 0)             # -Z axis -> forward (+Y), 1.5 deg down
    add_driver(car)
    print("car built; paint on", paint_obj.name if paint_obj else None)
    return car

