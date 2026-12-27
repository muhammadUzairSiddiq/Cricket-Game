"""Batsman v2: the bowler character with bat and kit, and shot animations built from motion principles, at 60 fps.

Run:  blender --background --python Tools/Blender/build_batsman_v2.py -- [Clip,Clip] [--strip DIR] [--video DIR] [--closeup DIR] [--export]

How a shot is made (times in seconds from bat-ball contact, so 0 is contact):
  * Body: every pelvis, chest and foot channel is a sum of overlapping minimum-jerk movements (Track). Hips are timed before
    chest, chest before hands, hands before bat, so nothing starts or stops together.
  * Bat: a smooth path through key positions (hands, handle direction, face). It is then re-timed by arc length, so the
    bat-head speed is a designed curve with its one peak at contact.
  * Arms: all frames are solved together (Gauss-Newton) for elbows, collar bones, top-hand grip and small bat corrections:
    wrists inside their range, elbows outside the body, bat outside body and pads, everything smooth in time.
  * Feet: planted on the ball of the foot; they only move inside authored steps, pivots and drags.
Cricket space = character root in Unity: +X off side, +Y up, +Z towards the bowler. Blender = (-X, -Z, Y).
"""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(ROOT, "Assets/MODELS/Animations/BowlerModel/CricketBowlerModel.fbx")
TEX = os.path.join(ROOT, "Assets/MODELS/Animations/Textures/CricketBowler")
OUT = os.path.join(HERE, "out")
FPS = 60
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

# bat, measured from the grip centre (midpoint of the two hands) towards the toe
BAT_TOP, BAT_SHOULDER, BAT_TOE, BAT_SWEET = -0.13, 0.17, 0.75, 0.56
HAND_GAP = 0.0490               # each hand's distance from the grip centre
GRIP_ALPHA = math.radians(42)   # how diagonally the handle lies across the palm
GRIP_BETA = math.radians(12)    # right hand turned round the handle; the left hand's turn is solved per frame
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
    k = 18
    def ring(d, r): return [Vector((r * math.cos(j * 2 * math.pi / k), -d, r * math.sin(j * 2 * math.pi / k))) for j in range(k)]
    loft(bm, [ring(BAT_TOP, .0135), ring(BAT_TOP + .002, .0165), ring(BAT_TOP + .007, .0190), ring(BAT_TOP + .014, .0190), ring(BAT_TOP + .024, .0170), ring(0, .0165), ring(BAT_SHOULDER - .040, .0162), ring(BAT_SHOULDER - .036, .0148)], 1)
    def blade(d, hw, face, edge, spine):  # cross-section: flat face, thick edges, ridge at the back
        return [Vector((x, -d, z)) for x, z in ((-hw, face - .004), (-hw * .8, face), (hw * .8, face), (hw, face - .004),
                (hw, face - edge), (hw * .45, face - edge - (spine - edge) * .55), (0, face - spine),
                (-hw * .45, face - edge - (spine - edge) * .55), (-hw, face - edge))]
    loft(bm, [blade(BAT_SHOULDER - .05, .0095, .009, .010, .018), blade(BAT_SHOULDER - .034, .0150, .0125, .022, .027), blade(BAT_SHOULDER, .03, .014, .022, .032),
              blade(BAT_SHOULDER + .035, .052, .015, .024, .040), blade(.42, .054, .015, .032, .055),
              blade(.60, .054, .015, .036, .062), blade(.70, .054, .015, .026, .042), blade(BAT_TOE - .012, .050, .014, .018, .026),
              blade(BAT_TOE, .040, .010, .012, .016)], 0)
    for z, s in ((.0156, 1), (-.0605, -1)):   # stickers: large on the face, small on the spine
        if s > 0:
            q = [(-.036, -.23), (.036, -.23), (.036, -.40), (-.036, -.40)]
            f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in q]); f.material_index = 2
    ob = new_obj("Bat", bm, [M_WILLOW, M_GRIP, M_STICKER], smooth=False)
    for q in ob.data.polygons: q.use_smooth = q.material_index == 1 and len(q.vertices) == 4
    return ob

HANDLE_R = .0165
FINGERS = ("Index", "Middle", "Ring", "Pinky")
def finger_curls(side):
    """angle of each finger joint that wraps the gloved finger round the handle (rest hand frame)"""
    f, u, p = HR[side]; w = HEAD[side + "Hand"]; ax = (u * ca + f * sa).normalized(); g = w + f * GRIP_F + p * GRIP_P
    sgn = 1 if (Matrix.Rotation(.5, 3, ax) @ f).dot(p) > 0 else -1
    def far(q): d = q - g; return (d - ax * d.dot(ax)).length
    out = {}
    for fin in FINGERS:
        J = [HEAD[f"{side}Hand{fin}{j}"] for j in (1, 2, 3, 4)]; pos, tot, angs = J[0], 0, []
        R = HANDLE_R + (.0125 if fin == "Pinky" else .0145)
        for a, b in zip(J, J[1:]):
            best = None
            for k in range(tot, min(tot + 100, 260), 2):
                e = pos + Matrix.Rotation(sgn * rad(k), 3, ax) @ (b - a)
                c = abs(min(far(pos.lerp(e, s)) for s in (.5, .75, 1)) - R)
                if best is None or c < best[0] - 1e-5: best = (c, k, e)
            tot, pos = best[1], best[2]; angs.append(tot)
        out[fin] = angs
    return sgn, out
CURL = {s: finger_curls(s) for s in ("Left", "Right")}

def smooth01(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def build_gloves():
    """batting gloves modelled closed round the handle: the grip never opens in play, so everything past the wrist is one piece on the hand bone"""
    bm = bmesh.new(); w = []; K = 14; R0 = HANDLE_R + .0012       # leather just touching the rubber
    sq = [(math.copysign(abs(math.cos(t)) ** .52, math.cos(t)), math.copysign(abs(math.sin(t)) ** .52, math.sin(t))) for t in ((j + .5) * 2 * math.pi / K for j in range(K))]      # rounded box
    for s in ("Left", "Right"):
        f, u, p = HR[s]; wr = HEAD[s + "Hand"]; a = u * ca + f * sa; e = f * ca - u * sa; g = wr + f * GRIP_F + p * GRIP_P
        def put(vs, fn=None):
            for v in vs: k = 1. if fn is None else fn((v.co - wr).dot(f)); w.append((v, {s + "Hand": k, s + "ForeArm": 1 - k}))
        polar = lambda st, ph, rr: g + a * st + (e * math.cos(ph) + p * math.sin(ph)) * rr
        def sweep(rows, mat=0):      # rows: centre, width direction, outward direction, half width, inner half, outer half
            return loft(bm, [[c + wd * (hw * x) + nd * ((ho if y > 0 else hi) * y) for x, y in sq] for c, wd, nd, hw, hi, ho in rows], mat)
        # ---- fingers: three padded blocks each, wrapped round the handle
        FW = .0117
        for i, (end, th) in enumerate(((138, .0250), (150, .0272), (147, .0262), (133, .0236))):      # index (blade side) to little finger
            st0 = (1.5 - i) * .0226 - .0035; br = [-66, (2, 8, 5, -3)[i], (66, 76, 72, 60)[i], end]; rows = []; wide = (1.0, 1.03, 1.0, .93)[i]
            def row(ph, wk, ok, dr=0.): q = rad(ph); n = e * math.cos(q) + p * math.sin(q); mid = R0 + .0085; return (g + a * (st0 + .0085 * (ph + 66) / 210) + n * (mid + dr), a, n, FW * wk * wide, .0085, (th - .0085) * ok)
            for k in range(3):
                p0, p1 = br[k], br[k + 1]
                for t, wk, ok in ((.0, .90, .62), (.09, .985, .90), (.28, 1.0, 1.02), (.5, 1.0, 1.06), (.72, 1.0, 1.02), (.91, .985, .90)): rows.append(row(p0 + (p1 - p0) * t, wk, ok))
            for d, k in ((0, .86), (5, .66), (8, .34)): c = row(end + d, .97 * k ** .4, k); rows.append((c[0], c[1], c[2], c[3], .0085 * k ** .3, c[5]))
            put(sweep(rows))
        # ---- hand: from the cuff over the back of the hand to the knuckles
        q100, q66 = [e * math.cos(rad(q)) + p * math.sin(rad(q)) for q in (-104, -66)]; rm = R0 + .0125
        spine = [(wr - f * .012, u, -p, .026, .022, .021), (wr + f * .007, u, -p, .0345, .026, .024), (wr + f * .026 + u * .001, (u * .8 + a * .2).normalized(), -p, .040, .023, .021), (wr + f * .044 + a * .001, (u * .4 + a * .6).normalized(), -p, .0435, .019, .0185),
                 (g + q100 * rm, a, q100, .0452, .0125, .0165), (g + (q100 + q66).normalized() * rm, a, (q100 + q66).normalized(), .0455, .0125, .0165), (g + q66 * rm, a, q66, .045, .0115, .0135), (g + (q66 + e * .25).normalized() * rm, a, (q66 + e * .25).normalized(), .041, .009, .008)]
        vs = sweep(spine); put(vs, lambda d: smooth01((d + .032) / .036))
        # ---- back pad: two big blocks standing on the back of the hand, piping between
        P = np.array([[*c, *wd, *nd, hw, hi, ho] for c, wd, nd, hw, hi, ho in spine]); at = lambda k: [float(np.interp(k, range(len(P)), P[:, j])) for j in range(12)]
        def slab(k0, k1, wide, high, mat=0, n=6):
            rows = []
            for j in range(n + 1):
                z = at(k0 + (k1 - k0) * j / n); c, wd, nd = Vector(z[:3]), Vector(z[3:6]).normalized(), Vector(z[6:9]).normalized(); ed = .45 if j in (0, n) else .92 if j in (1, n - 1) else 1
                rows.append((c + nd * (z[11] - .003), wd, nd, z[9] * wide * (.94 if j in (0, n) else 1), .004, .003 + high * ed))
            return sweep(rows, mat)
        put(slab(.75, 3.05, .90, .0115)); put(slab(3.18, 5.35, .93, .0115)); put(slab(3.03, 3.20, .955, .0105, 1, 3))
        # ---- thumb: thick at the ball of the hand, laid over the other side of the handle beside the index finger
        T = [(wr + f * .008 + u * .018 + p * .008, .017, .017, .015), (wr + f * .028 + u * .031 + p * .013, .019, .0175, .0175), (wr + f * .045 + u * .041 + p * .017, .0178, .0135, .0165)]
        pts = [(c, h1, h2, h3, None) for c, h1, h2, h3 in T]
        for ph, wk, ok in ((210, 1.06, 1.08), (201, 1.03, 1.0), (195, .93, .70), (190, 1.0, 1.0), (177, 1.05, 1.12), (162, 1.05, 1.12), (148, 1.0, 1.0), (140, .84, .76), (135, .58, .42)):
            q = rad(ph); n = e * math.cos(q) + p * math.sin(q); st0 = .0215 + .0125 * smooth01((ph - 140) / 80); over = .0235 * smooth01((186 - ph) / 34); pts.append((g + a * st0 + n * (R0 + .0088 + over), .0150 * wk, .0088 * min(1, wk), .0150 * ok, n))       # climbs over the tips of the index and middle finger
        rows = []
        for i, (c, hw, hi, ho, n) in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)][0] - pts[max(i - 1, 0)][0]).normalized(); q = c - g; n = n or (q - a * q.dot(a)).normalized(); n = (n - d * n.dot(d)).normalized(); rows.append((c, d.cross(n).normalized(), n, hw, hi, ho))
        put(sweep(rows))
        # ---- cuff
        k = 18; ring = lambda d, hu, hp: [wr + f * d + u * (hu * math.cos(j * 2 * math.pi / k)) + p * (hp * math.sin(j * 2 * math.pi / k)) for j in range(k)]; cw = lambda d: smooth01((d + .032) / .036)
        put(loft(bm, [ring(-.090, .0365, .034), ring(-.092, .0410, .0385), ring(-.086, .0428, .0402), ring(-.074, .0412, .0385), ring(-.060, .0395, .0365), ring(-.040, .0375, .034), ring(-.022, .0372, .0335), ring(-.004, .0392, .0325), ring(.002, .0385, .0315), ring(.001, .034, .026)], 0, cap=False), cw)
        put(loft(bm, [ring(-.069, .0395, .036), ring(-.068, .0428, .0397), ring(-.045, .0408, .0377), ring(-.044, .0370, .034)], 1, cap=False), cw)
    bm.verts.index_update(); idx = [(v.index, wt) for v, wt in w]; ob = new_obj("Gloves", bm, [M_GLOVE, M_GLOVE2])
    for i, wt in idx:
        for b, k in wt.items():
            if k > 0: (ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)).add([i], k, "REPLACE")
    ob.parent = arm; ob.modifiers.new("Armature", "ARMATURE").object = arm
    # the bare hand inside is never seen: take it out so that no skin can show
    src = bpy.data.objects["BodyS"]; bm = bmesh.new(); bm.from_mesh(src.data); dead = [v for v in bm.verts if any((v.co - HEAD[s + "Hand"]).dot(HR[s][0]) > -.070 and (v.co - HEAD[s + "Hand"]).length < .30 for s in ("Left", "Right"))]; bmesh.ops.delete(bm, geom=dead, context="VERTS"); 
    for v in bm.verts:      # the forearm goes slimly into the cuff
        for s in ("Left", "Right"):
            q = v.co - HEAD[s + "Hand"]; d = q.dot(HR[s][0])
            if -.150 < d and q.length < .2: ax = HR[s][0] * d; v.co = HEAD[s + "Hand"] + ax + (q - ax) * (1 - .22 * smooth01((d + .150) / .055))
    bm.to_mesh(src.data); bm.free()
    print("GLOVES", sum(len(q.vertices) - 2 for q in ob.data.polygons), "triangles; bare hand vertices removed", len(dead)); return ob

def leg_surface():
    """the trousers as a ray target: how far the cloth is from a point inside the leg"""
    from mathutils.bvhtree import BVHTree
    me = bpy.data.objects["OufitBottomS"].data; vs = [v.co.copy() for v in me.vertices]; out = {}
    for s, sx in (("Left", 1), ("Right", -1)): out[s] = BVHTree.FromPolygons(vs, [tuple(p.vertices) for p in me.polygons if all(vs[i].x * sx > -.005 for i in p.vertices)])
    return out
PAD_N, PAD_SIZE = 24, {}
def build_pads():
    """leg guards fitted to the leg: each ring follows the trouser surface, thick over the shin and thin at the sides"""
    surf = leg_surface(); bm = bmesh.new(); w = []
    for s, sx in (("Left", 1), ("Right", -1)):
        kn, an = HEAD[s + "Leg"], HEAD[s + "Foot"]; angs = [rad(5 * i) for i in range(72)]
        def section(z):      # centre and 72 radii of the leg at this height; below the trouser hem the last section slides down the shin
            zz = max(z, .215); ax = lambda q: kn + (an - kn) * ((kn.z - q) / (kn.z - an.z)); c = ax(zz); c.z = zz
            hit = lambda c, a: (surf[s].ray_cast(c, Vector((math.cos(a), math.sin(a), 0)), .25)[3] or .055)
            c = c + Vector(((hit(c, 0) - hit(c, math.pi)) / 2, (hit(c, math.pi / 2) - hit(c, -math.pi / 2)) / 2, 0))
            r = [hit(c, a) for a in angs]; r = [max(r[i], sum(r[(i + k) % 72] for k in range(-3, 4)) / 7) for i in range(72)]; d = ax(z) - ax(zz); return c + Vector((d.x, d.y, z - zz)), r
        K = kn.z; top = K + .115
        zs = [.112, .118, .135, .16, .20, .25, .30, .35, .40, K - .075] + [K - .06 + .0105 * i for i in range(13)] + [K + .078, K + .095, top - .005, top]
        sec = [section(z) for z in zs]; rs = np.array([q[1] for q in sec]); rs = np.maximum(rs - .003, np.stack([rs[max(0, i - 1):i + 2].mean(0) for i in range(len(zs))])); base = zs.index(.25)
        axis = lambda z: kn + (an - kn) * ((kn.z - z) / (kn.z - an.z)); cen = [q[0] for q in sec]
        for i in range(base): rs[i] = rs[base]; q = axis(zs[i]) - axis(.25); cen[i] = cen[base] + Vector((q.x, q.y, zs[i] - .25))      # the hem is uneven; carry the shin shape down to the boot
        outer, inner = [], []
        for i, z in enumerate(zs):
            c = cen[i]; u = (z - (K - .06)) / .042; roll = 0 < u < 3; span = rad(92 if z < K + .07 else 74); ro, ri = [], []; end = .45 if i in (0, len(zs) - 1) else 1
            for j in range(PAD_N):
                q = 2 * j / (PAD_N - 1) - 1; a = -math.pi / 2 + span * q; r = float(np.interp(a % (2 * math.pi), angs + [2 * math.pi], np.append(rs[i], rs[i][0]))) + .004
                th = .007 + .017 * max(0, math.cos(q * 1.45)) ** .8
                if roll: th += .007 * abs(math.sin(u * math.pi)) - .001
                elif z < K: th += .0035 * abs(math.cos(q * 3.5 * math.pi)) - .001        # the canes down the shin
                if z < .2: r += .010 * (1 - (z - .112) / .088) * max(0, math.cos(q * 1.4))     # opens a little over the instep
                d = Vector((math.cos(a), math.sin(a), 0)); e = end * (1 if 0 < j < PAD_N - 1 else .5); ro.append(c + d * (r + th * e)); ri.append(c + d * r)
            outer.append(ro); inner.append(ri)
        vs = loft(bm, [o + i[::-1] for o, i in zip(outer, inner)], 0)
        for z in (.185, .33, K - .085):     # thin straps round the calf
            rows = []
            for zz in (z - .011, z + .011): c, r = section(zz); rows.append([c + Vector((math.cos(angs[k]), math.sin(angs[k]), 0)) * (r[k] + .0045) for k in range(0, 72, 4)])
            vs += loft(bm, rows, 1, cap=False)
        for v in vs:      # stiff on the shin; the part above the knee gives a little with the thigh
            k = .42 * float(mj_((v.co.z - (K - .01)) / .10)); w.append((v, {s + "Leg": 1 - k, s + "UpLeg": k}))
        for tag, z in (("shin", .30), ("knee", K), ("flap", K + .095)):
            i = min(range(len(zs)), key=lambda q: abs(zs[q] - z)); o = outer[i]; c, r = sec[i]; r = [c + Vector((math.cos(a), math.sin(a), 0)) * q for a, q in zip(angs, r)]; ext = lambda p, k: round((max(v[k] for v in p) - min(v[k] for v in p)) * 100, 1)
            PAD_SIZE[s[0] + tag] = dict(leg_w=ext(r, 0), pad_w=ext(o, 0), leg_d=ext(r, 1), pad_front=round((min(v.y for v in r) - min(v.y for v in o)) * 100, 1))
        PAD_SIZE[s[0]] = dict(bottom=zs[0], top=round(top, 3), knee=round(K, 3))
    src = bpy.data.objects["BodyS"]; names = {g.index: g.name for g in src.vertex_groups}; new = {}; sv = src.data.vertices       # socks: the ankle skin pushed out a little
    for poly in src.data.polygons:
        if max(sv[i].co.z for i in poly.vertices) > .29: continue
        for i in poly.vertices:
            if i not in new: v = sv[i]; new[i] = bm.verts.new(v.co + v.normal * .0035); w.append((new[i], {names[g.group]: g.weight for g in v.groups if g.weight > .001}))
        bm.faces.new([new[i] for i in poly.vertices]).material_index = 0
    bm.verts.index_update(); idx = [(v.index, wt) for v, wt in w]; ob = new_obj("Pads", bm, [M_PAD, M_STRAP])
    for i, wt in idx:
        for b, k in wt.items():
            if k > 0: (ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)).add([i], k, "REPLACE")
    ob.parent = arm; ob.modifiers.new("Armature", "ARMATURE").object = arm; print("PADS", len(ob.data.vertices), "verts", PAD_SIZE)
    return ob
def mj_(x): x = min(1, max(0, x)); return x * x * x * (10 - 15 * x + 6 * x * x)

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
# ================================================================== motion engine
def mj(x):
    x = np.clip(x, 0, 1); return x * x * x * (10 - 15 * x + 6 * x * x)
def track(T, v0, moves):
    """v0, then (start, end, target) minimum-jerk moves; overlapping moves add up"""
    v = np.full(len(T), float(v0)); prev = v0
    for a, b, g in moves: v = v + (g - prev) * mj((T - a) / (b - a)); prev = g
    return v
def gauss(v, sig):
    """zero-phase smoothing in frames, ends held"""
    k = int(4 * sig) + 1; w = np.exp(-.5 * (np.arange(-k, k + 1) / sig) ** 2); w /= w.sum()
    p = np.concatenate([np.repeat(v[:1], k, 0), v, np.repeat(v[-1:], k, 0)])
    return np.apply_along_axis(lambda c: np.convolve(c, w, "valid"), 0, p)
def spline(x, Y):
    """natural-ish cubic spline with zero end slopes; returns a sampler"""
    x = np.asarray(x, float); Y = np.asarray(Y, float); n = len(x); h = np.diff(x)
    A = np.zeros((n, n)); B = np.zeros((n, Y.shape[1])); A[0, 0] = A[-1, -1] = 1
    for i in range(1, n - 1):
        A[i, i - 1], A[i, i], A[i, i + 1] = h[i], 2 * (h[i - 1] + h[i]), h[i - 1]
        B[i] = 3 * (h[i] * (Y[i] - Y[i - 1]) / h[i - 1] + h[i - 1] * (Y[i + 1] - Y[i]) / h[i])
    M = np.linalg.solve(A, B)
    def f(q):
        q = np.atleast_1d(q); i = np.clip(np.searchsorted(x, q, "right") - 1, 0, n - 2); s = ((q - x[i]) / h[i])[:, None]; H = h[i][:, None]
        return (2*s**3 - 3*s*s + 1) * Y[i] + (s**3 - 2*s*s + s) * H * M[i] + (3*s*s - 2*s**3) * Y[i + 1] + (s**3 - s*s) * H * M[i + 1]
    return f

# ---- small batched linear algebra (F = frames)
def dot(a, b): return (a * b).sum(-1)
def unit(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
def mv(M, v): return np.einsum("...ij,...j->...i", M, v)
def mT(M): return np.swapaxes(M, -1, -2)
def ncols(a, b, c): return np.stack((a, b, c), -1)
def rotvec(w):
    th = np.linalg.norm(w, axis=-1); k = w / np.maximum(th, 1e-9)[..., None]; c, s = np.cos(th), np.sin(th); x, y, z = k[..., 0], k[..., 1], k[..., 2]; C = 1 - c
    return np.stack((np.stack((c + x*x*C, x*y*C - z*s, x*z*C + y*s), -1), np.stack((y*x*C + z*s, c + y*y*C, y*z*C - x*s), -1), np.stack((z*x*C - y*s, z*y*C + x*s, c + z*z*C), -1)), -2)
def ang(a, b): return np.arctan2(np.linalg.norm(np.cross(a, b), axis=-1), dot(a, b))
def swing_twist(Rel, ax):
    """swing off the axis, and signed twist about it (radians)"""
    d = mv(Rel, np.broadcast_to(ax, Rel.shape[:-1])); sw = ang(np.broadcast_to(ax, d.shape), d)
    e = np.array(Vector(ax).orthogonal().normalized()); w = np.cross(np.broadcast_to(ax, d.shape), d); s = np.linalg.norm(w, axis=-1)
    back = rotvec(-w / np.maximum(s, 1e-9)[..., None] * sw[..., None]); e2 = mv(back, mv(Rel, np.broadcast_to(e, d.shape)))
    return sw, np.arctan2(dot(np.cross(np.broadcast_to(e, d.shape), e2), np.broadcast_to(ax, d.shape)), dot(np.broadcast_to(e, d.shape), e2))
def frame_np(d, h):
    d = unit(d); h = unit(h - d * dot(d, h)[..., None]); return ncols(d, h, np.cross(d, h))
def ncb(v): v = np.asarray(v, float); return np.stack((-v[..., 0], -v[..., 2], v[..., 1]), -1)
def nbc(v): return np.stack((-v[..., 0], v[..., 2], -v[..., 1]), -1)

NH = {k: np.array(v) for k, v in HEAD.items()}
SIDES = ("Left", "Right")
SEG = (("U", "Arm", "ForeArm"), ("F", "ForeArm", "Hand"), ("T", "UpLeg", "Leg"), ("S", "Leg", "Foot"))
LEN = {s + k: float(np.linalg.norm(NH[s + b] - NH[s + a])) for s in SIDES for k, a, b in SEG}
DIR = {s + k: (NH[s + b] - NH[s + a]) / LEN[s + k] for s in SIDES for k, a, b in SEG}
HINGE = {s: unit(np.cross(DIR[s + "U"], DIR[s + "F"])) for s in SIDES}
UB = {s: frame_np(DIR[s + "U"], HINGE[s]) for s in SIDES}
FB = {s: frame_np(DIR[s + "F"], HINGE[s]) for s in SIDES}
HB = {s: np.array(cols(*HR[s])) for s in SIDES}

def Rz(a): c, s, o, i = np.cos(a), np.sin(a), 0 * a, 0 * a + 1; return np.stack((np.stack((c, -s, o), -1), np.stack((s, c, o), -1), np.stack((o, o, i), -1)), -2)
def Rx(a): c, s, o, i = np.cos(a), np.sin(a), 0 * a, 0 * a + 1; return np.stack((np.stack((i, o, o), -1), np.stack((o, c, -s), -1), np.stack((o, s, c), -1)), -2)
def Ry(a): c, s, o, i = np.cos(a), np.sin(a), 0 * a, 0 * a + 1; return np.stack((np.stack((c, o, s), -1), np.stack((o, i, o), -1), np.stack((-s, o, c), -1)), -2)
def body_rot(yaw, lean, side): y, l, s = (np.radians(np.asarray(v, float)) for v in (yaw, lean, side)); return Rz(-y) @ Rx(l) @ Ry(s)
def mixr(A, B, k):
    """fraction k of the way from A to B"""
    D = mT(A) @ B; w = np.stack((D[..., 2, 1] - D[..., 1, 2], D[..., 0, 2] - D[..., 2, 0], D[..., 1, 0] - D[..., 0, 1]), -1)
    s = np.linalg.norm(w, axis=-1); th = np.arctan2(s, np.trace(D, axis1=-2, axis2=-1) - 1)
    return A @ rotvec(w / np.maximum(s, 1e-9)[..., None] * (th * k)[..., None])

# ------------------------------------------------------------------ stance and shot data
# pelvis: x y z yaw lean side; chest: yaw lean side. yaw 0 faces the bowler, 90 the off side; side + leans to the bowler.
STANCE = dict(px=-.111, py=.841, pz=.0, pyaw=86, plean=32, pside=0, cyaw=82, clean=56, cside=1)
HEAD0 = (9., 8.)       # head yaw and pitch in the stance: level, eyes on the bowler
FOOT0 = dict(L=(.0, .215, 76), R=(.0, -.205, 92))      # ankle x, z and yaw when flat
TOE0 = (.365, -.232)   # where the bat toe rests: on the ground just behind the back foot, outside its toes
def bat_down(hand, toe=TOE0, n=(.20, -.40, .89)):
    """hands wanted here, toe standing on the ground there"""
    h, p = np.array(hand, float), np.array((toe[0], 0., toe[1])); t = unit(p - h); return tuple(p - t * .75), tuple(t), n
BAT0 = bat_down((.331, .72, .040), n=(.95, -.28, .13))
POLE0 = dict(L=(.80, -.08, -.55), R=(-.70, .45, -.50))  # where the elbows like to point, chest space (left, back, up)

def ball_point(side, ax, az, yaw):
    an, bl = HEAD[side + "Foot"], HEAD[side + "ToeBase"]; o = cb((ax, 0, az)); b = Matrix.Rotation(rad(-yaw), 3, "Z") @ Vector((bl.x - an.x, bl.y - an.y, 0))
    return np.array((o + b)[:2])
SHOTS = {}
def shot(name, **k): SHOTS[name] = k

# Every time below is seconds from contact. `bat`: (tag, hands, handle->toe, face). Tags: top = end of backlift,
# hit = contact, fin = end of follow-through, rel = end of the held finish. `T` gives the times of the tags.
shot("Drive_Cover", start=-.60, end=1.20, T=dict(go=-.57, top=-.205, fin=.29, rel=.62, end=1.12),
    body=dict(
        px=[(-.55, -.33, -.135), (-.45, -.11, .02), (-.08, .30, .06), (.62, 1.12, -.12)],
        pz=[(-.56, -.34, -.035), (-.47, -.10, .38), (-.05, .36, .55), (.60, 1.12, 0)],
        py=[(-.55, -.36, .87), (-.44, -.13, .72), (-.05, .28, .90), (.26, .66, .885), (.62, 1.12, .885)],
        pyaw=[(-.56, -.30, 89), (-.26, .04, 58), (-.04, .34, 44), (.62, 1.12, 84)],
        plean=[(-.45, -.10, 24), (-.03, .32, 9), (.62, 1.12, 22)],
        pside=[(-.44, -.12, 9), (-.05, .32, 4), (.62, 1.12, 0)],
        cyaw=[(-.55, -.24, 86), (-.22, .09, 57), (.00, .40, 36), (.63, 1.13, 74)],
        clean=[(-.50, -.12, 43), (-.01, .38, 15), (.62, 1.12, 38)],
        cside=[(-.46, -.12, 22), (-.02, .38, 8), (.62, 1.12, 2)]),
    L=dict(steps=[(-.47, -.16, .26, .70, 50, .085), (.66, 1.06, .0, .215, 74, .06)], heel=[(-.44, -.33, 8), (-.33, -.20, -16), (-.19, -.115, 0), (.66, .82, 22), (.86, 1.04, 0)], pivot=[]),
    R=dict(steps=[(.02, .36, .05, .09, 70, .006), (.78, 1.16, .0, -.205, 92, .03)], heel=[(-.36, -.08, 58), (-.02, .30, 62), (.72, .92, 34), (.92, 1.16, 0)], pivot=[(-.24, -.02, 80)]),
    bat=[("mid", (.32, .98, -.13), (.22, -.10, -.97), (.62, -.76, .22)),
         ("top", (.27, 1.17, -.13), (.16, .80, -.58), (.85, -.40, -.34)),
         ("", (.31, 1.09, .14), (.06, .36, -.93), (.80, -.55, -.22)),
         ("", (.41, .94, .53), (.05, -.38, -.92), (.54, -.78, .30)),
         ("hit", (.49, .87, .80), (.09, -.985, -.13), (.42, -.08, .90)),
         ("", (.52, 1.00, .96), (.24, -.80, .55), (.36, .56, .74)),
         ("", (.48, 1.26, 1.05), (.32, -.50, .80), (.24, .84, .48)),
         ("fin", (.41, 1.45, 1.02), (.28, -.50, .82), (.20, .84, .50)),
         ("rel", (.40, 1.42, 1.03), (.25, -.62, .74), (.20, .75, .62)),
         ("", (.38, 1.10, .62), (.16, -.86, .48), (.14, .48, .86))],
    poleL=[(-.10, .30, (.75, -.55, .35)), (.65, 1.05, POLE0["L"])],
    ball=dict(bounce=(.30, 3.2), out=(10, 3.0, 19)))

shot("Drive_Straight", start=-.60, end=1.20, T=dict(go=-.57, top=-.205, fin=.40, rel=.60, end=1.12),
    body=dict(
        px=[(-.55, -.33, -.135), (-.45, -.11, -.05), (-.08, .30, -.03), (.62, 1.12, -.12)],
        pz=[(-.56, -.34, -.035), (-.47, -.10, .37), (-.05, .34, .51), (.60, 1.12, 0)],
        py=[(-.55, -.36, .875), (-.42, -.10, .775), (-.05, .30, .895), (.28, .60, .885), (.62, 1.12, .885)],
        pyaw=[(-.56, -.30, 89), (-.26, .04, 56), (-.04, .34, 40), (.62, 1.12, 84)],
        plean=[(-.45, -.10, 22), (-.03, .32, 7), (.62, 1.12, 22)],
        pside=[(-.44, -.12, 9), (-.05, .32, 4), (.62, 1.12, 0)],
        cyaw=[(-.55, -.24, 86), (-.22, .09, 54), (.00, .42, 28), (.63, 1.13, 74)],
        clean=[(-.50, -.12, 41), (-.01, .40, 11), (.62, 1.12, 38)],
        cside=[(-.46, -.12, 22), (-.02, .40, 7), (.62, 1.12, 2)]),
    L=dict(steps=[(-.47, -.16, .09, .74, 36, .085), (.66, 1.06, .0, .215, 74, .06)], heel=[(-.44, -.33, 8), (-.33, -.20, -16), (-.19, -.115, 0), (.66, .82, 22), (.86, 1.04, 0)], pivot=[]),
    R=dict(steps=[(.02, .34, .02, -.02, 68, .006), (.78, 1.16, .0, -.205, 92, .03)], heel=[(-.34, -.05, 50), (-.02, .28, 66), (.72, .92, 34), (.92, 1.16, 0)], pivot=[(-.24, -.02, 80)]),
    bat=[("mid", (.31, .98, -.13), (.18, -.10, -.97), (.62, -.76, .18)),
         ("top", (.25, 1.18, -.13), (.12, .82, -.56), (.85, -.38, -.36)),
         ("", (.26, 1.13, .07), (.04, .38, -.92), (.78, -.58, -.22)),
         ("", (.30, .945, .53), (.03, -.38, -.92), (.40, -.86, .32)),
         ("hit", (.32, .87, .84), (.03, -.99, -.10), (.03, -.10, .99)),
         ("", (.32, .99, 1.09), (.03, -.80, .60), (.00, .60, .80)),
         ("", (.28, 1.21, 1.19), (.02, -.14, .99), (.00, .99, .14)),
         ("fin", (.23, 1.38, 1.11), (.00, .42, .91), (.02, .91, -.42)),
         ("rel", (.23, 1.36, 1.10), (.00, .36, .93), (.02, .93, -.36)),
         ("", (.29, 1.12, .78), (.06, -.45, .89), (.05, .89, .45))],
    poleL=[(-.10, .30, (.75, -.55, .10)), (.65, 1.05, POLE0["L"])],
    ball=dict(bounce=(.32, 3.2), out=(.6, 2.0, 24)))

shot("Drive_Lofted", start=-.60, end=1.35, T=dict(go=-.57, top=-.215, fin=.44, rel=.70, end=1.28),
    body=dict(
        px=[(-.55, -.33, -.135), (-.45, -.11, -.05), (-.08, .30, -.02), (.72, 1.28, -.12)],
        pz=[(-.56, -.34, -.055), (-.47, -.10, .30), (-.05, .32, .40), (.72, 1.28, 0)],
        py=[(-.55, -.36, .87), (-.42, -.12, .775), (-.06, .26, .965), (.26, .62, .95), (.74, 1.28, .885)],
        pyaw=[(-.56, -.30, 91), (-.27, .04, 50), (-.05, .38, 20), (.72, 1.28, 84)],
        plean=[(-.45, -.12, 20), (-.04, .30, 0), (.72, 1.28, 22)],
        pside=[(-.44, -.12, 5), (-.05, .32, -2), (.72, 1.28, 0)],
        cyaw=[(-.55, -.24, 92), (-.23, .09, 44), (.00, .44, -4), (.72, 1.29, 74)],
        clean=[(-.50, -.14, 37), (-.03, .36, -4), (.72, 1.28, 38)],
        cside=[(-.46, -.12, 13), (-.04, .36, -5), (.72, 1.28, 2)]),
    L=dict(steps=[(-.47, -.17, .07, .62, 32, .085), (.80, 1.20, .0, .215, 74, .06)], heel=[(-.44, -.33, 8), (-.33, -.21, -16), (-.20, -.125, 0), (.80, .95, 22), (1.0, 1.18, 0)], pivot=[]),
    R=dict(steps=[(.04, .38, .0, -.10, 50, .006), (.86, 1.24, .0, -.205, 92, .03)], heel=[(-.32, -.05, 44), (-.02, .30, 64), (.82, 1.0, 34), (1.0, 1.24, 0)], pivot=[(-.24, -.02, 74)]),
    bat=[("mid", (.31, 1.01, -.16), (.18, .02, -.98), (.68, -.72, .11)),
         ("top", (.23, 1.29, -.17), (.05, .96, -.28), (.90, -.16, -.40)),
         ("", (.26, 1.22, .02), (.04, .58, -.81), (.82, -.48, -.30)),
         ("", (.30, 1.01, .38), (.05, -.30, -.95), (.46, -.84, .30)),
         ("hit", (.32, .93, .76), (.03, -.985, .15), (.02, .15, .985)),
         ("", (.30, 1.09, .96), (.00, -.40, .92), (.00, .92, .40)),
         ("", (.18, 1.45, 1.00), (-.06, .72, .69), (-.05, .69, -.72)),
         ("", (.03, 1.63, .75), (-.20, .96, -.20), (-.12, -.22, -.97)),
         ("fin", (-.05, 1.66, .60), (-.36, .36, -.86), (-.14, -.93, -.33)),
         ("rel", (-.05, 1.64, .61), (-.36, .42, -.83), (-.14, -.90, -.40)),
         ("", (.10, 1.53, .72), (-.14, .95, .28), (-.05, .28, -.95)),
         ("", (.26, 1.16, .62), (.05, -.20, .98), (.04, .98, .20))],
    poleL=[(-.08, .22, (.80, -.55, .15)), (.75, 1.1, POLE0["L"])],
    ball=dict(bounce=(.30, 3.2), out=(-1.0, 15, 21)))

shot("Pull", start=-.60, end=1.25, T=dict(go=-.57, top=-.205, fin=.38, rel=.62, end=1.18),
    body=dict(
        px=[(-.55, -.20, -.10), (-.16, .26, -.09), (.62, 1.18, -.12)],
        pz=[(-.54, -.18, -.25), (-.16, .20, -.17), (.60, 1.18, 0)],
        py=[(-.54, -.24, .865), (-.18, .16, .925), (.62, 1.18, .885)],
        pyaw=[(-.54, -.26, 86), (-.30, .00, 26), (-.04, .34, -4), (.62, 1.18, 84)],
        plean=[(-.50, -.14, 15), (-.10, .28, 5), (.62, 1.18, 22)],
        pside=[(-.50, -.16, -3), (-.05, .30, 1), (.62, 1.18, 0)],
        cyaw=[(-.52, -.22, 92), (-.25, .05, 24), (.00, .42, -36), (.62, 1.19, 74)],
        clean=[(-.50, -.14, 24), (-.10, .34, 7), (.62, 1.18, 38)],
        cside=[(-.50, -.12, -4), (-.02, .36, 2), (.62, 1.18, 2)]),
    L=dict(steps=[(-.36, -.13, -.17, .10, 30, .05), (.68, 1.02, .0, .215, 74, .05)], heel=[(-.40, -.28, 18), (-.24, -.09, 0), (.66, .80, 20), (.84, 1.02, 0)], pivot=[(.02, .32, 14)]),
    R=dict(steps=[(-.53, -.29, .06, -.47, 84, .05), (.76, 1.14, .0, -.205, 92, .04)], heel=[(-.52, -.42, 10), (-.40, -.28, 0), (-.20, .08, 30), (.02, .34, 48), (.74, .92, 25), (.94, 1.14, 0)], pivot=[(-.24, .06, 52), (.02, .36, 26)]),
    bat=[("mid", (.31, 1.02, -.28), (.20, .02, -.98), (.72, -.68, .13)),
         ("top", (.24, 1.33, -.32), (.14, .94, -.31), (.90, -.22, -.30)),
         ("", (.37, 1.34, -.20), (.42, .66, -.62), (.84, -.18, .42)),
         ("", (.49, 1.265, .08), (.86, .10, -.50), (.50, -.06, .86)),
         ("hit", (.41, 1.21, .24), (.84, -.10, .53), (-.50, -.07, .86)),
         ("", (.22, 1.22, .35), (.30, .02, .95), (-.94, -.03, .32)),
         ("", (-.12, 1.35, .28), (-.72, .32, .62), (-.60, -.02, -.80)),
         ("fin", (-.26, 1.49, .10), (-.72, .66, -.22), (.10, -.24, -.96)),
         ("rel", (-.25, 1.47, .11), (-.72, .67, -.16), (.06, -.20, -.97)),
         ("", (.02, 1.30, .30), (-.40, .30, .86), (-.70, .60, -.45)),
         ("", (.28, 1.02, .28), (.10, -.55, .82), (-.10, .82, .56))],
    ball=dict(bounce=(1.02, 7.0), out=(-19, 2.0, 7)))

shot("Flick", start=-.60, end=1.20, T=dict(go=-.57, top=-.200, fin=.38, rel=.60, end=1.12),
    body=dict(
        px=[(-.55, -.33, -.135), (-.45, -.11, -.10), (-.08, .30, -.09), (.62, 1.12, -.12)],
        pz=[(-.56, -.34, -.03), (-.47, -.10, .25), (-.05, .32, .33), (.60, 1.12, 0)],
        py=[(-.55, -.36, .88), (-.42, -.10, .815), (-.05, .30, .885), (.62, 1.12, .885)],
        pyaw=[(-.56, -.30, 88), (-.26, .04, 52), (-.05, .34, 26), (.62, 1.12, 84)],
        plean=[(-.45, -.10, 26), (-.05, .34, 16), (.62, 1.12, 22)],
        pside=[(-.44, -.12, 7), (-.05, .32, 5), (.62, 1.12, 0)],
        cyaw=[(-.55, -.24, 84), (-.22, .08, 46), (-.01, .40, 6), (.63, 1.13, 74)],
        clean=[(-.50, -.10, 44), (.00, .40, 24), (.62, 1.12, 38)],
        cside=[(-.46, -.12, 16), (-.02, .38, 9), (.62, 1.12, 2)]),
    L=dict(steps=[(-.45, -.17, .01, .54, 34, .075), (.66, 1.04, .0, .215, 74, .055)], heel=[(-.42, -.32, 8), (-.32, -.20, -12), (-.19, -.12, 0), (.66, .82, 22), (.86, 1.02, 0)], pivot=[]),
    R=dict(steps=[(.06, .36, .02, -.10, 58, .006), (.78, 1.16, .0, -.205, 92, .03)], heel=[(-.32, -.04, 40), (.00, .28, 60), (.72, .92, 30), (.92, 1.16, 0)], pivot=[(-.22, .00, 76)]),
    bat=[("mid", (.31, .98, -.13), (.20, -.08, -.97), (.62, -.76, .18)),
         ("top", (.25, 1.15, -.13), (.14, .80, -.58), (.85, -.40, -.34)),
         ("", (.26, 1.10, .04), (.08, .38, -.92), (.78, -.58, -.18)),
         ("", (.27, .96, .34), (.12, -.38, -.91), (.30, -.86, .40)),
         ("hit", (.25, .89, .67), (.10, -.99, -.02), (-.42, -.06, .90)),
         ("", (.17, .98, .86), (-.22, -.72, .66), (-.68, .60, .42)),
         ("", (.05, 1.15, .88), (-.60, .08, .79), (-.55, .68, -.48)),
         ("fin", (-.02, 1.30, .77), (-.60, .68, .42), (-.30, .28, -.91)),
         ("rel", (-.02, 1.29, .77), (-.60, .66, .45), (-.32, .30, -.90)),
         ("", (.14, 1.13, .60), (-.24, .00, .97), (-.32, .94, -.08)),
         ("", (.29, .96, .32), (.02, -.72, .69), (.0, .69, .72))],
    ball=dict(bounce=(.32, 3.0), out=(-15, 1.6, 13)))

# ------------------------------------------------------------------ bat path and timing
def quat_list(keys):
    out = []
    for t, n in keys:
        t = cb(t).normalized(); n = cb(n); n = (n - t * n.dot(t)).normalized(); q = cols(t, n, t.cross(n)).to_quaternion()
        if out and q.dot(Quaternion(out[-1])) < 0: q.negate()
        out.append(tuple(q))
    return out
def qmat(q):
    q = q / np.linalg.norm(q, axis=1, keepdims=True); w, x, y, z = q.T
    return np.stack((np.stack((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)), -1), np.stack((2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)), -1), np.stack((2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)), -1)), -2)
def bat_motion(sh, T, solved=None):
    """solved: (hands, bat rotation) per frame from a first pass; the same path is then only re-timed"""
    keys = [("s",) + BAT0] + list(sh["bat"]) + [("end",) + BAT0]; tag = {k[0]: i for i, k in enumerate(keys) if k[0]}
    H = np.array([cb(k[1]) for k in keys]); Q = np.array(quat_list([k[2:] for k in keys])); R = qmat(Q); S = H + R[:, :, 0] * BAT_SWEET
    d = np.linalg.norm(np.diff(S, axis=0), axis=1) + .5 * np.linalg.norm(np.diff(H, axis=0), axis=1); u = np.concatenate(([0], np.cumsum(np.maximum(d, .04))))
    fH, fQ = spline(u, H), spline(u, Q)
    if solved is not None:
        Q = np.array([tuple(Matrix(m).to_quaternion()) for m in solved[1].tolist()])
        for i in range(1, len(Q)):
            if Q[i] @ Q[i - 1] < 0: Q[i] = -Q[i]
        fr = np.arange(len(T), dtype=float); fH, fQ = spline(fr, solved[0]), spline(fr, Q); u = np.interp([0] + [sh["T"][k] for k in ("top", "fin", "rel")], T, fr); i0 = float(np.interp(0, T, fr))
        tag = dict(top=1, fin=2, rel=3, hit=4, last=5); u = np.concatenate((u, [i0, fr[-1]]))
    g = np.linspace(0, u[-1], 6000); gR = qmat(fQ(g)); gS = fH(g) + gR[:, :, 0] * BAT_SWEET
    s = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(gS, axis=0), axis=1)))); at = lambda name: float(np.interp(u[tag[name]], g, s))
    X = sh["T"]; nodes = [(X["go"], 0), (X["top"], at("top")), (0., at("hit")), (X["fin"], at("fin")), (X["rel"], at("rel")), (X["end"], s[-1])]
    V0, VE = .9, .16      # the loop at the top never quite stops; the finish keeps settling
    sig = lambda x: np.sin(np.pi * x / 2) ** 2
    tt, pos = [], []; N = 400; x = np.linspace(0, 1, N); vp = None
    for i, ((ta, sa_), (tb, sb)) in enumerate(zip(nodes, nodes[1:])):
        D, A = tb - ta, sb - sa_
        if i == 1: m = np.trapezoid(sig(x), x); vp = V0 + (A / D - V0) / m; v = V0 + (vp - V0) * sig(x)
        elif i == 2:
            lo, hi = .1, 12
            for _ in range(50):
                p = (lo + hi) / 2; v = VE + (vp - VE) * (1 - sig(x)) ** p
                if np.trapezoid(v, x) * D > A: lo = p
                else: hi = p
            shape = p
        else:
            va, vb = ((0, V0), None, None, (VE, VE), (VE, 0))[i]; base = va + (vb - va) * sig(x); b = np.sin(np.pi * x) ** 2; v = base + b * (A / D - np.trapezoid(base, x)) / np.trapezoid(b, x)
        c = np.concatenate(([0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(x)))) * D; c *= A / c[-1]
        tt += list(ta + x[:-1] * D); pos += list(sa_ + c[:-1])
    tt.append(nodes[-1][0]); pos.append(nodes[-1][1])
    uu = np.interp(np.interp(T, tt, pos), s, g)
    return fH(uu), qmat(fQ(uu)), dict(peak=vp, p=shape, arc=(nodes[2][1] - nodes[1][1], nodes[3][1] - nodes[2][1]))

# ------------------------------------------------------------------ feet
def feet_motion(side, sp, T):
    k = side[0]; x0, z0, yaw0 = FOOT0[k]; b = ball_point(side, x0, z0, yaw0); n = len(T)
    P = np.tile(b, (n, 1)); lift = np.zeros(n); moving = np.zeros(n, bool); drag = np.zeros(n, bool); prev = b; ym = []
    for a, e, x, z, yaw, h in sp["steps"]:
        tgt = ball_point(side, x, z, yaw); m = mj((T - a) / (e - a)); P = P + (tgt - prev) * m[:, None]; prev = tgt
        q = np.clip((T - a) / (e - a), 0, 1); lift += h * 64 * (q * (1 - q)) ** 3; on = (T > a) & (T < e); moving |= on
        if h < .02: drag |= on
        ym.append((a, e, yaw))
    yaw = track(T, yaw0, sorted(ym + sp["pivot"])); heel = track(T, 0, sp["heel"])
    an, bl = NH[side + "Foot"], NH[side + "ToeBase"]; B = Rz(np.radians(-yaw)); up, dn = np.maximum(heel, 0), np.minimum(heel, 0)
    bp = np.concatenate((P, np.full((n, 1), bl[2])), 1)
    Rf = B @ Rx(np.radians(up)); toe = B @ Rx(np.radians(np.maximum(0, up - 55)))
    ank = bp + mv(Rf, np.tile(an - bl, (n, 1)))
    Rh = B @ Rx(np.radians(dn)); hl = np.array((an[0], an[1] + .05, 0)); hp = bp + mv(B, np.tile(hl - bl, (n, 1)))    # heel strike rolls about the heel
    w = (heel < 0)[:, None]; ank = np.where(w, hp + mv(Rh, np.tile(an - hl, (n, 1))), ank); Rf = np.where(w[..., None], Rh, Rf); toe = np.where(w[..., None], Rh, toe)
    ank = ank + np.stack((0 * lift, 0 * lift, lift), 1)
    return dict(ank=ank, Rf=Rf, toe=toe, yaw=yaw, moving=moving, drag=drag, heel=heel)

# ------------------------------------------------------------------ ball
def ball_path(sh, hit, T):
    """cricket space; the bowler lets go at z = 17.5; T in seconds from contact"""
    by, bz = sh["ball"]["bounce"]; hit = np.asarray(hit); vz = -27.; tb = (bz) / vz; z0 = hit[2] - vz * 0
    p = np.zeros((len(T), 3)); tb = -bz / 27.; tr = -(17.5 - hit[2]) / 27.; zb = hit[2] + bz; g = 9.8; r = .036
    for i, t in enumerate(T):
        if t >= 0:
            v = np.array(sh["ball"]["out"], float); s = min(t, 3.); q = hit + v * s; y = hit[1] + v[1] * s - .5 * g * s * s
            if y < r: y = r + abs(math.sin(s * 9)) * .12 * math.exp(-s * 3)
            p[i] = (q[0], y, q[2])
        elif t >= tb:
            k = (t - tb) / -tb; vy = (hit[1] - r + .5 * g * tb * tb) / -tb; dt = t - tb; p[i] = (hit[0] + .10 * (1 - k), r + vy * dt - .5 * g * dt * dt, hit[2] - 27 * t)
        else:
            t1 = max(t, tr); D = tb - tr; dt = t1 - tr; h0 = 2.05; vy = (r - h0 + .5 * g * D * D) / D; w = dt / D
            p[i] = (hit[0] + .10 - .55 * (1 - w), h0 + vy * dt - .5 * g * dt * dt, hit[2] - 27 * t1)
    return p

# ------------------------------------------------------------------ arms: every frame solved together
NV = 18     # bat shift 3, bat turn 3, left: pole 3, collar 2, roll 1, slant 1; right: pole 3, collar 2
BATPTS = np.array([-.12, .16, .24, .32, .40, .48, .56, .64, .74])
def solve_arms(H0, B0, C, S2, caps, w, x0=None, ends=None, iters=60, pole=None, pin=(1, 1)):
    F = len(H0); off = {s: NH[s + "Shoulder"] - NH["Spine2"] for s in SIDES}; arm_off = {s: NH[s + "Arm"] - NH[s + "Shoulder"] for s in SIDES}
    lim = {s: LEN[s + "U"] + LEN[s + "F"] for s in SIDES}
    def forward(x):
        o = {}; H = H0 + x[:, :3]; B = rotvec(x[:, 3:6]) @ B0; t, n = B[..., 0], B[..., 1]; o.update(H=H, B=B, t=t, n=n)
        for sd, i in (("Left", 6), ("Right", 13)):
            L = sd == "Left"; sc = x[:, i + 3:i + 5]; Rs = C @ rotvec(np.stack((0 * sc[:, 0], sc[:, 0], sc[:, 1]), 1))
            c0 = S2 + mv(C, np.tile(off[sd], (F, 1))); a = c0 + mv(Rs, np.tile(arm_off[sd], (F, 1)))
            be = x[:, 11] if L else np.full(F, GRIP_BETA); al = GRIP_ALPHA + (x[:, 12] if L else np.zeros(F))
            p = mv(rotvec(t * be[:, None]), n); p = -p if L else p; q = np.cross(t, p) if L else np.cross(p, t)
            f = t * np.sin(al)[:, None] + q * np.cos(al)[:, None]; uu = t * np.cos(al)[:, None] - q * np.sin(al)[:, None]
            Rh = ncols(f, uu, p) @ HB[sd].T; c = H + t * (HAND_GAP * (-1 if L else 1)) - f * GRIP_F - p * GRIP_P
            l1, l2 = LEN[sd + "U"], LEN[sd + "F"]; d = c - a; Lr = np.linalg.norm(d, axis=1); Lc = np.clip(Lr, .16, (l1 + l2) * .998); ud = d / Lr[:, None]
            po = mv(C, x[:, i:i + 3]); pp = unit(po - ud * dot(po, ud)[:, None]); ex = (l1 * l1 - l2 * l2 + Lc * Lc) / (2 * Lc); h = np.sqrt(np.maximum(1e-8, l1 * l1 - ex * ex))
            el = a + ud * ex[:, None] + pp * h[:, None]; hg = -np.cross(ud, pp)
            RU = frame_np(el - a, hg) @ UB[sd].T; RF = frame_np(c - el, hg) @ FB[sd].T
            sw, tw = swing_twist(mT(RF) @ Rh, DIR[sd + "F"]); us, ut = swing_twist(mT(Rs) @ RU, DIR[sd + "U"])
            o[sd] = dict(a=a, c0=c0, c=c, el=el, Rs=Rs, RU=RU, RF=RF, hg=unit(hg), Rh=Rh, sw=sw, tw=tw, us=us, ut=ut, reach=Lr / lim[sd], perp=np.linalg.norm(po - ud * dot(po, ud)[:, None], axis=1), be=be, al=al)
        return o
    pl = {s: np.broadcast_to(np.asarray(pole[s], float), (F, 3)) for s in SIDES}
    hinge = lambda v: np.maximum(0, v)
    def resid(x):
        o = forward(x); r = []; add = r.append; t, H = o["t"], o["H"]
        add(x[:, :3] * w["H"][:, None]); rv = x[:, 3:6]; roll = dot(rv, B0[..., 0]); add((rv - B0[..., 0] * roll[:, None]) * w["dir"][:, None]); add(roll[:, None] * w["roll"][:, None])
        P = H[:, None] + t[:, None] * BATPTS[None, :, None]; cl = []
        for a, b, rad_, kind in caps:
            d = b - a; k = np.clip(np.einsum("fpi,fi->fp", P - a[:, None], d) / np.maximum(dot(d, d), 1e-9)[:, None], 0, 1); cl.append(np.linalg.norm(P - a[:, None] - d[:, None] * k[..., None], axis=2) - rad_ - .032)
        cl = np.stack(cl, 1); o["clear"] = cl; add(hinge(.022 - cl.reshape(F, -1)) * 90)
        for sd, i in (("Left", 6), ("Right", 13)):
            q = o[sd]; L = sd == "Left"
            add(np.stack((q["sw"] * .55, hinge(np.degrees(q["sw"]) - 50) / 3.2, hinge(np.abs(np.degrees(q["tw"])) - 55) / 9, hinge(np.abs(np.degrees(q["ut"])) - 50) / 14, q["ut"] * .35, hinge(np.degrees(q["us"]) - 105) / 12,
                          hinge(q["reach"] - w.get("reach", .965)) * 260, hinge(.42 - q["reach"]) * 20, hinge(.70 - q["perp"]) * 9), 1))
            add((hinge(mv(mT(C), q["el"] - S2)[:, 2] + .04) * w.get("tuck", 0 * x[:, 0]) * (0 if L else 1))[:, None])
            add((x[:, i:i + 3] - pl[sd]) * (.9 if L else 1.5)); add(x[:, i + 3:i + 5] * 1.6); add(hinge(np.abs(x[:, i + 3:i + 5]) - .35) * 14)
            if L: add(np.stack(((x[:, 11] - w.get("turn", -.14)) * .7, hinge(np.abs(x[:, 11]) - 2.) * 10, x[:, 12] * 400, 0 * x[:, 12]), 1))
            for nm, r0 in (("el", .055), ("c", .055), ("m", .05)):       # elbow, wrist and forearm outside the rib cage
                pt = (q["el"] + q["c"]) / 2 if nm == "m" else q[nm]; lo = mv(mT(C), pt - S2); lo = lo - np.array((0, -.005, .02)); e = np.sqrt((lo[:, 0] / (.165 + r0)) ** 2 + (lo[:, 1] / (.115 + r0)) ** 2 + (lo[:, 2] / .28) ** 4)
                add((hinge(1.04 - e) * 9)[:, None])
        return np.concatenate(r, 1), o
    x = np.zeros((F, NV)) if x0 is None else x0.copy()
    if x0 is None: x[:, 6:9], x[:, 13:16] = pl["Left"], pl["Right"]
    sm = np.array([1 / .0016] * 3 + [1 / .014] * 3 + [1 / .022] * 3 + [1 / .012] * 2 + [1 / .016] * 2 + [1 / .022] * 3 + [1 / .012] * 2) * .55
    D = np.zeros((F, F)); 
    for i in range(1, F - 1): D[i, i - 1:i + 2] = (1, -2, 1)
    DD = D.T @ D; E = np.zeros(F)
    if ends is not None: E[0], E[-1] = pin; E[1], E[-2] = .3 * pin[0], .3 * pin[1]
    N = F * NV; K = np.zeros((N, N)); idx = np.arange(F)
    for v in range(NV): K[np.ix_(idx * NV + v, idx * NV + v)] += DD * sm[v] ** 2 + np.diag(E * 1e4)
    def feats(o):      # what must accelerate gently: elbows, arm planes, forearm twist
        return np.concatenate([np.concatenate((o[q]["el"] / .012, o[q]["hg"] / .045, np.sin(o[q]["tw"])[:, None] / .06, np.cos(o[q]["tw"])[:, None] / .06), 1) for q in SIDES], 1)
    def total(x, r, ft): e = ((D @ ft) ** 2).sum() + (0 if ends is None else (E[:, None] * 1e4 * (x - ends) ** 2).sum()); return (r ** 2).sum() + ((D @ x * sm) ** 2).sum() + e
    lam, calm = 1e-2, 0; r, o = resid(x); ft = feats(o); c = total(x, r, ft)
    for it in range(iters):
        J = np.zeros((F, r.shape[1], NV)); JF = np.zeros((F, ft.shape[1], NV)); h = 1e-5
        for v in range(NV): y = x.copy(); y[:, v] += h; ry, oy = resid(y); J[:, :, v] = (ry - r) / h; JF[:, :, v] = (feats(oy) - ft) / h
        A = K.copy(); g = np.einsum("frv,fr->fv", J, r); JJ = np.einsum("fra,frb->fab", J, J)
        g += (DD @ x) * sm ** 2 + (0 if ends is None else E[:, None] * 1e4 * (x - ends))
        g += np.einsum("frv,fr->fv", JF, DD @ ft)
        for f in range(F):
            for q in range(max(0, f - 2), min(F, f + 3)): A[f * NV:f * NV + NV, q * NV:q * NV + NV] += DD[f, q] * (JF[f].T @ JF[q])
        for f in range(F): A[f * NV:f * NV + NV, f * NV:f * NV + NV] += JJ[f]
        ok = False
        for _ in range(6):
            dx = np.linalg.solve(A + np.eye(N) * lam * 10, -g.ravel()).reshape(F, NV); dx *= min(1, .6 / np.abs(dx).max()); y = x + dx; r2, o2 = resid(y); ft2 = feats(o2); c2 = total(y, r2, ft2)
            if c2 < c: ok = True; break
            lam *= 5
        if not ok: break
        calm = calm + 1 if (c - c2) < 1e-4 * c else 0; x, r, o, c, ft = y, r2, o2, c2, ft2; lam = max(lam / 4, 1e-6)
        if calm > 2: break
    o["cost"], o["it"] = c, it
    return x, o

# ------------------------------------------------------------------ one clip
def legs(R, Q, feet):
    out = {}
    for sd in SIDES:
        ft = feet[sd]; hip = Q["Hips"] + mv(R["Hips"], np.tile(NH[sd + "UpLeg"] - NH["Hips"], (len(Q["Hips"]), 1))); d = ft["ank"] - hip
        l1, l2 = LEN[sd + "T"], LEN[sd + "S"]; L = np.linalg.norm(d, axis=1); Lc = np.minimum(L, (l1 + l2) * .9985); ud = d / L[:, None]
        y = np.radians(ft["yaw"]); fwd = ncb(np.stack((np.sin(y), 0 * y, np.cos(y)), 1)); pf = mv(R["Hips"], np.tile((0., -1, 0), (len(d), 1))); pf[:, 2] = 0
        pole = fwd * .7 + unit(pf) * .3; pole = unit(pole - ud * dot(pole, ud)[:, None]); x = (l1 * l1 - l2 * l2 + Lc * Lc) / (2 * Lc); h = np.sqrt(np.maximum(1e-8, l1 * l1 - x * x))
        kn = hip + ud * x[:, None] + pole * h[:, None]; hg = -np.cross(ud, pole); X = np.array((1., 0, 0))
        R[sd + "UpLeg"] = frame_np(kn - hip, hg) @ frame_np(DIR[sd + "T"], X).T; R[sd + "Leg"] = frame_np(ft["ank"] - kn, hg) @ frame_np(DIR[sd + "S"], X).T
        R[sd + "Foot"], R[sd + "ToeBase"] = ft["Rf"], ft["toe"]; Q[sd + "UpLeg"], Q[sd + "Leg"], Q[sd + "Foot"] = hip, kn, ft["ank"]; out[sd] = L / (l1 + l2)
    return out
def body_motion(sh, T, feet):
    home = lambda k, m: m if not m or sh.get("stay") else m[:-1] + [m[-1][:2] + (STANCE[k],)]; b = {k: track(T, v, home(k, sh["body"].get(k, []))) for k, v in STANCE.items()}; n = len(T)
    if "add" in sh:
        for k, v in sh["add"].items(): b[k] = b[k] + v
    elif n > 1:
        e = mj((T - T[0]) / .3) * mj((T[-1] - T) / .3) * (1 - .8 * np.exp(-.5 * (T / .12) ** 2))
        for i, (k, a) in enumerate(dict(px=.004, py=.005, pz=.006, pyaw=.7, plean=.5, cyaw=1.0, clean=1.1, cside=.6).items()): b[k] = b[k] + a * e * (np.sin(2 * np.pi * (1.15 * T + i * .37)) + .5 * np.sin(2 * np.pi * (2.3 * T + i * .61)))
    hip = ncb(np.stack((b["px"], b["py"], b["pz"]), 1)); Rh = body_rot(b["pyaw"], b["plean"], b["pside"]); drop = np.zeros(n)
    C = body_rot(b["cyaw"], b["clean"], b["cside"]); trunk = 0
    for a, c, M in (("Hips", "Spine", Rh), ("Spine", "Spine1", mixr(Rh, C, .28)), ("Spine1", "Spine2", mixr(Rh, C, .64)), ("Spine2", "Head", C)): trunk = trunk + mv(M, np.tile(NH[c] - NH[a], (n, 1)))
    if n > 1 and "add" not in sh:      # the body turns round a still head: from mid-downswing to just after contact the hips give way to the turning chest
        h = hip + trunk; k = (mj((T + .34) / .24) * (1 - mj((T - .02) / .30)))[:, None]; ref = np.stack([np.interp(-.07, T, h[:, i]) for i in range(3)])
        hip = hip + .72 * k * (ref - h) * np.array((1, 1, .5))
    for _ in range(3):      # sink the pelvis, smoothly, where a leg would be over-stretched
        need = np.zeros(n)
        for sd in SIDES:
            j = hip + mv(Rh, np.tile(NH[sd + "UpLeg"] - NH["Hips"], (n, 1))) - np.stack((0 * drop, 0 * drop, drop), 1); v = feet[sd]["ank"] - j; mx = (LEN[sd + "T"] + LEN[sd + "S"]) * .982
            hz = np.hypot(v[:, 0], v[:, 1]); need = np.maximum(need, -v[:, 2] - np.sqrt(np.maximum(.01, mx * mx - hz * hz)))
        if need.max() < 1e-3: break
        k = 5; m = np.array([need[max(0, i - k):i + k + 1].max() for i in range(n)]); drop = drop + gauss(m, 3.) 
    hip[:, 2] -= drop
    C = body_rot(b["cyaw"], b["clean"], b["cside"]); R = {"Hips": Rh, "Spine": mixr(Rh, C, .28), "Spine1": mixr(Rh, C, .64), "Spine2": C}; Q = {"Hips": hip}
    for a, c in (("Hips", "Spine"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Spine2", "Neck")): Q[c] = Q[a] + mv(R[a], np.tile(NH[c] - NH[a], (n, 1)))
    return R, Q, b, drop.max()
def head_motion(R, Q, b, T, ball):
    n = len(T); C = R["Spine2"]; eye = Q["Neck"] + mv(C, np.tile(NH["Head"] - NH["Neck"], (n, 1))) + np.array((0, 0, .09)); d = nbc(ncb(ball) - eye)
    yaw = np.degrees(np.arctan2(d[:, 0], d[:, 2])); pit = np.degrees(np.arctan2(-d[:, 1], np.hypot(d[:, 0], d[:, 2])))
    late = np.clip(np.interp(T, [0, .07, .30], [0, .07, .16]), 0, 1); yaw, pit = np.interp(T - late, T, yaw), np.interp(T - late, T, pit)        # stay on the contact point, then follow the ball
    pit = 44 * np.tanh(pit / 44) - 3; yaw = b["cyaw"] + 74 * np.tanh((yaw - b["cyaw"]) / 74); s0 = mj((T - T[0]) / .25) * (1 - mj((T - T[-1] + .5) / .45))
    hy, hp = HEAD0; yaw, pit = hy + (gauss(yaw, 5.) - hy) * s0, hp + (gauss(pit, 5.) - hp) * s0; tilt = .30 * b["cside"] * s0
    R["Head"] = body_rot(yaw, pit, tilt); R["Neck"] = mixr(C, R["Head"], .45); Q["Head"] = Q["Neck"] + mv(R["Neck"], np.tile(NH["Head"] - NH["Neck"], (n, 1)))
def pad_capsule(s):      # offset from the shin bone and radius of a round post that covers the pad
    k, a = NH[s + "Leg"], NH[s + "Foot"]; v = np.array([tuple(q.co) for q in pads.data.vertices]); v = v[(v[:, 0] * k[0] > 0) & (abs(v[:, 2] - .32) < .06)]; c = k + (a - k) * ((k[2] - v[:, 2:]) / (k[2] - a[2])); d = (v - c)[:, :2]
    rr = float(np.ptp(d[:, 0])) / 2 + .004; return np.array(((d[:, 0].max() + d[:, 0].min()) / 2, d[:, 1].min() + rr, 0)), rr
PAD_CAP = {s: pad_capsule(s) for s in SIDES}; print("PAD_CAP", {k: (v[0].round(3), round(v[1], 3)) for k, v in PAD_CAP.items()})
def capsules(R, Q):
    n = len(Q["Hips"]); hd = Q["Head"] + mv(R["Head"], np.tile((0, -.03, .10), (n, 1))); out = [(Q["Hips"], Q["Spine2"], .135, "torso"), (Q["Spine2"], Q["Neck"], .145, "chest"), (hd, hd + mv(R["Head"], np.tile((0, 0, .04), (n, 1))), .150, "helmet")]
    for s in SIDES: o = mv(R[s + "Leg"], np.tile(PAD_CAP[s][0], (n, 1))); out += [(Q[s + "UpLeg"] * .8 + Q[s + "Leg"] * .2, Q[s + "Leg"], .088, s + "Thigh"), (Q[s + "Leg"] + o, Q[s + "Foot"] + o, PAD_CAP[s][1], s + "Pad")]
    return out
SOLVED = []
def solve(name):
    sh = SHOTS[name]; T = np.arange(round(sh["start"] * FPS), round(sh["end"] * FPS) + 1) / FPS; n = len(T)
    H, B, info = bat_motion(sh, T); feet = {s: feet_motion(s, sh[s[0]], T) for s in SIDES}; R, Q, b, drop = body_motion(sh, T, feet); reach = legs(R, Q, feet)
    ic = int(round(-sh["start"] * FPS)); hit = nbc(H[ic] + B[ic, :, 0] * BAT_SWEET + B[ic, :, 1] * (.015 + .036)); ball = ball_path(sh, hit, T); head_motion(R, Q, b, T, ball); caps = capsules(R, Q)
    pole = {s: np.stack([track(T, POLE0[s[0]][i], [(a, e, g[i]) for a, e, g in sh.get("pole" + s[0], [])]) for i in range(3)], 1) for s in SIDES}
    G = lambda s, c=0.: np.exp(-.5 * ((T - c) / s) ** 2); fin = sh["T"]["fin"] + .1
    w = dict(H=16 + 160 * G(.035) + 6 * G(.15, fin), dir=2.6 + 30 * G(.035) + 1.5 * G(.15, fin), roll=1.0 + 16 * G(.03), tuck=22 * (1 - mj((T - .02) / .15)))
    # the stance is solved once and every clip starts and ends on it
    e = STANCE_X; best = None      # several first guesses for the elbows; keep the cheapest solution
    for ot, ox in SOLVED:      # arm poses of shots already solved are good first guesses too
        x0 = np.stack([np.interp(T, ot, ox[:, i]) for i in range(NV)], 1); x0[:, :6] = 0; got = solve_arms(H, B, R["Spine2"], Q["Spine2"], caps, w, x0=x0, ends=e, pole=pole, iters=40)
        if best is None or got[1]["cost"] < best[1]["cost"]: best = got
    for L0, R0 in ((None, None), ((.7, -.5, -.3), (-.35, .25, -.95)), ((.8, -.3, .3), (-.35, .25, -.95)), ((.8, .1, -.6), (-.6, -.2, -.8))):
        x0 = np.zeros((n, NV)); env = (mj((T - T[0]) / .3) * mj((T[-1] - T) / .4))[:, None]
        for i, sd, g in ((6, "Left", L0), (13, "Right", R0)): x0[:, i:i + 3] = pole[sd] if g is None else e[i:i + 3] + (np.array(g) - e[i:i + 3]) * env
        got = solve_arms(H, B, R["Spine2"], Q["Spine2"], caps, w, x0=x0, ends=e, pole=pole, iters=40)
        if best is None or got[1]["cost"] < best[1]["cost"]: best = got
    x, o = best; info["cost"] = o["cost"]
    for _ in range(2):
        H, B, i2 = bat_motion(sh, T, (o["H"], o["B"])); info["peak"] = i2["peak"]; x[:, :6] = 0; e = e.copy(); e[:6] = 0
        hold = dict(w, H=w["H"] * 1.5, dir=w["dir"] * 2, roll=w["roll"] * 2); x, o = solve_arms(H, B, R["Spine2"], Q["Spine2"], caps, hold, x0=x, ends=e, pole=pole, iters=30)
    dress(R, Q, o)
    return dict(hit=hit, name=name, T=T, R=R, Q=Q, o=o, x=x, feet=feet, ball=ball, ic=ic, info=info, b=b, drop=drop, reach=reach, caps=caps, sh=sh)
def dress(R, Q, o):
    for sd in SIDES:
        q = o[sd]; R[sd + "Shoulder"], R[sd + "Arm"], R[sd + "Hand"] = q["Rs"], q["RU"], q["Rh"]; Q[sd + "Shoulder"], Q[sd + "Arm"], Q[sd + "ForeArm"], Q[sd + "Hand"] = q["c0"], q["a"], q["el"], q["c"]
        R[sd + "ForeArm"] = q["RF"] @ rotvec(DIR[sd + "F"][None] * (q["tw"] * .55)[:, None]); fingers(R, sd, q["Rh"], q["al"])
def fingers(R, sd, Rh, al):
    f, u, p = (np.array(v) for v in HR[sd]); sgn, curl = CURL[sd]; ax = unit(u[None] * np.cos(al)[:, None] + f[None] * np.sin(al)[:, None])
    for fin, angs in curl.items():
        for j, a in enumerate(angs): R[f"{sd}Hand{fin}{j + 1}"] = Rh @ rotvec(ax * (sgn * math.radians(a)))
    for j in (1, 2, 3): R[f"{sd}HandThumb{j}"] = Rh @ THUMB[sd][j - 1]
TOE_PTS = np.array([(x, d, z) for x, d, zz in ((.040, BAT_TOE, (.006, .010, -.006)), (.050, BAT_TOE - .012, (.010, .014, -.012))) for x in (-x, x) for z in zz])
def toe_low(H, B): t, n = B[..., 0], B[..., 1]; w = np.cross(n, t); return (H[:, None] + w[:, None] * TOE_PTS[None, :, :1] + t[:, None] * TOE_PTS[None, :, 1:2] + n[:, None] * TOE_PTS[None, :, 2:])[..., 2].min(1)
def thumb_pose(sd):
    """turn the three thumb bones until the thumb lies round the handle: pads touch it, the tip meets the index finger"""
    f, u, p = (np.array(v) for v in HR[sd]); w0 = NH[sd + "Hand"]; g = w0 + f * GRIP_F + p * GRIP_P; ax = u * math.cos(GRIP_ALPHA) + f * math.sin(GRIP_ALPHA); J = [NH[f"{sd}HandThumb{j}"] for j in (1, 2, 3, 4)]; rng = np.random.default_rng(3)
    sgn, curl = CURL[sd]; q = [NH[f"{sd}HandIndex{j}"] for j in (1, 2, 3, 4)]; ix = q[0]
    for j, a in enumerate(curl["Index"]): ix = ix + rotvec(ax[None] * (sgn * math.radians(a)))[0] @ (q[j + 1] - q[j])
    far = lambda P: np.linalg.norm((P - g) - ((P - g) @ ax)[:, None] * ax, axis=1)
    def run(v):      # v: first bone's turn (3), then bend of the other two about the handle and a swing
        A = rotvec(v[:, :3]); b2 = rotvec(ax * v[:, 3:4] + p * v[:, 5:6] * .5); b3 = rotvec(ax * v[:, 4:5]); R1 = A; R2 = b2 @ A; R3 = b3 @ R2
        P2 = J[0] + mv(R1, np.tile(J[1] - J[0], (len(v), 1))); P3 = P2 + mv(R2, np.tile(J[2] - J[1], (len(v), 1))); P4 = P3 + mv(R3, np.tile(J[3] - J[2], (len(v), 1))); touch = HANDLE_R + .0155; c = 0
        for P, k, soft in ((P2, touch + .004, 1), ((P2 + P3) / 2, touch, 1), (P3, touch, 3), ((P3 + P4) / 2, touch, 3), (P4, touch, 3)): d = far(P) - k; c = c + np.where(d < 0, d * 3, d * .6 * soft) ** 2 * 1e4
        gap = np.linalg.norm(P4 - ix, axis=1); c = c + (np.maximum(0, gap - .034) ** 2 * .35 + np.maximum(0, .024 - gap) ** 2 * 6) * 1e4; c = c + .12 * (np.linalg.norm(v[:, :3], axis=1) / .5) ** 2 + .05 * ((v[:, 3] / .6) ** 2 + (v[:, 4] / .7) ** 2 + (v[:, 5] / .4) ** 2) + 20 * np.maximum(0, np.linalg.norm(v[:, :3], axis=1) - 1.0) ** 2 + 20 * np.maximum(0, abs(v[:, 3:5]) - 1.2).sum(1) ** 2
        return c, (R1, R2, R3), (P2, P3, P4), gap
    best = np.zeros((1, 6)); sig = .8
    for k in range(60): v = best + rng.normal(size=(1500, 6)) * sig; v[0] = best[0]; c = run(v)[0]; best = v[[int(np.argmin(c))]]; sig = max(.004, sig * .90)
    c, Rs, P, gap = run(best); print("THUMB", sd, "cost", round(float(c[0]), 2), "from handle surface mm", [round(float(far(q)[0] - HANDLE_R) * 1000) for q in P], "tip to index", round(float(gap[0]) * 1000), "mm turns", np.degrees(best[0]).round())
    return [q[0] for q in Rs]
THUMB = {sd: thumb_pose(sd) for sd in SIDES}
def solve_stance():
    """first let hands and bat find a comfortable place, then stand the toe exactly on the ground there and solve again"""
    global BAT0
    T = np.zeros(1); feet = {s: feet_motion(s, dict(steps=[], heel=[], pivot=[]), T) for s in SIDES}; R, Q, b, _ = body_motion(dict(body={}), T, feet); legs(R, Q, feet)
    R["Head"] = body_rot(np.array([HEAD0[0]]), np.array([HEAD0[1]]), np.zeros(1)); R["Neck"] = mixr(R["Spine2"], R["Head"], .45); Q["Head"] = Q["Neck"] + mv(R["Neck"], (NH["Head"] - NH["Neck"])[None])
    one = np.ones(1); x = None
    for hard in (40,):
        B = qmat(np.array(quat_list([BAT0[1:]]))); H = ncb(np.array([BAT0[0]])); H[:, 2] -= toe_low(H, B); BAT0 = (tuple(nbc(H[0])), tuple(nbc(B[0, :, 0])), tuple(nbc(B[0, :, 1])))
        x, o = solve_arms(H, B, R["Spine2"], Q["Spine2"], capsules(R, Q), dict(H=one * 14 * hard, dir=one * 9 * hard, roll=one * 1.5 * hard, reach=.925, turn=.85), x0=x, pole={s: POLE0[s[0]] for s in SIDES}, iters=150)
        if hard == 1: t = o["t"][0]; h = nbc(o["H"][0]); BAT0 = bat_down(h, n=tuple(nbc(o["n"][0]))); x[:, :6] = 0
    print("STANCE wrists", *(f"{s} {np.degrees(o[s]['sw'][0]):.0f} twist {np.degrees(o[s]['tw'][0]):.0f} reach {o[s]['reach'][0]:.2f}" for s in SIDES), "hands", np.round(BAT0[0], 3), "toe low", round(float(toe_low(o["H"], o["B"])[0]) * 1000, 2), "mm clear", round(o["clear"].min(), 3))
    return x[0]
STANCE_X = solve_stance()

# ------------------------------------------------------------------ waiting for the ball
IDLE_T = 3.6
TAPS = ((.50, .78, .93, .085), (1.02, 1.17, 1.28, .042), (2.28, 2.60, 2.77, .068))     # leaves the ground, highest, hits, how high
def tap_height(T):
    h = np.zeros(len(T))
    for a, p, e, m in TAPS:
        h = np.where((T >= a) & (T < p), m * mj((T - a) / (p - a)), h); h = np.where((T >= p) & (T < e), m * (1 - np.clip((T - p) / (e - p), 0, 1) ** 1.9), h)     # let go, it drops and hits
        u = (T - e) / .075; h = np.where((u >= 0) & (u < 1), m * .05 * 4 * u * (1 - u), h)       # tiny bounce
    return h
def solve_wait(name):
    lift = name == "Backlift"; T = np.arange(round((.75 if lift else IDLE_T) * FPS) + 1) / FPS; n = len(T); f0 = dict(steps=[], heel=[], pivot=[]); sn = lambda k, p=0.: np.sin(2 * np.pi * k * T / IDLE_T + p) - math.sin(p)
    if lift:      # weight presses back, shoulders coil, bat swings up behind
        m = mj(T / .62); late = mj((T - .06) / .66); add = dict(px=.012 * m, py=.012 * m, pz=-.022 * m, pyaw=2 * m, plean=-2 * m, cyaw=9 * late, clean=-12 * m, cside=1 * late); f0L = dict(f0, heel=[(.12, .60, 9)])
        keys = [BAT0, ((.35, .84, -.12), (.12, -.52, -.85), (.52, -.70, .49)), ((.36, .99, -.24), (.17, .12, -.98), (.80, -.58, .05)), ((.36, 1.08, -.24), (.17, .56, -.81), (.85, -.46, -.18))]
        fH, fQ = spline(np.arange(4.), np.array([ncb(np.array(k[0])) for k in keys])), spline(np.arange(4.), np.array(quat_list([k[1:] for k in keys]))); u = 3 * (.97 * mj(T / .60) + .03 * mj(T / .75)); H, B = fH(u), qmat(fQ(u))
    else:
        h = tap_height(T); L = gauss(h, 2.5) / .085; Ls = np.interp(T - .035, T, L); f0L = f0
        settle = np.exp(-.5 * ((T - 2.05) / .20) ** 2)      # a last small nod down and back as the bowler turns
        add = dict(px=.004 * sn(1, .6) + .003 * sn(2), py=.0035 * sn(1) - .004 * settle + .003 * L, pz=.013 * sn(1, -.5) + .005 * sn(3), pyaw=.7 * sn(1, 1.), plean=-.5 * sn(1) + .8 * settle, pside=.8 * sn(1, -.5), cyaw=.8 * sn(2, .4) + 1.6 * Ls, clean=-1.2 * sn(1) - 1.8 * Ls + 1.0 * settle, cside=.5 * sn(1, -.3) - .9 * Ls)
    sh = dict(body={}, add=add); feet = dict(Left=feet_motion("Left", f0L, T), Right=feet_motion("Right", f0, T)); R, Q, b, drop = body_motion(sh, T, feet); reach = legs(R, Q, feet)
    hy = HEAD0[0] + (0 * T if lift else 1.2 * sn(1, 2.) + 1.0 * sn(2)); hp = HEAD0[1] + (0 * T if lift else .9 * sn(2, 1.) + 3.2 * settle); R["Head"] = body_rot(hy, hp, 0 * T); R["Neck"] = mixr(R["Spine2"], R["Head"], .45); Q["Head"] = Q["Neck"] + mv(R["Neck"], np.tile(NH["Head"] - NH["Neck"], (n, 1)))
    if not lift:
        H0, B0 = ncb(np.array([BAT0[0]])), qmat(np.array(quat_list([BAT0[1:]]))); t0, n0 = B0[0, :, 0], B0[0, :, 1]; P0 = H0[0] + t0 * .75; az = unit((t0 * np.array((1, 1, 0)))[None])[0]; follow = .55 * (Q["Spine2"] - Q["Spine2"][:1])
        W = H0 + follow + np.stack((-.022 * L, .006 * L, .016 * L), 1); drp = W[:, 2] - (P0[2] + h); P = W * np.array((1, 1, 0)) + az * np.sqrt(np.maximum(.01, .75 ** 2 - drp ** 2))[:, None]; g = mj(h / .035)[:, None]; P = P * g + P0 * np.array((1, 1, 0)) * (1 - g); P[:, 2] = P0[2] + h
        t = unit(P - W); H = P - t * .75; ax = np.cross(np.tile(t0, (n, 1)), t); sa_ = np.linalg.norm(ax, axis=1); nn = mv(rotvec(ax / np.maximum(sa_, 1e-9)[:, None] * np.arcsin(np.clip(sa_, 0, 1))[:, None]), np.tile(n0, (n, 1))); nn = unit(nn - t * dot(nn, t)[:, None]); B = ncols(t, nn, np.cross(t, nn)); H[:, 2] += h - toe_low(H, B)
    caps = capsules(R, Q); one = np.ones(n); w = dict(H=(60 if lift else 500) * one, dir=(20 if lift else 350) * one, roll=(8 if lift else 60) * one); w = {k: v * (1 + (10 * (1 - mj(T / .2)) if lift else 0)) for k, v in w.items()}
    pole = {s: np.array(POLE0[s[0]]) for s in SIDES}
    if lift: w["tuck"] = 22 * mj(T / .3); k = mj(T / .4)[:, None]; pole["Right"] = pole["Right"] * (1 - k) + np.array((-.95, .15, -.45)) * k      # back elbow stays out by the hip, not across the chest
    best = None
    for L0, R0 in ((None, None), ((.7, -.5, -.3), (-.35, .25, -.95)), ((.8, -.3, .3), (-.75, .35, -.55)), ((.8, .1, -.6), (-.6, -.2, -.8)))[:4 if lift else 1]:
        x0 = np.tile(STANCE_X, (n, 1)); x0[1:, :6] = 0
        for i, g in ((6, L0), (13, R0)):
            if g is not None: x0[:, i:i + 3] += (np.array(g) - x0[:, i:i + 3]) * mj(T / .35)[:, None]
        got = solve_arms(H, B, R["Spine2"], Q["Spine2"], caps, w, x0=x0, ends=STANCE_X, pole=pole, iters=40, pin=(1, 0 if lift else 1))
        if best is None or got[1]["cost"] < best[1]["cost"]: best = got
    x, o = best; dress(R, Q, o)
    return dict(name=name, T=T, R=R, Q=Q, o=o, x=x, feet=feet, ic=-1, info={}, b=b, drop=drop, reach=reach, caps=caps, sh=sh, loop=not lift, h=None if lift else h)
def measure_wait(c):
    T, R, Q, o = c["T"], c["R"], c["Q"], c["o"]; low = toe_low(o["H"], o["B"]) * 1000; tip = o["H"] + o["t"] * .75; m = {"toe_mm_start_end": (round(low[0], 2), round(low[-1], 2)), "toe_mm_lowest": round(low.min(), 2)}
    if c["h"] is not None:
        g = c["h"] < 1e-6; m["toe_mm_while_down"] = (round(low[g].min(), 2), round(low[g].max(), 2)); m["taps"] = [(f"{e:.2f}s", f"{low[(T >= a) & (T <= e)].max() / 10:.1f} cm", f"{-np.diff(low[(T > e - .06) & (T <= e + .001)]).max() * FPS / 1000:.2f} m/s") for a, p, e, _ in TAPS]
        m["toe_drift_mm"] = round(float(np.linalg.norm((tip - tip[0])[g][:, :2], axis=1).max()) * 1000, 1)
        pos = np.concatenate([Q[k] for k in ("Hips", "Head", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand")], 1); m["seam_mm"] = round(float(abs(pos[0] - pos[-1]).max()) * 1000, 3); m["seam_speed_jump_mm_s"] = round(float(abs((pos[1] - pos[0]) - (pos[-1] - pos[-2])).max()) * FPS * 1000, 1); m["seam_deg"] = round(max(float(np.degrees(ang(R[k][:1, :, 0], R[k][-1:, :, 0])[0])) for k in R), 3)
        m["quietest_0.5s_cm"] = round(min(float(np.linalg.norm(np.diff(Q["Spine2"][i:i + 30], axis=0), axis=1).sum()) for i in range(0, len(T) - 30, 5)) * 100, 2)
    m["end_elbows_in_chest_space_cm"] = {s[0]: (mv(mT(R["Spine2"]), Q[s + "ForeArm"] - Q["Spine2"])[-1] * 100).round().tolist() for s in SIDES}
    m["upperarm_from_rest_deg"] = {s[0]: int(np.degrees(o[s]["us"]).max()) for s in SIDES}
    m["wrist"] = {s[0]: int(np.degrees(o[s]["sw"]).max()) for s in SIDES}; m["reach"] = {s[0]: (round(float(o[s]["reach"].min()), 3), round(float(o[s]["reach"].max()), 3)) for s in SIDES}; cl = o["clear"]; i = np.unravel_index(np.argmin(cl), cl.shape); m["clear_cm"] = f"{cl[i] * 100:.1f} {c['caps'][i[1]][3]}@{T[i[0]]:.2f}"
    m["foot_slide_cm"] = {s[0]: round(float(np.linalg.norm((lambda p: p - p[0])((Q[s + "Foot"] + mv(R[s + "Foot"], np.tile(NH[s + "ToeBase"] - NH[s + "Foot"], (len(T), 1))))[:, :2]), axis=1).max()) * 100, 2) for s in SIDES}; m["head_move_cm"] = round(float(np.linalg.norm(Q["Head"] - Q["Head"][0], axis=1).max()) * 100, 1); m["fastest_dps"] = sorted(((int(rate(R[k]).max()), k) for k in R if "Hand" not in k or len(k) < 10), reverse=True)[:3]
    return m

# ------------------------------------------------------------------ measurements
def rate(M): D = mT(M[:-1]) @ M[1:]; return np.degrees(np.arccos(np.clip((np.trace(D, axis1=1, axis2=2) - 1) / 2, -1, 1))) * FPS
def measure(c):
    T, R, Q, o, ic = c["T"], c["R"], c["Q"], c["o"], c["ic"]; tip = o["H"] + o["t"] * BAT_SWEET; v = np.linalg.norm(np.diff(tip, axis=0), axis=1) * FPS; tm = (T[1:] + T[:-1]) / 2; ms = lambda i: int(round(tm[i] * 1000)); m = {}
    a, z = np.searchsorted(T, c["sh"]["T"]["top"]), np.searchsorted(T, c["sh"]["T"]["fin"]); k = a + int(np.argmax(v[a:z])); m["bat_peak"] = f"{v[k]:.1f} m/s at {ms(k):+d} ms"; w = v[a:z]
    m["bat_peaks"] = int(((w[1:-1] > w[:-2]) & (w[1:-1] >= w[2:]) & (w[1:-1] > .15 * w.max())).sum())
    m["order_ms"] = {}
    for nm, s in (("pelvis", rate(R["Hips"])), ("chest", rate(R["Spine2"])), ("hands", np.linalg.norm(np.diff(o["H"], axis=0), axis=1) * FPS), ("bat", v)): s = gauss(s, 1.); i0, i1 = np.searchsorted(T, -.25), np.searchsorted(T, .001 if nm == "hands" else .15); m["order_ms"][nm] = ms(i0 + int(np.argmax(s[i0:i1])))
    m["wrist"] = {s[0]: f"{np.degrees(o[s]['sw']).max():.0f}@{int(T[int(np.argmax(o[s]['sw']))] * 1000):+d}" for s in SIDES}; m["pron"] = {s[0]: int(np.degrees(np.abs(o[s]["tw"])).max()) for s in SIDES}; m["armtwist"] = {s[0]: int(np.degrees(np.abs(o[s]["ut"])).max()) for s in SIDES}
    m["reach"] = {s[0]: round(float(o[s]["reach"].max()), 3) for s in SIDES}; cl = o["clear"]; i = np.unravel_index(np.argmin(cl), cl.shape); m["clear_cm"] = f"{cl[i] * 100:.1f} {c['caps'][i[1]][3]}@{int(T[i[0]] * 1000):+d}"
    m["slide_cm"] = {}
    for s in SIDES:      # travel of the planted ball of the foot (or heel while the toe is up) between steps
        ft = c["feet"][s]; p = Q[s + "Foot"] + mv(R[s + "Foot"], np.tile(NH[s + "ToeBase"] - NH[s + "Foot"], (len(T), 1))); still = ~ft["moving"] & (ft["heel"] >= 0); st = still[1:] & still[:-1]; worst = 0; run = None
        for i in range(len(T)):
            if still[i]: run = p[i, :2] if run is None else run; worst = max(worst, np.linalg.norm(p[i, :2] - run))
            else: run = None
        m["slide_cm"][s[0]] = round(float(worst) * 100, 2)
    acc = {}
    for b in ("Hips", "Spine2", "Head", "LeftLeg", "RightLeg", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand"):
        W = R[b]; D = mT(W[:-1]) @ W[1:]; om = np.stack((D[:, 2, 1] - D[:, 1, 2], D[:, 0, 2] - D[:, 2, 0], D[:, 1, 0] - D[:, 0, 1]), 1) / 2 * FPS; al = np.linalg.norm(np.diff(om, axis=0), axis=1); acc[b] = (float(np.degrees(np.linalg.norm(om, axis=1)).max()), float(al.max() / (np.linalg.norm(om, axis=1).max() + 1e-6)))
    m["jerkiest"] = max(((round(v[1], 2), b) for b, v in acc.items() if v[0] > 60)); m["fastest_dps"] = sorted(((int(v[0]), b, int(tm[int(np.argmax(rate(R[b])))] * 1000)) for b, v in acc.items()), reverse=True)[:3]
    hd = Q["Head"]; i0, i1 = np.searchsorted(T, -.15), ic + 1; m["head_cm_last150ms"] = round(float(np.linalg.norm(hd[i1] - hd[i0])) * 100, 1); m["bat_shift_cm"] = round(float(np.linalg.norm(c["x"][:, :3], axis=1).max()) * 100, 1); m["bat_turn_deg"] = int(np.degrees(np.linalg.norm(c["x"][:, 3:6], axis=1)).max())
    if "--curves" in ARGS: m["wrist_curve"] = {s[0]: " ".join(f"{v:.0f}" for v in np.degrees(o[s]["sw"][::3])) for s in SIDES}
    m["drop"] = round(float(c["drop"]), 3); m["swing"] = {k: (round(v, 2) if not isinstance(v, tuple) else tuple(round(float(q), 2) for q in v)) for k, v in c["info"].items()}
    return m

# ------------------------------------------------------------------ bake onto the bones
for p in arm.pose.bones: p.rotation_mode = "QUATERNION"
TOPO = [b.name for b in bones]
def bake(c):
    R, Q, n = c["R"], c["Q"], len(c["T"]); act = bpy.data.actions.new(c["name"]); act.use_fake_user = True; arm.animation_data_create(); arm.animation_data.action = act; W = {}
    for b in TOPO:
        par = bones[b].parent; rest = np.array(REST[b]); loc = np.array(REST[par.name].inverted() @ REST[b]) if par else rest
        base = W[par.name] @ loc if par else np.tile(rest, (n, 1, 1))
        if b not in R: W[b] = base; continue
        M = np.tile(np.eye(4), (n, 1, 1)); M[:, :3, :3] = R[b] @ np.array(RESTR[b]); M[:, :3, 3] = Q["Hips"] if b == "Hips" else base[:, :3, 3]; W[b] = M
        q = [Matrix(m).to_quaternion() for m in (mT(base[:, :3, :3]) @ M[:, :3, :3]).tolist()]
        for i in range(1, n):
            if q[i].dot(q[i - 1]) < 0: q[i].negate()
        rows = [("rotation_quaternion", np.array([tuple(v) for v in q]))]
        if b == "Hips": rows.append(("location", (np.linalg.inv(base) @ np.concatenate((M[:, :3, 3], np.ones((n, 1))), 1)[..., None])[:, :3, 0]))
        for path, v in rows:
            for k in range(v.shape[1]):
                fc = act.fcurve_ensure_for_datablock(arm, f'pose.bones["{b}"].{path}', index=k); fc.keyframe_points.add(n); fc.keyframe_points.foreach_set("co", np.stack((np.arange(n), v[:, k]), 1).ravel().astype(np.float32)); fc.keyframe_points.foreach_set("interpolation", [1] * n); fc.update()
    return act

if "--sweep" in ARGS:      # which fixed right-hand grip suits all shots best
    for a in (30, 40, 50, 60):
        for b in (-30, -10, 10, 30):
            GRIP_ALPHA, GRIP_BETA = rad(a), rad(b); STANCE_X = solve_stance(); row = []
            for k in ("Drive_Cover", "Pull", "Flick", "Drive_Lofted"):
                o = solve(k)["o"]; row.append(f"{o['cost']:.0f}/{np.degrees(o['Right']['sw']).max():.0f}/{np.degrees(o['Left']['sw']).max():.0f}")
            print("SWEEP", a, b, row)
    sys.exit(0)
WAIT = ("Idle_Stance", "Backlift")
ORDER = ["Idle_Stance", "Backlift", "Drive_Cover", "Pull", "Drive_Straight", "Flick", "Drive_Lofted"]
pick = ARGS[0].split(",") if ARGS and not ARGS[0].startswith("--") else ORDER
def opt(k): return ARGS[ARGS.index(k) + 1] if k in ARGS else None
clips, acts = {}, {}
for nm in sorted(pick, key=lambda k: WAIT.index(k) - 2 if k in WAIT else ("Drive_Straight", "Flick", "Drive_Lofted", "Drive_Cover", "Pull").index(k)):
    if nm in WAIT:
        clips[nm] = solve_wait(nm); acts[nm] = bake(clips[nm]); print("CLIP", nm, "cost", round(clips[nm]["o"]["cost"]), "it", clips[nm]["o"]["it"])
        for k, v in measure_wait(clips[nm]).items(): print("   ", k, v)
        continue
    clips[nm] = solve(nm); SOLVED.append((clips[nm]["T"], clips[nm]["x"])); acts[nm] = bake(clips[nm]); print("CLIP", nm, "cost", round(clips[nm]["o"]["cost"]), "it", clips[nm]["o"]["it"])
    for k, v in measure(clips[nm]).items(): print("   ", k, v)

clips = {k: clips[k] for k in ORDER if k in clips}

# ------------------------------------------------------------------ save and export
def xyz(v, d=3): return dict(zip("xyz", [round(float(q), d) for q in v]))
def export():
    os.makedirs(OUT, exist_ok=True); info = []
    for nm, c in clips.items():
        if nm in WAIT: info.append(dict(name=nm, startFrame=0, endFrame=len(c["T"]) - 1, fps=FPS, loop=c["loop"], contactFrame=-1)); continue
        o, ic = c["o"], c["ic"]; tip = o["H"] + o["t"] * BAT_SWEET + o["n"] * .015
        info.append(dict(name=nm, startFrame=0, endFrame=len(c["T"]) - 1, fps=FPS, loop=False, contactFrame=ic, contactTime=round(ic / FPS, 4), sweetSpot=xyz(nbc(tip[ic])), batFaceNormal=xyz(nbc(o["n"][ic])), batVelocity=xyz(nbc((tip[ic + 1] - tip[ic - 1]) * FPS / 2), 2)))
    a = arm.animation_data; a.action = None; scene.frame_start, scene.frame_end = 0, max(len(c["T"]) for c in clips.values())
    for nm in clips: tr = a.nla_tracks.new(); tr.name = nm; st = tr.strips.new(nm, 0, acts[nm]); st.name = nm; st.extrapolation = "NOTHING"
    # after the clips are baked the bones go back to the source T-pose, which becomes the FBX default pose (Unity's avatar)
    from io_scene_fbx import export_fbx_bin
    inner = export_fbx_bin.fbx_animations
    def then_tpose(data):
        res = inner(data)
        for t in a.nla_tracks: t.mute = True
        for p in arm.pose.bones: p.matrix_basis = BIND_NODE_POSE[p.name]
        bpy.context.view_layer.update(); return res
    export_fbx_bin.fbx_animations = then_tpose
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Batsman.fbx"), object_types={"ARMATURE", "MESH", "EMPTY"}, use_mesh_modifiers=False, add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y",
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.02, path_mode="STRIP")
    export_fbx_bin.fbx_animations = inner
    json.dump(dict(fbx="Batsman.fbx", fps=FPS, axes="Unity local space of the character root: +x off side, +y up, +z towards the bowler; metres; right-handed batsman",
                   stanceSweetSpotNote="contactFrame -1 means the clip has no bat-ball contact", clips=info), open(os.path.join(OUT, "clips.json"), "w"), indent=1)
    for t in list(a.nla_tracks): a.nla_tracks.remove(t)
    use(ORDER[0]) if ORDER[0] in acts else None; bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "batsman_v2.blend"), relative_remap=True); print("EXPORTED", len(info), "clips")

# ------------------------------------------------------------------ previews
def use(nm): arm.animation_data.action = acts[nm]; arm.animation_data.action_slot = acts[nm].slots[0]
def look(cam, frm, to): cam.location = cb(frm); cam.rotation_euler = (cb(to) - cb(frm)).to_track_quat("-Z", "Y").to_euler()
def camera(): cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam")); scene.collection.objects.link(cam); scene.camera = cam; return cam
def quad(name, x0, x1, z0, z1, y, mat):
    me = bpy.data.meshes.new(name); me.from_pydata([cb((x0, y, z0)), cb((x1, y, z0)), cb((x1, y, z1)), cb((x0, y, z1))], [], [(0, 1, 2, 3)]); me.materials.append(mat); ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob); return ob
def workbench(w, h):
    r = scene.render; r.engine = "BLENDER_WORKBENCH"; r.resolution_x, r.resolution_y = w, h; sh = scene.display.shading; sh.color_type = "TEXTURE"; sh.show_cavity = True; sh.show_shadows = True; sh.shadow_intensity = .3
    scene.view_settings.exposure = .9; scene.view_settings.view_transform = "Standard"; sh.background_type = "VIEWPORT"; sh.background_color = (.35, .40, .48)
def strip(d, step=3, px=230):
    cam = camera(); cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.35; quad("Ground", -4, 4, -4, 4, 0, material("PreviewGrass", (.35, .42, .30))); workbench(px, px); r = scene.render; os.makedirs(d, exist_ok=True)
    views = [((5, 1.6, .4), "off side"), ((.3, 1.7, 6), "front")]
    for nm, c in clips.items():
        use(nm); ic = c["ic"]; views = [((float(q[0]), float(q[1]), float(q[2])), "") for q in [v.split(",") for v in opt("--views").split("/")]] if opt("--views") else views; fs = [f for f in range(ic % step, len(c["T"]), step)]; lo, hi = [int(v) for v in (opt("--range") or "0,9999").split(",")]; fs = [f for f in fs if lo <= f <= hi]; per = 12; blocks = []
        for k in range(0, len(fs), per):
            for vw, _ in views:
                row = []
                for f in fs[k:k + per]:
                    scene.frame_set(f); look(cam, (vw[0], vw[1], vw[2] + .3), (.1, .95, .3)); r.filepath = os.path.join(d, f"_t{os.getpid()}.png"); bpy.ops.render.render(write_still=True)
                    im = bpy.data.images.load(r.filepath); a = np.array(im.pixels[:], dtype=np.float32).reshape(px, px, 4); bpy.data.images.remove(im)
                    if f == ic: a[:7, :, :3] = (1, 0, 0)
                    a[:, :1, :3] = 0; row.append(a)
                while len(row) < min(per, len(fs)): row.append(np.zeros((px, px, 4), np.float32))
                blocks.append(np.concatenate(row, 1))
        s = np.concatenate(blocks[::-1], 0); im = bpy.data.images.new("s", s.shape[1], s.shape[0]); im.pixels = s.ravel(); im.filepath_raw = os.path.join(d, nm + ".png"); im.file_format = "PNG"; im.save(); print("STRIP", nm, "ms", [int(c["T"][f] * 1000) for f in fs])
def closeup(d):
    cam = camera(); workbench(640, 640); cam.data.type = "ORTHO"; cam.data.ortho_scale = .62; os.makedirs(d, exist_ok=True)
    for nm, c in clips.items():
        use(nm)
        for tag, f in (("top", c["ic"] - 13), ("hit", c["ic"]), ("fin", c["ic"] + 24)):
            scene.frame_set(f); H = nbc(c["o"]["H"][f]); out = []
            for v in ((1, .25, .5), (-.4, .3, 1)):
                look(cam, tuple(H + unit(np.array(v)) * 4), tuple(H)); scene.render.filepath = os.path.join(d, f"{nm}_{tag}{len(out)}.png"); bpy.ops.render.render(write_still=True); out.append(1)
if "--export" in ARGS: export()
if opt("--strip"): strip(opt("--strip"), int(opt("--step") or 3))
if opt("--closeup"): closeup(opt("--closeup"))

# ------------------------------------------------------------------ preview videos
def world():
    """a simple ground: pitch, creases, stumps, boards; and a ball"""
    G = lambda n, c, ro=.9: material(n, c, rough=ro)
    quad("Grass", -80, 80, -80, 80, -.004, G("PvGrass", (.045, .17, .03))); quad("Pitch", -1.52, 1.52, -2.6, 20.3, 0, G("PvPitch", (.50, .38, .22)))
    for k in range(-8, 9): 
        if k % 2: quad("Mow", -80, 80, k * 9, k * 9 + 9, -.002, G("PvGrass2", (.06, .21, .04)))
    wh = G("PvLine", (.9, .9, .88)); quad("Crease", -1.83, 1.83, -.02, .03, .002, wh); quad("Bowling", -1.32, 1.32, -1.245, -1.195, .002, wh)
    for x in (-1.34, 1.30): quad("Return", x, x + .04, -2.6, .0, .002, wh)
    quad("Crease2", -1.83, 1.83, 17.65, 17.70, .002, wh); wood = G("PvStump", (.62, .42, .18), .5)
    for z in (-1.22, 18.9):
        bm = bmesh.new()
        for x in (-.095, 0, .095): tube(bm, [cb((x, 0, z)), cb((x, .70, z)), cb((x, .711, z))], .0175, 0, 10)
        for x in (-.05, .05): tube(bm, [cb((x - .05, .722, z)), cb((x + .05, .722, z))], .009, 0, 8)
        new_obj("Stumps", bm, [wood])
    bm = bmesh.new(); N = 72; q = [[bm.verts.new(cb((68 * math.cos(a), h, 9 + 68 * math.sin(a)))) for h in (0, 1.1, 1.1, 9)] for a in (i * 2 * math.pi / N for i in range(N))]
    for i in range(N):
        a, b = q[i], q[(i + 1) % N]; bm.faces.new((a[0], b[0], b[1], a[1])).material_index = i % 2; bm.faces.new((a[2], b[2], b[3], a[3])).material_index = 2 + i % 2
    new_obj("Boards", bm, [G("PvBoard", (.02, .10, .30)), G("PvBoard2", (.55, .55, .55)), G("PvStand", (.16, .19, .24)), G("PvStand2", (.20, .23, .28))], smooth=False)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=.036); ball = new_obj("Ball", bm, [G("PvBall", (.45, .015, .02), .35)])
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); scene.collection.objects.link(sun); sun.data.energy = 4.2; sun.data.angle = .02; sun.data.color = (1, .95, .86); sun.rotation_euler = (rad(42), rad(-28), rad(20))
    fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "SUN")); scene.collection.objects.link(fill); fill.data.energy = 1.0; fill.data.use_shadow = False; fill.data.color = (.8, .9, 1); fill.rotation_euler = (rad(60), rad(40), rad(-120))
    w = scene.world or bpy.data.worlds.new("W"); scene.world = w; w.use_nodes = True; bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.42, .62, .90, 1); bg.inputs[1].default_value = .75
    return ball
def video(d):
    os.makedirs(d, exist_ok=True); ball = world(); r = scene.render; r.resolution_x, r.resolution_y, r.fps = 1280, 720, 60; r.engine = opt("--engine") or "BLENDER_EEVEE"
    if r.engine == "BLENDER_WORKBENCH": workbench(1280, 720)
    else: scene.eevee.taa_render_samples = int(opt('--samples') or 6); scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "AgX - Medium High Contrast"
    cams = []
    for frm, to, lens in (((.70, 2.15, -5.6), (.10, .92, .9), 46), ((5.2, 1.25, .9), (0, .95, .35), 42)): c = camera(); c.data.lens = lens; look(c, frm, to); cams.append(c)
    r.use_stamp = True; r.use_stamp_note = True; r.stamp_font_size = 22; r.stamp_background = (0, 0, 0, .45)
    for k in ("date", "time", "render_time", "frame", "camera", "scene", "filename", "memory", "hostname", "lens", "marker", "frame_range", "sequencer_strip"):
        if hasattr(r, "use_stamp_" + k): setattr(r, "use_stamp_" + k, False)
    im = r.image_settings
    if hasattr(im, "media_type"): im.media_type = "VIDEO"
    im.file_format = "FFMPEG"; ff = r.ffmpeg; ff.format = "MPEG4"; ff.codec = "H264"; ff.constant_rate_factor = "HIGH"; ff.gopsize = 30
    for nm, c in clips.items():
        a = arm.animation_data; a.action = None; ic = c["ic"]; n = len(c["T"])
        for t in list(a.nla_tracks): a.nla_tracks.remove(t)
        tr = a.nla_tracks.new(); scene.timeline_markers.clear(); at = 1; ball.animation_data_clear(); lo, hi = 6, min(n - 1, ic + 42)
        for k, (cam, s0, s1, slow) in enumerate(((0, 0, n - 1, 1), (1, 0, n - 1, 1), (0, lo, hi, 4), (1, lo, hi, 4))):
            st = tr.strips.new(f"{nm}{k}", at, acts[nm]); st.action_frame_start, st.action_frame_end = s0, s1; st.scale = slow; st.frame_start = at; st.extrapolation = "NOTHING"; L = (s1 - s0) * slow
            m = scene.timeline_markers.new(f"c{k}", frame=at); m.camera = cams[cam]
            P = ball_path(c["sh"], c["hit"], (np.arange(L) / slow + s0 - ic) / FPS)
            for j, p in enumerate(P): ball.location = cb(p); ball.keyframe_insert("location", frame=at + j)
            at += L
        r.stamp_note_text = nm.replace("_", " ") + "   |   real speed, then 0.25x"
        scene.camera = cams[0]; scene.frame_start, scene.frame_end = 1, at - 1
        if opt("--frames"): fr = [int(v) for v in opt("--frames").split(",")]; im.media_type = "IMAGE"; im.file_format = "PNG"
        else: fr = None
        if fr:
            for f in fr: scene.frame_set(f); scene.camera = [m.camera for m in sorted(scene.timeline_markers, key=lambda m: m.frame) if m.frame <= f][-1]; r.filepath = os.path.join(d, f"{nm}_{f:04d}.png"); t0 = __import__("time").time(); bpy.ops.render.render(write_still=True); print("FRAME", round(__import__("time").time() - t0, 2), "s")
        else: r.use_file_extension = False; r.filepath = os.path.join(d, nm + ".mp4"); bpy.ops.render.render(animation=True); print("VIDEO", nm, at - 1, "frames")
if opt("--video"): video(opt("--video"))

def stance_video(path):
    """waiting (two loops) and backlift from behind and from the side, then the pads close up"""
    ball = world(); ball.hide_render = True; r = scene.render; workbench(1280, 720); r.fps = 30; scene.display.render_aa = "8"; cams = []
    for frm, to, lens in (((.70, 2.15, -5.6), (.10, .92, .9), 46), ((5.2, 1.25, .1), (.05, .82, 0), 50), ((2.1, .75, 1.5), (.07, .40, 0), 58), ((.75, .62, -2.5), (.07, .40, 0), 58), ((1.9, 1.0, 1.1), (.27, .72, 0), 110), ((1.6, 1.0, -1.7), (.27, .72, 0), 110)): c = camera(); c.data.lens = lens; look(c, frm, to); cams.append(c)
    a = arm.animation_data; a.action = None; at = 1; tr = a.nla_tracks.new(); scene.timeline_markers.clear(); I, K = "Idle_Stance", "Backlift"
    for k, seq in enumerate(((I, I, K), (I, I, K), (I,), (I,))):
        m = scene.timeline_markers.new(f"c{k}", frame=at); m.camera = cams[k]
        for nm in seq:
            n = len(clips[nm]["T"]) - 1; st = tr.strips.new(f"{nm}{at}", at, acts[nm]); st.action_frame_start, st.action_frame_end = 0, n; st.scale = .5; st.frame_start = at; st.extrapolation = "HOLD_FORWARD"; at += round(n / 2)
        at += 14 if K in seq else 0
    im = r.image_settings; scene.frame_start, scene.frame_end = 1, at - 1; scene.camera = cams[0]
    if opt("--frames"):
        im.file_format = "PNG"; ms = sorted(scene.timeline_markers, key=lambda q: q.frame)
        for f in [int(v) for v in opt("--frames").split(",")]: scene.frame_set(f); scene.camera = [q.camera for q in ms if q.frame <= f][-1]; r.filepath = path.replace(".mp4", f"_{f:04d}.png"); bpy.ops.render.render(write_still=True)
        return
    if hasattr(im, "media_type"): im.media_type = "VIDEO"
    im.file_format = "FFMPEG"; ff = r.ffmpeg; ff.format = "MPEG4"; ff.codec = "H264"; ff.constant_rate_factor = "HIGH"; ff.gopsize = 15; r.use_file_extension = False; r.filepath = path; bpy.ops.render.render(animation=True); print("VIDEO", at - 1, "frames, cuts at", [q.frame for q in scene.timeline_markers])
if opt("--stance"): stance_video(opt("--stance"))
