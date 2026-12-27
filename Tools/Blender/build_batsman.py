"""Builds the batsman from the bowler character: kit, 25 clips, FBX and clips.json.

Run:  blender --background --python Tools/Blender/build_batsman.py [-- --render DIR [Clip,Clip] | --no-export]

Poses are authored in "cricket space", which equals the character's local space in Unity:
    +X = off side, +Y = up, +Z = towards the bowler   (metres, right-handed batsman)
Blender space is (-X, -Z, Y) of that. Everything is solved per frame with analytic IK (hands on the
bat, feet on the ground) and written straight onto the original bones, so no constraint is exported.
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Matrix, Vector, Quaternion
from bpy_extras import anim_utils

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, "Assets/MODELS/Animations/BowlerModel/CricketBowlerModel.fbx")
TEX = os.path.join(ROOT, "Assets/MODELS/Animations/Textures/CricketBowler")
OUT = os.path.join(ROOT, "Assets/MODELS/Batsman")
FPS = 30
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

# bat, measured from the grip centre (midpoint of the two hands) towards the toe
BAT_TOP, BAT_SHOULDER, BAT_TOE, BAT_SWEET = -0.13, 0.17, 0.75, 0.56
HAND_GAP = 0.052          # each hand's distance from the grip centre
GRIP_ALPHA = math.radians(64)   # how diagonally the handle lies across the palm
GRIP_BETA = math.radians(15)    # right hand turned round the handle; the left hand's turn is solved per frame
GRIP_F, GRIP_P = 0.078, 0.036   # handle centre from the wrist: along the fingers, out of the palm

def cb(v):                 # cricket -> blender
    return Vector((-v[0], -v[2], v[1]))
def bc(v):                 # blender -> cricket / Unity local
    return (-v[0], v[2], -v[1])
def rad(a): return math.radians(a)

# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=SRC)
scene = bpy.context.scene
scene.render.fps = FPS
arm = bpy.data.objects["Armature"]
bones = arm.data.bones
REST = {b.name: b.matrix_local.copy() for b in bones}
RESTR = {n: m.to_3x3().normalized() for n, m in REST.items()}
HEAD = {b.name: b.head_local.copy() for b in bones}
BIND_NODE_POSE = {p.name: p.matrix_basis.copy() for p in arm.pose.bones}  # the source's T-pose nodes

for im in list(bpy.data.images):
    bpy.data.images.remove(im)
SRC_MATS = {  # name: (texture, colour)
    "BeardMaterial": (None, (.03, .02, .015)), "HairMaterial": (None, (.03, .02, .015)),
    "BodyMaterial": (None, (.42, .25, .16)), "EyeMaterial": ("EyeDiffuse.png", (.8, .8, .8)),
    "FootWearMaterial": ("FootWearDiffuse.png", (.8, .8, .8)), "SkinMaterial": ("SkinDiffuse.png", (.42, .25, .16)),
    "OutfitBottomMaterial": (None, (0, .17, 0)), "OutfitTopMaterial": ("OutfitTopDifffuse.png", (0, .17, 0)),
    "TeethMaterial": ("TeethDiffuse.png", (.8, .8, .8))}
def material(name, col, tex=None, rough=.6):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (*col, 1)
    bs.inputs["Roughness"].default_value = rough
    nt.links.new(bs.outputs[0], out.inputs[0])
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TEX, tex))
        nt.links.new(t.outputs[0], bs.inputs["Base Color"])
    m.diffuse_color = (*col, 1)
    return m
for n, (t, c) in SRC_MATS.items():
    material(n, c, t)
M_WILLOW = material("BatWillow", (.72, .50, .27))
M_GRIP = material("BatGrip", (.05, .05, .06))
M_STICKER = material("BatSticker", (.65, .03, .03))
M_PAD = material("PadWhite", (.82, .82, .78))
M_STRAP = material("PadStrap", (.08, .08, .09))
M_GLOVE = material("GloveWhite", (.85, .85, .82))
M_GLOVE2 = material("GloveTrim", (0, .17, 0))
M_HELMET = material("HelmetShell", (0, .11, .02), rough=.3)
M_GRILLE = material("HelmetGrille", (.25, .26, .28), rough=.35)

# ------------------------------------------------------------------ hand frames (rest)
def hand_rest(side):
    w, m = HEAD[side + "Hand"], HEAD[side + "HandMiddle1"]
    f = (m - w).normalized()
    u = HEAD[side + "HandIndex1"] - HEAD[side + "HandPinky1"]
    u = (u - f * u.dot(f)).normalized()
    p = u.cross(f) if side == "Right" else f.cross(u)
    return f, u, p
HR = {s: hand_rest(s) for s in ("Left", "Right")}
def cols(a, b, c):
    return Matrix((a, b, c)).transposed()
ca, sa = math.cos(GRIP_ALPHA), math.sin(GRIP_ALPHA)
def hand_on_bat(side, H, t, n, beta=None):
    """wrist position and world delta rotation of a hand holding the bat"""
    p = Quaternion(t, GRIP_BETA if beta is None else beta) @ n
    if side == "Left": p = -p
    q = p.cross(t) if side == "Right" else t.cross(p)
    f, u = t * sa + q * ca, t * ca - q * sa
    R = cols(f, u, p) @ cols(*HR[side]).transposed()
    g = H + t * (HAND_GAP if side == "Right" else -HAND_GAP)
    return g - f * GRIP_F - p * GRIP_P, R
def bat_in_rest():
    """the bat's grip centre, toe direction and face in the rest pose, fixed to the right hand"""
    f, u, p = HR["Right"]
    t = u * ca + f * sa
    n = Quaternion(t, -GRIP_BETA) @ p
    return HEAD["RightHand"] + f * GRIP_F + p * GRIP_P - t * HAND_GAP, t, n

# ------------------------------------------------------------------ modelling helpers
def new_obj(name, bm, mats, groups=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    for p in me.polygons: p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob
def loft(bm, rings, mat=0, cap=True, closed=True):
    vs = [[bm.verts.new(c) for c in r] for r in rings]
    k = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(k if closed else k - 1):
            f = bm.faces.new((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i])); f.material_index = mat
    if cap and closed:
        for r in (vs[0], vs[-1]):
            f = bm.faces.new(r); f.material_index = mat
    return [v for r in vs for v in r]
def tube(bm, pts, r, mat=0, k=6):
    rings = []
    for i, c in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = d.orthogonal() if abs(d.z) > .9 else d.cross(Vector((0, 0, 1)))
        a.normalize(); b = d.cross(a)
        rings.append([c + (a * math.cos(j * 2 * math.pi / k) + b * math.sin(j * 2 * math.pi / k)) * r for j in range(k)])
    return loft(bm, rings, mat)
def pill(bm, a, b, ax, ay, ra, rb, mat=0, k=8):
    """capsule-like padding from a to b; ra along ax, rb along ay"""
    d = b - a
    prof = [(-.02, .55), (.12, .95), (.5, 1.05), (.88, .95), (1.02, .55)]
    return loft(bm, [[a + d * s + (ax * ra * math.cos(j * 2 * math.pi / k) + ay * rb * math.sin(j * 2 * math.pi / k)) * w
                      for j in range(k)] for s, w in prof], mat)
def skin(ob, weights):
    for bone, idx in weights.items():
        ob.vertex_groups.new(name=bone).add(idx, 1.0, "REPLACE")
    ob.parent = arm
    ob.modifiers.new("Armature", "ARMATURE").object = arm
def apply_mods(ob):
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)

# ------------------------------------------------------------------ kit
def build_bat():
    """local space: -Y = handle to toe, +Z = face, origin at the grip centre"""
    bm = bmesh.new()
    k = 10
    def ring(d, r): return [Vector((r * math.cos(j * 2 * math.pi / k), -d, r * math.sin(j * 2 * math.pi / k))) for j in range(k)]
    loft(bm, [ring(BAT_TOP, .017), ring(BAT_TOP + .008, .0205), ring(BAT_TOP + .02, .0175), ring(0, .0165), ring(BAT_SHOULDER, .016)], 1)
    def blade(d, hw, face, edge, spine):  # cross-section: flat face, thick edges, ridge at the back
        return [Vector((x, -d, z)) for x, z in ((-hw, face - .004), (-hw * .8, face), (hw * .8, face), (hw, face - .004),
                (hw, face - edge), (hw * .45, face - edge - (spine - edge) * .55), (0, face - spine),
                (-hw * .45, face - edge - (spine - edge) * .55), (-hw, face - edge))]
    loft(bm, [blade(BAT_SHOULDER - .05, .014, .012, .02, .026), blade(BAT_SHOULDER, .03, .014, .022, .032),
              blade(BAT_SHOULDER + .035, .052, .015, .024, .040), blade(.42, .054, .015, .032, .055),
              blade(.60, .054, .015, .036, .062), blade(.70, .054, .015, .026, .042), blade(BAT_TOE - .012, .050, .014, .018, .026),
              blade(BAT_TOE, .040, .010, .012, .016)], 0)
    for z, s in ((.0156, 1), (-.0605, -1)):   # stickers: large on the face, small on the spine
        if s > 0:
            q = [(-.036, -.23), (.036, -.23), (.036, -.40), (-.036, -.40)]
            f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in q]); f.material_index = 2
    return new_obj("Bat", bm, [M_WILLOW, M_GRIP, M_STICKER], smooth=False)

def build_gloves():
    bm = bmesh.new(); w = {}
    def put(bone, vs): w.setdefault(bone, []).extend(vs)
    for s in ("Left", "Right"):
        f, u, p = HR[s]; wr = HEAD[s + "Hand"]
        def ring(d, hu, hp, off): return [wr + f * d + u * (hu * math.cos(j * math.pi / 5)) + p * (off + hp * math.sin(j * math.pi / 5)) for j in range(10)]
        put(s + "ForeArm", loft(bm, [ring(-.085, .046, .043, 0), ring(-.055, .043, .040, 0), ring(-.008, .041, .036, 0)], 1))   # cuff stays with the forearm
        put(s + "Hand", loft(bm, [ring(-.022, .038, .032, 0), ring(.02, .048, .033, .002), ring(.07, .053, .031, .002), ring(.108, .049, .026, .001)], 0))
        for i in range(4):   # sausage padding on the back of the hand
            c = wr + f * (.018 + .023 * i) - p * .028
            put(s + "Hand", pill(bm, c - u * .040, c + u * .040, f, p, .0115, .011, 0))
        for fin in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for j in (1, 2, 3):
                bn = f"{s}Hand{fin}{j}"
                a, b = HEAD[bn], HEAD[f"{s}Hand{fin}{j + 1}"]
                d = (b - a).normalized(); ax = (u - d * u.dot(d)).normalized(); ay = d.cross(ax)
                r = .0140 if fin == "Pinky" else .0165
                put(bn, pill(bm, a, b, ax, ay, r, r + .002, 0))
                back = ay if ay.dot(p) < 0 else -ay
                put(bn, pill(bm, a + back * .008, b + back * .008, ax, ay, r * .95, r * .85, 1 if j == 2 else 0))
    bm.verts.index_update()
    idx = {b: [v.index for v in vs] for b, vs in w.items()}
    ob = new_obj("Gloves", bm, [M_GLOVE, M_GLOVE2]); skin(ob, idx)
    return ob

def build_pads():
    tr = bpy.data.objects["OufitBottomS"].data.vertices
    bm = bmesh.new(); w = {}
    for s, sx in (("Left", 1), ("Right", -1)):
        kn, an = HEAD[s + "Leg"], HEAD[s + "Foot"]
        def centre(z):
            k = (kn.z - z) / (kn.z - an.z); return kn.lerp(an, max(-.05, min(1.1, k)))
        def fit(z):     # how far the trousers reach from the leg axis, front half
            c = centre(z)
            d = [math.hypot(v.co.x - c.x, v.co.y - c.y) for v in tr if v.co.x * sx > 0.01 and abs(v.co.z - z) < .035 and v.co.y < c.y + .03]
            return max(d + [.062])
        n = 22; vs = []; outer = []; inner = []
        zs = [.095, .11, .15, .22, .30, .38, .44, .47, .50, .53, .56, .59, .62, .65, .70, .745, .755]
        fits = [fit(z) for z in zs]
        for i, z in enumerate(zs):
            c = centre(z); r = sum(fits[max(0, i - 2):i + 3]) / len(fits[max(0, i - 2):i + 3]) + .010
            span = rad(118) if .3 < z < .66 else rad(100) if z <= .3 else rad(82)
            th = .010 if z in (.095, .755) else .024
            if .46 < z < .64: th += .012 * abs(math.sin((z - .47) / .06 * math.pi))      # knee rolls
            ro, ri = [], []
            for j in range(n):
                a = -math.pi / 2 + span * (2 * j / (n - 1) - 1)
                rib = .006 * abs(math.sin(j / (n - 1) * 7 * math.pi)) if not .46 < z < .64 else 0
                e = 1 if 0 < j < n - 1 else .4
                d = Vector((math.cos(a), math.sin(a), 0))
                y = -.008 if z > .64 else 0
                ro.append(Vector((c.x, c.y + y, z)) + d * (r + th * e + rib)); ri.append(Vector((c.x, c.y + y, z)) + d * r)
            outer.append(ro); inner.append(ri)
        vs += loft(bm, [o + i[::-1] for o, i in zip(outer, inner)], 0)
        for z in (.20, .36, .485):     # straps round the back of the leg
            c = centre(z); r = fit(z) + .014
            ring = lambda zz, rr: [Vector((c.x + rr * math.cos(j * math.pi / 8), c.y + rr * math.sin(j * math.pi / 8), zz)) for j in range(16)]
            vs += loft(bm, [ring(z - .016, r), ring(z + .016, r)], 1, cap=False)
        w[s + "Leg"] = vs
    bm.verts.index_update()
    idx = {b: [v.index for v in vs] for b, vs in w.items()}
    ob = new_obj("Pads", bm, [M_PAD, M_STRAP]); skin(ob, idx)
    return ob

def build_helmet():
    pts = [v.co for n in ("HairS", "HeadS") for v in bpy.data.objects[n].data.vertices if v.co.z > 1.70]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    eye = HEAD["LeftEye"].z
    c = Vector((0, (lo.y + hi.y) / 2, eye + .015))
    ra, rb, rc = (hi.x - lo.x) / 2 + .020, (hi.y - lo.y) / 2 + .020, hi.z - c.z + .020
    bm = bmesh.new()
    n, k = 28, 9
    def low(a):    # rim height by azimuth: open over the face, down past the ears, down at the nape
        f = -math.sin(a)                                # 1 at the face
        x = max(0, min(1, (f - .30) / .35)); x = x * x * (3 - 2 * x)
        return (-.095) * (1 - x) + .034 * x
    rings = []
    for i in range(k + 1):
        r = []
        for j in range(n):
            a = 2 * math.pi * j / n; zt = low(a); s = i / k
            if s < .72:
                th = s / .72 * math.pi / 2 * (1 if zt < 0 else math.acos(min(1, zt / rc)) / (math.pi / 2))
                h, z = math.sin(th), rc * math.cos(th)
            else:
                q = (s - .72) / .28
                if zt < 0: h, z = 1 - .10 * q * q, zt * q
                else: h, z = math.sqrt(1 - (zt / rc) ** 2) + .002 * q, zt - .004 * q
            r.append(c + Vector((ra * h * math.cos(a), rb * h * math.sin(a), z)))
        rings.append(r)
    top = bm.verts.new(rings[0][0])
    vs = [[top] * n] + [[bm.verts.new(p) for p in r] for r in rings[1:]]
    for a, b in zip(vs, vs[1:]):
        for j in range(n):
            q = [a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]]
            q = [v for i, v in enumerate(q) if v not in q[:i]]
            bm.faces.new(q)
    shell = new_obj("Helmet", bm, [M_HELMET, M_GRILLE])
    m = shell.modifiers.new("s", "SOLIDIFY"); m.thickness = .010; m.offset = -1; apply_mods(shell)
    bm = bmesh.new(); bm.from_mesh(shell.data)
    def arc(a, z, g=1.0, y=0.): return c + Vector((ra * g * math.cos(a), rb * g * math.sin(a) + y, z))
    A0, A1 = -math.pi / 2 - rad(64), -math.pi / 2 + rad(64); N = 13
    pk = []           # peak
    for j in range(N):
        a = A0 + (A1 - A0) * j / (N - 1); e = math.cos((j / (N - 1) - .5) * math.pi) ** .6
        i, o = arc(a, .040, .97), arc(a, .024, 1.0, -.062 * e)
        pk.append([i + Vector((0, 0, .006)), o + Vector((0, 0, .004)), o - Vector((0, 0, .003)), i - Vector((0, 0, .004))])
    loft(bm, pk, 0)
    for z, g in ((-.035, 1.16), (-.062, 1.17), (-.090, 1.16), (-.118, 1.12)):      # grille bars
        A = rad(78)
        tube(bm, [arc(-math.pi / 2 + A * (2 * j / 14 - 1), z, 1.0 + (g - 1) * math.cos((j / 14 - .5) * math.pi) ** .5, -.012 * math.cos((j / 14 - .5) * math.pi)) for j in range(15)], .0032, 1, 5)
    for a in (-34, 34, -76, 76):
        g = math.cos(rad(a) * .95)
        tube(bm, [arc(-math.pi / 2 + rad(a), z, 1 + .16 * max(0, g) ** .5, -.012 * max(0, g)) for z in (-.035, -.062, -.09, -.118)], .0032, 1, 5)
    ob = new_obj("Helmet", bm, [M_HELMET, M_GRILLE]); bpy.data.objects.remove(shell); ob.name = "Helmet"
    skin(ob, {"Head": list(range(len(ob.data.vertices)))})
    return ob

bat = build_bat()
g, t, n = bat_in_rest()
BAT_REST = cols(t.cross(n) * -1, -t, n).to_4x4(); BAT_REST.translation = g      # x, y=-toe, z=face
sweet = bpy.data.objects.new("BatSweetSpot", None); sweet.empty_display_size = .05
scene.collection.objects.link(sweet)
gloves, pads, helmet = build_gloves(), build_pads(), build_helmet()
arm.data.pose_position = "REST"; bpy.context.view_layer.update()
bat.parent = arm; bat.parent_type = "BONE"; bat.parent_bone = "RightHand"
bpy.context.view_layer.update()
bat.matrix_world = arm.matrix_world @ BAT_REST
sweet.parent = bat; sweet.location = (0, -BAT_SWEET, .015)
arm.data.pose_position = "POSE"

# ------------------------------------------------------------------ poses
# hp pelvis position; p* pelvis and c* chest: yaw (0 faces the bowler, 90 the off side), lean forward,
# side lean (+ = to the batsman's left, the bowler). lf/rf: ankle x, z, yaw, heel raise, lift.
# H grip centre, t handle->toe, n face. look: head yaw, pitch down, tilt. lw: 0 = left hand off the bat (at LH).
STANCE = dict(hp=(-.13, .87, 0), p=(84, 24, 0), c=(70, 42, 3), lf=(0, .20, 72, 0, 0), rf=(0, -.20, 92, 0, 0),
              H=(.36, .775, .03), t=(.16, -1, -.16), n=(.12, 0, 1), look=(8, 10, 0), lw=1., LH=(-.4, 1.0, .3), rk=0., lk=0.)
def P(base=None, **kw):
    d = dict(base or {}); d.update(kw); return d
BL = P(hp=(-.13, .87, -.04), p=(88, 22, -2), c=(86, 34, -2), H=(.33, 1.08, -.16), t=(.18, .62, -.76), n=(.8, -.5, -.2), look=(5, 8, 0))
HIGH = P(BL, H=(.30, 1.22, -.20), t=(.12, .85, -.50), n=(.85, -.35, -.35), c=(92, 28, -3))
# front-foot platform, just before and at contact
FF = dict(lf=(.12, .74, 38, 0, 0), rf=(0, -.20, 82, 38, 0), hp=(-.02, .80, .36), p=(62, 14, 8), c=(56, 34, 20), look=(4, 32, 0))
FFdown = P(FF, hp=(-.04, .82, .28), p=(70, 14, 6), c=(66, 34, 16), rf=(0, -.20, 88, 14, 0), H=(.33, .98, .36), t=(.10, -.45, -.88), n=(.25, -.85, .45), look=(4, 26, 0))
STRIDE = P(BL, lf=(.12, .74, 38, 0, 0), hp=(-.07, .84, .16), p=(80, 18, 4), c=(80, 34, 10), H=(.31, 1.14, .02), t=(.16, .60, -.78), n=(.8, -.5, -.2), look=(4, 18, 0))
# back-foot platform
BACK = dict(rf=(.08, -.48, 95, 0, 0), lf=(.08, -.02, 70, 12, 0), hp=(-.03, .93, -.30), p=(80, 10, 0), c=(74, 20, 4), look=(4, 16, 0))
BACKUP = P(BACK, H=(.32, 1.24, -.42), t=(.12, .75, -.65), n=(.8, -.4, -.3), c=(88, 18, 0))
S = STANCE

CLIPS = {}   # name: (contact frame or None, loop, [(frame, overrides)])
def shot(name, contact, *keys, loop=False): CLIPS[name] = (contact, loop, list(keys))

shot("Backlift", None, (0, S), (10, BL), (20, BL))
shot("Defence_Front", 16, (0, S), (6, BL), (11, STRIDE), (14, P(FFdown, H=(.34, .93, .52), t=(.06, -.80, -.6), n=(.1, -.6, .8))),
     (16, P(FF, H=(.33, .90, .74), t=(.03, -.95, -.30), n=(.04, -.30, .95), look=(4, 40, 0))),
     (24, P(FF, H=(.33, .88, .76), t=(.03, -.94, -.33), n=(.04, -.33, .94), look=(4, 42, 0))), (40, S))
shot("Defence_Back", 16, (0, S), (6, P(BL, rf=(.08, -.48, 95, 0, 0), hp=(-.08, .90, -.18))), (11, BACKUP),
     (14, P(BACK, H=(.33, 1.10, -.12), t=(.06, -.75, -.6), n=(.1, -.6, .8))),
     (16, P(BACK, H=(.33, 1.13, .08), t=(.03, -.96, -.26), n=(.04, -.26, .96))),
     (23, P(BACK, H=(.33, 1.10, .10), t=(.03, -.95, -.30), n=(.04, -.30, .95))), (40, S))
STRAIGHT = P(FF, H=(.33, .92, .74), t=(.03, -.99, -.06), n=(.02, -.06, 1))
shot("Drive_Straight", 17, (0, S), (7, BL), (12, STRIDE), (15, FFdown), (17, STRAIGHT),
     (20, P(FF, c=(46, 26, 16), H=(.27, 1.12, 1.00), t=(.02, -.25, .97), n=(0, .97, .25), look=(2, 22, 0))),
     (25, P(FF, p=(55, 10, 8), c=(38, 14, 12), H=(.19, 1.42, .98), t=(-.02, .75, .66), n=(0, .66, -.75), look=(0, 8, 0))),
     (32, P(FF, p=(55, 10, 8), c=(38, 13, 12), H=(.18, 1.44, .96), t=(-.02, .85, .52), n=(0, .52, -.85), look=(0, 5, 0))), (50, S))
FFC = P(FF, lf=(.30, .68, 50, 0, 0), hp=(.06, .80, .33), p=(68, 16, 8), c=(64, 38, 18), look=(16, 32, 0))
shot("Drive_Cover", 17, (0, S), (7, BL), (12, P(STRIDE, lf=FFC["lf"], hp=(-.02, .84, .15))),
     (15, P(FFC, H=(.44, 1.0, .34), t=(.16, -.45, -.86), n=(.4, -.8, .4), hp=(.02, .82, .26), c=(72, 38, 14))),
     (17, P(FFC, H=(.52, .93, .64), t=(.10, -.99, -.08), n=(.50, 0, .86))),
     (20, P(FFC, c=(56, 28, 16), H=(.56, 1.12, .84), t=(.55, -.20, .80), n=(0, .97, .2), look=(26, 20, 0))),
     (25, P(FFC, p=(60, 12, 8), c=(48, 16, 12), H=(.44, 1.42, .82), t=(.35, .78, .52), n=(.35, .45, -.8), look=(30, 6, 0))),
     (32, P(FFC, p=(60, 12, 8), c=(47, 15, 12), H=(.42, 1.44, .80), t=(.28, .88, .38), n=(.35, .35, -.85), look=(32, 4, 0))), (50, S))
FFO = P(FF, lf=(.02, .72, 22, 0, 0), hp=(-.06, .80, .36), p=(52, 12, 8), c=(44, 34, 18), look=(-4, 32, 0))
shot("Drive_On", 17, (0, S), (7, BL), (12, P(STRIDE, lf=FFO["lf"], hp=(-.10, .84, .16))),
     (15, P(FFO, H=(.30, .98, .36), t=(.12, -.45, -.88), n=(.1, -.85, .5), hp=(-.08, .82, .28), c=(56, 34, 16))),
     (17, P(FFO, H=(.27, .92, .75), t=(.04, -.99, -.05), n=(-.35, -.03, .94))),
     (20, P(FFO, c=(34, 24, 14), H=(.12, 1.12, 1.00), t=(-.25, -.2, .95), n=(-.15, .97, .2), look=(-12, 20, 0))),
     (25, P(FFO, p=(42, 10, 8), c=(20, 12, 10), H=(.0, 1.42, .92), t=(-.32, .72, .60), n=(-.2, .60, -.8), look=(-18, 6, 0))),
     (32, P(FFO, p=(42, 10, 8), c=(19, 11, 10), H=(-.02, 1.44, .90), t=(-.32, .84, .45), n=(-.2, .45, -.85), look=(-20, 4, 0))), (50, S))
# finish with the bat over the left shoulder
OVER = dict(H=(-.12, 1.62, .62), t=(-.45, .25, -.85), n=(-.2, -.95, -.2))
shot("Drive_Lofted", 17, (0, S), (7, HIGH), (12, P(STRIDE, H=(.28, 1.26, -.02), t=(.12, .80, -.58), n=(.8, -.4, -.3))), (15, FFdown),
     (17, P(FF, c=(48, 24, 10), hp=(-.04, .84, .32), H=(.31, .96, .74), t=(.03, -.96, .14), n=(-.02, .16, .98), look=(2, 28, 0))),
     (20, P(FF, c=(36, 12, 6), hp=(-.02, .87, .36), p=(48, 8, 6), H=(.20, 1.32, .98), t=(-.04, .25, .97), n=(0, .97, -.25), look=(0, 5, 0))),
     (23, P(FF, c=(22, 3, 4), hp=(0, .90, .40), p=(38, 4, 4), rf=(0, -.18, 62, 50, 0), H=(.04, 1.58, .82), t=(-.15, .95, .20), n=(-.1, .2, -.95), look=(0, -8, 0))),
     (27, P(FF, c=(10, 0, 2), hp=(0, .91, .42), p=(30, 3, 3), rf=(0, -.18, 50, 55, 0), look=(0, -12, 0), **OVER)),
     (34, P(FF, c=(9, 0, 2), hp=(0, .91, .42), p=(30, 3, 3), rf=(0, -.18, 50, 55, 0), look=(0, -14, 0), **OVER)),
     (38, P(FF, c=(22, 6, 4), hp=(-.04, .90, .34), p=(42, 8, 2), rf=(0, -.19, 64, 38, 0), look=(0, -6, 0), H=(.08, 1.58, .84), t=(-.12, .97, .20), n=(-.1, .2, -.95))),
     (42, P(FF, c=(38, 18, 6), hp=(-.08, .88, .20), p=(56, 14, 2), H=(.26, 1.20, .60), t=(.15, .35, .92), n=(0, .9, -.3), look=(0, 0, 0), rf=(0, -.2, 80, 15, 0))), (54, S))
CUT = dict(rf=(.30, -.40, 102, 0, 0), lf=(.06, .06, 82, 18, 0), hp=(.08, .84, -.24), p=(94, 18, -4), c=(92, 36, -4), look=(48, 24, 0))
shot("Cut_Square", 17, (0, S), (7, P(HIGH, rf=CUT["rf"], hp=(-.02, .88, -.14))), (12, P(CUT, c=(108, 24, -6), H=(.30, 1.36, -.42), t=(-.05, .80, -.60), n=(.85, -.3, -.4), look=(35, 14, 0))),
     (15, P(CUT, c=(102, 32, -6), H=(.50, 1.24, -.40), t=(.35, .10, -.93), n=(.85, -.4, .25), look=(46, 20, 0))),
     (17, P(CUT, H=(.64, 1.08, -.16), t=(.76, -.22, -.58), n=(.62, -.12, .78))),
     (19, P(CUT, c=(78, 32, -2), H=(.62, 1.10, .10), t=(.88, -.10, .46), n=(-.42, .20, .88), look=(55, 18, 0))),
     (23, P(CUT, p=(82, 14, -2), c=(58, 20, 2), H=(.34, 1.36, .30), t=(.05, .45, .89), n=(-.80, .5, -.2), look=(62, 10, 0))),
     (27, P(CUT, p=(78, 12, 0), c=(48, 16, 4), H=(.12, 1.50, .22), t=(-.52, .75, .35), n=(-.65, -.1, -.75), look=(62, 8, 0))),
     (33, P(CUT, p=(78, 12, 0), c=(48, 16, 4), H=(.11, 1.50, .22), t=(-.55, .74, .30), n=(-.65, -.1, -.75), look=(60, 8, 0))),
     (42, P(CUT, p=(82, 18, 0), c=(64, 32, 4), hp=(-.04, .86, -.10), H=(.36, 1.05, .26), t=(.25, -.35, .90), n=(-.2, .9, .4), look=(20, 10, 0), rf=(.12, -.28, 96, 0, 0))), (54, S))
LC = P(CUT, hp=(.08, .80, -.26), c=(104, 42, -8), look=(70, 32, 0))
shot("Cut_Late", 19, (0, S), (7, P(HIGH, rf=CUT["rf"], hp=(-.02, .88, -.14))), (13, P(CUT, c=(108, 26, -6), H=(.34, 1.30, -.40), t=(.05, .72, -.68), n=(.85, -.4, -.3), look=(40, 16, 0))),
     (17, P(LC, H=(.52, 1.10, -.36), t=(.35, .05, -.93), n=(.92, -.2, .3), look=(60, 28, 0))),
     (19, P(LC, H=(.58, .98, -.30), t=(.62, -.42, -.66), n=(.78, .25, .55))),
     (22, P(LC, H=(.62, .92, -.18), t=(.90, -.42, -.10), n=(.2, .2, .95))),
     (26, P(LC, c=(96, 40, -6), H=(.60, .96, -.04), t=(.90, -.25, .30), n=(-.25, .4, .88))),
     (32, P(LC, c=(96, 40, -6), H=(.60, .97, -.03), t=(.90, -.22, .32), n=(-.25, .4, .88))), (50, S))
PULL = dict(rf=(.10, -.46, 60, 0, 0), lf=(-.24, .02, 22, 10, 0), hp=(-.08, .88, -.24), p=(30, 8, -4), c=(22, 16, -4), look=(4, 12, 0))
shot("Pull", 18, (0, S), (7, P(HIGH, rf=(.10, -.46, 84, 0, 0), hp=(-.06, .90, -.20))),
     (12, P(PULL, p=(70, 12, -2), c=(78, 18, -4), H=(.26, 1.38, -.36), t=(.25, .72, -.65), n=(.85, -.2, .1), lf=(-.10, .06, 50, 12, 0))),
     (15, P(PULL, p=(50, 10, -4), c=(50, 18, -4), H=(.42, 1.32, -.12), t=(.80, .22, -.56), n=(.52, -.15, .84))),
     (18, P(PULL, H=(.30, 1.20, .20), t=(.86, -.16, .48), n=(-.45, -.10, .88))),
     (21, P(PULL, p=(14, 6, -2), c=(-6, 12, -2), H=(-.02, 1.26, .26), t=(-.10, .06, .99), n=(-.98, -.2, -.08), look=(-16, 8, 0))),
     (25, P(PULL, p=(4, 4, 0), c=(-26, 6, 0), H=(-.30, 1.44, .06), t=(-.86, .42, -.05), n=(.05, -.5, -.86), look=(-34, 2, 0), rf=(.10, -.44, 30, 35, 0))),
     (28, P(PULL, p=(2, 4, 0), c=(-30, 5, 0), H=(-.30, 1.50, -.02), t=(-.60, .45, -.66), n=(.5, -.55, -.65), look=(-36, 0, 0), rf=(.10, -.44, 26, 38, 0))),
     (34, P(PULL, p=(2, 4, 0), c=(-30, 5, 0), H=(-.30, 1.50, -.02), t=(-.58, .47, -.66), n=(.5, -.55, -.65), look=(-36, 0, 0), rf=(.10, -.44, 26, 38, 0))),
     (43, P(PULL, p=(40, 14, 0), c=(28, 24, 0), hp=(-.10, .88, -.10), H=(.14, 1.12, .28), t=(-.05, .0, 1), n=(-.6, .8, 0), look=(-5, 8, 0), rf=(.04, -.32, 76, 0, 0), lf=(-.10, .12, 50, 0, 0))), (55, S))
shot("Hook", 18, (0, S), (7, P(HIGH, rf=(.12, -.46, 84, 0, 0), hp=(-.06, .91, -.20))),
     (12, P(PULL, p=(70, 8, -2), c=(78, 8, -6), H=(.24, 1.48, -.36), t=(.25, .82, -.5), n=(.85, -.2, .1), lf=(-.10, .06, 50, 12, 0), look=(4, 0, 0))),
     (15, P(PULL, p=(48, 6, -4), c=(50, 6, -8), H=(.36, 1.50, -.12), t=(.80, .35, -.48), n=(.5, .0, .86), look=(4, -4, 0))),
     (18, P(PULL, p=(24, 2, -4), c=(14, 0, -10), hp=(-.10, .92, -.24), H=(.20, 1.52, .16), t=(.86, .12, .50), n=(-.48, .22, .85), look=(4, -8, 0))),
     (21, P(PULL, p=(6, 0, -2), c=(-20, -2, -6), hp=(-.10, .93, -.24), H=(-.14, 1.58, .14), t=(-.25, .30, .92), n=(-.92, .2, -.3), look=(-24, -8, 0), rf=(.12, -.44, 24, 30, 0))),
     (25, P(PULL, p=(-10, 0, 0), c=(-44, -2, 0), hp=(-.10, .93, -.24), H=(-.38, 1.60, -.10), t=(-.85, .50, -.20), n=(-.1, -.5, -.85), look=(-60, -8, 0), rf=(.12, -.44, 4, 45, 0))),
     (28, P(PULL, p=(-14, 0, 0), c=(-50, -2, 0), hp=(-.10, .93, -.24), H=(-.38, 1.60, -.18), t=(-.48, .50, -.72), n=(.5, -.5, -.7), look=(-66, -8, 0), rf=(.12, -.44, 0, 48, 0))),
     (34, P(PULL, p=(-14, 0, 0), c=(-50, -2, 0), hp=(-.10, .93, -.24), H=(-.38, 1.60, -.18), t=(-.46, .52, -.72), n=(.5, -.5, -.7), look=(-66, -8, 0), rf=(.12, -.44, 0, 48, 0))),
     (44, P(PULL, p=(40, 14, 0), c=(28, 24, 0), hp=(-.10, .88, -.10), H=(.14, 1.12, .28), t=(-.05, .0, 1), n=(-.6, .8, 0), look=(-5, 8, 0), rf=(.04, -.32, 76, 0, 0), lf=(-.10, .12, 50, 0, 0))), (56, S))
FL = P(FF, lf=(.04, .52, 28, 0, 0), hp=(-.07, .84, .22), p=(56, 12, 6), c=(50, 32, 14), look=(0, 32, 0))
shot("Flick", 17, (0, S), (7, BL), (12, P(STRIDE, lf=FL["lf"], hp=(-.10, .86, .10))),
     (15, P(FL, H=(.28, .98, .26), t=(.12, -.55, -.82), n=(.0, -.8, .55), c=(60, 32, 12))),
     (17, P(FL, H=(.24, .95, .58), t=(.10, -.98, .02), n=(-.55, -.04, .83))),
     (20, P(FL, p=(42, 10, 6), c=(28, 24, 10), H=(.04, 1.08, .74), t=(-.62, -.22, .75), n=(-.5, .84, -.1), look=(-22, 20, 0))),
     (24, P(FL, p=(34, 8, 4), c=(10, 14, 6), H=(-.12, 1.26, .62), t=(-.86, .44, .25), n=(-.15, .1, -.98), look=(-38, 8, 0), rf=(0, -.2, 66, 42, 0))),
     (31, P(FL, p=(34, 8, 4), c=(9, 13, 6), H=(-.12, 1.27, .61), t=(-.86, .48, .18), n=(-.15, .05, -.98), look=(-40, 6, 0), rf=(0, -.2, 66, 42, 0))),
     (40, P(FL, hp=(-.10, .86, .10), p=(66, 18, 2), c=(48, 32, 6), H=(.20, .98, .42), t=(-.05, -.5, .86), n=(-.1, .86, .5), look=(-4, 12, 0), rf=(0, -.2, 84, 12, 0))), (52, S))
GL = P(FL, lf=(.06, .36, 40, 0, 0), hp=(-.10, .86, .12), p=(64, 14, 4), c=(58, 32, 10), rf=(0, -.2, 88, 16, 0))
shot("Glance_Leg", 17, (0, S), (7, BL), (12, P(STRIDE, lf=GL["lf"], hp=(-.12, .87, .05))),
     (15, P(GL, H=(.28, .98, .22), t=(.10, -.72, -.68), n=(-.1, -.65, .72))),
     (17, P(GL, H=(.24, .97, .46), t=(.08, -.97, -.20), n=(-.72, -.15, .66), look=(-4, 36, 0))),
     (20, P(GL, p=(56, 12, 4), c=(44, 30, 10), H=(.14, .98, .56), t=(-.22, -.92, .30), n=(-.96, .22, -.05), look=(-20, 30, 0))),
     (24, P(GL, p=(50, 12, 4), c=(32, 26, 8), H=(.05, 1.03, .58), t=(-.52, -.62, .58), n=(-.80, .55, -.2), look=(-45, 20, 0))),
     (30, P(GL, p=(50, 12, 4), c=(32, 26, 8), H=(.05, 1.03, .58), t=(-.52, -.60, .60), n=(-.80, .55, -.2), look=(-50, 18, 0))),
     (39, P(GL, hp=(-.12, .87, .06), p=(66, 18, 2), c=(56, 34, 6), H=(.31, .95, .42), t=(.06, -.86, .50), n=(-.1, .5, .86), look=(-14, 14, 0), rf=(0, -.2, 90, 8, 0))), (50, S))
KN = dict(lf=(.06, .66, 18, 0, 0), rf=(-.06, -.24, 62, 62, 0), hp=(-.10, .50, .20), p=(44, 14, 4), c=(42, 30, 8), look=(4, 22, 0), rk=1.)
shot("Sweep", 19, (0, S), (7, HIGH), (13, P(KN, hp=(-.10, .62, .14), p=(66, 14, 2), c=(76, 26, 4), rf=(-.04, -.22, 76, 40, 0), H=(.32, 1.08, -.02), t=(.30, .62, -.72), n=(.85, -.4, .1))),
     (16, P(KN, c=(58, 28, 6), H=(.42, .90, .26), t=(.82, -.02, -.57), n=(.56, -.18, .80))),
     (19, P(KN, H=(.32, .72, .62), t=(.90, -.34, .26), n=(-.26, -.12, .95))),
     (22, P(KN, p=(30, 12, 2), c=(16, 22, 6), H=(.02, .84, .70), t=(.02, .02, 1), n=(-.95, -.25, .02), look=(-16, 16, 0))),
     (26, P(KN, p=(22, 10, 0), c=(-6, 12, 4), H=(-.20, 1.06, .46), t=(-.88, .44, .10), n=(-.0, -.4, -.9), look=(-42, 8, 0))),
     (33, P(KN, p=(22, 10, 0), c=(-8, 11, 4), H=(-.20, 1.08, .44), t=(-.82, .52, -.15), n=(.1, -.4, -.9), look=(-46, 6, 0))),
     (43, P(KN, hp=(-.12, .72, .08), p=(60, 18, 0), c=(46, 32, 2), H=(.16, .98, .40), t=(-.10, -.25, .96), n=(-.3, .9, .2), look=(-5, 10, 0), rf=(-.03, -.22, 78, 34, 0), lf=(.03, .40, 46, 0, 0), rk=.4)), (56, S))
shot("Sweep_Reverse", 20, (0, S), (7, P(BL, H=(.34, .96, 0), t=(.15, .1, -.98), n=(.6, -.8, -.1))),
     (12, P(KN, hp=(-.10, .64, .14), p=(60, 14, 2), c=(52, 28, 4), H=(.26, .96, .34), t=(-.10, -.55, .83), n=(-.1, .83, .55), rf=(-.04, -.22, 76, 40, 0))),
     (16, P(KN, p=(40, 14, 4), c=(20, 26, 6), H=(.08, .90, .60), t=(-.82, .20, .54), n=(.45, .72, .52))),
     (20, P(KN, p=(48, 14, 4), c=(46, 34, 6), H=(.36, .74, .56), t=(-.10, -.40, .91), n=(.90, .30, .30))),
     (23, P(KN, p=(58, 14, 4), c=(68, 30, 6), H=(.52, .84, .42), t=(.78, .02, .62), n=(.60, .25, -.76), look=(40, 18, 0))),
     (28, P(KN, p=(64, 12, 2), c=(82, 22, 4), H=(.44, 1.06, .18), t=(.80, .55, -.24), n=(-.1, -.3, -.95), look=(62, 10, 0))),
     (34, P(KN, p=(64, 12, 2), c=(83, 21, 4), H=(.44, 1.07, .17), t=(.78, .57, -.26), n=(-.1, -.3, -.95), look=(64, 8, 0))),
     (40, P(KN, hp=(-.12, .64, .12), p=(64, 16, 0), c=(68, 30, 2), H=(.42, .95, .28), t=(.80, -.1, .58), n=(.2, .9, -.1), look=(25, 10, 0))),
     (46, P(KN, hp=(-.12, .76, .06), p=(70, 20, 0), c=(66, 36, 2), H=(.36, .92, .24), t=(.35, -.75, .55), n=(.2, .6, .75), look=(10, 10, 0), rf=(-.02, -.22, 84, 24, 0), lf=(.03, .34, 54, 0, 0), rk=.3)), (58, S))
shot("Slog_Sweep", 19, (0, S), (7, HIGH), (13, P(KN, hp=(-.10, .66, .12), p=(68, 12, 0), c=(82, 20, -2), rf=(-.04, -.22, 76, 40, 0), H=(.28, 1.22, -.10), t=(.20, .82, -.54), n=(.85, -.3, .1))),
     (16, P(KN, hp=(-.10, .56, .18), c=(60, 24, 2), H=(.42, .94, .24), t=(.72, -.32, -.62), n=(.52, -.35, .78))),
     (19, P(KN, hp=(-.10, .54, .22), c=(36, 22, 2), H=(.28, .82, .64), t=(.76, -.56, .32), n=(-.30, .12, .94))),
     (22, P(KN, hp=(-.10, .58, .24), p=(24, 8, 0), c=(6, 10, 2), H=(-.02, 1.08, .72), t=(-.15, .35, .92), n=(-.85, .40, -.3), look=(-18, 0, 0))),
     (26, P(KN, hp=(-.10, .62, .24), p=(12, 6, 0), c=(-20, 2, 0), H=(-.26, 1.34, .42), t=(-.70, .70, -.10), n=(-.3, -.4, -.85), look=(-34, -12, 0), rf=(-.06, -.24, 40, 66, 0), rk=.6)),
     (33, P(KN, hp=(-.10, .62, .24), p=(12, 6, 0), c=(-22, 1, 0), H=(-.27, 1.36, .36), t=(-.55, .60, -.58), n=(.3, -.5, -.8), look=(-36, -14, 0), rf=(-.06, -.24, 40, 66, 0), rk=.6)),
     (38, P(KN, hp=(-.11, .66, .18), p=(30, 10, 0), c=(4, 10, 2), H=(-.08, 1.26, .62), t=(-.45, .85, .30), n=(-.6, -.1, -.8), look=(-24, -6, 0), rf=(-.05, -.23, 54, 54, 0), rk=.5)),
     (44, P(KN, hp=(-.12, .74, .08), p=(60, 18, 0), c=(44, 30, 2), H=(.14, 1.02, .42), t=(-.10, -.10, .98), n=(-.4, .9, .1), look=(-5, 6, 0), rf=(-.03, -.22, 78, 34, 0), lf=(.03, .40, 46, 0, 0), rk=.4)), (57, S))
SC = dict(lf=(.08, .58, 14, 0, 0), rf=(.10, -.22, 58, 40, 0), hp=(-.06, .58, .14), p=(34, 18, 0), c=(22, 34, 0), look=(4, 14, 0), rk=.5)
shot("Scoop", 19, (0, S), (7, P(BL, H=(.34, .98, -.02), t=(.15, .2, -.97), n=(.5, -.85, -.1))),
     (13, P(SC, hp=(-.06, .68, .10), p=(48, 18, 0), c=(42, 32, 2), H=(.28, .84, .38), t=(.10, -.62, .78), n=(-.05, .78, .62))),
     (17, P(SC, H=(.24, .72, .56), t=(.06, -.30, .95), n=(-.05, .95, .30))),
     (19, P(SC, H=(.22, .80, .60), t=(.04, -.02, 1), n=(-.12, .99, .02))),
     (22, P(SC, hp=(-.10, .62, .12), c=(14, 18, 4), H=(.10, 1.08, .58), t=(-.10, .75, .65), n=(-.25, .62, -.74), look=(0, 0, 0))),
     (26, P(SC, hp=(-.12, .66, .10), c=(6, 8, 6), H=(-.06, 1.34, .42), t=(-.35, .92, -.15), n=(-.3, -.2, -.93), look=(-20, -18, 0))),
     (32, P(SC, hp=(-.12, .66, .10), c=(4, 6, 6), H=(-.08, 1.37, .38), t=(-.42, .82, -.38), n=(-.1, -.4, -.9), look=(-34, -22, 0))),
     (43, P(SC, hp=(-.12, .78, .05), p=(66, 20, 0), c=(52, 34, 2), H=(.24, .96, .34), t=(.05, -.45, .88), n=(-.05, .88, .45), look=(0, 8, 0), lf=(.03, .34, 50, 0, 0), rf=(.03, -.2, 82, 14, 0), rk=.2)), (56, S))
HE = P(FF, lf=(-.02, .46, 28, 0, 0), hp=(-.08, .76, .16), p=(50, 14, 2), c=(48, 38, 4), rf=(0, -.20, 78, 24, 0), look=(2, 36, 0))
shot("Helicopter", 17, (0, S), (7, HIGH), (12, P(STRIDE, lf=HE["lf"], hp=(-.10, .82, .06), H=(.28, 1.20, -.08), t=(.14, .78, -.60), n=(.8, -.4, -.3))),
     (15, P(HE, H=(.37, .90, .22), t=(.16, -.50, -.85), n=(.15, -.82, .5), c=(58, 38, 4))),
     (17, P(HE, H=(.28, .82, .48), t=(.04, -.99, .06), n=(-.18, .05, .98))),
     (19, P(HE, c=(36, 26, 2), hp=(-.08, .80, .20), H=(.16, 1.02, .74), t=(-.10, -.10, .99), n=(-.35, .93, .06), look=(-2, 20, 0))),
     (22, P(HE, c=(18, 8, 0), hp=(-.08, .88, .20), p=(34, 6, 0), H=(.04, 1.50, .56), t=(-.40, .85, .32), n=(-.6, .0, -.80), look=(-6, -6, 0))),
     (25, P(HE, c=(8, -4, -2), hp=(-.08, .92, .18), p=(26, 0, 0), H=(.0, 1.84, .34), t=(-.42, .36, -.83), n=(-.15, -.93, -.33), look=(-6, -14, 0), rf=(0, -.2, 60, 36, 0))),
     (28, P(HE, c=(8, -4, -2), hp=(-.08, .92, .18), p=(26, 0, 0), H=(.06, 1.88, .32), t=(.76, .32, -.56), n=(.25, -.94, -.2), look=(-6, -14, 0), rf=(0, -.2, 60, 36, 0))),
     (31, P(HE, c=(14, -2, 0), hp=(-.08, .92, .18), p=(30, 2, 0), H=(.10, 1.74, .46), t=(.80, .42, .42), n=(.35, -.90, .2), look=(-4, -12, 0), rf=(0, -.2, 62, 34, 0))),
     (36, P(HE, c=(22, 6, 0), hp=(-.08, .90, .16), p=(36, 4, 0), H=(.18, 1.46, .56), t=(.52, .62, .58), n=(.55, -.72, .3), look=(-2, -8, 0), rf=(0, -.2, 66, 28, 0))),
     (46, P(HE, c=(50, 28, 2), hp=(-.11, .87, .08), p=(66, 16, 0), H=(.34, 1.02, .34), t=(.55, -.30, .78), n=(.55, .15, .75), look=(4, 6, 0), rf=(0, -.2, 84, 8, 0), lf=(0, .32, 50, 0, 0))), (58, S))
UC = dict(rf=(.14, -.44, 98, 0, 0), lf=(.02, .02, 72, 14, 0), hp=(-.02, .91, -.26), p=(86, 4, -6), c=(84, 6, -12), look=(28, 4, 0))
shot("Upper_Cut", 18, (0, S), (7, P(HIGH, rf=UC["rf"], hp=(-.05, .91, -.18))), (12, P(UC, c=(100, 4, -8), H=(.28, 1.46, -.44), t=(.05, .82, -.56), n=(.85, -.2, -.3), look=(20, 0, 0))),
     (15, P(UC, c=(96, 6, -12), H=(.48, 1.40, -.42), t=(.45, .02, -.89), n=(.82, .1, .5))),
     (18, P(UC, H=(.58, 1.40, -.20), t=(.80, .20, -.55), n=(.42, .45, .78), look=(40, -4, 0))),
     (21, P(UC, c=(70, -2, -14), H=(.48, 1.64, .02), t=(.72, .68, .15), n=(-.35, .30, .85), look=(62, -14, 0))),
     (25, P(UC, c=(58, -4, -12), H=(.26, 1.78, .02), t=(-.08, .90, .42), n=(-.85, .2, -.3), look=(82, -20, 0))),
     (32, P(UC, c=(57, -4, -12), H=(.24, 1.78, .02), t=(-.14, .92, .36), n=(-.85, .15, -.3), look=(84, -22, 0))),
     (43, P(UC, hp=(-.10, .89, -.10), p=(84, 18, 0), c=(70, 28, 0), H=(.36, 1.10, .20), t=(.40, -.30, .86), n=(-.1, .85, .4), look=(12, 5, 0), rf=(.05, -.28, 94, 0, 0), lf=(.01, .14, 72, 0, 0))), (55, S))
LV = P(FF, lf=(.22, .62, 48, 0, 0), hp=(-.02, .84, .24), p=(72, 12, 4), c=(76, 18, 8), rf=(0, -.2, 88, 16, 0), look=(8, 26, 0))
shot("Leave", None, (0, S), (7, BL), (14, P(LV, H=(.16, 1.50, .16), t=(.02, .92, -.38), n=(.85, -.1, -.4))), (19, P(LV, H=(.14, 1.56, .18), t=(.0, .96, -.28), n=(.85, -.1, -.4), look=(35, 28, 0))),
     (27, P(LV, H=(.14, 1.56, .18), t=(.0, .96, -.28), n=(.85, -.1, -.4), look=(85, 20, 0))), (36, P(LV, H=(.30, 1.20, .16), t=(.2, .35, -.9), n=(.7, -.7, -.1), hp=(-.07, .86, .12), look=(40, 14, 0))), (48, S))
shot("Miss", 17, (0, S), (7, BL), (12, STRIDE), (15, FFdown), (17, P(STRAIGHT, H=(.36, .92, .74), t=(.08, -.99, -.06))),
     (20, P(FF, c=(50, 28, 16), H=(.34, 1.06, .96), t=(.12, -.50, .85), n=(0, .85, .5), look=(12, 34, 0))),
     (26, P(FF, c=(62, 26, 12), hp=(-.04, .82, .28), H=(.38, 1.02, .78), t=(.25, -.72, .64), n=(0, .66, .74), look=(75, 28, 0))),
     (38, P(FF, c=(78, 24, 6), hp=(-.06, .84, .18), p=(80, 12, 2), H=(.40, .98, .52), t=(.30, -.88, .30), n=(.1, .3, .94), look=(118, 14, 0), rf=(0, -.2, 90, 14, 0))),
     (46, P(FF, c=(76, 26, 6), hp=(-.07, .84, .16), p=(80, 14, 2), H=(.40, .96, .48), t=(.30, -.90, .25), n=(.1, .3, .94), look=(110, 18, 0), rf=(0, -.2, 90, 12, 0))), (60, S))
UP = dict(lf=(-.02, .16, 62, 0, 0), rf=(0, -.17, 100, 0, 0), hp=(-.04, .985, 0), p=(80, 4, 0), c=(78, 8, 0))
shot("Bowled_Reaction", None, (0, S), (5, BL), (10, P(FFdown, H=(.34, .96, .44), t=(.08, -.8, -.6), n=(.1, -.6, .8), lf=(.08, .5, 50, 0, 0), hp=(-.07, .83, .16))),
     (15, P(FF, lf=(.08, .5, 50, 0, 0), hp=(-.07, .84, .16), c=(74, 30, 8), H=(.36, .94, .46), t=(.15, -.96, .1), n=(.1, .1, .98), look=(80, 34, 0), rf=(0, -.2, 90, 14, 0))),
     (24, P(FF, lf=(.08, .5, 50, 0, 0), hp=(-.05, .87, .13), p=(92, 10, 2), c=(104, 24, 2), H=(.38, .94, .14), t=(.35, -.92, .1), n=(.4, .1, .9), look=(150, 34, 0), rf=(0, -.2, 104, 6, 0))),
     (38, P(FF, lf=(.08, .5, 50, 0, 0), hp=(-.05, .87, .13), p=(92, 10, 2), c=(104, 26, 2), H=(.38, .93, .14), t=(.35, -.92, .1), n=(.4, .1, .9), look=(150, 40, 0), rf=(0, -.2, 104, 6, 0))),
     (54, P(UP, c=(76, 22, 0), H=(.30, .98, .02), t=(.30, -.95, .06), n=(.1, .1, .98), look=(72, 48, 0))),
     (62, P(UP, c=(76, 26, 0), hp=(-.05, .97, 0), H=(.32, .94, .02), t=(.30, -.95, .06), n=(.1, .1, .98), look=(66, 54, 0))),
     (74, P(UP, c=(76, 25, 0), hp=(-.05, .97, 0), H=(.32, .95, .02), t=(.30, -.95, .06), n=(.1, .1, .98), look=(80, 50, 0))), (90, S))
CE = dict(lf=(-.17, .10, -8, 0, 0), rf=(.17, -.06, 22, 0, 0), hp=(0, 1.0, .02), p=(8, 0, 0), look=(6, -8, 0))
shot("Celebrate", None, (0, S), (12, P(CE, hp=(-.02, .95, .02), p=(40, 8, 0), c=(36, 12, 0), H=(.34, 1.12, .28), t=(.3, .35, .85), n=(.1, .9, -.3), look=(4, 0, 0), lw=.6, LH=(-.10, 1.15, .42))),
     (22, P(CE, c=(-6, -6, 3), H=(.36, 1.92, .12), t=(.12, .98, .10), n=(.0, -.1, 1), lw=0., LH=(-.50, 1.62, .22))),
     (32, P(CE, c=(-3, -4, 1), H=(.35, 1.84, .14), t=(.22, .95, .15), n=(.0, -.1, 1), lw=0., LH=(-.48, 1.52, .26), look=(16, -4, 0))),
     (42, P(CE, c=(-6, -6, 3), H=(.36, 1.93, .12), t=(.08, .98, .06), n=(.0, -.1, 1), lw=0., LH=(-.50, 1.64, .22), look=(22, -10, 0))),
     (52, P(CE, c=(0, -4, 1), H=(.35, 1.85, .14), t=(.20, .95, .15), n=(.0, -.1, 1), lw=0., LH=(-.48, 1.52, .26), look=(-16, -4, 0))),
     (62, P(CE, c=(-4, -5, 2), H=(.36, 1.92, .12), t=(.10, .98, .08), n=(.0, -.1, 1), lw=0., LH=(-.50, 1.62, .22), look=(-10, -8, 0))),
     (76, P(CE, hp=(-.04, .94, .02), p=(44, 10, 0), c=(40, 16, 0), H=(.36, 1.12, .30), t=(.3, .20, .92), n=(.0, .95, -.2), look=(4, 0, 0), lw=.7, LH=(-.02, 1.10, .42))), (92, S))
_idle = lambda dy, dc, da: P(S, hp=(-.13, .87 + dy, 0), c=(70, 42 + dc, 3), H=(.36, .775 + dy * .8 + da, .03 - da * .4), look=(8, 10 - dc * .5, 0))
shot("Idle_Stance", None, (0, S), (15, _idle(-.008, .8, 0)), (30, _idle(.004, -.8, 0)), (36, _idle(.004, -.6, .05)), (41, _idle(0, 0, 0)),
     (46, _idle(.002, -.2, .035)), (51, _idle(0, 0, 0)), (60, S), loop=True)

def run_keys(L=20):
    """in-place run, bat in the right hand; one full cycle in L frames"""
    path = [(0, .34, .02, -18), (.12, .12, 0, 0), (.27, -.18, .0, 14), (.38, -.42, .06, 55), (.52, -.40, .30, 80), (.68, .05, .32, 45), (.84, .42, .16, 0), (.94, .42, .05, -16), (1, .34, .02, -18)]
    def foot(u):
        u %= 1
        for a, b in zip(path, path[1:]):
            if a[0] <= u <= b[0]:
                k = (u - a[0]) / (b[0] - a[0]); k = k * k * (3 - 2 * k) if a[2] == 0 and b[2] > .01 else k
                return [a[i] + (b[i] - a[i]) * k for i in range(1, 4)]
    ks = []
    for f in range(L + 1):
        u = f / L; lz, ly, lp = foot(u); rz, ry, rp = foot(u + .5); s = math.sin(2 * math.pi * (u + .20))     # s>0: left leg forward
        b = math.cos(4 * math.pi * (u - .14))
        ks.append((f, dict(hp=(0, .955 - .030 * b, .0), p=(-7 * s, 10, 0), c=(9 * s, 17, 0), look=(0, 2, 0),
            lf=(-.075, lz, -2, lp, ly), rf=(.075, rz, 2, rp, ry), rk=0., lk=0., lw=0.,
            H=(.27 - .05 * s, 1.08 + .07 * s, .28 + .20 * s), t=(-.25, .30 + .25 * s, .92), n=(-.9, .35, -.3),
            LH=(-.27 - .02 * s, 1.13 - .08 * s, .06 - .26 * s))))
    return ks
shot("Run", None, *run_keys(), loop=True)

ORDER = ["Idle_Stance", "Backlift", "Defence_Front", "Defence_Back", "Drive_Straight", "Drive_Cover", "Drive_On", "Drive_Lofted",
         "Cut_Square", "Cut_Late", "Pull", "Hook", "Flick", "Glance_Leg", "Sweep", "Sweep_Reverse", "Slog_Sweep", "Scoop",
         "Helicopter", "Upper_Cut", "Leave", "Miss", "Bowled_Reaction", "Celebrate", "Run"]
assert set(ORDER) == set(CLIPS), set(ORDER) ^ set(CLIPS)

# ------------------------------------------------------------------ interpolation
def curve(fr, vals, f, mono):
    """cubic Hermite through keys; mono = no overshoot, so held values stay exactly still"""
    n = len(fr)
    if f <= fr[0]: return vals[0]
    if f >= fr[-1]: return vals[-1]
    i = max(j for j in range(n) if fr[j] <= f)
    def slope(j):
        if j in (0, n - 1): return 0.
        a = (vals[j] - vals[j - 1]) / (fr[j] - fr[j - 1]); b = (vals[j + 1] - vals[j]) / (fr[j + 1] - fr[j])
        if mono: return 0. if a * b <= 0 else 2 * a * b / (a + b)
        ha, hb = fr[j] - fr[j - 1], fr[j + 1] - fr[j]
        m = (a * hb + b * ha) / (ha + hb)
        return m
    h = fr[i + 1] - fr[i]; s = (f - fr[i]) / h; a, b = vals[i], vals[i + 1]
    return (2*s**3 - 3*s*s + 1) * a + (s**3 - 2*s*s + s) * h * slope(i) + (3*s*s - 2*s**3) * b + (s**3 - s*s) * h * slope(i + 1)

def bat_basis(t, n):
    t = cb(t).normalized(); n = cb(n); n = (n - t * n.dot(t)).normalized()
    return cols(t, n, t.cross(n))
def expand(keys):
    fr, full, cur = [], [], dict(STANCE)
    for f, o in keys:
        d = dict(STANCE); d.update(o); fr.append(f); full.append(d)
    return fr, full
def sample(fr, full, quats, f):
    out = {}
    for k in ("hp", "p", "c", "look", "lf", "rf", "LH"):
        out[k] = [curve(fr, [d[k][i] for d in full], f, k in ("lf", "rf", "hp")) for i in range(len(full[0][k]))]
    out["H"] = [curve(fr, [d["H"][i] for d in full], f, False) for i in range(3)]
    for k in ("lw", "rk", "lk"): out[k] = curve(fr, [d[k] for d in full], f, True)
    q = Quaternion([curve(fr, [x[i] for x in quats], f, False) for i in range(4)]); q.normalize()
    out["q"] = q
    for k in ("lf", "rf"):      # lift a foot while it travels
        for a, b, da, db in zip(fr, fr[1:], full, full[1:]):
            if a < f < b and b - a > 1:
                dist = math.hypot(da[k][0] - db[k][0], da[k][1] - db[k][1])
                if dist > .03: out[k][4] += min(.09, .04 + dist * .10) * math.sin(math.pi * (f - a) / (b - a)) ** 1.5
    return out

# ------------------------------------------------------------------ solver
def body_rot(yaw, lean, side):
    return Matrix.Rotation(rad(-yaw), 3, "Z") @ Matrix.Rotation(rad(lean), 3, "X") @ Matrix.Rotation(rad(side), 3, "Y")
def mixr(a, b, k): return a.to_quaternion().slerp(b.to_quaternion(), k).to_matrix()
def frame_of(d, h):
    d = d.normalized(); h = (h - d * h.dot(d)).normalized(); return cols(d, h, d.cross(h))
LEN = {s + k: (HEAD[s + b] - HEAD[s + a]).length for s in ("Left", "Right")
       for k, a, b in (("U", "Arm", "ForeArm"), ("F", "ForeArm", "Hand"), ("T", "UpLeg", "Leg"), ("S", "Leg", "Foot"))}
DIR = {s + k: (HEAD[s + b] - HEAD[s + a]).normalized() for s in ("Left", "Right")
       for k, a, b in (("U", "Arm", "ForeArm"), ("F", "ForeArm", "Hand"), ("T", "UpLeg", "Leg"), ("S", "Leg", "Foot"))}
HINGE = {s: DIR[s + "U"].cross(DIR[s + "F"]).normalized() for s in ("Left", "Right")}
FINGER_CURL = {"Index": (48, 62, 45), "Middle": (55, 68, 48), "Ring": (60, 70, 48), "Pinky": (62, 66, 45)}

def spine_pose(s):
    """pelvis-to-head world rotations and joint positions"""
    R, Q = {}, {}
    R["Hips"] = body_rot(*s["p"]); ch = body_rot(*s["c"])
    R["Spine"], R["Spine1"], R["Spine2"] = mixr(R["Hips"], ch, .30), mixr(R["Hips"], ch, .65), ch
    yaw, pit, tilt = s["look"]
    cy = s["c"][0]; yaw = cy + max(-78, min(78, yaw - cy))      # neck limit
    hd = body_rot(yaw, pit, tilt)
    R["Neck"], R["Head"] = mixr(ch, hd, .45), hd
    Q["Hips"] = cb(s["hp"])
    for a, b in (("Hips", "Spine"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Spine2", "Neck"), ("Neck", "Head")):
        Q[b] = Q[a] + R[a] @ (HEAD[b] - HEAD[a])
    return R, Q

def foot_pose(side, ft):
    x, z, yaw, heel, lift = ft
    an, ball = HEAD[side + "Foot"], HEAD[side + "ToeBase"]
    base = Matrix.Rotation(rad(-yaw), 3, "Z")
    Rf = base @ Matrix.Rotation(rad(heel), 3, "X")
    o = cb((x, 0, z)); off = Vector((an.x, an.y, 0))
    if heel >= 0:     # roll over the ball of the foot, toes stay flat
        bp = o + base @ (ball - off); ank = bp + Rf @ (an - ball); toe = base @ Matrix.Rotation(rad(max(0, heel - 58)), 3, "X")
    else:             # heel strike
        hl = Vector((an.x, an.y + .05, 0)); ank = o + base @ (hl - off) + Rf @ (an - hl); toe = Rf
    if lift > .1: toe = mixr(toe, Rf, min(1, (lift - .1) / .1))
    return ank + Vector((0, 0, lift)), Rf, toe

def two_bone(a, c, l1, l2, pole):
    d = c - a; L = max(abs(l1 - l2) + .01, min(d.length, (l1 + l2) * .999)); u = d.normalized()
    x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = math.sqrt(max(0, l1 * l1 - x * x))
    p = (pole - u * pole.dot(u)).normalized()
    return a + u * x + p * h

def swing_twist(R, axis):
    q = R.to_quaternion(); k = Vector((q.x, q.y, q.z)).dot(axis)
    tw = Quaternion((q.w, *(axis * k)))
    if tw.magnitude < 1e-6: return 180., 0.
    tw.normalize(); a = 2 * math.atan2(Vector((tw.x, tw.y, tw.z)).dot(axis), tw.w)
    a = (a + math.pi) % (2 * math.pi) - math.pi
    sw = q @ tw.inverted()
    return 2 * math.degrees(math.acos(min(1, abs(sw.w)))), math.degrees(a)

NPHI = 72
def lw_all(frames): return all(F["lw"] > .999 for F in frames)
def solve_roll(frames, side, contact, returns):
    """Left: how far the top hand is turned round the handle. Right: how far the bat face is rolled away from the
    authored one (never around contact). Per frame, least wrist bend over any elbow, smoothly."""
    L = side == "Left"; U, Fo = LEN[side + "U"], LEN[side + "F"]; df = DIR[side + "F"]; m = 1 if L else -1
    opts = [rad(a) for a in (range(-80, 61, 10) if L else range(-70, 71, 10))]; rows = []
    for F in frames:
        a = F["sh"][side]; ch = F["R"]["Spine2"]; row = []
        for b in opts:
            c, Rh = hand_on_bat("Left", F["H"], F["t"], F["n"], b) if L else hand_on_bat("Right", F["H"], F["t"], Quaternion(F["t"], b) @ F["n"]); best = 1e9
            for pole in ((.4, 0, -1), (1, 0, -.4), (.9, 0, .3), (.3, -.8, -.5), (0, -1, .3)):
                el = two_bone(a, c, U, Fo, ch @ Vector((pole[0] * m, pole[1], pole[2])))
                Rf = frame_of(c - el, (el - a).cross(c - el)) @ frame_of(df, HINGE[side]).transposed()
                sw, tw = swing_twist(Rf.transposed() @ Rh, df)
                best = min(best, (sw / 45) ** 2 + (max(0, abs(tw) - 45) / 35) ** 2 + (max(0, abs(tw) - 95) / 12) ** 2)
            row.append(best + (.25 if L else .5) * (b / rad(50)) ** 2)
        rows.append(row)
    K = range(len(opts)); best, back = rows[0][:], []
    for row in rows[1:]:
        cur, bk = [], []
        for i in K:
            v, j = min((best[j] + .25 * (i - j) ** 2, j) for j in K); cur.append(v + row[i]); bk.append(j)
        best = cur; back.append(bk)
    i = min(K, key=lambda i: best[i]); path = [i]
    for bk in reversed(back): i = bk[i]; path.append(i)
    be = [opts[i] for i in reversed(path)]
    n = len(be) - 1; home = STANCE_ROLL if L else 0.
    for i in range(n + 1):        # clips leave and rejoin the stance with the same grip; the face is as authored at contact
        ds = [(i, 6)] + ([(n - i, 6)] if returns else []) + ([(max(0, abs(i - contact) - 1), 4)] if contact is not None and not L else [])
        for d, w in ds:
            if d < w: k = d / w; k = k * k * (3 - 2 * k); be[i] = home + (be[i] - home) * k
    fix = {0, n} | ({contact - 1, contact, contact + 1} if contact is not None and not L else set())
    for _ in range(4): be = [be[j] if j in fix else (be[j - 1] + 2 * be[j] + be[j + 1]) / 4 for j in range(n + 1)]
    for F, b in zip(frames, be):
        if L: F["hands"]["Left"] = hand_on_bat("Left", F["H"], F["t"], F["n"], b)
        else:
            F["n"] = Quaternion(F["t"], b) @ F["n"]
            F["hands"]["Right"] = hand_on_bat("Right", F["H"], F["t"], F["n"])
            if F["lw"] > .999: F["hands"]["Left"] = hand_on_bat("Left", F["H"], F["t"], F["n"], STANCE_ROLL)
STANCE_ROLL = rad(-20)
def solve_clip(name, stance_phi):
    contact, loop, keys = CLIPS[name]
    fr, full = expand(keys)
    quats = []
    for d in full:
        q = bat_basis(d["t"], d["n"]).to_quaternion()
        if quats and q.dot(quats[-1]) < 0: q.negate()
        quats.append(q)
    N = fr[-1]; frames = []; stats = dict(shift=0, shiftf=0)
    for f in range(N + 1):
        s = sample(fr, full, quats, f)
        feet = {"Left": foot_pose("Left", s["lf"]), "Right": foot_pose("Right", s["rf"])}
        R, Q = spine_pose(s)
        drop = 0
        for it in range(6):       # sink the pelvis if a leg cannot reach
            worst = 0
            for sd in feet:
                hip = Q["Hips"] + R["Hips"] @ (HEAD[sd + "UpLeg"] - HEAD["Hips"]) - Vector((0, 0, drop))
                v = feet[sd][0] - hip; mx = (LEN[sd + "T"] + LEN[sd + "S"]) * .992
                if v.length > mx:
                    hz = math.hypot(v.x, v.y); worst = max(worst, -v.z - math.sqrt(max(.01, mx * mx - hz * hz)))
            if worst < 1e-4: break
            drop += worst
        for k in Q: Q[k] = Q[k] - Vector((0, 0, drop))
        stats["drop"] = max(stats.get("drop", 0), drop)
        B = s["q"].to_matrix(); t, n = B.col[0].copy(), B.col[1].copy(); H = cb(s["H"])
        sh = {}
        for sd in ("Left", "Right"):      # collar bones follow a reaching arm
            w = hand_on_bat(sd, H, t, n)[0]
            if sd == "Left" and s["lw"] < 1: w = cb(s["LH"]).lerp(w, s["lw"])
            c0 = Q["Spine2"] + R["Spine2"] @ (HEAD[sd + "Shoulder"] - HEAD["Spine2"])
            a0 = c0 + R["Spine2"] @ (HEAD[sd + "Arm"] - HEAD[sd + "Shoulder"])
            v = (w - a0); k = max(0, min(1, (v.length / (LEN[sd + "U"] + LEN[sd + "F"]) - .55) / .5)); k = k * k * (3 - 2 * k)
            d0 = (a0 - c0).normalized(); ax = d0.cross(v.normalized())
            q = Quaternion(ax.normalized(), rad(20) * k * min(1, ax.length * 1.3)) if ax.length > 1e-4 else Quaternion()
            R[sd + "Shoulder"] = q.to_matrix() @ R["Spine2"]; Q[sd + "Shoulder"] = c0
            sh[sd] = c0 + R[sd + "Shoulder"] @ (HEAD[sd + "Arm"] - HEAD[sd + "Shoulder"])
        H0 = H.copy()
        for it in range(25):              # pull the bat in until both hands reach the handle
            for sd in ("Left", "Right"):
                if sd == "Left" and s["lw"] < .999: continue
                w = hand_on_bat(sd, H, t, n)[0]; v = w - sh[sd]; mx = (LEN[sd + "U"] + LEN[sd + "F"]) * .985
                if v.length > mx: H = H - v.normalized() * (v.length - mx)
        if (H - H0).length > stats["shift"]: stats["shift"], stats["shiftf"] = (H - H0).length, f
        hands = {"Right": hand_on_bat("Right", H, t, n), "Left": hand_on_bat("Left", H, t, n, STANCE_ROLL)}
        if s["lw"] < 1:                   # free left hand: loose fist in line with the forearm
            w, Rh = hands["Left"]; fw = cb(s["LH"])
            d = fw - sh["Left"]; mx = (LEN["LeftU"] + LEN["LeftF"]) * .985
            if d.length > mx: fw = sh["Left"] + d.normalized() * mx
            el = two_bone(sh["Left"], fw, LEN["LeftU"], LEN["LeftF"], R["Spine2"] @ Vector((.5, .7, -.6)))
            fd = (fw - el).normalized(); inw = R["Spine2"] @ Vector((-1, 0, -.1)); inw = (inw - fd * inw.dot(fd)).normalized()
            u = inw.cross(fd)
            hands["Left"] = (fw.lerp(w, s["lw"]), mixr(cols(fd, u, inw) @ cols(*HR["Left"]).transposed(), Rh, s["lw"]))
        for sd in feet:
            hip = Q["Hips"] + R["Hips"] @ (HEAD[sd + "UpLeg"] - HEAD["Hips"]); ank, Rf, toe = feet[sd]
            yaw = s["lf" if sd == "Left" else "rf"][2]
            fwd = cb((math.sin(rad(yaw)), 0, math.cos(rad(yaw)))); pf = R["Hips"] @ Vector((0, -1, 0)); pf.z = 0
            pole = fwd * .75 + pf.normalized() * .25
            kn = two_bone(hip, ank, LEN[sd + "T"], LEN[sd + "S"], pole + Vector((0, 0, -.9 * s["rk" if sd == "Right" else "lk"])))
            d1, d2 = kn - hip, ank - kn; h = d1.cross(d2)
            h = h.normalized() if h.length > 1e-5 else pole.cross(Vector((0, 0, -1)))
            side_ax = Vector((0, 0, 1)).cross(pole) * -1
            if h.dot(cb((1, 0, 0))) == 0: h = side_ax
            X = Vector((1, 0, 0))
            R[sd + "UpLeg"] = frame_of(d1, h) @ frame_of(DIR[sd + "T"], X).transposed()
            R[sd + "Leg"] = frame_of(d2, h) @ frame_of(DIR[sd + "S"], X).transposed()
            R[sd + "Foot"], R[sd + "ToeBase"] = Rf, toe
            Q[sd + "UpLeg"], Q[sd + "Leg"], Q[sd + "Foot"] = hip, kn, ank
        frames.append(dict(R=R, Q=Q, sh=sh, hands=hands, H=H, t=t, n=n, lw=s["lw"]))
    if not loop and not name.startswith("Defence"): solve_roll(frames, "Right", contact, name != "Backlift")
    if lw_all(frames): solve_roll(frames, "Left", contact, name != "Backlift")
    # elbows: the whole-clip swivel path with the least wrist strain and no jumps
    for sd in ("Left", "Right"):
        circ, cost, e1 = [], [], None
        for F in frames:
            a, (c, Rh) = F["sh"][sd], F["hands"][sd]
            l1, l2 = LEN[sd + "U"], LEN[sd + "F"]; d = c - a; L = max(.08, min(d.length, (l1 + l2) * .999)); u = d.normalized()
            if e1 is None: e1 = (Vector((0, 0, -1)) - u * -u.z)
            e1 = (e1 - u * e1.dot(u)).normalized(); e2 = u.cross(e1)
            x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = math.sqrt(max(0, l1 * l1 - x * x))
            circ.append((a, c, a + u * x, e1.copy(), e2, h, Rh))
            ch = F["R"]["Spine2"]; out = ch @ Vector((1 if sd == "Left" else -1, .25, -.9)); mid = F["Q"]["Spine2"]
            row = []
            for i in range(NPHI):
                ph = 2 * math.pi * i / NPHI; ed = e1 * math.cos(ph) + e2 * math.sin(ph); el = a + u * x + ed * h
                Rf = frame_of(c - el, (el - a).cross(c - el)) @ frame_of(DIR[sd + "F"], HINGE[sd]).transposed()
                sw, tw = swing_twist(Rf.transposed() @ Rh, DIR[sd + "F"])
                loc = ch.transposed() @ (el - mid)
                k = (sw / 45) ** 2 + (max(0, abs(tw) - 45) / 35) ** 2 + (max(0, abs(tw) - 95) / 12) ** 2 + .9 * (1 - ed.dot(out.normalized()))
                r = math.hypot(loc.x / .20, loc.y / .15)
                if r < 1 and loc.z < .12: k += 8 * (1 - r)
                if loc.y > .1: k += 14 * (loc.y - .1)
                row.append(k)
            cost.append(row)
        best, back = [cost[0][:]], []
        if stance_phi and name != "Run": best = [[0 if i == stance_phi[sd] else 1e9 for i in range(NPHI)]]
        for row in cost[1:]:
            pv = best[-1]; cur, bk = [], []
            for i in range(NPHI):
                b, j = min((pv[(i + o) % NPHI] + .06 * o * o, (i + o) % NPHI) for o in range(-7, 8))
                cur.append(b + row[i]); bk.append(j)
            best.append(cur); back.append(bk)
        i = min(range(NPHI), key=lambda i: best[-1][i])
        path = [i]
        for bk in reversed(back): i = bk[i]; path.append(i)
        path.reverse()
        if not stance_phi and name == "Idle_Stance": stats.setdefault("phi", {})[sd] = path[0]
        phi = [path[0]]
        for j in path[1:]: phi.append(phi[-1] + (j - phi[-1] + NPHI / 2) % NPHI - NPHI / 2)
        phi = [p * 2 * math.pi / NPHI for p in phi]
        if name != "Backlift":  # land on the elbow angle the clip started from
            a, c, m, e1, e2, h, _ = circ[0]; d0 = e1 * math.cos(phi[0]) + e2 * math.sin(phi[0])
            a, c, m, e1, e2, h, _ = circ[-1]; e = math.atan2(d0.dot(e2), d0.dot(e1)); err = (e - phi[-1] + math.pi) % (2 * math.pi) - math.pi
            k = min(14, len(phi) - 1) if not loop else len(phi) - 1
            for j in range(k + 1):
                w = j / k; phi[len(phi) - 1 - k + j] += err * w * w * (3 - 2 * w)
        for _ in range(5):
            phi = [phi[0]] + [(phi[j - 1] + 2 * phi[j] + phi[j + 1]) / 4 for j in range(1, len(phi) - 1)] + [phi[-1]]
        for F, ph, (a, c, m, e1, e2, h, Rh) in zip(frames, phi, circ):
            el = m + (e1 * math.cos(ph) + e2 * math.sin(ph)) * h; R, Q = F["R"], F["Q"]
            hg = (el - a).cross(c - el)
            if sd == "Left" and F["lw"] > .999:       # a wrist past its limit lets the glove rock on the handle
                Rf = frame_of(c - el, hg) @ frame_of(DIR["LeftF"], HINGE["Left"]).transposed()
                sw, tw = swing_twist(Rf.transposed() @ Rh, DIR["LeftF"])
                if sw > 50:
                    q = (Rf.transposed() @ Rh).to_quaternion(); k = Vector((q.x, q.y, q.z)).dot(DIR["LeftF"])
                    tq = Quaternion((q.w, *(DIR["LeftF"] * k))); tq.normalize()
                    Rh = Rf @ tq.slerp(q, (50 + 22 * math.tanh((sw - 50) / 40)) / sw).to_matrix()
                    ff, uu, pp = (Rh @ v for v in HR["Left"])
                    c = F["H"] - F["t"] * HAND_GAP - ff * GRIP_F - pp * GRIP_P
                    v = c - a; mx = (LEN["LeftU"] + LEN["LeftF"]) * .999
                    if v.length > mx: c = a + v.normalized() * mx
                    el = two_bone(a, c, LEN["LeftU"], LEN["LeftF"], el - (a + c) / 2); hg = (el - a).cross(c - el)
            R[sd + "Arm"] = frame_of(el - a, hg) @ frame_of(DIR[sd + "U"], HINGE[sd]).transposed()
            Rf = frame_of(c - el, hg) @ frame_of(DIR[sd + "F"], HINGE[sd]).transposed()
            sw, tw = swing_twist(Rf.transposed() @ Rh, DIR[sd + "F"])
            if abs(tw) > 100: tw = math.copysign(100 * (180 - abs(tw)) / 80, tw)      # fades out towards 180, so it never flips
            R[sd + "ForeArm"] = Rf @ Matrix.Rotation(rad(tw * .6), 3, DIR[sd + "F"])
            R[sd + "Hand"] = Rh; Q[sd + "Arm"], Q[sd + "ForeArm"], Q[sd + "Hand"] = a, el, c
            if sw > stats.get("wrist", (0,))[0]: stats["wrist"] = (round(sw), sd, frames.index(F))
            f, u, p = HR[sd]
            ax = (u * .45 + (u * ca + f * sa) * .55).normalized()      # fingers wrap along the slanted handle
            sgn = 1 if (Matrix.Rotation(.5, 3, ax) @ f).dot(p) > 0 else -1
            for fin, ang in FINGER_CURL.items():
                tot = 0
                for j in (1, 2, 3):
                    tot += ang[j - 1]; R[f"{sd}Hand{fin}{j}"] = Rh @ Matrix.Rotation(sgn * rad(tot), 3, ax)
            for j, k in ((1, 14), (2, 34), (3, 56)):
                R[f"{sd}HandThumb{j}"] = Rh @ Matrix.Rotation(sgn * rad(k), 3, (ax * .7 + f * .5).normalized())
    if loop:
        frames[-1] = frames[0]
    return frames, stats

# ------------------------------------------------------------------ checks
def seg_dist(p, a, b):
    d = b - a; k = max(0, min(1, (p - a).dot(d) / d.length_squared)); return (p - a - d * k).length
def clearance(F):
    Q, R = F["Q"], F["R"]; hd = Q["Head"] + R["Head"] @ Vector((0, -.02, .10)); worst = (9, "")
    ank = {s: Q[s + "Foot"] for s in ("Left", "Right")}
    parts = [("torso", Q["Hips"], Q["Spine2"], .145), ("chest", Q["Spine2"], Q["Neck"], .15), ("head", hd, hd + Vector((0, 0, .02)), .145)]
    for s in ("Left", "Right"):
        parts += [(s + "Thigh", Q[s + "UpLeg"].lerp(Q[s + "Leg"], .25), Q[s + "Leg"], .085), (s + "Shin", Q[s + "Leg"], ank[s], .10)]
    for i in range(12):
        p = F["H"] + F["t"] * (.12 + (BAT_TOE - .12) * i / 11)
        for nm, a, b, r in parts:
            c = seg_dist(p, a, b) - r - .02
            if c < worst[0]: worst = (c, nm)
    return worst

# ------------------------------------------------------------------ bake
for p in arm.pose.bones: p.rotation_mode = "QUATERNION"
TOPO = [b.name for b in bones]           # parents come first
def bake(name, frames):
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data_create(); arm.animation_data.action = act
    data = {}
    prevq = {}
    for F in frames:
        W = {}
        for b in TOPO:
            par = bones[b].parent
            base = W[par.name] @ REST[par.name].inverted() @ REST[b] if par else REST[b]
            if b in F["R"]:
                M = (F["R"][b] @ RESTR[b]).to_4x4(); M.translation = F["Q"]["Hips"] if b == "Hips" else base.translation
                q = (base.to_3x3().normalized().transposed() @ M.to_3x3()).to_quaternion()
                if b in prevq and q.dot(prevq[b]) < 0: q.negate()
                prevq[b] = q; data.setdefault((b, "rotation_quaternion"), []).append(tuple(q))
                if b == "Hips": data.setdefault((b, "location"), []).append(tuple(base.inverted() @ M.translation))
                W[b] = M
            else:
                W[b] = base
    pop = (0, "", 0)
    for (b, path), rows in data.items():
        for c in range(len(rows[0])):
            fc = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{path}', index=c)
            fc.keyframe_points.add(len(rows))
            fc.keyframe_points.foreach_set("co", [v for i, r in enumerate(rows) for v in (i, r[c])])
            fc.keyframe_points.foreach_set("interpolation", [1] * len(rows)); fc.update()
        if path == "rotation_quaternion":
            for i in range(1, len(rows)):
                a = 2 * math.degrees(math.acos(min(1, abs(Quaternion(rows[i]).dot(Quaternion(rows[i - 1]))))))
                if a > pop[0]: pop = (round(a), b, i)
    act.frame_range = (0, len(frames) - 1) if False else act.frame_range
    return act, pop

_, st0 = solve_clip("Idle_Stance", None)
PHI = st0["phi"]
only = None
if "--render" in ARGS:
    i = ARGS.index("--render"); RDIR = ARGS[i + 1]
    if len(ARGS) > i + 2 and not ARGS[i + 2].startswith("--"): only = ARGS[i + 2].split(",")
info, acts = {}, {}
for name in ORDER:
    if only and name not in only: continue
    frames, st = solve_clip(name, PHI)
    acts[name], pop = bake(name, frames)
    cl = min((clearance(F) + (i,) for i, F in enumerate(frames)), key=lambda x: x[0])
    contact, loop, _ = CLIPS[name]
    e = dict(name=name, startFrame=0, endFrame=len(frames) - 1, fps=FPS, loop=loop, contactFrame=contact if contact is not None else -1)
    if contact is not None:
        F = frames[contact]; p = F["H"] + F["t"] * BAT_SWEET + F["n"] * .015
        e["contactTime"] = round(contact / FPS, 4)
        e["sweetSpot"] = dict(zip("xyz", [round(v, 3) for v in bc(p)]))
        e["batFaceNormal"] = dict(zip("xyz", [round(v, 3) for v in bc(F["n"])]))
        G = frames[contact - 1], frames[min(contact + 1, len(frames) - 1)]
        v = ((G[1]["H"] + G[1]["t"] * BAT_SWEET) - (G[0]["H"] + G[0]["t"] * BAT_SWEET)) * FPS / 2
        e["batVelocity"] = dict(zip("xyz", [round(x, 2) for x in bc(v)]))
    info[name] = e
    print(f"CHK {name:16s} reach-shift {st['shift']:.3f}@{st['shiftf']} drop {st['drop']:.3f} wrist {st.get('wrist')} fastest {pop} "
          f"clear {cl[0]:.3f} {cl[1]}@{cl[2]} sweet {tuple(e.get('sweetSpot', {}).values())} v {tuple(e.get('batVelocity', {}).values())} kneeR {min(F['Q']['RightLeg'].z for F in frames):.2f}")

# ------------------------------------------------------------------ preview renders
def render(rdir):
    import numpy as np
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam")); scene.collection.objects.link(cam); scene.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.35
    pl = bpy.data.meshes.new("g"); pl.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
    gr = bpy.data.objects.new("PreviewGround", pl); scene.collection.objects.link(gr); pl.materials.append(material("PreviewGrass", (.35, .42, .30)))
    r = scene.render; r.engine = "BLENDER_WORKBENCH"; S_ = 300; r.resolution_x = r.resolution_y = S_
    sh = scene.display.shading; sh.color_type = "TEXTURE"; sh.show_cavity = True; sh.show_shadows = True; sh.shadow_intensity = .25; scene.view_settings.exposure = 1.0; sh.background_type = "VIEWPORT"; sh.background_color = (.35, .40, .48); scene.view_settings.view_transform = "Standard"
    views = [cb((1.0, .0, 2.6)), cb((3, .5, .5))]     # from in front on the off side, and square on the off side
    for nm, act in acts.items():
        arm.animation_data.action = act; arm.animation_data.action_slot = act.slots[0]
        c, _, keys = CLIPS[nm]; fs = [k[0] for k in keys]
        if len(fs) > 8:
            mid = c if c in fs else fs[len(fs) // 2]
            fs = sorted(set(fs[1:-1][:8]) | {mid}) if c is not None else fs[::max(1, len(fs) // 8)][:8]
        rows = []
        for v in views:
            row = []
            for f in fs:
                scene.frame_set(f); tgt = cb((0, .95, .2)); cam.location = tgt + v.normalized() * 6 + Vector((0, 0, .9))
                cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
                r.filepath = os.path.join(rdir, f"_tmp{os.getpid()}.png"); bpy.ops.render.render(write_still=True)
                im = bpy.data.images.load(r.filepath); px = np.array(im.pixels[:], dtype=np.float32).reshape(S_, S_, 4); bpy.data.images.remove(im)
                if f == c: px[:8, :, :3] = (1, 0, 0)
                row.append(px)
            rows.append(np.concatenate(row, 1))
        sheet = np.concatenate(rows[::-1], 0)
        im = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0]); im.pixels = sheet.ravel().tolist()
        im.filepath_raw = os.path.join(rdir, nm + ".png"); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
        print("SHEET", nm, fs)
    if "--closeup" in ARGS:
        r.resolution_x = r.resolution_y = 700; cam.data.ortho_scale = .8
        for tag, nm, f, tgt, v in (("hands", "Drive_Straight", 17, (.3, .95, .7), (1, .2, 1)), ("stance", "Idle_Stance", 0, (.3, .85, .05), (.6, .2, 1)), ("head", "Idle_Stance", 0, (.25, 1.4, .1), (.6, .1, 1))):
            arm.animation_data.action = acts[nm]; arm.animation_data.action_slot = acts[nm].slots[0]; scene.frame_set(f)
            cam.location = cb(tgt) + cb(v).normalized() * 5; cam.rotation_euler = (cb(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
            r.filepath = os.path.join(rdir, f"close_{tag}.png"); bpy.ops.render.render(write_still=True)
if "--render" in ARGS:
    os.makedirs(RDIR, exist_ok=True); render(RDIR)
    sys.exit(0)
if "--no-export" in ARGS: sys.exit(0)

# ------------------------------------------------------------------ save and export
os.makedirs(OUT, exist_ok=True)
scene.frame_start, scene.frame_end = 0, 60
arm.animation_data.action = None
for name in ORDER:         # one muted-by-export strip per clip: gives clean take names
    tr = arm.animation_data.nla_tracks.new(); tr.name = name
    st = tr.strips.new(name, 0, acts[name]); st.name = name; st.extrapolation = "NOTHING"
    tr.mute = True
for t in arm.animation_data.nla_tracks: t.mute = False
# Once the exporter has baked the clips, put the bones in the source's T-pose: that is what gets written as the
# default node pose, and what Unity builds the Humanoid avatar from.
from io_scene_fbx import export_fbx_bin
_animations = export_fbx_bin.fbx_animations
def animations_then_tpose(scene_data):
    result = _animations(scene_data)
    for t in arm.animation_data.nla_tracks: t.mute = True
    for p in arm.pose.bones: p.matrix_basis = BIND_NODE_POSE[p.name]
    bpy.context.view_layer.update()
    return result
export_fbx_bin.fbx_animations = animations_then_tpose
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Batsman.fbx"), object_types={"ARMATURE", "MESH", "EMPTY"}, use_mesh_modifiers=False,
    add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y", bake_anim=True,
    bake_anim_use_all_bones=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
    bake_anim_simplify_factor=0.05, path_mode="STRIP")
json.dump(dict(fbx="Batsman.fbx", fps=FPS, axes="Unity local space of the character root: +x off side, +y up, +z towards the bowler; metres; right-handed batsman",
               stanceSweetSpotNote="contactFrame -1 means the clip has no bat-ball contact", clips=[info[n] for n in ORDER]),
          open(os.path.join(OUT, "clips.json"), "w"), indent=1)
for t in arm.animation_data.nla_tracks: t.mute = True
arm.animation_data.action = acts["Idle_Stance"]; arm.animation_data.action_slot = acts["Idle_Stance"].slots[0]
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "batsman.blend"), relative_remap=True)
print("DONE")
