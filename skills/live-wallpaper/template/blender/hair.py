"""Wind on the driver, for driver.py: real hair strands on the scan's painted-on hair, and the shirt lifting in the
airflow of the open Targa.  Both loop with the film: every motion is a whole number of cycles per LOOP frames.

The scan's own hair is a painted shell, so it cannot move.  grow_hair() plants strands on it (where the texture is
hair-dark), combed back and lifted for volume, clumped like real hair; wind_hair() adds a geometry-nodes deformer that
leans the strands back and makes the tips flutter.  shirt_wind() gives the shirt (texture white) slow billows.
"""
import math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

LOOP, F0 = 960, 10                    # frames per loop, first frame of the loop


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def tex_sampler(img, n=1024):
    """Bilinear lookup of an image (downscaled to n x n) at UVs (k, 2) -> RGB (k, 3)."""
    im = img.copy()
    im.scale(n, n)
    px = np.empty(n * n * 4, np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    px = px.reshape(n, n, 4)[:, :, :3]

    def sample(uv):
        x = np.clip((uv[:, 0] % 1.0) * n - 0.5, 0, n - 1.001)
        y = np.clip((uv[:, 1] % 1.0) * n - 0.5, 0, n - 1.001)
        x0, y0 = x.astype(int), y.astype(int)
        fx, fy = (x - x0)[:, None], (y - y0)[:, None]
        return (px[y0, x0] * (1 - fx) * (1 - fy) + px[y0, x0 + 1] * fx * (1 - fy)
                + px[y0 + 1, x0] * (1 - fx) * fy + px[y0 + 1, x0 + 1] * fx * fy)
    return sample


def luma_sat(c):
    return c @ np.array([0.2126, 0.7152, 0.0722]), c.max(1) - c.min(1)


def vertex_colours(me, sample):
    """Texture colour per vertex (mean over its face corners)."""
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    vi = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", vi)
    c = sample(uv.reshape(-1, 2))
    out = np.zeros((len(me.vertices), 3))
    cnt = np.zeros(len(me.vertices))
    np.add.at(out, vi, c)
    np.add.at(cnt, vi, 1)
    return out / np.maximum(cnt, 1)[:, None]


def shirt_mask(me, sample):
    """1 on the white shirt, 0 elsewhere (skin, waistcoat, tie, trousers), softened over the mesh."""
    lum, sat = luma_sat(vertex_colours(me, sample))
    m = smooth(lum, 0.50, 0.66) * (1 - smooth(sat, 0.10, 0.18))
    ev = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    for _ in range(2):
        acc, cnt = m.copy(), np.ones_like(m)
        np.add.at(acc, ev[:, 0], m[ev[:, 1]])
        np.add.at(acc, ev[:, 1], m[ev[:, 0]])
        np.add.at(cnt, ev[:, 0], 1)
        np.add.at(cnt, ev[:, 1], 1)
        m = acc / cnt
    return m


class Surface:
    """Nearest point on the mesh with a smooth (vertex-interpolated) normal."""

    def __init__(self, me):
        me.calc_loop_triangles()
        self.co = np.array([v.co[:] for v in me.vertices])
        self.vn = np.array([v.normal[:] for v in me.vertices])
        self.tri = np.array([t.vertices[:] for t in me.loop_triangles])
        self.bvh = BVHTree.FromPolygons([Vector(c) for c in self.co], [tuple(t) for t in self.tri])

    def nearest(self, p):
        q, _, i, _ = self.bvh.find_nearest(Vector(p))
        a, b, c = self.co[self.tri[i]]
        v0, v1, v2 = b - a, c - a, np.array(q) - a
        d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
        den = d00 * d11 - d01 * d01 or 1e-12
        w1 = (d11 * d20 - d01 * d21) / den
        w2 = (d00 * d21 - d01 * d20) / den
        n = (1 - w1 - w2) * self.vn[self.tri[i][0]] + w1 * self.vn[self.tri[i][1]] + w2 * self.vn[self.tri[i][2]]
        return np.array(q), n / (np.linalg.norm(n) or 1)


def grow_hair(body, sample, eyes, up, n_roots=60000, seed=5, n_pts=10):
    """Strands on the hair-dark part of the scalp.  Head frame from the eyes: O between them, F forward, U up.
    Swept back: ~8 cm on top at the front, ~6 cm at the crown, 2 cm at the sides and nape."""
    rng = np.random.default_rng(seed)
    me = body.data
    surf = Surface(me)
    eL, eR = (np.array(e[:]) for e in eyes)
    U = np.array(up[:])
    R = eR - eL
    R -= (R @ U) * U
    R /= np.linalg.norm(R)
    F = np.cross(U, R)
    if F[1] < 0:                                       # he looks down the road (+y)
        F = -F
    O = (eL + eR) / 2 - F * 0.085

    # area-weighted roots on the head's triangles
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    tl = np.array([t.loops[:] for t in me.loop_triangles])
    P = surf.co[surf.tri]
    cen = P.mean(1) - O
    keep = ((cen @ U) > -0.09) & (np.linalg.norm(cen, axis=1) < 0.16)
    P, tl = P[keep], tl[keep]
    area = 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
    k = rng.choice(len(P), size=n_roots * 3, p=area / area.sum())
    r1, r2 = rng.random(len(k)), rng.random(len(k))
    s1 = np.sqrt(r1)
    w = np.stack([1 - s1, s1 * (1 - r2), s1 * r2], 1)
    roots = np.einsum("ki,kij->kj", w, P[k])
    ruv = np.einsum("ki,kij->kj", w, uv[tl[k]])
    lum, sat = luma_sat(sample(ruv))
    rel = roots - O
    h, f = rel @ U, rel @ F
    dark = (lum < 0.20) & (sat < 0.14)
    region = (h > 0.045) | ((f < -0.03) & (h > -0.075))
    sel = np.flatnonzero(dark & region)[:n_roots]
    roots, rel, h, f = roots[sel], rel[sel], h[sel], f[sel]
    side = np.abs(rel @ R)
    print("hair roots", len(roots), "of", len(k), "samples")

    top = smooth(h, 0.055, 0.105)
    L = (0.019 + 0.061 * top * (1 - 0.35 * smooth(-f, 0.0, 0.10))) * rng.uniform(0.82, 1.08, len(roots))
    lift = 0.0008 + 0.0035 * top                     # the scan's hair shell already has volume
    down = 0.12 + 0.85 * smooth(side, 0.045, 0.075) * (1 - top)
    pts = np.empty((len(roots), n_pts, 3))
    for i in range(len(roots)):
        jit = rng.normal(0, 0.06, 3)
        D = -F - U * down[i] + R * 0.12 + jit           # back, down at the sides, a touch toward his right
        p, n = surf.nearest(roots[i])
        pts[i, 0] = p + n * 0.0004
        step = L[i] / (n_pts - 1)
        for j in range(1, n_pts):
            s = j / (n_pts - 1)
            t = D - (D @ n) * n
            t /= np.linalg.norm(t) or 1
            q, n = surf.nearest(pts[i, j - 1] + t * step)
            pts[i, j] = q + n * (0.0004 + lift[i] * math.sin(0.5 * math.pi * s))

    # clumps: strands follow a leader's shape and their tips gather to it
    lead = rng.choice(len(roots), size=max(1, len(roots) // 60), replace=False)
    kd = KDTree(len(lead))
    for i, j in enumerate(lead):
        kd.insert(Vector(roots[j]), i)
    kd.balance()
    s = np.linspace(0, 1, n_pts)[:, None]
    out = pts.copy()
    for i in range(len(roots)):
        j = lead[kd.find(Vector(roots[i]))[1]]
        shape = (pts[j] - pts[j, :1]) - (pts[i] - pts[i, :1])
        out[i] += 0.70 * s ** 1.2 * shape
        out[i] += 0.50 * s ** 2 * ((pts[j] + (pts[i, :1] - pts[j, :1]) * (1 - s)) - out[i])
    out += rng.normal(0, 0.00025, out.shape) * s ** 1.5        # a little frizz

    cv = bpy.data.hair_curves.new("EricHair")
    cv.add_curves([n_pts] * len(roots))
    cv.attributes["position"].data.foreach_set("vector", out.astype(np.float32).ravel())
    rad = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT")
    rad.data.foreach_set("value", np.tile(0.000055 * (1 - s[:, 0]) + 0.000018 * s[:, 0], len(roots)).astype(np.float32))
    ww = cv.attributes.new("wind_w", "FLOAT", "POINT")
    ww.data.foreach_set("value", (s[:, 0][None, :] ** 1.6 * (L[:, None] / 0.08)).astype(np.float32).ravel())
    ob = bpy.data.objects.new("Driver_Hair", cv)
    bpy.context.scene.collection.objects.link(ob)
    cv.materials.append(hair_material())
    ob["head_centre"] = list(O + U * 0.02)
    return ob


def hair_material():
    m = bpy.data.materials.new("EricHairStrands")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    hb.parametrization = "MELANIN"
    hb.inputs["Melanin"].default_value = 0.90                 # dark brown, matches the scan
    hb.inputs["Melanin Redness"].default_value = 0.35
    hb.inputs["Roughness"].default_value = 0.28
    hb.inputs["Radial Roughness"].default_value = 0.35
    hb.inputs["Random Roughness"].default_value = 0.15
    hb.inputs["Random Color"].default_value = 0.10
    nt.links.new(hb.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


# ------------------------------------------------------------------ looping noise for geometry nodes
def _n(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _math(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def _vmath(nt, op, a, b=None, scale=None):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (tuple, list)):
            n.inputs[i].default_value = x
        else:
            nt.links.new(x, n.inputs[i])
    if scale is not None:
        if isinstance(scale, (int, float)):
            n.inputs["Scale"].default_value = scale
        else:
            nt.links.new(scale, n.inputs["Scale"])
    return n.outputs["Vector"] if op != "DOT_PRODUCT" and op != "LENGTH" else n.outputs["Value"]


def looping_noise(nt, pos, freq, r, k1, k2, tau):
    """4D noise that changes smoothly over the loop and returns exactly at its end: the sample point runs round two
    circles, k1 and k2 times per loop.  Returns a centred vector in [-1, 1]^3."""
    def circ(k, fn):
        return _math(nt, fn, _math(nt, "MULTIPLY", tau, 2 * math.pi * k))
    cx, sx = circ(k1, "COSINE"), circ(k1, "SINE")
    cz, w = circ(k2, "COSINE"), circ(k2, "SINE")
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(_math(nt, "MULTIPLY", cx, r), comb.inputs["X"])
    nt.links.new(_math(nt, "MULTIPLY", sx, r), comb.inputs["Y"])
    nt.links.new(_math(nt, "MULTIPLY", cz, r), comb.inputs["Z"])
    v = _vmath(nt, "ADD", _vmath(nt, "SCALE", pos, scale=freq), comb.outputs[0])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = 1.0
    nz.inputs["Detail"].default_value = 1.5
    nz.inputs["Roughness"].default_value = 0.5
    nt.links.new(v, nz.inputs["Vector"])
    nt.links.new(_math(nt, "MULTIPLY", w, r), nz.inputs["W"])
    return _vmath(nt, "SCALE", _vmath(nt, "SUBTRACT", nz.outputs["Color"], (0.5, 0.5, 0.5)), scale=2.0)


def loop_tau(nt):
    st = nt.nodes.new("GeometryNodeInputSceneTime")
    return _math(nt, "DIVIDE", _math(nt, "SUBTRACT", st.outputs["Frame"], F0), LOOP)


def deformer(name, build):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi, go = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
    sp = ng.nodes.new("GeometryNodeSetPosition")
    ng.links.new(gi.outputs[0], sp.inputs["Geometry"])
    ng.links.new(sp.outputs[0], go.inputs[0])
    ng.links.new(build(ng), sp.inputs["Offset"])
    return ng


def wind_hair(ob, centre, lean=0.010, sway=0.030, flutter=0.012):
    """The airflow over the windscreen: strands lean back, whole locks sway (~1-2 Hz) in slow gusts and the tips
    flutter (~5 Hz).  Displacements that would push a strand into the scalp are mirrored outward."""
    def build(nt):
        tau = loop_tau(nt)
        pos = nt.nodes.new("GeometryNodeInputPosition").outputs[0]
        na = nt.nodes.new("GeometryNodeInputNamedAttribute")
        na.data_type = "FLOAT"
        na.inputs["Name"].default_value = "wind_w"
        wgt = na.outputs["Attribute"]
        locks = looping_noise(nt, pos, 5.0, 0.5, 19, 29, tau)
        tips = looping_noise(nt, pos, 14.0, 0.55, 67, 83, tau)
        gust = looping_noise(nt, pos, 2.0, 0.45, 5, 7, tau)
        g = _math(nt, "ADD", 0.7, _math(nt, "MULTIPLY", 0.6, _vmath(nt, "DOT_PRODUCT", gust, (1, 0, 0))))
        off = _vmath(nt, "ADD", _vmath(nt, "SCALE", (0.0, -1.0, 0.35), scale=_math(nt, "MULTIPLY", g, lean)),
                     _vmath(nt, "ADD", _vmath(nt, "SCALE", locks, scale=_math(nt, "MULTIPLY", g, sway)),
                            _vmath(nt, "SCALE", tips, scale=flutter)))
        out = _vmath(nt, "NORMALIZE", _vmath(nt, "SUBTRACT", pos, tuple(centre)))
        inward = _math(nt, "MINIMUM", _vmath(nt, "DOT_PRODUCT", off, out), 0.0)
        off = _vmath(nt, "SUBTRACT", off, _vmath(nt, "SCALE", out, scale=_math(nt, "MULTIPLY", inward, 2.0)))
        return _vmath(nt, "SCALE", off, scale=wgt)
    mod = ob.modifiers.new("Wind", "NODES")
    mod.node_group = deformer("HairWind", build)


def shirt_wind(body, mask, amp=0.012):
    """Shirt billows: the white cloth moves in and out along its normal in slow travelling swells."""
    a = body.data.attributes.new("flutter", "FLOAT", "POINT")
    a.data.foreach_set("value", mask.astype(np.float32))

    def build(nt):
        tau = loop_tau(nt)
        pos = nt.nodes.new("GeometryNodeInputPosition").outputs[0]
        nrm = nt.nodes.new("GeometryNodeInputNormal").outputs[0]
        na = nt.nodes.new("GeometryNodeInputNamedAttribute")
        na.data_type = "FLOAT"
        na.inputs["Name"].default_value = "flutter"
        nz = looping_noise(nt, pos, 9.0, 0.6, 41, 53, tau)                # ~1.4 Hz, 11 cm swells
        h = _vmath(nt, "DOT_PRODUCT", nz, (0.577, 0.577, 0.577))
        return _vmath(nt, "SCALE", nrm, scale=_math(nt, "MULTIPLY", _math(nt, "MULTIPLY", h, amp), na.outputs["Attribute"]))
    mod = body.modifiers.new("ShirtWind", "NODES")
    mod.node_group = deformer("ShirtWind", build)
