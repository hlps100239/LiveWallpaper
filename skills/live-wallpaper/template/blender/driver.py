"""Driver for the 911: a well-dressed man in a white shirt, black pinstripe waistcoat, black tie, dark trousers and
dress shoes, a steel sports watch (blue dial) on his left wrist and sunglasses, belted in, hands on the wheel.
The person is RenderPeople's "Eric Rigged 001" (Sketchfab, CC BY 4.0; assets/human/eric/eric.glb), a photogrammetry
scan with its own skeleton.  He is posed once with that skeleton (IK to the rim and pedals, each finger wrapped round
the rim) and baked to static meshes in car-local coordinates (+y forward, z up, metres), saved to driver.blend;
car.py links the objects under the Car frame.
Run:  blender -b --factory-startup -P driver.py        (SUNGLASSES=0 leaves the sunglasses off)
"""
import bpy, bmesh, math, os, re, sys
from pathlib import Path
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "driver.blend"
MODEL = HERE.parent / "assets" / "human" / "eric" / "eric.glb"
SUNGLASSES = os.environ.get("SUNGLASSES", "1") == "1"
WATCH = os.environ.get("WATCH", "0") == "1"           # the scan's cuffs cover the wrist: no room for a watch

# cabin, car-local metres (measured from the model: seat, wheel rim, footwell) [model: redo all of these per car]
H_POINT = Vector((-0.36, -0.27, 0.395))             # hip-joint centre on the cushion
TRUNK_TILT = 6.0                                     # deg the trunk leans back, shoulders on the backrest
DRIVER_SCALE = float(os.environ.get("DRIVER_SCALE", "1.0"))   # Eric is 1.86 m; < 1 if his head meets the roof
ANCHOR_UP = Vector((-0.70, -0.52, 0.96))             # upper seatbelt anchor on the B-pillar
WHEEL_N = Vector((0.0, -0.964, 0.266)).normalized()  # rim plane normal, toward the driver
WHEEL_PULL = 0.05                                    # car.py pulls the wheel this far out on its column (reach adj.)
WHEEL_C = Vector((-0.35, 0.255, 0.765)) + WHEEL_N * WHEEL_PULL
WHEEL_R = 0.17
ANKLE_L = Vector((-0.47, 0.50, 0.19))                # left foot on the dead pedal, right on the throttle
ANKLE_R = Vector((-0.24, 0.47, 0.20))
GRIP_GAMMA = math.radians(-20)                       # knuckles a little round the front of the rim
RIM_CLEAR = 0.027                                    # rim centre line to the knuckle joints, palm side
SIGN = {"l": 1, "r": -1}

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
VL = bpy.context.view_layer


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def world_coords(o):
    co = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", co)
    M = np.array(o.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def select_only(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    VL.objects.active = o


# ================================================================= the model: metres, facing -y, his left at +x
bpy.ops.import_scene.gltf(filepath=str(MODEL))
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
scan = next(o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers))
for o in [o for o in bpy.data.objects if o.type == "MESH" and o is not scan]:
    bpy.data.objects.remove(o)                       # a stray icosphere ships in the file
print("import pose offsets", max(p.location.length for p in rig.pose.bones), "shape keys", bool(scan.data.shape_keys))
select_only(scan)                                    # the imported pose becomes the rest pose (skin kept as is)
bpy.ops.object.modifier_apply(modifier=next(m for m in scan.modifiers if m.type == "ARMATURE").name)
select_only(rig)
bpy.ops.object.mode_set(mode="POSE")
bpy.ops.pose.select_all(action="SELECT")
bpy.ops.pose.armature_apply()
bpy.ops.object.mode_set(mode="OBJECT")
for o in (rig, scan):                                # centimetres -> metres, no parents
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = Matrix.Scale(0.01 * DRIVER_SCALE, 4) @ mw
for o in [o for o in bpy.data.objects if o.type == "EMPTY"]:
    bpy.data.objects.remove(o)
VL.update()
bpy.ops.object.select_all(action="DESELECT")
for o in (rig, scan):
    o.select_set(True)
VL.objects.active = rig
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
am = scan.modifiers.new("Rig", "ARMATURE")
am.object = rig
scan.parent = rig                                    # both at identity: the parent inverse stays identity
scan.name = "Driver_Body"
VL.update()

# chain bones point at their child joint (rest geometry only: the skin does not move)
BN = {re.sub(r"_\d+$", "", b.name): b.name for b in rig.data.bones}
CHAINS = [["hip", "spine_01", "spine_02", "spine_03", "neck", "head", "head_end"]]
for s in SIGN:
    CHAINS += [[f"shoulder_{s}", f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}", f"middle_01_{s}"],
               [f"upperleg_{s}", f"lowerleg_{s}", f"foot_{s}", f"ball_{s}", f"foot_end_{s}"]]
    CHAINS += [[f"{f}_01_{s}", f"{f}_02_{s}", f"{f}_03_{s}", f"{f}_end_{s}"]
               for f in ("thumb", "index", "middle", "ring", "pinky")]
select_only(rig)
bpy.ops.object.mode_set(mode="EDIT")
eb = rig.data.edit_bones
for e in eb:
    e.use_connect = False
for ch in CHAINS:
    for a_, b_ in zip(ch[:-1], ch[1:]):
        e, c = eb[BN[a_]], eb[BN[b_]]
        if (c.head - e.head).length > 1e-4:
            e.tail = c.head.copy()
bpy.ops.object.mode_set(mode="OBJECT")
VL.update()
PB = rig.pose.bones


def pb(k):
    return PB[BN[k]]


def wpos(k, tail=False):
    p = pb(k)
    return rig.matrix_world @ (p.tail if tail else p.head)


def rot_about(k, R3, pivot):
    """Turn bone k (and everything below it) by the world rotation R3 about a world point."""
    M = rig.matrix_world
    T = Matrix.Translation(pivot) @ R3.to_4x4() @ Matrix.Translation(-pivot)
    p = pb(k)
    p.matrix = M.inverted() @ T @ M @ p.matrix
    VL.update()


def aim_to(k, target, child=None):
    """Point bone k's head -> tail (or -> a child's head) at a world point."""
    h = wpos(k)
    t = wpos(child) if child else wpos(k, tail=True)
    rot_about(k, (t - h).rotation_difference(target - h).to_matrix(), h)


def hand_frame(s):
    """Columns: d wrist->knuckles, n out of the palm, l = n x d (thumb side on +l for the left hand)."""
    W, K, I, P_ = (wpos(x) for x in (f"hand_{s}", f"middle_01_{s}", f"index_01_{s}", f"pinky_01_{s}"))
    d = (K - W).normalized()
    a_ = I - P_
    a_ = (a_ - a_.dot(d) * d).normalized()
    n = d.cross(a_) * SIGN[s]
    return Matrix((d, n, n.cross(d))).transposed(), W, K


GRIP_OFF = {}
for s in SIGN:
    F, W, K = hand_frame(s)
    assert F.col[1].z < 0, f"hand {s}: palm should face down in the A-pose"
    C = K + F.col[1] * RIM_CLEAR - F.col[0] * 0.005  # where the rim sits in the hand
    GRIP_OFF[s] = F.transposed() @ (C - W)
H = max(v.co.z for v in scan.data.vertices) - min(v.co.z for v in scan.data.vertices)
print("height", round(H, 3), "eyes", wpos("eye_l"), wpos("eye_r"), "grip offsets", GRIP_OFF)

# ================================================================= seat it
rig.rotation_mode = "XYZ"
rig.rotation_euler = (math.radians(-TRUNK_TILT), 0.0, math.pi)      # face +y, lean back
VL.update()
rig.location += H_POINT - (wpos("upperleg_l") + wpos("upperleg_r")) / 2
VL.update()
print("hip", (wpos("upperleg_l") + wpos("upperleg_r")) / 2, "shoulders", wpos("upperarm_l"), wpos("upperarm_r"))


def rim_frame(clock_deg):
    """Point on the rim, its outward radius and its tangent; 0 = 12 o'clock, 90 = 3 o'clock (driver's view)."""
    right = Vector((1, 0, 0))
    up = WHEEL_N.cross(right).normalized()
    a = math.radians(clock_deg)
    r_out = math.sin(a) * right + math.cos(a) * up
    return WHEEL_C + WHEEL_R * r_out, r_out, math.cos(a) * right - math.sin(a) * up


def rim_nearest(p):
    """Nearest point on the rim's centre line to p, and the rim tangent there."""
    q = p - WHEEL_C
    q = q - q.dot(WHEEL_N) * WHEEL_N
    r = q.normalized()
    return WHEEL_C + WHEEL_R * r, WHEEL_N.cross(r).normalized()


def grip_frame(clock, gamma, phi):
    """Hand frame (d, n, l) holding the rim at `clock`: knuckles `gamma` round the front of the rim, and the hand
    turned `phi` about the palm normal so the rim can cross the palm on a slant, as a real grip does."""
    G, r_out, _ = rim_frame(clock)
    nw = -(math.cos(gamma) * r_out + math.sin(gamma) * WHEEL_N)
    dw = math.sin(gamma) * r_out - math.cos(gamma) * WHEEL_N
    return G, Matrix.Rotation(phi, 3, nw) @ Matrix((dw, nw, nw.cross(dw))).transposed()


def wrist_angles(s, F):
    """Hand against forearm, degrees: extension (+ = bent back) and ulnar deviation (+ = toward the little finger)."""
    f = (wpos(f"hand_{s}") - wpos(f"lowerarm_{s}")).normalized()
    d, n, l = F.col[0], F.col[1], F.col[2]
    return (math.degrees(math.atan2(f.dot(n), f.dot(d))),
            SIGN[s] * math.degrees(math.atan2(f.dot(l), f.dot(d))))


cons = {}
for bone, pole in (("lowerarm_l", H_POINT + Vector((-0.39, 0.07, 0.055))),     # poles ride with the seat
                   ("lowerarm_r", H_POINT + Vector((0.41, 0.07, 0.055))),
                   ("lowerleg_l", H_POINT + Vector((-0.14, 0.87, 0.805))),
                   ("lowerleg_r", H_POINT + Vector((0.16, 0.87, 0.805)))):
    c = pb(bone).constraints.new("IK")
    e1, e2 = link(bpy.data.objects.new("T", None)), link(bpy.data.objects.new("P", None))
    e2.location = pole
    c.target, c.pole_target, c.chain_count = e1, e2, 2
    cons[bone] = c
cons["lowerleg_l"].target.location, cons["lowerleg_r"].target.location = ANKLE_L, ANKLE_R
for s, side in (("l", -1), ("r", 1)):
    G, F = grip_frame(side * 80, math.radians(-20), 0.0)
    cons[f"lowerarm_{s}"].target.location = G - F @ GRIP_OFF[s]
for bone, c in cons.items():                         # pole angle: the one that puts the joint nearest its pole
    best = None
    for ang in (-90, 0, 90, 180):
        c.pole_angle = math.radians(ang)
        VL.update()
        d_ = (rig.matrix_world @ pb(bone).head - c.pole_target.location).length
        if best is None or d_ < best[0]:
            best = (d_, ang)
    c.pole_angle = math.radians(best[1])
VL.update()

# each hand: the grip (clock position, knuckle wrap, slant across the palm) that leaves the wrist most natural --
# a holding hand is a little bent back and barely turned sideways, never kinked
GRIP, FW = {}, {}
for s, side in (("l", -1), ("r", 1)):
    c = cons[f"lowerarm_{s}"]
    best = None
    for clock in (72, 80, 88, 96):
        for gamma in range(-50, 31, 5):
            for phi in range(-35, 36, 5):
                G, F = grip_frame(side * clock, math.radians(gamma), math.radians(phi))
                c.target.location = G - F @ GRIP_OFF[s]
                VL.update()
                ext, uln = wrist_angles(s, F)
                miss = (rig.matrix_world @ pb(f"lowerarm_{s}").tail - c.target.location).length
                cost = (((ext - 18) / 10) ** 2 + ((uln - 4) / 7) ** 2 + (phi / 20) ** 2 + ((gamma + 15) / 30) ** 2
                        + ((clock - 80) / 12) ** 2 + 1e4 * max(0.0, miss - 0.004)
                        + 50 * (max(0.0, ext - 40) + max(0.0, -5 - ext) + max(0.0, uln - 18) + max(0.0, -8 - uln)))
                if best is None or cost < best[0]:
                    best = (cost, clock, gamma, phi, ext, uln, G, F)
    cost, clock, gamma, phi, ext, uln, G, F = best
    GRIP[s], FW[s] = G, F
    c.target.location = G - F @ GRIP_OFF[s]
    VL.update()
    print(f"grip {s}: clock {side * clock} gamma {gamma} phi {phi} -> wrist ext {ext:.1f} ulnar {uln:.1f} cost {cost:.2f}")
for bone, c in cons.items():
    print("IK", bone, "miss", round((rig.matrix_world @ pb(bone).tail - c.target.location).length, 4))
select_only(rig)
bpy.ops.object.mode_set(mode="POSE")
bpy.ops.pose.select_all(action="SELECT")
bpy.ops.pose.visual_transform_apply()
for b in PB:
    for c in list(b.constraints):
        b.constraints.remove(c)
bpy.ops.object.mode_set(mode="OBJECT")
for o in [o for o in bpy.data.objects if o.type == "EMPTY"]:
    bpy.data.objects.remove(o)
VL.update()

for s in SIGN:
    # the forearm turns the palm onto the rim (pronation / supination): share that roll out along the forearm --
    # a third at the elbow, a third in the twist bone, a third at the wrist -- so the skin does not wring at the wrist
    F, W, K = hand_frame(s)
    a = (W - wpos(f"lowerarm_{s}")).normalized()
    q = (FW[s] @ F.transposed()).to_quaternion()
    th = 2 * math.atan2(Vector((q.x, q.y, q.z)).dot(a), q.w)
    th = (th + math.pi) % (2 * math.pi) - math.pi
    rot_about(f"lowerarm_{s}", Matrix.Rotation(th / 3, 3, a), wpos(f"lowerarm_{s}"))
    tw = pb(f"lowerarm_twist_{s}")
    inherited = tw.parent is not None and tw.parent.name == BN[f"lowerarm_{s}"]
    rot_about(f"lowerarm_twist_{s}", Matrix.Rotation(th / 3 if inherited else 2 * th / 3, 3, a),
              wpos(f"lowerarm_twist_{s}"))
    F, W, K = hand_frame(s)
    rot_about(f"hand_{s}", FW[s] @ F.transposed(), W)
    F, W, K = hand_frame(s)
    print("hand", s, "forearm roll", round(math.degrees(th)), "twist parent", tw.parent.name if tw.parent else None,
          "rim miss", round((W + F @ GRIP_OFF[s] - GRIP[s]).length, 4), "wrist", [round(x, 1) for x in wrist_angles(s, F)])
    dw = F.col[0]
    for f in ("index", "middle", "ring", "pinky", "thumb"):
        names = [f"{f}_01_{s}", f"{f}_02_{s}", f"{f}_03_{s}", f"{f}_end_{s}"]
        if f == "thumb":
            names = names[1:]                        # the thumb closes from its middle joint, round the inside
        pts = [wpos(x) for x in names]
        C, ax = rim_nearest(pts[0])                  # each finger round the rim where it actually crosses the hand
        C = C + ax * (pts[0] - C).dot(ax)
        r = pts[0] - C
        R = min(max(r.length, 0.02), 0.032)
        sgn = 1 if ax.cross(r).dot(dw) > 0 else -1
        if f == "thumb":
            sgn = -sgn
        ang, tg = 0.0, []
        for a_, b_ in zip(pts[:-1], pts[1:]):
            ang = min(ang + 2 * math.asin(min((b_ - a_).length / (2 * R), 0.98)), math.radians(255))
            tg.append(C + Matrix.Rotation(sgn * ang, 3, ax) @ (r.normalized() * R))
        for nm, nxt, t in zip(names[:-1], names[1:], tg):
            aim_to(nm, t, child=nxt)
        print("finger", s, f, "radius", round(r.length, 4), "wrap deg", round(math.degrees(ang)))

aim_to("neck", wpos("neck") + Vector((0, 0.16, 1)))   # level gaze down the road
aim_to("head", wpos("head") + Vector((0, 0.05, 1)))
for s in SIGN:
    aim_to(f"foot_{s}", wpos(f"foot_{s}") + Vector((0, 0.85, -0.35)))
    aim_to(f"ball_{s}", wpos(f"ball_{s}") + Vector((0, 1, -0.05)))

# remember what the accessories need from the skeleton
u = (wpos("head", tail=True) - wpos("head")).normalized()
eL, eR = wpos("eye_l"), wpos("eye_r")
J = {"hand_l": wpos("hand_l"), "hand_r": wpos("hand_r"), "lowerarm_l": wpos("lowerarm_l"), "upperarm_l": wpos("upperarm_l"),
     "upperarm_r": wpos("upperarm_r"), "neck_01": wpos("neck"), "thigh_l": wpos("upperleg_l"),
     "thigh_r": wpos("upperleg_r")}
DORSAL_L = -FW["l"].col[1]
THUMB_L = FW["l"].col[2]

# ================================================================= bake to a static mesh
dg = bpy.context.evaluated_depsgraph_get()
dg.update()
me = bpy.data.meshes.new_from_object(scan.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
mw = scan.matrix_world.copy()
scan.modifiers.clear()
scan.data = me
scan.parent = None
scan.matrix_world = mw
bpy.data.objects.remove(rig)
scan.data.transform(scan.matrix_world)
scan.matrix_world = Matrix()
scan.vertex_groups.clear()
for p in scan.data.polygons:
    p.use_smooth = True
VL.update()
skin = scan.data.materials[0]
bsdf = next(n for n in skin.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Metallic"].default_value = 0.0
bsdf.inputs["Roughness"].default_value = 0.6
bsdf.inputs["Specular IOR Level"].default_value = 0.4
skin.name = "EricScan"
sys.path.insert(0, str(HERE))
import hair                                          # noqa: E402  (wind on hair and shirt)
TEX = hair.tex_sampler(bsdf.inputs["Base Color"].links[0].from_node.image)
SHIRT = hair.shirt_mask(scan.data, TEX)
print("shirt verts", int((SHIRT > 0.5).sum()), "of", len(SHIRT))

# ================================================================= small helpers for modelled parts
def mat(name, color, rough, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        b.inputs[k].default_value = v
    return m


def obj_from_bm(name, bm, material, M=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    o = link(bpy.data.objects.new(name, me))
    o.data.materials.append(material)
    if M is not None:
        o.matrix_world = M
    return o


def frame(origin, x, y, z):
    M = Matrix((x.normalized(), y.normalized(), z.normalized())).transposed().to_4x4()
    M.translation = origin
    return M


def to_local(M, P):
    Mi = np.array(M.inverted())
    return P @ Mi[:3, :3].T + Mi[:3, 3]



# ================================================================= head frame, eyes, skull
fwd = Vector((0, 1, 0))
fwd = (fwd - fwd.dot(u) * u).normalized()
rgt = fwd.cross(u)
O = (eL + eR) / 2
HF = frame(O, rgt, fwd, u)
bw = world_coords(scan)
hl = to_local(HF, bw)
head = hl[(np.linalg.norm(hl, axis=1) < 0.17) & (hl[:, 2] > -0.04)]
print("eyes", eL, eR, "head verts", len(head))

# ================================================================= sunglasses
lens_m = mat("SunLens", (0.006, 0.008, 0.012), 0.03, 0.0, **{"Coat Weight": 1.0, "Coat Roughness": 0.0})
frame_m = mat("SunFrame", (0.008, 0.008, 0.009), 0.25, 0.0, **{"Coat Weight": 0.6, "Coat Roughness": 0.05})
temple_x = head[(np.abs(head[:, 2]) < 0.012) & (head[:, 1] < -0.01) & (head[:, 1] > -0.07)][:, 0]
W, Hh, EXP, YAW = 0.054, 0.043, 2.8, math.radians(9)
BRIDGE = 0.017                                       # gap between the lenses: their centres sit wider than the eyes


def superellipse(n, w, h, e):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        pts.append((math.copysign(abs(c) ** (2 / e), c) * w / 2, math.copysign(abs(s) ** (2 / e), s) * h / 2))
    return pts


def lens_frame(sign, push=0.0):
    lx = (rgt * math.cos(YAW) + fwd * math.sin(YAW) * sign)   # sign +1 left lens, -1 right lens
    c = O - rgt * sign * (W + BRIDGE) / 2 + fwd * (0.027 + push) + u * 0.003
    return c, lx.normalized(), u


def rim_points(sign, push=0.0):
    c, lx, lz = lens_frame(sign, push)
    return [c + lx * x + lz * y - (lz.cross(lx)) * 0.004 * ((x / (W / 2 + 0.001)) ** 2)
            for x, y in superellipse(40, W + 0.002, Hh + 0.002, EXP)]


def bridge_points(push=0.0):
    (cl, lxl, _), (cr, lxr, _) = lens_frame(1, push), lens_frame(-1, push)
    a, b = cl + lxl * (W / 2) + u * (Hh * 0.25), cr - lxr * (W / 2) + u * (Hh * 0.25)
    return [a.lerp(b, k / 8) + (u * 0.004 + fwd * 0.002) * (1 - (k / 4 - 1) ** 2) for k in range(9)]


# slide the glasses forward until the rims and the bridge clear the skin (they used to sink into the brow)
face = BVHTree.FromPolygons([Vector(v) for v in bw], [tuple(q.vertices) for q in scan.data.polygons])


def skin_gap(push):                                  # smallest distance of the frame in front of the face
    g = []
    for q in rim_points(1, push) + rim_points(-1, push) + bridge_points(push):
        hit = face.ray_cast(q + fwd * 0.10, -fwd, 0.20)[0]
        if hit:
            g.append((q - hit).dot(fwd))
    return min(g)


PUSH = max(0.0, 0.0025 - skin_gap(0.0))              # 1.7 mm tube + 0.8 mm air
print("sunglasses: skin gap", round(skin_gap(0.0) * 1000, 1), "mm, pushed", round(PUSH * 1000, 1), "mm ->",
      round(skin_gap(PUSH) * 1000, 1), "mm")


rims = []
for sign in (1, -1):
    c, lx, lz = lens_frame(sign, PUSH)
    bm = bmesh.new()
    vs = [bm.verts.new(c + lx * x + lz * y - (lz.cross(lx)) * 0.004 * ((x / (W / 2)) ** 2))
          for x, y in superellipse(40, W, Hh, EXP)]
    bm.faces.new(vs)
    bm.normal_update()
    o = obj_from_bm("Driver_Lens", bm, lens_m)
    o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.0018
    rims.append(rim_points(sign, PUSH))


def tube(name, pts, radius, material, cyclic=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 3
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (*q, 1)
    sp.use_cyclic_u = cyclic
    o = link(bpy.data.objects.new(name, cu))
    o.data.materials.append(material)
    return o


for i, r in enumerate(rims):
    tube(f"Driver_SunRim{i}", r, 0.0017, frame_m, cyclic=True)
cL, lxL, _ = lens_frame(1, PUSH)
cR, lxR, _ = lens_frame(-1, PUSH)
tube("Driver_SunBridge", bridge_points(PUSH), 0.0016, frame_m)
for c, lx, sgn in ((cL, lxL, -1), (cR, lxR, 1)):
    hinge = c + lx * sgn * (W / 2 + 0.002) + u * (Hh * 0.28)
    xs = sgn * ((temple_x * sgn).max() + 0.003)        # each side on its own: heads are not symmetric
    pts = [hinge]
    for dy, dz in ((-0.020, -0.000), (-0.050, -0.002), (-0.080, -0.004), (-0.098, -0.010), (-0.108, -0.024)):
        p = O + rgt * xs + fwd * dy + u * (0.006 + dz)
        pts.append(p)
    tube("Driver_SunTemple", pts, 0.0018, frame_m)

# ================================================================= watch (steel, integrated bracelet, blue dial)
steel = mat("WatchSteel", (0.80, 0.80, 0.82), 0.12, 1.0)
brushed = mat("WatchBrushed", (0.78, 0.78, 0.80), 0.28, 1.0, **{"Anisotropic": 0.7})
dialm = bpy.data.materials.new("WatchDial")
dialm.use_nodes = True
nt = dialm.node_tree
b = nt.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.015, 0.05, 0.16, 1)
b.inputs["Roughness"].default_value = 0.35
b.inputs["Metallic"].default_value = 0.5
tc = nt.nodes.new("ShaderNodeTexCoord")
wave = nt.nodes.new("ShaderNodeTexWave")           # horizontal embossed bands across the dial
wave.wave_type, wave.bands_direction = "BANDS", "Y"
wave.inputs["Scale"].default_value = 18.0
nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])
bp = nt.nodes.new("ShaderNodeBump")
bp.inputs["Distance"].default_value = 0.0003
nt.links.new(wave.outputs["Fac"], bp.inputs["Height"])
nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
lume = mat("WatchLume", (0.85, 0.85, 0.80), 0.3, 0.3)
crystal = mat("WatchCrystal", (1, 1, 1), 0.0, 0.0, **{"Transmission Weight": 1.0, "IOR": 1.77})

a = (J["hand_l"] - J["lowerarm_l"]).normalized()
dor = (DORSAL_L - DORSAL_L.dot(a) * a).normalized()
thumb = THUMB_L.copy()
thumb = (thumb - thumb.dot(a) * a - thumb.dot(dor) * dor).normalized()
twelve = -thumb                                     # 12 faces the ulnar side, crown toward the hand
# fit the watch to the real wrist: the skin section just past the shirt cuff (the texture tells cuff from skin)
CO = np.array([v.co[:] for v in scan.data.vertices])
rel_ = CO - np.array(J["hand_l"][:])
s_ = rel_ @ np.array(a[:])
rad_ = rel_ - np.outer(s_, np.array(a[:]))
near_arm = (s_ > -0.14) & (s_ < 0.05) & (np.linalg.norm(rad_, axis=1) < 0.06)
s_cuff = float(s_[near_arm & (SHIRT > 0.5)].max())
s_w = s_cuff + 0.004                                 # the case just clears the cuff edge
ring = near_arm & (np.abs(s_ - s_w) < 0.011) & (SHIRT < 0.3)
sec = rad_[ring]
mid = sec.mean(0)
d_c, t_c = (sec - mid) @ np.array(dor[:]), (sec - mid) @ np.array(thumb[:])
P0 = J["hand_l"] + a * s_w + Vector(mid)
half_d, half_t = float(np.percentile(np.abs(d_c), 90)), float(np.percentile(np.abs(t_c), 90))
top_d, c_t, c_d = half_d, 0.0, 0.0
print("wrist: cuff at", round(s_cuff, 4), "watch at", round(s_w, 4), "section half", round(half_d, 4), round(half_t, 4),
      "verts", int(ring.sum()))
x3 = twelve.cross(dor)
assert x3.dot(a) > 0, "3 o'clock should face the hand"
WC = P0 + twelve * c_t + dor * (top_d + 0.0045)
WM = frame(WC, x3, twelve, dor)


def rounded_oct(R, n=64, k=0.65):
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        oc = math.cos(math.pi / 8) / math.cos(((t + math.pi / 8) % (math.pi / 4)) - math.pi / 8)
        r = R * (k * oc + (1 - k))
        out.append((r * math.cos(t), r * math.sin(t)))
    return out


def prism(name, outline, z0, z1, material, M):
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in outline]
    hi_ = [bm.verts.new((x, y, z1)) for x, y in outline]
    bm.faces.new(lo[::-1])
    bm.faces.new(hi_)
    n = len(outline)
    for i in range(n):
        bm.faces.new((lo[i], lo[(i + 1) % n], hi_[(i + 1) % n], hi_[i]))
    bm.normal_update()
    o = obj_from_bm(name, bm, material, M, smooth=False)
    o.modifiers.new("Bevel", "BEVEL").width = 0.0004
    return o


prism("Driver_WatchCase", rounded_oct(0.0198), -0.0042, 0.0022, brushed, WM)
prism("Driver_WatchBezel", rounded_oct(0.0186), 0.0022, 0.0036, steel, WM)
prism("Driver_WatchDial", [(0.0157 * math.cos(2 * math.pi * i / 64), 0.0157 * math.sin(2 * math.pi * i / 64))
                           for i in range(64)], 0.0016, 0.0019, dialm, WM)
prism("Driver_WatchCrystal", [(0.0160 * math.cos(2 * math.pi * i / 64), 0.0160 * math.sin(2 * math.pi * i / 64))
                              for i in range(64)], 0.0036, 0.0041, crystal, WM)
for sx_ in (-1, 1):                                 # the "ears" at 3 and 9
    prism("Driver_WatchEar", [(sx_ * 0.0196, -0.005), (sx_ * 0.0222, -0.004), (sx_ * 0.0222, 0.004),
                              (sx_ * 0.0196, 0.005)][:: sx_], -0.0030, 0.0012, steel, WM)
prism("Driver_WatchCrown", [(0.0222, -0.0024), (0.0255, -0.0024), (0.0255, 0.0024), (0.0222, 0.0024)],
      -0.0022, 0.0012, steel, WM)
for hr in range(12):                                # baton indices (date window at 3)
    if hr == 3:
        continue
    t = math.pi / 2 - 2 * math.pi * hr / 12
    c = Vector((0.0128 * math.cos(t), 0.0128 * math.sin(t), 0))
    d = Vector((math.cos(t), math.sin(t), 0))
    n_ = Vector((-d.y, d.x, 0))
    L = 0.0034 if hr % 3 else 0.0042
    outline = [tuple((c + d * sx_ * L / 2 + n_ * sy * 0.0005)[:2]) for sx_, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    prism("Driver_WatchIndex", outline, 0.0019, 0.0024, lume, WM)
for ang, L, wdt in ((math.radians(90 - 305), 0.0088, 0.0013), (math.radians(90 - 60), 0.0128, 0.0010)):
    d = Vector((math.cos(ang), math.sin(ang), 0))
    n_ = Vector((-d.y, d.x, 0))
    outline = [tuple((d * s + n_ * w)[:2]) for s, w in ((-0.002, -wdt / 2), (L, -wdt / 3), (L + 0.0007, 0),
                                                         (L, wdt / 3), (-0.002, wdt / 2))]
    prism("Driver_WatchHand", outline, 0.0026, 0.0029, lume, WM)

# bracelet: H-links round the wrist from the 12 lug to the 6 lug, the long way under the wrist
cy_, cz_ = c_t - twelve.dot(WC - P0), (c_d - top_d) - 0.0045
ey, ez = half_t + 0.0040, half_d + 0.0040
phi12 = math.atan2((-0.002 - cz_) / ez, (0.019 - cy_) / ey)
phi6 = math.atan2((-0.002 - cz_) / ez, (-0.019 - cy_) / ey)
span = (phi12 - phi6) % (2 * math.pi)
span = 2 * math.pi - span if span < math.pi else span
arc, prev = [], None
N = 400
for i in range(N + 1):
    p = phi12 - span * i / N
    q_ = Vector((0, cy_ + ey * math.cos(p), cz_ + ez * math.sin(p)))
    arc.append(q_)
lens_ = [0.0]
for i in range(1, len(arc)):
    lens_.append(lens_[-1] + (arc[i] - arc[i - 1]).length)
total = lens_[-1]
pitch = 0.0062
nlinks = int(total / pitch)
bm_c, bm_o = bmesh.new(), bmesh.new()
for k in range(nlinks):
    s = (k + 0.5) * total / nlinks
    i = next(i for i in range(len(lens_)) if lens_[i] >= s)
    p = arc[i]
    tng = (arc[min(i + 1, N)] - arc[max(i - 1, 0)]).normalized()
    nrm = p - Vector((0, cy_, cz_))
    nrm = (nrm - nrm.dot(tng) * tng).normalized()
    taper = 1.0 - 0.22 * math.sin(math.pi * s / total)
    for bmx, wx, off in ((bm_c, 0.0078 * taper, 0.0), (bm_o, 0.0074 * taper, 0.0078 * taper),
                         (bm_o, 0.0074 * taper, -0.0078 * taper)):
        R3 = Matrix((Vector((1, 0, 0)), tng, nrm)).transposed()
        res = bmesh.ops.create_cube(bmx, size=1.0)
        vs = res["verts"]
        bmesh.ops.scale(bmx, vec=(wx * 0.96, pitch * 0.90, 0.0034), verts=vs)
        bmesh.ops.transform(bmx, matrix=R3.to_4x4(), verts=vs)
        bmesh.ops.translate(bmx, vec=p + Vector((off, 0, 0)) + nrm * 0.0017, verts=vs)
for bmx, m_, nm in ((bm_c, steel, "Driver_WatchLinksC"), (bm_o, brushed, "Driver_WatchLinksO")):
    o = obj_from_bm(nm, bmx, m_, WM, smooth=False)
    o.modifiers.new("Bevel", "BEVEL").width = 0.0005
print("watch at", WC, "links", nlinks)

# ================================================================= seat belt (3-point, driver on the left)
clothes_bvh = []
for o in (scan,):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    clothes_bvh.append(BVHTree.FromBMesh(bm))
    bm.free()


def on_body(p, d):
    """First body surface seen looking back along -d from 40 cm out, ignoring the head and cap above the shoulder."""
    o = p + d * 0.4
    for _ in range(8):
        hit = clothes_bvh[0].ray_cast(o, -d, (o - p).dot(d) + 0.25)
        if hit[0] is None:
            return None
        if hit[0].z < shoulder_top.z + 0.05:
            return hit
        o = hit[0] - d * 1e-4
    return None


def belt_path(points, look, n_per_m=120):
    out = []
    for a_, b_ in zip(points[:-1], points[1:]):
        n = max(2, int((b_ - a_).length * n_per_m))
        for i in range(n):
            p = a_.lerp(b_, i / n)
            d = look(p).normalized()
            hit = on_body(p, d)
            if hit:
                out.append((hit[0] + hit[1] * 0.005, hit[1]))
            else:
                out.append((p, d))
    out.append((points[-1], look(points[-1]).normalized()))
    P = [p for p, _ in out]
    for _ in range(4):                                  # relax kinks
        P = [P[0]] + [(P[i - 1] + P[i] * 2 + P[i + 1]) / 4 for i in range(1, len(P) - 1)] + [P[-1]]
    return [(P[i], out[i][1]) for i in range(len(P))]


webbing = bpy.data.materials.new("BeltWebbing")
webbing.use_nodes = True
nt = webbing.node_tree
b = nt.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.014, 0.014, 0.016, 1)
b.inputs["Roughness"].default_value = 0.6
b.inputs["Sheen Weight"].default_value = 0.08
wv = nt.nodes.new("ShaderNodeTexWave")
wv.inputs["Scale"].default_value = 300.0
nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["UV"], wv.inputs["Vector"])
bp = nt.nodes.new("ShaderNodeBump")
bp.inputs["Distance"].default_value = 0.0004
nt.links.new(wv.outputs["Fac"], bp.inputs["Height"])
nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])


def ribbon(name, path, half=0.024):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    L = []
    for i, (p, n) in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)][0] - path[max(i - 1, 0)][0]).normalized()
        w = t.cross(n).normalized() * half
        L.append((bm.verts.new(p - w), bm.verts.new(p + w)))
    acc = 0.0
    for i in range(len(L) - 1):
        f = bm.faces.new((L[i][0], L[i][1], L[i + 1][1], L[i + 1][0]))
        seg = (path[i + 1][0] - path[i][0]).length
        for lp, uvv in zip(f.loops, ((0, acc), (1, acc), (1, acc + seg), (0, acc + seg))):
            lp[uvl].uv = (uvv[0] * 0.05, uvv[1])
        acc += seg
    bm.normal_update()
    o = obj_from_bm(name, bm, webbing)
    o.modifiers.new("Thick", "SOLIDIFY").thickness = 0.0016
    return o


shoulder_top = J["upperarm_l"] * 0.55 + J["neck_01"] * 0.45 + u * 0.03
BUCKLE = Vector((J["thigh_r"].x + 0.10, J["thigh_r"].y - 0.02, J["thigh_r"].z + 0.02))
ANCHOR_LO = Vector((J["thigh_l"].x - 0.17, J["thigh_l"].y - 0.10, J["thigh_l"].z - 0.04))
chest_look = lambda p: Vector((0, 1, 0.25)).lerp(Vector((0, 0.35, 1)),
                                                 max(0.0, min(1.0, (p.z - (shoulder_top.z - 0.10)) / 0.10)))
lap_look = lambda p: Vector((0, 0.6, 1))
ribbon("Driver_BeltShoulder", belt_path([ANCHOR_UP, shoulder_top, BUCKLE], chest_look))
ribbon("Driver_BeltLap", belt_path([ANCHOR_LO, (ANCHOR_LO + BUCKLE) / 2 + Vector((0, 0.06, 0.03)), BUCKLE], lap_look))
bm = bmesh.new()                                    # buckle + latch plate
res = bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.034, 0.062, 0.018), verts=res["verts"])
bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-35), 3, "X"), verts=res["verts"])
bmesh.ops.translate(bm, vec=BUCKLE + Vector((0.012, -0.015, -0.012)), verts=res["verts"])
o = obj_from_bm("Driver_Buckle", bm, mat("BuckleBlack", (0.012, 0.012, 0.013), 0.35), smooth=False)
o.modifiers.new("Bevel", "BEVEL").width = 0.003
bm = bmesh.new()
res = bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(0.030, 0.026, 0.0035), verts=res["verts"])
bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-35), 3, "X"), verts=res["verts"])
bmesh.ops.translate(bm, vec=BUCKLE + Vector((0.012, 0.022, 0.006)), verts=res["verts"])
obj_from_bm("Driver_Latch", bm, steel, smooth=False).modifiers.new("Bevel", "BEVEL").width = 0.001

# ================================================================= wind: real hair strands, shirt billows
hair_ob = hair.grow_hair(scan, TEX, (eL, eR), u)
hair.wind_hair(hair_ob, hair_ob["head_centre"])
belt_pts = np.vstack([np.array([v.co[:] for v in o.data.vertices]) @ np.array(o.matrix_world)[:3, :3].T
                      + np.array(o.matrix_world)[:3, 3] for o in bpy.data.objects if o.name.startswith("Driver_Belt")])
from mathutils.kdtree import KDTree                                           # noqa: E402
kd_ = KDTree(len(belt_pts))
for i_, p_ in enumerate(belt_pts):
    kd_.insert(p_, i_)
kd_.balance()
belt_d = np.array([kd_.find(c_)[2] for c_ in CO])
mask = SHIRT.copy()
for d_, lo, hi in ((belt_d, 0.02, 0.05),                                    # still under the belt
                   (np.linalg.norm(CO - np.array(J["hand_l"][:]), axis=1), 0.05, 0.09),   # cuffs (the watch)
                   (np.linalg.norm(CO - np.array(J["hand_r"][:]), axis=1), 0.05, 0.09)):
    mask *= hair.smooth(d_, lo, hi)
hair.shirt_wind(scan, mask)

# ================================================================= tidy up and save
for o in list(bpy.data.objects):
    if o.type not in ("MESH", "CURVE", "CURVES"):
        bpy.data.objects.remove(o)
    elif not SUNGLASSES and o.name.startswith(("Driver_Sun", "Driver_Lens")):
        bpy.data.objects.remove(o)
    elif not WATCH and o.name.startswith("Driver_Watch"):
        bpy.data.objects.remove(o)
for o in bpy.data.objects:
    print("obj", o.name, o.type, len(o.data.vertices) if o.type == "MESH" else "")
bpy.ops.wm.save_as_mainfile(filepath=str(OUT))
print("saved", OUT)
