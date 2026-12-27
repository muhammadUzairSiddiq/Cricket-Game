"""Phone version of a player: hero_<id>.blend -> out/players/<id>.blend, <id>.fbx, <id>_rig.json and textures.
Same bones, names and rest pose as the shared bowler skeleton (bowler_rig.json); joints sit where this player's own joints are.
blender --background --python game_player.py -- idris [--views DIR]
"""
import bpy, sys, os, json, math, time
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
HERE = os.path.dirname(os.path.abspath(__file__)); A = sys.argv[sys.argv.index("--") + 1:]; WHO = A[0]; opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d
OUT = os.path.join(HERE, "out", "players"); TEX = os.path.join(OUT, WHO); os.makedirs(TEX, exist_ok=True); T0 = time.time(); say = lambda *a: print("INFO_ %4d s" % (time.time() - T0), *a, flush=True)
PL = json.load(open(os.path.join(HERE, "players.json"), encoding="utf8")); PL = PL.get("players", PL) if isinstance(PL, dict) else PL; PL = PL[WHO] if isinstance(PL, dict) else next(p for p in PL if p["id"] == WHO)
TEAM = json.load(open(os.path.join(HERE, "team_kits.json"), encoding="utf8")); SHIRT = TEAM["shirts"][WHO]; KIT = TEAM["teams"][SHIRT["team"]]; PLAIN = KIT.get("design") == "plain"; LEAN = bool(PL.get("lean"))   # plain: white cloth that the game tints; lean: many of him on the field at once
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
BAT = PL["role"] == "batter"; src_ = os.path.join(HERE, "hero_%s_body.blend" % WHO); bpy.ops.wm.open_mainfile(filepath=src_ if os.path.exists(src_) else os.path.join(HERE, "hero_%s.blend" % WHO)); sc = bpy.context.scene; O = bpy.data.objects; sc.render.engine = "CYCLES"; sc.cycles.samples = 6; sc.cycles.device = "CPU"
RIG = O["Rig"]; RN = {p.name.split(":")[-1]: p for p in RIG.pose.bones}; mw = np.array(RIG.matrix_world)
def co(o, world=True): v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3).astype(float); M = np.array(o.matrix_world); return v @ M[:3, :3].T + M[:3, 3] if world else v
def tris(o): o.data.calc_loop_triangles(); return len(o.data.loop_triangles)
def select(*obs, active=None):
    for o in sc.objects: o.select_set(False)
    for o in obs: o.hide_set(False); o.hide_viewport = False; o.select_set(True)
    bpy.context.view_layer.objects.active = active or obs[0]
def freeze(o):                                                                  # world coordinates, no parent
    if o.data.shape_keys: o.data = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    V = co(o); o.parent = None; o.matrix_world = Matrix(); o.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); o.data.update()
def apply(o):
    select(o)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
def copy(o, name): q = o.copy(); q.data = o.data.copy(); q.name = name; sc.collection.objects.link(q); q.hide_render = False; return q
def decimate(o, n, group=None, inv=False):
    m = o.modifiers.new("D", "DECIMATE"); m.ratio = min(1, n / tris(o)); m.use_collapse_triangulate = True
    if group: m.vertex_group = group; m.invert_vertex_group = inv; m.vertex_group_factor = 1.
    apply(o); say(o.name, "tris", tris(o)); return o
# ------------------------------------------------------------------ skeleton: this player's joints, shared rest pose
SH = json.load(open(os.path.join(HERE, "bowler_rig.json")))["bones"]; H = {k: np.array(v["head"]) for k, v in SH.items()}; PAR = {k: v.get("parent") for k, v in SH.items()}
C = {b: (mw @ np.append(np.array(p.head), 1))[:3] for b, p in RN.items()}; TAIL = {b: (mw @ np.append(np.array(p.tail), 1))[:3] for b, p in RN.items()}
def rot_cur(b): p = RN[b]; return np.array((p.matrix @ p.bone.matrix_local.inverted()).to_3x3().normalized())
def smin(a, b): return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())
def frame(d, h): d = unit(np.asarray(d, float)); h = unit(h - d * (h @ d)); return np.stack((d, h, np.cross(d, h)), -1)
def HRf(h, s): w = h[s + "Hand"]; f = unit(h[s + "HandMiddle1"] - w); u = h[s + "HandIndex1"] - h[s + "HandPinky1"]; return f, unit(u - f * (u @ f))
D = {b: rot_cur(b).T for b in ("Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "LeftShoulder", "RightShoulder")}
for s in ("Left", "Right"):
    d = lambda q, a, b: q[s + b] - q[s + a]; hc, hs = np.cross(d(C, "Arm", "ForeArm"), d(C, "ForeArm", "Hand")), np.cross(d(H, "Arm", "ForeArm"), d(H, "ForeArm", "Hand"))
    D[s + "Arm"] = frame(d(H, "Arm", "ForeArm"), hs) @ frame(d(C, "Arm", "ForeArm"), hc).T; F0 = frame(d(H, "ForeArm", "Hand"), hs) @ frame(d(C, "ForeArm", "Hand"), hc).T
    D[s + "Hand"] = frame(*HRf(H, s)) @ frame(*HRf(C, s)).T; ax = unit(d(H, "ForeArm", "Hand")); L = D[s + "Hand"] @ F0.T; v = np.cross(ax, (1, 0, 0)); w = L @ v; tw = math.atan2(np.cross(v, w) @ ax, v @ w); D[s + "ForeArm"] = np.array(Matrix.Rotation(tw * .5, 3, Vector(ax))) @ F0; say(s, "wrist twist deg %.0f" % math.degrees(tw))
    for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"):
        for j in (1, 2, 3): b = f"{s}Hand{f}{j}"; e = (C[f"{s}Hand{f}{j + 1}"] if j < 3 else TAIL[b]) - C[b]; g = D[s + "Hand"] @ e; D[b] = smin(g, H[f"{s}Hand{f}{j + 1}"] - H[b]) @ D[s + "Hand"]
    D[s + "UpLeg"] = smin(d(C, "UpLeg", "Leg"), d(H, "UpLeg", "Leg")); D[s + "Leg"] = smin(d(C, "Leg", "Foot"), d(H, "Leg", "Foot"))
    a, b = d(C, "Foot", "ToeBase") * (1, 1, 0), d(H, "Foot", "ToeBase") * (1, 1, 0); D[s + "Foot"] = D[s + "ToeBase"] = smin(a, b)
N_ = {}; GEO = {}
for b in SH:                                                                    # new joint places, parents first
    p = PAR[b]; s = b[:4] if b.startswith("Left") else b[:5]
    if b == "Hips": N_[b] = C[b].copy(); continue
    if b in C: N_[b] = N_[p] + D[p] @ (C[b] - C[p])
    elif b[-1] == "4" and b[:-1] + "3" in C: q = b[:-1] + "3"; N_[b] = N_[q] + D[q] @ (TAIL[q] - C[q])
    elif b in ("LeftEye", "RightEye"): N_[b] = N_["Head"] + D["Head"] @ (np.array(O["Eye" + b[0]].matrix_world.translation) - C["Head"])
    else: N_[b] = N_[p] + (H[b] - H[p])
for b in SH:
    if b not in D: D[b] = D[PAR[b]] if PAR[b] in D else np.eye(3)
DEF = [b for b in SH if b in C and b in RN] + ["LeftEye", "RightEye"]; IX = {b: i for i, b in enumerate(DEF)}; C["LeftEye"], C["RightEye"] = [np.array(O["Eye" + q].matrix_world.translation) for q in "LR"]
ALIAS = dict(LeftBreast="Spine2", RightBreast="Spine2", Root="Hips"); UN = np.zeros((len(DEF), 4, 4)); UN[:, 3, 3] = 1       # UN: rest pose -> the pose the clothes were made in
K = PL["height"] / 1.845; ST = {}; SAME = WHO != "idris"
if SAME:
    for b in SH:
        if b not in ("LeftEye", "RightEye"): N_[b] = H[b] * K
    for q in "LR": b = ("Left" if q == "L" else "Right") + "Eye"; N_[b] = N_["Head"] + D["Head"] @ (C[b] - C["Head"])
    NEXT = {}; [NEXT.update({s + a: s + b}) for s in ("Left", "Right") for a, b in (("Arm", "ForeArm"), ("ForeArm", "Hand"), ("UpLeg", "Leg"), ("Leg", "Foot"))]
    for b, c in NEXT.items(): v = N_[c] - N_[b]; k = np.linalg.norm(v) / np.linalg.norm(C[c] - C[b]); a = unit(v); ST[b] = np.eye(3) + (1 / k - 1) * np.outer(a, a); say("stretch", b, "%.2f" % k) if abs(k - 1) > .04 else None
for b in DEF: R_ = D[b].T @ ST.get(b, np.eye(3)); UN[IX[b], :3, :3] = R_; UN[IX[b], :3, 3] = C[b] - R_ @ N_[b]
if SAME:                                                                        # the trunk moves as one piece, drawn out evenly from hips to shoulders; neck and head keep their shape and sit on it
    free = {s: C[s + "Shoulder"] + D[s + "Shoulder"] @ (C[s + "Arm"] - C[s + "Shoulder"]) for s in ("Left", "Right")}      # arm joints with the shoulders not let down
    v = ((N_["LeftArm"] + N_["RightArm"]) / 2 - N_["Hips"]) * (0, 1, 1); w = (sum(free.values()) / 2 - C["Hips"]) * (0, 1, 1); v = v * (1 - .012 / np.linalg.norm(v)); k = np.linalg.norm(v) / np.linalg.norm(w); a = unit(v); R_ = smin(v, w) @ (np.eye(3) + (1 / k - 1) * np.outer(a, a)); kx = abs(N_["LeftArm"][0] - N_["RightArm"][0]) / abs(C["LeftArm"][0] - C["RightArm"][0]); say("trunk stretch %.3f" % k, "shoulders wider by %.3f" % kx)
    for b in ("Hips", "Spine", "Spine1", "Spine2"): UN[IX[b], :3, :3] = R_; UN[IX[b], :3, 3] = C["Hips"] - R_ @ N_["Hips"]
    TI = np.linalg.inv(UN[IX["Spine2"]]); on_ = lambda q: (TI @ np.append(q, 1))[:3]
    n0 = on_(C["Neck"]); up = D["Neck"] @ (C["Head"] - C["Neck"]); ey = D["Head"] @ ((C["LeftEye"] + C["RightEye"]) / 2 - C["Head"]); low = np.clip((n0 + up + ey)[2] - H["LeftEye"][2] * K, 0, .4 * up[2]); say("eyes high by mm %.0f," % (((n0 + up + ey)[2] - H["LeftEye"][2] * K) * 1000), "neck shorter by %.0f of %.0f" % (low * 1000, up[2] * 1000)); a = unit(up); L_ = np.linalg.norm(up); NS = np.eye(3) + (L_ / (L_ - low / a[2]) - 1) * np.outer(a, a)
    for b in ("Neck", "Head"): R_ = D[b].T @ (NS if b == "Neck" else np.eye(3)); at_ = n0 + (up - a * low / a[2] if b == "Head" else 0); UN[IX[b], :3, :3] = R_; UN[IX[b], :3, 3] = C[b] - R_ @ at_; say(b, "sits off its joint mm", ((at_ - N_[b]) * 1000).round(0))
    for q in "LR": b = ("Left" if q == "L" else "Right") + "Eye"; N_[b] = (np.linalg.inv(UN[IX["Head"]]) @ np.append(C[b], 1))[:3]; UN[IX[b], :3, 3] = C[b] - UN[IX[b], :3, :3] @ N_[b]
    for s in ("Left", "Right"): b = s + "Shoulder"; R_ = D[b].T; UN[IX[b], :3, :3] = R_; UN[IX[b], :3, 3] = C[s + "Arm"] - R_ @ N_[s + "Arm"]; say(s, "arm joint off the trunk's place mm", ((on_(free[s]) - N_[s + "Arm"]) * 1000).round(0))

def weights(o):
    nm = {g.index: g.name.split(":")[-1] for g in o.vertex_groups}; W = np.zeros((len(o.data.vertices), len(DEF)))
    for v in o.data.vertices:
        for g in v.groups:
            b = nm.get(g.group, ""); b = ALIAS.get(b, b)
            if b in IX: W[v.index, IX[b]] += g.weight
    return W
def only(n, **k): W = np.zeros((n, len(DEF))); [W.__setitem__((slice(None), IX[b]), v) for b, v in k.items()]; return W
def smooth(x, E_, n):
    d = np.bincount(E_.ravel(), minlength=len(x)).astype(float); x = np.array(x, float)
    for _ in range(n):
        a = np.zeros_like(x); np.add.at(a, E_[:, 0], x[E_[:, 1]]); np.add.at(a, E_[:, 1], x[E_[:, 0]]); x = .5 * x + .5 * (a.T / np.maximum(d, 1)).T
    return x
def bind(o, W):
    k = np.argsort(-W, 1)[:, 4:]; W = W.copy(); np.put_along_axis(W, k, 0, 1); W[W.sum(1) < 1e-6, IX["Hips"]] = 1; W[W < .01] = 0; W /= W.sum(1, keepdims=True); V = co(o); M = np.einsum("nb,bij->nij", W, UN); X = np.linalg.solve(M, np.c_[V, np.ones(len(V))][..., None])[:, :3, 0]
    GEO[o.name] = (o, W, X)
# ------------------------------------------------------------------ painting on a garment: every texel knows its place (and any other value of the vertices)
def raster(tri_uv, tri_val, size, h=None):
    h = h or size; P = np.zeros((h, size, tri_val.shape[2]), np.float32); M = np.zeros((h, size), bool)
    for a, val in zip(tri_uv * (size, h), tri_val):
        lo = np.maximum(np.floor(a.min(0) - 1.5).astype(int), 0); hi = np.minimum(np.ceil(a.max(0) + 1.5).astype(int), (size - 1, h - 1)); X, Y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1)); d = (a[1, 1] - a[2, 1]) * (a[0, 0] - a[2, 0]) + (a[2, 0] - a[1, 0]) * (a[0, 1] - a[2, 1])
        if abs(d) < 1e-9 or not X.size: continue
        w0 = ((a[1, 1] - a[2, 1]) * (X + .5 - a[2, 0]) + (a[2, 0] - a[1, 0]) * (Y + .5 - a[2, 1])) / d; w1 = ((a[2, 1] - a[0, 1]) * (X + .5 - a[2, 0]) + (a[0, 0] - a[2, 0]) * (Y + .5 - a[2, 1])) / d; w = np.stack((w0, w1, 1 - w0 - w1), -1); e = 1.6 / max(np.sqrt(abs(d)), 1.6); q = (w > -e).all(-1); inn = (w >= 0).all(-1); q &= inn | ~M[Y, X]; P[Y[q], X[q]] = w[q] @ val; M[Y[q], X[q]] |= inn[q]
    return P, M
def image(name, C_, linear=True, alpha=None, data=False):
    if linear: C_ = np.where(C_ < .0031308, C_ * 12.92, 1.055 * np.maximum(C_, 1e-9) ** (1 / 2.4) - .055)
    h, w = C_.shape[:2]; im = bpy.data.images.new(WHO + "_" + name, w, h, alpha=alpha is not None, is_data=data); im.pixels.foreach_set(np.concatenate((C_, (np.ones((h, w)) if alpha is None else alpha)[..., None]), 2).astype(np.float32).ravel()); return store(im)
def store(im): im.filepath_raw = os.path.join(TEX, im.name + ".png"); im.file_format = "PNG"; im.save(); return im
def words(txt, bold=.03):
    """Coverage picture of a word, 0..1, cropped to the letters."""
    cu = bpy.data.curves.new("t", "FONT"); cu.body = txt; cu.offset = bold; cu.space_character = 1.06; o = bpy.data.objects.new("t", cu); sc.collection.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles(); V = np.array([v.co[:2] for v in me.vertices]); T = np.array([t.vertices[:] for t in me.loop_triangles]); bpy.data.objects.remove(o)
    lo, hi = V.min(0), V.max(0); V = (V - lo) / (hi - lo); w = 1024; h = int(w * (hi - lo)[1] / (hi - lo)[0]); h = min(h, 2048); m = np.zeros((h, w), bool)
    for t in T:
        a = V[t] * (w, h); l, u = np.maximum(np.floor(a.min(0)).astype(int), 0), np.minimum(np.ceil(a.max(0)).astype(int), (w - 1, h - 1)); X, Y = np.meshgrid(np.arange(l[0], u[0] + 1), np.arange(l[1], u[1] + 1)); g = lambda p, q: (q[0] - p[0]) * (Y + .5 - p[1]) - (q[1] - p[1]) * (X + .5 - p[0]); e = np.stack((g(a[0], a[1]), g(a[1], a[2]), g(a[2], a[0]))); m[Y, X] |= (e >= 0).all(0) | (e <= 0).all(0)
    return m.astype(np.float32), w / h
def decal(m, u, v):                                                             # u, v 0..1 over the word
    h, w = m.shape; ok = (u > 0) & (u < 1) & (v > 0) & (v < 1); x, y = np.clip(u * w - .5, 0, w - 1.001), np.clip(v * h - .5, 0, h - 1.001); i, j = x.astype(int), y.astype(int); a, b = x - i, y - j; i1, j1 = np.minimum(i + 1, w - 1), np.minimum(j + 1, h - 1); return ok * ((m[j, i] * (1 - a) + m[j, i1] * a) * (1 - b) + (m[j1, i] * (1 - a) + m[j1, i1] * a) * b)
mix = lambda c, col, w: c * (1 - w[..., None]) + np.array(col) * w[..., None]; line = lambda d, w, s=.0008: ss(w + s, w - s, np.abs(d))
def uvs(o): me = o.data; me.calc_loop_triangles(); uv = np.empty(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2) % 1.0000001; T = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("loops", T); L = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", L); T = T.reshape(-1, 3); return uv[T], L[T]
def uv_normal(hi, low, name, size):
    """Folds of the fine cloth as a normal map for the light one; both share the same UVs, so nothing can be missed."""
    n = np.empty(len(hi.data.vertices) * 3, np.float32); hi.data.vertex_normals.foreach_get("vector", n); uv, T = uvs(hi); Nh = unit(raster(uv, n.reshape(-1, 3)[T], size)[0].astype(float)); me = low.data; me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.calc_tangents(uvmap="UVMap"); me.calc_loop_triangles(); L = np.array([t.loops[:] for t in me.loop_triangles]); g = lambda k, d: (lambda a: (me.loops.foreach_get(k, a), a.reshape(-1, d))[1])(np.empty(len(me.loops) * d, np.float32)); N0, T0_, S = g("normal", 3), g("tangent", 3), g("bitangent_sign", 1); u2 = np.empty(len(me.loops) * 2); me.uv_layers["UVMap"].data.foreach_get("uv", u2); u2 = u2.reshape(-1, 2) % 1.0000001
    P, M = raster(u2[L], np.c_[N0, T0_, S * np.cross(N0, T0_)][L], size); N1, T1, B1 = [unit(P[..., i:i + 3].astype(float)) for i in (0, 3, 6)]; q = np.stack([(Nh * k).sum(-1) for k in (T1, B1, N1)], -1); q[..., 2] = np.maximum(q[..., 2], .3); q = unit(q); q[(np.abs(Nh).sum(-1) < .1) | ~M] = (0, 0, 1); me.free_tangents(); return image(name, q * .5 + .5, linear=False, data=True)
MX = -1 if BAT and PL["hand"] == "left" else 1                                    # left-hand batters are built right-handed and mirrored by the game: their letters are painted mirrored
def small_badge(c, u, v, on, r):                                                 # what stands inside the shield
    des = KIT.get("design"); T = KIT["trim"]; seg = lambda a, b, th: (lambda t: ss(th + .0003, th - .0003, np.hypot(u - a[0] - t * (b[0] - a[0]), v - a[1] - t * (b[1] - a[1]))))(np.clip(((u - a[0]) * (b[0] - a[0]) + (v - a[1]) * (b[1] - a[1])) / ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2), 0, 1))
    if des == "comet": S_ = [((.004, -.006), (.004, -.0059), .0044), ((.002, -.002), (-.011, .013), .0011), ((-.001, -.007), (-.013, .005), .0008), ((.006, .0), (-.003, .013), .0008)]
    elif des == "rain": S_ = [((x_, z_), (x_ + .0030, z_ + .0085), .0012) for x_, z_ in ((-.010, .002), (-.002, .003), (.006, .002), (-.006, -.011), (.002, -.013))]
    elif des == "bolt": S_ = [((.005, .013), (-.006, -.0005), .0016), ((-.006, -.0005), (.006, .0015), .0016), ((.006, .0015), (-.004, -.014), .0016)]
    elif des == "kite": S_ = [((0, .013), (.0085, .003), .0011), ((.0085, .003), (0, -.013), .0011), ((0, -.013), (-.0085, .003), .0011), ((-.0085, .003), (0, .013), .0011), ((0, .013), (0, -.013), .0006), ((-.0085, .003), (.0085, .003), .0006)]
    else: return c
    for a, b, th in S_: c = mix(c, T, seg(a, b, th) * on * (r < .0168))
    return c
def back_panel(V, uv, T, size, top):
    """Width of the back piece of the shirt where the number stands, the same to both sides of the spine: the piece is found from the layout, not from the body."""
    key = np.c_[T.reshape(-1, 1), np.round(uv.reshape(-1, 2) * 1e5)].astype(np.int64); _, k = np.unique(key, axis=0, return_inverse=True); k = k.reshape(-1, 3); L = np.arange(k.max() + 1)
    while True:
        m = L[k].min(1); N = L.copy(); np.minimum.at(N, k.ravel(), np.repeat(m, 3))
        if (N == L).all(): break
        L = N
    X = V[T.ravel()].reshape(-1, 3, 3); mid = X.mean(1); q = np.where(mid[:, 1] > .02)[0]; lab = L[k[:, 0]]; me_ = lab[q[np.argmin(np.hypot(mid[q, 0], mid[q, 2] - (top - .26)))]]; P = X[lab == me_].reshape(-1, 3); half = []
    for z0 in np.arange(top - .372, top - .147, .015): b = P[np.abs(P[:, 2] - z0) < .012]; half.append(min(b[:, 0].max(), -b[:, 0].min()))
    say("back panel half widths mm", [int(h * 1000) for h in half]); return 2 * min(half)
def soft_white(o, name, size=2048):
    """Plain white cloth with nothing but soft shade in the folds: the game multiplies the club colour over it."""
    me = o.data; V = co(o); n = np.empty(len(V) * 3, np.float32); me.vertex_normals.foreach_get("vector", n); n = n.reshape(-1, 3); uv, T = uvs(o); tree = BVHTree.FromPolygons(V.tolist(), T.tolist()); ray = unit(np.random.default_rng(1).normal(size=(24, 3))); reach = .05; ao = np.zeros(len(V))
    for i in range(len(V)): ao[i] = np.mean([1 if h is None else h / reach for h in (tree.ray_cast(Vector(V[i] + n[i] * .0008), Vector(q), reach)[3] for q in unit(ray + n[i] * 1.02))])
    E_ = np.array([e.vertices[:] for e in me.edges]); ao = smooth(ao, E_, 14); hi = np.percentile(ao, 75); import bmesh; bm = bmesh.new(); bm.from_mesh(me); W = weights(o); arm = sum(W[:, IX[b]] for b in ("LeftArm", "RightArm", "LeftForeArm", "RightForeArm")) > .5; nd = np.full(len(V), .1)
    for part in (arm, ~arm):                                                    # a cuff marks only the sleeve, not the side it hangs against
        rim = [e.verts[0].co.lerp(e.verts[1].co, t) for e in bm.edges if e.is_boundary and part[e.verts[0].index] for t in (0, .25, .5, .75)]; kd = KDTree(max(len(rim), 1)); [kd.insert(v, i) for i, v in enumerate(rim)]; kd.balance()
        for i in np.where(part)[0] if rim else (): nd[i] = min(kd.find(V[i])[2], .1)
    bm.free()
    P, M = raster(uv, np.c_[ao, nd][T], size); a, d = P[..., 0].astype(float), P[..., 1].astype(float); c = np.array(KIT["main"], float) * ((.74 + .26 * np.clip((a / hi - .35) / .65, 0, 1)) * (1 - .16 * line(d - .018, .0009, .0009)))[..., None]   # a stitched line beside collar, cuffs and hems
    for _ in range(10):
        F_ = np.zeros_like(c); q = np.zeros(M.shape)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)): m_ = np.roll(M, d, ax); F_ += np.roll(c, d, ax) * m_[..., None]; q += m_
        g = ~M & (q > 0); c[g] = F_[g] / q[g][:, None]; M = M | g
    c[~M] = c[M].mean(0); return image(name, c)
def jersey_colour(o, size=2048):
    if PLAIN: return soft_white(o, "Jersey", size)
    V = co(o); W = weights(o); arm = [sum(W[:, IX[s + b]] for b in ("Arm", "ForeArm")) for s in ("Left", "Right")]; al = np.zeros(len(V)); ay = np.zeros(len(V)); side = V[:, 0] > 0
    for s, q in (("Left", side), ("Right", ~side)): a, e = C[s + "Arm"], C[s + "ForeArm"]; d = unit(e - a); t = (V - a) @ d; al[q] = t[q]; ay[q] = (V[:, 1] - (a[1] + t * d[1]))[q]
    E_ = np.array([e.vertices[:] for e in o.data.edges]); aw = smooth(np.where(side, *arm), E_, 40); q = (aw[E_[:, 0]] - .5) * (aw[E_[:, 1]] - .5) < 0; f = ((.5 - aw[E_[q, 0]]) / (aw[E_[q, 1]] - aw[E_[q, 0]]))[:, None]; seam = V[E_[q, 0]] * (1 - f) + V[E_[q, 1]] * f; ks = KDTree(len(seam)); [ks.insert(v, i) for i, v in enumerate(seam)]; ks.balance(); sd = np.array([min(ks.find(v)[2], .1) for v in V]) * np.sign(aw - .5); import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); neck = np.array([e.verts[0].co.lerp(e.verts[1].co, t) for e in bm.edges if e.is_boundary and all(v.co.z > 1.30 and abs(v.co.x) < .15 for v in e.verts) for t in np.linspace(0, 1, 16)]); bm.free(); kd = KDTree(len(neck)); [kd.insert(v, i) for i, v in enumerate(neck)]; kd.balance(); nd = np.array([min(kd.find(v)[2], .2) for v in V])
    uv, T = uvs(o); P, M = raster(uv, np.c_[V, aw, al, ay, nd, sd][T], size); x, y, z, aw, al, ay, nd, sd = np.moveaxis(P.astype(float), 2, 0); c = np.tile(np.array(KIT["main"], float), (size, size, 1)); torso = ss(.55, .45, aw); front = (y < 0) * torso; back = (y > .0) * torso; cuff = V[:, 2][W[:, IX["LeftArm"]] > .5].min(); cu = al[(aw > .6) & M].max()
    tone = ss(.0, .02, (z - 1.12 + .45 * np.abs(x)) % .060) * ss(.060, .040, (z - 1.12 + .45 * np.abs(x)) % .060); c = c * (1 - .13 * tone * ss(1.36, 1.05, z))[..., None]
    DES = KIT.get("design", "lance"); badge = None; top_ = float(V[(np.abs(V[:, 0]) < .03) & (V[:, 1] > 0)][:, 2].max())
    if DES == "lance":
        # lance: shaft from the hem to the chest with a leaf-shaped point, on the player's right side, repeated on the back so it wraps the same side
        x0 = x + .128; tip = 1.325; h_ = tip - z; leaf = np.where((h_ > 0) & (h_ < .115), .0165 * np.sin(np.pi * np.clip(h_ / .115, 0, 1) ** .72), 0); shaft = np.where(h_ >= .105, .0048, 0); w_ = np.maximum(leaf, shaft); g_ = (np.abs(h_ - .118) < .0045) * .019; w_ = np.maximum(w_, g_); e = np.abs(x0) - w_; on = (w_ > 0) * front
        c = mix(c, KIT["dark"], ss(.0036, .0026, e) * on); c = mix(c, KIT["trim"], ss(.0005, -.0005, e) * on); c = mix(c, KIT["dark"], line(x0, .0007) * (leaf > .006) * front)
    if DES == "tides":                                                          # deep teal running down into aqua; three white waves above the hem, right round the body
        an = np.arctan2(x / .19, -(y + .02) / .125); lo = V[:, 2].min(); c = mix(c, KIT["light"], ss(1.24, lo + .05, z) * .92 * torso)
        for k_, (up, am, th, ph) in enumerate(((.085, .0085, .0034, 0.), (.112, .0075, .0024, .9), (.135, .0065, .0015, 1.8))): wv = lo + up + am * np.sin(an * 11 + ph); c = mix(c, KIT["trim"], line(z - wv, th) * torso)
    if DES == "foxes":                                                          # orange raglan shoulders; a fox's face in thin lines on the front
        rag = np.abs(x) - (.078 + (top_ - z) * .52); yk = (z > top_ - .19) * 1.; c = mix(c, KIT["sleeve"], ss(-.0008, .0008, rag) * yk); c = mix(c, KIT["letters"], line(rag, .0014) * yk * torso * (z > top_ - .185))
        ax_, zz = np.abs(x) / .86, (z - (top_ - .385)) / .86; PT = dict(a=(0, .055), b=(.034, .062), c=(.088, .122), d=(.104, .020), e=(0, -.105), f=(.030, -.038), g=(.030, .012), h=(.074, .034), i=(.040, .008), j=(0, -.076), k=(.011, -.076))
        for p_, q_, th in (("a", "b", .0013), ("b", "c", .0013), ("c", "d", .0013), ("d", "e", .0013), ("d", "f", .0009), ("f", "k", .0009), ("h", "i", .0017), ("b", "g", .0009), ("g", "f", .0009), ("j", "k", .0013)):
            u0, v0 = PT[p_]; du, dv = PT[q_][0] - u0, PT[q_][1] - v0; t_ = np.clip(((ax_ - u0) * du + (zz - v0) * dv) / (du * du + dv * dv), 0, 1); c = mix(c, KIT["trim"], ss(th + .0006, th - .0004, np.hypot(ax_ - u0 - t_ * du, zz - v0 - t_ * dv)) * front)
    if DES == "claws":                                                          # tone-on-tone claw marks torn across the chest and round the back
        for g0, z0 in ((-.02, 1.20), (.035, .985)):
            for k_ in range(4):
                a_ = (x * .80 + (z - z0) * .60) * np.where(y > .0, -1, 1) + .0; b_ = x * -.60 * np.where(y > .0, -1, 1) + (z - z0) * .80 + (k_ - 1.5) * .034 + a_ * a_ * .9; L_ = .125 - abs(k_ - 1.4) * .022; w_ = .0075 * np.clip(1 - np.abs(a_ - g0) / L_, 0, 1) ** .75; c = mix(c, KIT["light"], ss(.0006, -.0006, np.abs(b_) - w_) * (w_ > 0) * torso)
    if DES == "comet":                                                          # crimson falling into purple; a comet across the chest
        lo = V[:, 2].min(); c = mix(c, KIT["light"], ss(1.30, lo + .10, z) * torso); p0, p1 = np.array((.050, top_ - .400)), np.array((-.150, top_ - .165)); d = p1 - p0; Lc = np.hypot(*d); d = d / Lc; t_ = (x - p0[0]) * d[0] + (z - p0[1]) * d[1]; b_ = -(x - p0[0]) * d[1] + (z - p0[1]) * d[0] + .10 * np.clip(t_, 0, 1) ** 2; q = np.clip(t_ / Lc, 0, 1)
        for off, w0, a_, end in ((0, .0125, .95, 1.), (.55, .0050, .8, .74), (-.55, .0050, .8, .82), (1., .0030, .7, .5), (-1., .0030, .7, .58)): w_ = w0 * (1 - .55 * q / end) * (q < end) * (t_ > 0); c = mix(c, KIT["trim"], ss(.0006, -.0006, np.abs(b_ - off * (.010 + .022 * q)) - w_) * (w_ > 0) * front * a_ * np.clip(1 - q / end, 0, 1) ** .7)
        c = mix(c, KIT["letters"], ss(.0170, .0160, np.hypot(t_, b_)) * front)
    if DES == "rain":                                                           # slanting rain, thicker towards the hem
        an = np.arctan2(x / .19, -(y + .02) / .125) * .155; u_ = an + z * .36; k_ = np.floor(u_ / .0135); h1 = np.modf(np.abs(np.sin(k_ * 12.9898) * 43758.5453))[0]; v_ = np.modf(np.abs(z / (.070 + .050 * h1) + h1 * 7))[0]; f_ = np.abs(u_ / .0135 - k_ - .5) * .0135; w_ = .00125 * np.clip(v_ / .5, 0, 1) * (v_ < .5); c = mix(c, KIT["light"], ss(.0005, -.0003, f_ - w_) * (w_ > 0) * torso * ss(top_ - .10, top_ - .42, z))
    if DES == "bolt":                                                           # a lightning band across the chest, thinning out at the sides
        PT = np.array(((-.20, -.062), (.030, .052), (.010, .012), (.20, .062), (-.030, -.052), (-.010, -.012))); zz = z - (top_ - .375); e_ = np.full(x.shape, 9.); in_ = np.zeros(x.shape, bool)
        for (u0, v0), (u1, v1) in zip(PT, np.roll(PT, -1, 0)): t_ = np.clip(((x - u0) * (u1 - u0) + (zz - v0) * (v1 - v0)) / ((u1 - u0) ** 2 + (v1 - v0) ** 2), 0, 1); e_ = np.minimum(e_, np.hypot(x - u0 - t_ * (u1 - u0), zz - v0 - t_ * (v1 - v0))); in_ ^= ((v0 > zz) != (v1 > zz)) & (x < (u1 - u0) * (zz - v0) / (v1 - v0 + 1e-12) + u0)
        c = mix(c, KIT["dark"], ss(.0006, -.0006, np.where(in_, -e_, e_)) * (y < .0) * torso)
    if DES == "kite":                                                           # sky blue rising from the hem; a red kite flying across the chest, its tail curling to the hip
        lo = V[:, 2].min(); c = mix(c, KIT["trim"], ss(lo + .20, lo + .02, z) * .9 * torso); an_ = np.radians(-38); cx, cz = -.045, top_ - .270; u_ = (x - cx) * np.cos(an_) - (z - cz) * np.sin(an_); v_ = (x - cx) * np.sin(an_) + (z - cz) * np.cos(an_); h_ = np.where(v_ > 0, .058, .092); d_ = np.abs(u_) / .050 + np.abs(v_) / h_ - 1
        c = mix(c, KIT["light"], ss(.02, -.01, d_) * front); c = mix(c, KIT["main"], np.maximum(line(u_, .0011), line(v_, .0011)) * (d_ < -.04) * front)
        t_ = -(v_ + .092); sw = .016 * np.sin(np.clip(t_, 0, 1) * 48) * np.clip(t_ / .05, 0, 1); c = mix(c, KIT["light"], line(u_ - sw, .0016) * (t_ > -.002) * (t_ < .20) * front)
        for tb in (.045, .095, .145): sb = .016 * np.sin(tb * 48) * min(1, tb / .05); a_, b_ = np.abs(t_ - tb), np.abs(u_ - sb); c = mix(c, KIT["light"], ss(.0006, -.0006, a_ - b_ * .55) * (b_ < .012) * (t_ > 0) * front)
    # sleeves, cuffs, collar
    c = mix(c, KIT.get("sleeve", KIT["dark"]), ss(-.001, .001, sd)); c = mix(c, KIT["trim"], line(al - cu + .030, .0032) * (aw > .6)); c = mix(c, KIT.get("collar", KIT["dark"]), ss(.0215, .0200, nd)); c = mix(c, KIT["trim"], line(nd - .0245, .0016))
    # badge: shield with an upright lance
    u, v = MX * (x - .078), z - 1.262; r = np.where(v > 0, np.maximum(np.abs(u) * 1.02, v * .92), np.maximum(np.abs(u) * 1.02, np.hypot(u * .75, v * .78))); c = mix(c, KIT["trim"], ss(.0215, .0207, r) * front); c = mix(c, KIT["dark"], ss(.0188, .0180, r) * front); badge = DES; lw = np.where((v > .002) & (v < .0150), .0042 * np.sin(np.pi * np.clip((.0150 - v) / .013, 0, 1) ** .7), np.where((v <= .002) & (v > -.016), .0010, 0)); 
    if DES == "lance": c = mix(c, KIT["trim"], ss(.0003, -.0003, np.abs(u) - lw) * (lw > 0) * front * (r < .018)); c = mix(c, KIT["trim"], line(v + .001, .0007, .0003) * (np.abs(u) < .009) * front)
    if DES == "foxes":                                                          # small fox head
        w_ = np.abs(u); head = np.maximum(-v - .0125 + w_ * 1.25, v - .0125 + np.abs(w_ - .0088) * 1.9 * (v > .0035) + (v <= .0035) * 0); head = np.maximum(head, w_ - .0125); head = np.maximum(head, (v - .0045) - np.maximum(0, .0075 - np.abs(w_ - .0088) * 1.7)); c = mix(c, KIT["trim"], ss(.0004, -.0004, head) * front * (r < .0165)); eye_ = np.hypot(w_ - .0052, (v - .0005) * 1.6) - .0014; c = mix(c, KIT["dark"], ss(.0003, -.0003, eye_) * front)
    if DES == "claws":
        for q in (-.0085, 0., .0085): e_ = u - q - v * .32; w_ = .0024 * np.clip(1 - np.abs(v) / .0145, 0, 1) ** .6; c = mix(c, KIT["trim"], ss(.0003, -.0003, np.abs(e_) - w_) * (w_ > 0) * front * (r < .0168))
    if DES == "tides":
        for q, col in ((.0055, KIT["trim"]), (-.0010, KIT["light"]), (-.0075, KIT["trim"])): c = mix(c, col, line(v - q - .0022 * np.sin(u * 2 * np.pi / .0125), .0011, .0003) * front * (r < .0168))
    c = small_badge(c, u, v, front, r)
    # name and number on the back, maker on the sleeves
    top = float(V[(np.abs(V[:, 0]) < .03) & (V[:, 1] > 0)][:, 2].max()); m, r_ = words(SHIRT["name"].upper()); hh = .046; ww = min(hh * r_, .19 if DES == "foxes" else .27); hh = min(hh, ww / r_ * 1.15); c = mix(c, KIT["letters"], decal(m, (-MX * x + ww / 2) / ww, (z - (top - .115)) / hh) * back); m, r_ = words(str(SHIRT["number"]), .045); hh = .225; ww = hh * r_
    if PL["macro"]["gender"] < .5 or PL.get("fit_number"): ww = min(ww, back_panel(V, uv, T, size, top) * .76); hh = min(hh, ww / r_ * 1.12)   # a narrower back: 12 % of the panel stays free on each side
    c = mix(c, KIT["letters"], decal(m, (-MX * x + ww / 2) / ww, (z - (top - .147 - hh)) / hh) * back)
    m, r_ = words("KESTREL"); ww = .062; hh = ww / r_; sy = np.where(x > 0, ay, -ay); c = mix(c, KIT.get("maker", KIT["letters"]), decal(m, (MX * sy + ww / 2) / ww, (cu - .075 - al) / hh + .5) * (aw > .6) * (np.abs(x) > .20)); say("shirt back top %.3f sleeve %.3f" % (top, cu)); return image("Jersey", c)
# ------------------------------------------------------------------ baking
QUICK = "--quick" in A                                                          # for looking at the hair only: other pictures come from the last run
def kept(name):
    f = os.path.join(TEX, WHO + "_" + name + ".png")
    if QUICK and os.path.exists(f): im = bpy.data.images.load(f); im.name = WHO + "_" + name; im.colorspace_settings.name = "Non-Color" if "normal" in name else "sRGB"; return im
def ribbons(name, P, w, col, ref=None):
    """Hair strands as thin flat strips facing away from the skin, so they can be baked."""
    m, n = P.shape[:2]; t = np.gradient(P, axis=1); N0 = ref if ref is not None else unit(P - np.array((0, -.03, 1.6))); s = unit(np.cross(t, N0)) * w / 2; V = np.stack((P - s, P + s), 2).reshape(-1, 3); i = (np.arange(m)[:, None] * n + np.arange(n - 1)).ravel() * 2; F = np.stack((i, i + 1, i + 3, i + 2), 1); me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.ravel().astype(np.int32)); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype=np.int32)); me.update(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(glow(name, col)); return o
def glow(name, col): m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o.inputs[0]); return m
def emit_base(mat):                                                             # the material shows its plain colour; returns the way back
    nt = mat.node_tree; p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"); e = nt.nodes.new("ShaderNodeEmission"); l = p.inputs["Base Color"].links
    if l: nt.links.new(l[0].from_socket, e.inputs[0])
    else: e.inputs[0].default_value = p.inputs["Base Color"].default_value
    nt.links.new(e.outputs[0], out.inputs[0]); return lambda: nt.links.new(p.outputs[0], out.inputs[0])
def fill_scalp(o, im):
    """Skin that shows between painted hairs (a parting, thin spots) takes the hair colour; the hairline itself stays as it is."""
    n = im.size[0]; px = np.empty(n * n * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(n, n, 4); uv, T = uvs(o); V = co(o); P, M = raster(uv, V[T], n); x, y, z = np.moveaxis(P, 2, 0); core, brow = M & (z > 1.700), M & (z > 1.645) & (z < 1.660) & (y < -.125)
    if core.sum() < 50 or brow.sum() < 50: return say("scalp not filled")
    hc, sc_ = np.median(px[core][:, :3], 0), np.median(px[brow][:, :3], 0); hair_ = (np.linalg.norm(px[..., :3] - hc, axis=2) < .6 * np.linalg.norm(px[..., :3] - sc_, axis=2)) & M; h = hair_
    def grow_(a):
        b = a.copy(); b[1:] |= a[:-1]; b[:-1] |= a[1:]; b[:, 1:] |= a[:, :-1]; b[:, :-1] |= a[:, 1:]; return b
    for _ in range(18): h = grow_(h)
    e = ~h & M
    for _ in range(18): e = grow_(e)
    fill = M & ~e & ~hair_ & ((z > 1.695) | (z > 1.660) & (y > -.04) & (PL["hair"]["style"] in ("side_part", "long_back", "tied")) | (z > 1.672) & (np.abs(x - .030) < .014) & (PL["hair"]["style"] == "side_part")); R = np.random.default_rng(5); px[fill, :3] = hc * R.uniform(.85, 1.1, (int(fill.sum()), 1)); im.pixels.foreach_set(px.ravel()); im.update(); store(im); say("scalp filled, pixels", int(fill.sum()))
def bake(low, highs, kind, name, size, dist=.004):
    im = bpy.data.images.new(WHO + "_" + name, size, size, is_data=kind == "NORMAL"); m = bpy.data.materials.new("bake"); m.use_nodes = True; t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im; m.node_tree.nodes.active = t; t.select = True; low.data.materials.clear(); low.data.materials.append(m); vis = {o: o.hide_render for o in sc.objects}
    for o in sc.objects: o.hide_render = o is not low and o not in highs
    select(low, *highs, active=low); bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=dist, max_ray_distance=dist * 2.5, margin=12, normal_space="TANGENT"); [setattr(o, "hide_render", v) for o, v in vis.items()]; low.data.materials.clear(); say("baked", name); return store(im)
def material(name, col, nrm=None, rough=.6, alpha=False, spec=.4):
    m = bpy.data.materials.new(WHO.title() + "_" + name); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]; p.inputs["Roughness"].default_value = rough; p.inputs["Specular IOR Level"].default_value = spec
    if isinstance(col, bpy.types.Image):
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = col; nt.links.new(t.outputs[0], p.inputs["Base Color"])
        if alpha: nt.links.new(t.outputs[1], p.inputs["Alpha"]); m.surface_render_method = "DITHERED"
    else: p.inputs["Base Color"].default_value = (*col, 1)
    if nrm: t = nt.nodes.new("ShaderNodeTexImage"); t.image = nrm; q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t.outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], p.inputs["Normal"])
    return m
def dress(o, m): o.data.materials.clear(); o.data.materials.append(m); o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons)); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
# ------------------------------------------------------------------ hair
def strand(name):
    o = O.get(name)
    if not o: return None
    c = o.data; n = len(c.curves); p = np.empty(len(c.points) * 3, np.float32); c.attributes["position"].data.foreach_get("vector", p); return p.reshape(n, -1, 3).astype(float)
def outward(Q): return unit(Q - np.stack((Q[..., 0] * 0, np.full(Q.shape[:-1], -.035), np.clip(Q[..., 2], 1.40, 1.615)), -1))
def cards(name, layers, texname, strips, W, mat, off=(), tie=None, roll_=.12):
    """layers: (strands, number of cards, points along a card, width factor, lift); off: (tree, distance) to stay away from; tie: height over the band's middle -> its half height"""
    R = np.random.default_rng(3); VV, FF, UU, NN = [], [], [], []; base = 0
    for S, count, pts, wf, lift in layers:
        n = S.shape[1]; k = [int(n * q) for q in (.25, .6)] + [n - 1]; f = S[:, k].reshape(len(S), -1) / math.sqrt(3); order = R.permutation(len(S))[:16000]; f_ = f[order]; lo, hi = .002, .06
        for _ in range(9):                                                      # spread the cards evenly
            rad = (lo + hi) / 2; left = np.ones(len(f_), bool); pick = []
            for i in range(len(f_)):
                if left[i]: pick.append(i); left &= ((f_ - f_[i]) ** 2).sum(1) > rad * rad
                if len(pick) > count * 1.3: break
            lo, hi = (rad, hi) if len(pick) > count else (lo, rad)
        for i in pick:
            d = ((f_ - f_[i]) ** 2).sum(1); q = np.argsort(d)[:24]; q = q[d[q] < (rad * .8) ** 2]; P = S[order[q]].mean(0); x = np.linspace(0, n - 1, pts); j = np.minimum(x.astype(int), n - 2); Q0 = P
            hit = [k_ for k_ in range(n) if any(t_ is not None and t_.find(P[k_])[2] < d_ for t_, d_ in off)]   # the card stops where it would touch an ear or a lip
            if hit:
                if hit[0] < n * .2: continue
                P = P[np.linspace(0, hit[0] - 1, n).round().astype(int)] if n > 12 else P[:1] + (P - P[:1]) * (hit[0] / n) * .8
            if tie:                                                             # a point on each edge of the band, so the card can bend there
                g = tie[0](P) + np.arange(n) * 1e-7; xs = np.arange(n - 1); c = [k_ + (e - g[k_]) / (g[k_ + 1] - g[k_]) for e in (-tie[1], tie[1]) for k_ in xs[(g[:-1] - e) * (g[1:] - e) < 0]]
                for v in c[:3]: m_ = 1 + np.argmin(np.abs(x[1:-1] - v)); x[m_] = v
                x = np.sort(x); j = np.minimum(x.astype(int), n - 2)
            P = P[j] + (P[j + 1] - P[j]) * (x - j)[:, None]
            N0 = outward(P); t = unit(np.gradient(P, axis=0)); roll = R.normal(0, roll_); s = unit(np.cross(t, N0)); s = s * math.cos(roll) + N0 * math.sin(roll); w = np.clip(rad * wf, *W) * np.interp(np.linspace(0, 1, pts), [0, .15, .7, 1], [.85, 1, .95, .6]); P = P + N0 * lift
            if tie:
                g = np.abs(tie[0](P)); m_ = 1 - ss(tie[1] * 1.05, tie[1] * 2.2, g)
                for v in np.where(m_ > 0)[0]: q0, n0 = B.find_nearest(Vector(P[v]))[:2]; h_ = float((P[v] - np.array(q0)) @ np.array(n0)); P[v] += np.array(n0) * (min(h_, .0015 + i % 5 * .0002) - h_) * m_[v]
            k_ = R.integers(strips); u0, u1 = k_ / strips + .003, (k_ + 1) / strips - .003
            if R.random() < .5: u0, u1 = u1, u0
            VV.append(np.stack((P - s * w[:, None] / 2, P + s * w[:, None] / 2), 1).reshape(-1, 3)); NN.append(np.repeat(unit(N0 + .25 * np.cross(s, t) * np.sign((np.cross(s, t) * N0).sum(1))[:, None]), 2, 0)); a = base + np.arange(pts - 1) * 2; FF.append(np.stack((a, a + 1, a + 3, a + 2), 1)); y = 1 - np.linspace(.01, .99, pts); UU.append(np.stack((np.tile((u0, u1), pts), np.repeat(y, 2)), 1)); base += pts * 2
        say(name, "cards", len(pick), "spacing mm %.1f" % (rad * 1000))
    V, F, U, N1 = [np.concatenate(q) for q in (VV, FF, UU, NN)]; me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist()); l = me.uv_layers.new(name="UVMap"); l.data.foreach_set("uv", U[F.ravel()].astype(np.float32).ravel()); me.polygons.foreach_set("use_smooth", [True] * len(F)); me.normals_split_custom_set_from_vertices(N1.tolist()); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(mat); o["n"] = 1; NRM[name] = N1; return o
NRM = {}
def hair_texture(name, strips, col, dens, size=1024, tip=.35, wide=(.8, 2.0)):
    R = np.random.default_rng(8); A_ = np.zeros((size, size)); L_ = np.zeros((size, size)); Y = np.arange(size); w = size // strips; f = 1 - (Y + .5) / size                                          # f: 0 at the root (top of the picture)
    for k in range(strips):
        for i in range(dens):
            x = w * (.5 + .46 * R.uniform(-1, 1) * (1 if i % 3 else .7)); end = 1 - tip * R.random() ** 1.5; path = k * w + np.clip(x + R.normal(0, w * .05) * np.sin(f * R.uniform(2, 6) + R.uniform(0, 6)) + (w * .5 - x) * f ** 2 * R.uniform(0, .45), 2, w - 3); th = R.uniform(*wide) * np.clip((end - f) / .25, 0, 1) ** .6; b = R.uniform(.55, 1.5)
            for dx in range(-3, 4): X = np.floor(path).astype(int) + dx; cov = np.clip(th - np.abs(X + .5 - path) + .5, 0, 1) * (f < end); X = np.clip(X, k * w, (k + 1) * w - 1); up = cov > A_[Y, X] * .6; L_[Y, X] = np.where(up, b, L_[Y, X]); A_[Y, X] = np.maximum(A_[Y, X], cov)
    from_ = np.where(A_ > .02, L_, 1.); return image(name, from_[..., None] * np.array(col), alpha=A_)
# ------------------------------------------------------------------ build
face = O["Face"]; 
for g in [g for g in face.vertex_groups if g.name.split(":")[-1] not in IX and g.name.split(":")[-1] not in ALIAS and g.name not in ("ears", "lips")]: face.vertex_groups.remove(g)
def grouped(o, name, least=.5):
    g = o.vertex_groups.get(name)
    if not g: return None
    i = [v.index for v in o.data.vertices if any(q.group == g.index and q.weight > least for q in v.groups)]; V = co(o)[i]; t = KDTree(len(V)); [t.insert(v, k) for k, v in enumerate(V)]; t.balance(); say(name, len(V), V.min(0).round(3), V.max(0).round(3)); return t
freeze(face); EARS, LIPS = grouped(face, "ears"), grouped(face, "lips"); [face.vertex_groups.remove(g) for g in list(face.vertex_groups) if g.name in ("ears", "lips")]; FV = co(face); sk = copy(face, "Skin"); sk.data.materials.clear(); sk.name = "Skin"
if BAT:
    import bmesh
    W = weights(sk); V = co(sk); dead = np.zeros(len(V), bool)
    for s in ("Left", "Right"): w = C[s + "Hand"]; f = unit(C[s + "HandMiddle1"] - w); dead |= ((V - w) @ f > -.055) & (sum(W[:, i] for b, i in IX.items() if b.startswith(s + "Hand") or b == s + "ForeArm") > .3)
    bm = bmesh.new(); bm.from_mesh(sk.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(dead)[0]], context="VERTS"); bm.to_mesh(sk.data); bm.free(); say("hand skin removed", int(dead.sum()))
def region(V): face_ = (V[:, 2] > 1.505) & ((V[:, 1] < -.055) | (np.abs(V[:, 0]) > .066)) & (V[:, 2] < 1.665); head = V[:, 2] > 1.505; return np.where(face_, 2, np.where(head, 1, 0))
for part, want in ((0, 2300 if LEAN else 1500 if BAT else 3200), (1, 450 if LEAN else 700), (2, 2500 if LEAN else 4600)):                             # arms and neck, scalp under the hair, face: each gets its own share
    r = region(co(sk)); g = sk.vertex_groups.get("keep") or sk.vertex_groups.new(name="keep"); g.add(list(range(len(r))), 1., "REPLACE"); g.add(np.where(r == part)[0].tolist(), 0., "REPLACE"); sk.data.calc_loop_triangles(); T = np.array([t.vertices[:] for t in sk.data.loop_triangles]); inside = int((r[T] == part).all(1).sum()); decimate(sk, len(T) - inside + want, "keep", True)
sk.name = "Skin"; bpy.ops.object.select_all(action="DESELECT"); select(sk); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
try: bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=.004, rotate=True); say("uv packed")
except Exception as e: say("uv pack failed", e)
bpy.ops.object.mode_set(mode="OBJECT"); tone = lambda k, d: tuple(PL.get(k, {}).get("card", d)); dark = tuple(max(a, b * .85) for a, b in zip((.010, .0065, .005), tone("hair", (0, 0, 0)))); extra = []; B = BVHTree.FromPolygons(FV.tolist(), [p.vertices[:] for p in face.data.polygons]); far = lambda t, P, d: np.array([t is None or t.find(q)[2] > d for q in P.reshape(-1, 3)]).reshape(P.shape[:-1]); hair, beard = strand("Hair"), [strand(n) for n in ("Beard", "Moustache", "Philtrum")]; beard = [b for b in beard if b is not None]
def clean_front(S):
    """No loose marks on the forehead: strands start on a smooth hairline and end before they hang below it."""
    f = (S[:, 0, 1] < -.06) & (S[:, 0, 2] > 1.60) & (np.abs(S[:, 0, 0]) < .045); xb = np.linspace(-.045, .045, 16); h = np.array([np.percentile(S[f & (np.abs(S[:, 0, 0] - x_) < .006), 0, 2], 6) if (f & (np.abs(S[:, 0, 0] - x_) < .006)).sum() > 8 else np.nan for x_ in xb])
    if np.isnan(h).all(): return S
    ok = ~np.isnan(h); h = np.interp(xb, xb[ok], h[ok]); h = np.convolve(np.pad(h, 1, mode="edge"), (.25, .5, .25), "valid"); line_ = np.interp(S[..., 0], xb, h); out_ = f & (S[:, 0, 2] < line_[:, 0]); low = np.where((S[..., 1] < -.06) & (np.abs(S[..., 0]) < .045), line_ - .0015 - S[..., 2], -1).max(1); k = np.where(f & (low > 0), np.clip((S[:, 0, 2] - line_[:, 0] + .0015) / np.maximum(S[:, 0, 2] - S[..., 2].min(1), 1e-5), 0, 1), 1.)
    say("forehead: strands removed", int(out_.sum()), "shortened", int((k < 1).sum())); S = S[:, :1] + (S - S[:, :1]) * k[:, None, None]; return S[~out_ & (k > .15)]
def rooted(S, length, w, name, lift=.0004, col=None):                                     # the first millimetres of every strand, laid on the skin
    P0 = S[:, 0]; near = [B.find_nearest(Vector(p)) for p in P0]; n = np.array([q[1] for q in near]); p = np.array([q[0] for q in near]); length = np.minimum(length, np.linalg.norm(np.diff(S, axis=1), axis=2).sum(1))[:, None]; d = S[:, min(3, S.shape[1] - 1)] - P0; d = unit(d - n * (d * n).sum(1)[:, None]); return ribbons(name, np.stack([p + n * lift + d * length * t for t in (0, .5, 1)], 1), w, col or dark, np.repeat(n[:, None], 3, 1))
hair = hair[far(EARS, hair[:, 0], .0015)]; hair = hair if PL["hair"]["style"] == "side_part" else clean_front(hair); LEN = np.linalg.norm(np.diff(hair, axis=1), axis=2).sum(1); SHORT = np.percentile(LEN, 90) < .05; CROP = PL["hair"]["style"] == "crop"; MID = PL["hair"]["style"] == "side_part"; side_ = strand("Side"); extra.append(rooted(hair, .010, .00020 if SHORT and not CROP else .00035, "RScalp")); fade = strand("Fade"); extra += [rooted(fade, .006, .00014, "RFade")] if fade is not None else []; extra += [rooted(side_, .008, .00030, "RSide")] if side_ is not None else []; BL = PL.get("beard", {}).get("len", 1.); extra += [rooted(b, .0042 if BL < .9 else .0050, .00013 if BL < .9 else .00018, "RBeard%d" % i, col=tone("beard", (.013, .0085, .0065))) for i, b in enumerate(beard)]; br = strand("Brows"); extra.append(ribbons("RBrows", br + outward(br) * .0004, .00009, tone("brow", (.012, .008, .006))))
back = emit_base(face.data.materials[0]); sc.cycles.samples = 12; col = bake(sk, [face] + extra, "EMIT", "Skin", 2048, .0016); back(); fill_scalp(sk, col); [O.remove(o) for o in extra]; sc.cycles.samples = 4; nrm = kept("Skin_normal") or bake(sk, [face], "NORMAL", "Skin_normal", 2048, .0016); dress(sk, material("Skin", col, nrm, .52, spec=.35)); bind(sk, weights(sk)); sk.name = "Skin"
if BAT:                                                                         # the forearm goes slimly into the cuff
    X = GEO["Skin"][2]
    for s in ("Left", "Right"): w = N_[s + "Hand"]; f = unit(N_[s + "HandMiddle1"] - w); q = X - w; d = q @ f; on = (np.linalg.norm(q, axis=1) < .2) & (d > -.150); ax = f * d[:, None]; X[on] = (w + ax + (q - ax) * (1 - .22 * ss(-.150, -.095, d))[:, None])[on]
# clothes
def unpinch(o):
    """Thin pinched folds on the chest and shoulders turn into dark cuts at phone size: smooth them out, leave the collar, armpits and soft folds alone."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); V = np.array([v.co[:] for v in bm.verts]); top = V[:, 2].max(); rim = np.array([v.co[:] for v in bm.verts if v.is_boundary and v.co.z > top - .13 and abs(v.co.x) < .11]); t = KDTree(max(len(rim), 1)); [t.insert(v, i) for i, v in enumerate(rim)]; t.balance(); ax = np.abs(V[:, 0]); area = (V[:, 2] > top - .25) & (ax < .165) | (V[:, 2] > top - .14) & (ax < .21); area &= np.array([t.find(v)[2] is None or t.find(v)[2] > .034 for v in V])
    if PLAIN and o.name.startswith("Jersey"):                                   # on white cloth the crumpled armpits show as well: smooth them too, but not the outside of the sleeve, or the arm comes through
        ed = np.array([v.co[:] for v in bm.verts if v.is_boundary]); t2 = KDTree(len(ed)); [t2.insert(v, i) for i, v in enumerate(ed)]; t2.balance(); pit = np.array([C[q + "Arm"] + np.array((-k * .015, 0, -.105)) for q, k in (("Left", 1), ("Right", -1))]); area |= (np.linalg.norm(V[:, None] - pit[None], axis=2).min(1) < .105) & np.array([t2.find(v)[2] > .015 for v in V])
    if o.name.startswith("Trousers"): area = (V[:, 2] < top - .03) & (V[:, 2] > top - .40)
    m = np.zeros(len(V)); sharp = 0
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > (.9 if o.name.startswith("Trousers") else .45):
            for v in e.verts:
                if area[v.index]: m[v.index] = 1; sharp += 1
    E_ = np.array([[v.index for v in e.verts] for e in bm.edges]); bm.free(); n = np.bincount(E_.ravel(), minlength=len(V)).clip(1)
    def mean(X): Y = np.zeros_like(X); np.add.at(Y, E_[:, 0], X[E_[:, 1]]); np.add.at(Y, E_[:, 1], X[E_[:, 0]]); return Y / (n[:, None] if X.ndim > 1 else n)
    for _ in range(5): m = np.maximum(m, mean(m) > .12)
    for _ in range(6): m = .5 * m + .5 * mean(m)
    if o.name.startswith("Jersey"):                                             # a corner of the hem that stands out like a flap is pushed in to the line of the cloth beside it
        lo = V[:, 2].min(); q = np.where(V[:, 2] < lo + .12)[0]; c0 = np.median(V[q, :2], 0); d = V[q, :2] - c0; r = np.hypot(*d.T); th = np.arctan2(d[:, 1] / .8, d[:, 0]); lim = np.array([np.percentile(r[np.abs((th - t_ + np.pi) % (2 * np.pi) - np.pi) < .30], 70) for t_ in th]) + .010; out = r > lim; fade = ss(lo + .12, lo + .08, V[q, 2]); r2 = np.where(out, r + (lim + np.minimum(r - lim, .02) * .15 - r) * fade, r); V[q, :2] = c0 + d * (r2 / r)[:, None]; say("hem flap points", int(out.sum()), "worst mm %.1f" % ((r - r2).max() * 1000))
    m = (m * area)[:, None]; X = V.copy()
    for _ in range(25 if o.name.startswith("Trousers") else 150): X += (mean(X) - X) * m * .8
    o.data.vertices.foreach_set("co", X.astype(np.float32).ravel()); o.data.update(); say("pinched folds: corners", sharp, "points smoothed", int((m > .1).sum()), "most moved mm %.1f" % (np.linalg.norm(X - V, axis=1).max() * 1000))
for nm, n, mat_rough in (("Jersey", 3300 if LEAN else 4600, .72), ("Trousers", 2800 if LEAN else 3300 if BAT else 4200, .74)):
    hi = O[nm]; freeze(hi); unpinch(hi); low = copy(hi, nm + "_low"); [low.modifiers.remove(m) for m in list(low.modifiers)]; cim = (kept("Jersey") or jersey_colour(hi)) if nm == "Jersey" else None
    if cim is None and PLAIN: cim = soft_white(hi, "Trousers", 1024 if LEAN else 2048)
    if cim is None: src = next(t.image for t in hi.data.materials[0].node_tree.nodes if t.type == "TEX_IMAGE" and "colour" in t.image.name.lower()); cim = bpy.data.images.new(WHO + "_Trousers", *src.size); px = np.empty(src.size[0] * src.size[1] * 4, np.float32); src.pixels.foreach_get(px); cim.pixels.foreach_set(px); store(cim)
    for t in hi.data.materials[0].node_tree.nodes:
        if t.type == "BUMP": t.inputs["Strength"].default_value = 0
    [setattr(m, "show_render", False) for m in hi.modifiers if m.type == "SOLIDIFY"]; decimate(low, n); nim = kept(nm + "_normal") or uv_normal(hi, low, nm + "_normal", 1024); dress(low, material(nm, cim, nim, mat_rough, spec=.25)); bind(low, smooth(weights(low), np.array([e.vertices[:] for e in low.data.edges]), 3)); O.remove(hi); low.name = nm; GEO[nm] = GEO.pop(nm + "_low")
# shoes, laces, socks
sh = O["Shoes"]; freeze(sh); [sh.modifiers.remove(m) for m in list(sh.modifiers)]; src = next(t.image for t in sh.data.materials[0].node_tree.nodes if t.type == "TEX_IMAGE" and "colour" in t.image.name.lower()); px = np.empty(src.size[0] * src.size[1] * 4, np.float32); src.pixels.foreach_get(px); im = bpy.data.images.new(WHO + "_Shoes", *src.size); im.pixels.foreach_set(px); store(im); hi_ = next((t.image for t in sh.data.materials[0].node_tree.nodes if t.type == "TEX_IMAGE" and "height" in t.image.name.lower()), None); nim = None
if hi_: q = np.empty(hi_.size[0] * hi_.size[1] * 4, np.float32); hi_.pixels.foreach_get(q); q = q.reshape(hi_.size[1], hi_.size[0], 4)[..., 0]; gx, gy = np.gradient(q, axis=1), np.gradient(q, axis=0); nn = unit(np.stack((-gx * 2.2, -gy * 2.2, np.ones_like(gx)), -1)); nim = image("Shoes_normal", nn * .5 + .5, linear=False, data=True)
decimate(sh, 1200 if LEAN else 1900); dress(sh, material("Shoes", im, nim, .5)); SW = weights(sh); bind(sh, SW); skd = KDTree(len(sh.data.vertices)); [skd.insert(v, i) for i, v in enumerate(co(sh))]; skd.balance(); near_shoe = lambda V: SW[[skd.find(v)[1] for v in V]]
so = O["Socks"]; freeze(so); [so.modifiers.remove(m) for m in list(so.modifiers)]; decimate(so, 200) if LEAN else None; dress(so, material("Socks", (.62, .63, .62), rough=.9, spec=.2)); bind(so, weights(so))
la = O["Laces"]; la.data.bevel_resolution = 0; bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(la.evaluated_get(bpy.context.evaluated_depsgraph_get())); lo_ = bpy.data.objects.new("Lace", me); lo_.matrix_world = la.matrix_world; sc.collection.objects.link(lo_); bpy.context.view_layer.update(); freeze(lo_); decimate(lo_, 256) if LEAN else None; dress(lo_, material("Lace", (.80, .81, .80), rough=.8, spec=.2)); bind(lo_, near_shoe(co(lo_)))
# eyes: one round low mesh each, picture taken from the detailed eye
eye_im = None
for s, nm in (("L", "LeftEye"), ("R", "RightEye")):
    e = O["Eye" + s]; r = float(np.linalg.norm(co(e, False), axis=1).max()); seg, V, F = 20, [], []; an = np.r_[0, np.radians([10, 20, 30, 42, 58, 78, 100, 130, 165])]; ed = [(-r * math.cos(a), r * math.sin(a)) for a in an]
    for yy, rr in ed:
        for j in range(seg): a = 2 * math.pi * j / seg; V.append((rr * math.sin(a), yy, rr * math.cos(a)))
    for i in range(len(ed) - 1):
        for j in range(seg): F.append((i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j))
    me = bpy.data.meshes.new("LowEye" + s); me.from_pydata(V, [], F); l = me.uv_layers.new(name="UVMap"); Q = np.array(V)[np.array(F).ravel()]; ang = np.arccos(np.clip(-Q[:, 1] / r, -1, 1)); rh = np.hypot(Q[:, 0], Q[:, 2]) + 1e-9; k = ang / math.pi * .98 * .5; l.data.foreach_set("uv", np.stack((.5 + Q[:, 0] / rh * k, .5 + Q[:, 2] / rh * k), 1).astype(np.float32).ravel()); o = bpy.data.objects.new("LowEye" + s, me); sc.collection.objects.link(o); o.matrix_world = e.matrix_world; bpy.context.view_layer.update()
    if eye_im is None: back = emit_base(e.data.materials[0]); sc.cycles.samples = 16; eye_im = bake(o, [e], "EMIT", "Eye", 512, .0015); back(); eye_m = material("Eye", eye_im, rough=.08, spec=.6)
    freeze(o); dress(o, eye_m); bind(o, only(len(V), **{nm: 1}))
# lashes, teeth, tongue, head band
for o in [q for q in list(O) if q.type == "MESH" and any(k in q.name for k in ("eyelash", "teeth", "tongue", "Xtra"))]:
    freeze(o); n0 = tris(o); kind = "Lash" if "eyelash" in o.name else "Band" if "Xtra" in o.name else "Teeth" if "teeth" in o.name else "Tongue"
    if kind == "Lash":
        import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); seen = set(); V, F = [], []; ec = [np.array(O["Eye" + q].matrix_world.translation) for q in "LR"]          # every lash becomes one thin blade
        nth = 0
        for v in bm.verts:
            if v.index in seen: continue
            st, isl = [v], []; seen.add(v.index); nth += 1
            while st: a = st.pop(); isl.append(a); [(seen.add(b.index), st.append(b)) for e in a.link_edges for b in (e.other_vert(a),) if b.index not in seen]
            if nth % (4 if LEAN else 2): continue                                                # every second one, a little wider
            P = np.array([q.co for q in isl]); m = P.mean(0); ax = np.linalg.svd(P - m)[2][0]; t = (P - m) @ ax; a, b = P[t < t.min() + .12 * np.ptp(t)].mean(0), P[t > t.max() - .12 * np.ptp(t)].mean(0); c = ec[0] if m[0] > 0 else ec[1]
            if np.linalg.norm(b - c) < np.linalg.norm(a - c): a, b = b, a
            mid = P[np.abs(t) < .15 * np.ptp(t)].mean(0) if (np.abs(t) < .15 * np.ptp(t)).any() else m; sd = unit(np.cross(b - a, m - c)) * (.0005 if LEAN else .00032); k = len(V); V += [a - sd, a + sd, mid - sd * .8, mid + sd * .8, b]; F += [(k, k + 1, k + 3, k + 2), (k + 2, k + 3, k + 4)]
        bm.free(); q = bpy.data.meshes.new("Lash"); q.from_pydata([tuple(v) for v in V], [], F); q.uv_layers.new(name="UVMap"); q.materials.append(bpy.data.materials.new("x")); o.vertex_groups.clear(); o.data = q; im = None
        dress(o, material("Lash", im or dark, rough=.6, alpha=bool(im), spec=.1))
    else:
        decimate(o, dict(Band=420, Teeth=300 if LEAN else 700, Tongue=60 if LEAN else 150)[kind]); dress(o, material(kind, dict(Band=tuple(PL.get("hair", {}).get("band", (.01, .045, .024))), Teeth=(.62, .56, .46), Tongue=(.30, .08, .07))[kind], rough=.85 if kind == "Band" else .3))
    
    if kind == "Band": import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    say(kind, n0, "->", tris(o)); o.name = kind; bind(o, only(len(o.data.vertices), Head=1))
# hair and beard cards
TIED = PL["hair"]["style"] == "tied"; tail = strand("Tail") if TIED else None; band = None if TIED else GEO.get("Band"); tie = None
if band:                                                                        # the band's own plane, from its points
    q = band[2]; c_, cf = q.mean(0), np.linalg.lstsq(np.c_[q[:, :2] - q.mean(0)[:2], np.ones(len(q))], q[:, 2], rcond=None)[0]; over = lambda P: P[..., 2] - ((P[..., :2] - c_[:2]) @ cf[:2] + cf[2]); tie = (over, float(np.percentile(np.abs(over(q)), 97))); say("band half height mm %.1f" % (tie[1] * 1000))
black = tuple(PL.get("hair", {}).get("card", (.0050, .0036, .0030))); hm = material("Hair", hair_texture("Hair", 8, black, 40 if SHORT else 74, 1024, .8 if SHORT else .75, (.8, 2.0) if SHORT else (.6, 1.5)), rough=.62, alpha=True, spec=.16)
if SHORT: keep_ = LEN > (.0035 if CROP else .0065 if BAT else .0085); hair = hair[keep_]; LEN = LEN[keep_]
depth = np.linalg.norm(hair[:, 8 if hair.shape[1] > 20 else hair.shape[1] // 3] - np.array((0, -.035, 1.615)), axis=1); order = np.argsort(depth); a, b = hair[order[:len(order) // 2]], hair[order[len(order) // 2:]]
hc = cards("Hair", [(a, 360, 3, 2.8, .0), (b, 520, 3, 2.7, .0)] if CROP and (BAT or LEAN) else [(a, 700, 3, 2.6, .0), (b, 1100, 3, 2.4, .0)] if CROP or (SHORT and not MID and not BAT) else [(a, 200, 4, 2.4, .0), (b, 260, 5, 2.0, .0006)] + ([(side_[far(EARS, side_[:, 0], .0015)], 330, 3, 2.4, .0)] if side_ is not None else []) if MID else [(a, 240, 3, 2.0, .0), (b, 480, 3, 1.8, .0)] if SHORT else [(a, 280, 7, 2.2, .0), (b, 530 if TIED and beard else 560, 8, 1.7, .0008)] + ([(tail, 110, 9, 2.2, .0)] if tail is not None else []), "Hair", 8, (.006, .015) if MID or (CROP and (BAT or LEAN)) else (.005, .011) if SHORT else (.006, .016), hm, ((EARS, .003),), tie, .35 if SHORT else .12); V = co(hc); w = ss(1.42, 1.52, V[:, 2]); bind(hc, only(len(V), Head=w, Neck=(1 - w) * .5, Spine2=(1 - w) * .5))
if beard and BL > .3:                                                           # mostly painted on the skin; short thin tufts break the outline
    bm = material("Beard", hair_texture("Beard", 8, tone("beard", (.0075, .0052, .0042)), 26, 512, .8, (.45, 1.1)), rough=.7, alpha=True, spec=.12); short = lambda S, k: S[:, :1] + (S - S[:, :1]) * k
    bc = cards("Beard", [(short(beard[0], .75 if BL < .9 else 1.), 520, 2, 2.0, .0)] + ([(short(beard[1], .6), 130, 2, 1.7, .0)] if len(beard) > 1 else []), "Beard", 8, (.0035, .007), bm, ((LIPS, .0022), (EARS, .002)), None, .5); bind(bc, only(len(bc.data.vertices), Head=1))
def cut(name, hide):
    """Take away the faces of a mesh whose three points are all hidden."""
    import bmesh
    o, W, X = GEO[name]; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); f = [q for q in bm.faces if all(hide[v.index] for v in q.verts)]; bmesh.ops.delete(bm, geom=f, context="FACES_ONLY"); bm.verts.ensure_lookup_table(); lone = [v for v in bm.verts if not v.link_faces]; kp = np.ones(len(X), bool); kp[[v.index for v in lone]] = False
    bmesh.ops.delete(bm, geom=lone, context="VERTS"); bm.to_mesh(o.data); bm.free(); GEO[name] = (o, W[kp], X[kp]); say(name, "hidden faces removed", len(f))
def inner(name, hide, rings=1):                                                  # only points whose neighbours are hidden as well
    E_ = np.array([e.vertices[:] for e in GEO[name][0].data.edges]); h = hide.copy()
    for _ in range(rings): b = h.copy(); np.logical_and.at(b, E_[:, 0], h[E_[:, 1]]); np.logical_and.at(b, E_[:, 1], h[E_[:, 0]]); h = b
    return h
if True:                                                                        # chest skin beside the collar; for batters also the arms inside the sleeves: a swinging arm would push through the cloth
    o, W, X = GEO["Skin"]; jo, JW, JX = GEO["Jersey"]; hide = np.zeros(len(X), bool); w_body = sum(W[:, IX[q]] for q in ("Spine1", "Spine2", "Neck", "LeftShoulder", "RightShoulder"))
    for s_, sg in (("Left", 1), ("Right", -1)) if BAT or PL.get("bare_sleeves") else ():
        a, e = N_[s_ + "Arm"], N_[s_ + "ForeArm"]; L_ = np.linalg.norm(e - a); d = (e - a) / L_; w = sum(W[:, IX[s_ + q]] for q in ("Arm", "ForeArm", "Shoulder")); tree = BVHTree.FromPolygons(JX.tolist(), [q.vertices[:] for q in jo.data.polygons if JW[q.vertices[:], IX[s_ + "Arm"]].mean() > .5])
        for i in np.where((w > .3) & (X[:, 0] * sg > .10))[0]:
            t = float((X[i] - a) @ d); q = X[i] - a - t * d; m_ = np.linalg.norm(q)
            if t < .02: hide[i] = abs(X[i, 0]) > .13; continue
            hide[i] = t < PL.get("sleeve_hide", .184 if BAT else .172) * K or BAT and t < L_ and all(tree.ray_cast(Vector(a + d * (t + g)), Vector(q / max(m_, 1e-6)), .2)[0] is not None for g in (.045, .060))
    cnt = {}; [cnt.__setitem__(k, cnt.get(k, 0) + 1) for q in jo.data.polygons for k in q.edge_keys]; rim = np.array(sorted({i for k, n_ in cnt.items() if n_ == 1 for i in k})); rim = JX[rim]; rim = rim[(rim[:, 2] > JX[:, 2].max() - .14) & (np.abs(rim[:, 0]) < .12)]; t = KDTree(len(rim)); [t.insert(v, i) for i, v in enumerate(rim)]; t.balance()
    for i in np.where((X[:, 2] < rim[:, 2].max()) & (W[:, IX["Head"]] < .3))[0]:   # chest and shoulder skin beside the collar
        q, _, d = t.find(X[i]); hide[i] |= d > .030 and X[i, 2] < q[2] and w_body[i] > .5 and X[i, 2] > N_["Spine2" if BAT else "Spine1"][2]
    cut("Skin", hide)
# ------------------------------------------------------------------ batting gear: the shared pieces of the batting file, fitted to him and painted in his team's colours
def paint_gear(o, name, X, fn, size, rough, reach=.03):
    """fn(x, y, z, material number) -> colour; hollows are darkened from the shape itself."""
    ids = np.array([p.material_index for p in o.data.polygons]); select(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    while o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers[0])
    bpy.ops.object.mode_set(mode="OBJECT"); o.data.uv_layers.new(name="UVMap"); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.004); bpy.ops.object.mode_set(mode="OBJECT")
    me = o.data; n = np.empty(len(me.vertices) * 3, np.float32); me.vertex_normals.foreach_get("vector", n); n = n.reshape(-1, 3); me.calc_loop_triangles(); T = np.array([t.vertices[:] for t in me.loop_triangles]); tp = np.array([t.polygon_index for t in me.loop_triangles]); tree = BVHTree.FromPolygons(X.tolist(), T.tolist()); R = np.random.default_rng(1); ray = unit(R.normal(size=(28, 3))); ao = np.zeros(len(X))
    for i in range(len(X)):
        v = unit(ray + n[i] * 1.02); hit = [tree.ray_cast(Vector(X[i] + n[i] * .0006), Vector(q), reach)[3] for q in v]; ao[i] = np.mean([1 if h is None else h / reach for h in hit])
    E_ = np.array([e.vertices[:] for e in me.edges]); ao = smooth(ao, E_, 1); uv, TV = uvs(o); val = np.concatenate((np.c_[X, ao][TV], np.repeat(ids[tp][:, None, None], 3, 1)), 2); P, M = raster(uv, val, size); x, y, z, a, m = np.moveaxis(P.astype(float), 2, 0); c = fn(x, y, z, np.round(m)) * (.38 + .62 * np.clip(a * 1.15, 0, 1))[..., None]; 
    for _ in range(10):                                                         # colour runs on past every edge of the layout
        F_ = np.zeros_like(c); q = np.zeros(M.shape)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)): m_ = np.roll(M, d, ax); F_ += np.roll(c, d, ax) * m_[..., None]; q += m_
        g = ~M & (q > 0); c[g] = F_[g] / q[g][:, None]; M = M | g
    c[~M] = c[M].mean(0); dress(o, material(name, image(name, c), rough=rough, spec=.45 if rough < .5 else .25))
if BAT:
    before = set(O); acts = set(bpy.data.actions); bpy.ops.import_scene.fbx(filepath=os.path.join(HERE, "out", "anims", "bat_common.fbx")); new = [o for o in O if o not in before]; ga = next(o for o in new if o.type == "ARMATURE"); ga.data.pose_position = "REST"; bpy.context.view_layer.update(); nm_ = lambda n: next(o for o in new if o.name.split(".")[0] == n); BATM, SWEET = np.array(nm_("Bat").matrix_world), np.array(nm_("Bat").matrix_world.inverted() @ nm_("BatSweetSpot").matrix_world); dw = np.concatenate([co(nm_(q)) for q in ("HairS", "HeadS")]); dw = dw[dw[:, 2] > 1.70]; eye0 = H["LeftEye"][2]
    white, straps = np.array((.78, .78, .75)), np.array(KIT["dark"]); wash = lambda x, c: np.broadcast_to(np.array(c, float), x.shape + (3,)).copy()
    for n in ("Gloves", "Pads", "Helmet"):
        o = nm_(n); W = weights(o); o.data = o.data.copy(); V = co(o); o.modifiers.clear(); o.parent = None; o.matrix_world = Matrix(); o.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); o.data.update(); o.vertex_groups.clear()
        if n == "Pads":                                                         # the old socks go: he has his own
            import bmesh; bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); seen = np.zeros(len(bm.verts), bool); dead = []
            for v in bm.verts:
                if seen[v.index]: continue
                st, isl = [v], []; seen[v.index] = True
                while st:
                    a = st.pop(); isl.append(a)
                    for e in a.link_edges:
                        b = e.other_vert(a)
                        if not seen[b.index]: seen[b.index] = True; st.append(b)
                if max(q.co.z for q in isl) < .5 and all(f_.material_index == 0 for q in isl for f_ in q.link_faces): dead += isl
            kp = np.ones(len(V), bool); kp[[v.index for v in dead]] = False; bmesh.ops.delete(bm, geom=dead, context="VERTS"); bm.to_mesh(o.data); bm.free(); W, V = W[kp], V[kp]
        if n in ("Gloves", "Pads"):                                             # a little lighter; weights follow the nearest old point
            decimate(o, 5200 if n == "Gloves" else 4300); t = KDTree(len(V)); [t.insert(v, i) for i, v in enumerate(V)]; t.balance(); V = co(o); W = W[[t.find(v)[1] for v in V]]
        X = V * K
        if n == "Helmet":                                                       # same room round his head as round the old one
            sx = np.concatenate((GEO["Skin"][2], )); ez = N_["LeftEye"][2]; sx = sx[sx[:, 2] > ez - .035 * K]; lo, hi = sx.min(0), sx.max(0); l0, h0 = dw.min(0), dw.max(0); c0 = np.array((0, (l0[1] + h0[1]) / 2, eye0 + .015)); r0 = np.array(((h0[0] - l0[0]) / 2 + .020, (h0[1] - l0[1]) / 2 + .020, h0[2] - c0[2] + .020)); ear = np.abs(sx[:, 0]); c1 = np.array((0, (lo[1] + hi[1]) / 2, ez + .015)); r1 = np.array((np.percentile(ear, 99) + .022, (hi[1] - lo[1]) / 2 + .024, hi[2] - c1[2] + .030)); X = c1 + (V - c0) * r1 / r0; HC, HR_ = c1, r1; say("helmet radii", r1.round(3), "old", (r0 * K).round(3))
        o.name = n; GEO[n] = (o, W, X); o.data.vertices.foreach_set("co", X.astype(np.float32).ravel()); o.data.update()
        if n == "Gloves": paint_gear(o, n, X, lambda x, y, z, m: mix(wash(x, white), KIT["main"], (m == 1) * 1.), 1024, .7, .02)
        if n == "Pads":
            kz = N_["LeftLeg"][2]; wd, wr_ = words("KESTREL")
            def f(x, y, z, m):
                if PLAIN: return mix(wash(x, white), straps, (m == 1) * 1.)
                c = wash(x, white); fl = z - kz; c = mix(c, KIT["main"], ss(.070 * K, .072 * K, fl)); c = mix(c, KIT["trim"], line(fl - .069 * K, .0022)); sx_ = np.where(x > 0, N_["LeftLeg"][0], N_["RightLeg"][0]); ww = .085; c = mix(c, KIT["letters"], decal(wd, (MX * (x - sx_) + ww / 2) / ww, (fl - .092 * K) / (ww / wr_) + .5) * (y < 0)); c = mix(c, KIT["main"], line(z - .150 * K, .010, .001) * (y < .02)); return mix(c, straps, (m == 1) * 1.)
            paint_gear(o, n, X, f, 1024, .65)
        if n == "Helmet":
            nz = np.empty(len(o.data.polygons) * 3, np.float32); o.data.polygons.foreach_get("normal", nz); cz = np.array([X[list(p.vertices)].mean(0) for p in o.data.polygons]); inw = ((cz - HC) / HR_ ** 2 * nz.reshape(-1, 3)).sum(1) < 0; mi = np.array([p.material_index for p in o.data.polygons]); shell = np.linalg.norm((cz - HC) / HR_, axis=1) < 1.03; o.data.materials.append(o.data.materials[0]); o.data.polygons.foreach_set("material_index", np.where((mi == 0) & inw & shell, 2, mi))
            if PLAIN:                                                           # the grille is a piece of its own, so the white shell can be tinted alone
                import bmesh; mi = np.array([p.material_index for p in o.data.polygons]); g_ = copy(o, "Grille")
                for q, want in ((g_, True), (o, False)):
                    bm = bmesh.new(); bm.from_mesh(q.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f_ for f_ in bm.faces if (f_.material_index == 1) != want], context="FACES_ONLY"); bm.verts.ensure_lookup_table(); lone = [v for v in bm.verts if not v.link_faces]; kp = np.ones(len(X), bool); kp[[v.index for v in lone]] = False; bmesh.ops.delete(bm, geom=lone, context="VERTS"); bm.to_mesh(q.data); bm.free()
                    if want: GEO["Grille"] = (q, W[kp], X[kp])
                    else: GEO[n] = (q, W[kp], X[kp])
                dress(g_, material("Grille", (.10, .105, .11), rough=.35, spec=.45)); X = GEO[n][2]; say("grille apart: faces", len(g_.data.polygons), "shell", len(o.data.polygons))
            def f(x, y, z, m):
                if PLAIN: return mix(wash(x, KIT["main"]), (.012, .013, .012), (m == 2) * 1.)
                v = z - HC[2] - .070; u = np.abs(x); c = wash(x, np.array(KIT["main"]) * .8); fr = y < HC[1]; c = mix(c, KIT["trim"], line(u - .017, .0016) * ((~fr) | (v > .030))); e = np.where(v > 0, np.maximum(u, v * .92), np.maximum(u, np.hypot(u * .75, v * .78))); c = mix(c, KIT["trim"], ss(.0205, .0197, e) * fr); c = mix(c, KIT["dark"], ss(.0178, .0170, e) * fr); lnc = KIT.get("design", "lance") == "lance"; w = np.where(lnc & (v > -.013) & (v < .014), .0034 * np.sin(np.pi * np.clip((v + .013) / .027, 0, 1) ** .8), 0); c = mix(c, KIT["trim"], ss(.0003, -.0003, u - w) * (w > 0) * fr)
                if KIT.get("design") == "claws":
                    for q in (-.0085, 0., .0085): w_ = .0026 * np.clip(1 - np.abs(v) / .0140, 0, 1) ** .6; c = mix(c, KIT["trim"], ss(.0003, -.0003, np.abs(MX * x - q - v * .32) - w_) * (w_ > 0) * fr * (e < .0165))
                if KIT.get("design") == "tides":
                    for q, col in ((.0065, KIT["trim"]), (.0, KIT["light"]), (-.0065, KIT["trim"])): c = mix(c, col, line(v - q - .0022 * np.sin(x * 2 * np.pi / .0125), .0013, .0003) * fr * (e < .0165))
                if KIT.get("design") == "foxes":                                # the small fox head of the shirt badge
                    w_ = u; head = np.maximum(-v - .0125 + w_ * 1.25, v - .0125 + np.abs(w_ - .0088) * 1.9 * (v > .0035)); head = np.maximum(np.maximum(head, w_ - .0125), (v - .0045) - np.maximum(0, .0075 - np.abs(w_ - .0088) * 1.7)); c = mix(c, KIT["trim"], ss(.0004, -.0004, head) * fr * (e < .0165)); c = mix(c, KIT["dark"], ss(.0003, -.0003, np.hypot(w_ - .0052, (v - .0005) * 1.6) - .0014) * fr)
                c = small_badge(c, MX * x, v, fr, e); c = mix(c, (.10, .105, .11), (m == 1) * 1.); return mix(c, (.012, .013, .012), (m == 2) * 1.)
            paint_gear(o, n, X, f, 1024, .3)
    # trousers go inside the pads and are gathered under the straps
    o, W, X = GEO["Trousers"]; E_ = np.array([e.vertices[:] for e in o.data.edges]); po, PW, PX = GEO["Pads"]; F_ = [p.vertices[:] for p in po.data.polygons]; fac = np.ones(len(X)); AX = np.zeros_like(X); top = PX[:, 2].max()
    for s, sg in (("Left", 1), ("Right", -1)):
        so_ = nm_("OufitBottomS"); SV = co(so_) * K; slim = BVHTree.FromPolygons(SV.tolist(), [p.vertices[:] for p in so_.data.polygons if SV[p.vertices[0], 0] * sg > 0]); tree = BVHTree.FromPolygons(PX.tolist(), [f_ for f_ in F_ if PX[f_[0], 0] * sg > 0]); kn, an = N_[s + "Leg"], N_[s + "Foot"]
        for i in np.where((X[:, 0] * sg > 0) & (X[:, 2] < top))[0]:
            a = kn + (an - kn) * ((kn[2] - X[i, 2]) / (kn[2] - an[2])); a[2] = X[i, 2]; AX[i] = a; q = X[i] - a; r_ = np.linalg.norm(q)
            if r_ > 1e-4:
                h = tree.ray_cast(Vector(a), Vector(q / r_), .25)[3]; fac[i] = min(1, (h - .007) / r_) if h and h > .035 else 1; z_ = max(X[i, 2], .225 * K); a2 = kn + (an - kn) * ((kn[2] - z_) / (kn[2] - an[2])); h2 = slim.ray_cast(Vector(a2), Vector(q / r_), .25)[3]; fac[i] = min(fac[i], (h2 + .001) / r_) if h2 and h2 > .03 else fac[i]          # no wider than the trousers the pads were made on
    raw = fac.copy(); hide = np.zeros(len(X), bool)
    for _ in range(3): fac = np.minimum(raw, smooth(fac, E_, 2))
    on = (AX != 0).any(1); X[on] = AX[on] + (X[on] - AX[on]) * fac[on][:, None]; say("trousers drawn in: points", int((raw < 1).sum()), "most %.0f %%" % (100 - 100 * raw.min()))
    pm = np.array([p.material_index for p in po.data.polygons]); low_ = PX[:, 2].min()
    for s, sg in (("Left", 1), ("Right", -1)):                                  # what the pads cover (not the straps) is never seen, but it pokes through when the knee bends
        tree = BVHTree.FromPolygons(PX.tolist(), [f_ for f_, m_ in zip(F_, pm) if m_ == 0 and PX[f_[0], 0] * sg > 0])
        for i in np.where(on & (X[:, 0] * sg > 0) & (X[:, 2] < top - .045))[0]:
            q = X[i] - AX[i]; m_ = np.linalg.norm(q); hide[i] = m_ > 1e-4 and all(tree.ray_cast(Vector(AX[i] + (0, 0, g)), Vector(q / m_), .25)[0] is not None for g in (0, .03))
    cut("Trousers", inner("Trousers", hide))
    # hair pressed down under the helmet
    O.remove(GEO.pop("Socks")[0])                                               # never seen under trousers and pads
    X = GEO[next(k for k in GEO if k.startswith("Hair"))][2]; sk_ = GEO["Skin"]; tree = BVHTree.FromPolygons(sk_[2].tolist(), [p.vertices[:] for p in sk_[0].data.polygons])
    for i in range(len(X)): q0, n0 = [np.array(v) for v in tree.find_nearest(Vector(X[i]))[:2]]; h = (X[i] - q0) @ n0; X[i] += n0 * (.013 * math.tanh(h / .013) - h) if h > 0 else 0
    [O.remove(q) for q in new if q not in {v[0] for v in GEO.values()}]; [bpy.data.actions.remove(q) for q in list(bpy.data.actions) if q not in acts]
if SAME:                                                                        # soles on the ground of the clips
    fz = N_["LeftFoot"][2]; z0 = GEO["Shoes"][2][:, 2].min(); k = (fz - .001 * K) / (fz - z0); say("sole was at mm %.1f" % (z0 * 1000), "scaled %.2f" % k)
    for n in ("Shoes", "Socks", "Lace"):
        if n in GEO: X = GEO[n][2]; q = X[:, 2] < fz; X[q, 2] = fz + (X[q, 2] - fz) * k
def iron(name):
    """A tiny fold turned over in the light cloth shows as a dark speck: pull its corners flat between their neighbours."""
    o, W, X = GEO[name]; o.data.calc_loop_triangles(); T = np.array([t.vertices[:] for t in o.data.loop_triangles]); ek = {}
    for i, t in enumerate(T):
        for a, b in ((0, 1), (1, 2), (2, 0)): ek.setdefault((min(t[a], t[b]), max(t[a], t[b])), []).append(i)
    E_ = np.array(list(ek)); rim = np.zeros(len(X), bool); [rim.__setitem__(list(k), True) for k, f in ek.items() if len(f) != 2]; two = [(k, f) for k, f in ek.items() if len(f) == 2]; K2, F2 = np.array([k for k, f in two]), np.array([f for k, f in two]); still = rim | (np.abs(X[:, 0]) < .03) | (X[:, 2] > X[:, 2].max() - .06); X0 = X.copy(); d = np.bincount(E_.ravel(), minlength=len(X)).clip(1)[:, None]; first = None
    for k_ in range(40):
        n = unit(np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])); bad = (n[F2[:, 0]] * n[F2[:, 1]]).sum(1) < .35; m = np.zeros(len(X), bool); m[K2[bad].ravel()] = True; m[T[F2[bad].ravel()].ravel()] = True; m &= ~still; first = int(m.sum()) if first is None else first
        if not m.any(): break
        Y = np.zeros_like(X); np.add.at(Y, E_[:, 0], X[E_[:, 1]]); np.add.at(Y, E_[:, 1], X[E_[:, 0]]); X[m] += (Y / d - X)[m] * .6
    say(name, "ironed: corners", first, "left", int(m.sum()), "most moved mm %.1f" % (np.linalg.norm(X - X0, axis=1).max() * 1000))
iron("Trousers")
if PLAIN: iron("Jersey")
# ------------------------------------------------------------------ the shared armature with this player's joints; stored at 1/k like the shared body
zmin = min(X[:, 2].min() for n, (o, W, X) in GEO.items() if n == "Shoes"); shift = np.zeros(3) if SAME else np.array((-N_["Hips"][0], 0, -zmin)); height = PL["height"]; N_ = {b: (v + shift) / K for b, v in N_.items()}
before = set(O); bpy.ops.import_scene.fbx(filepath=os.path.join(os.path.dirname(os.path.dirname(HERE)), "Assets/MODELS/Animations/BowlerModel/CricketBowlerModel.fbx")); new = [o for o in O if o not in before]; arm = next(o for o in new if o.type == "ARMATURE"); [O.remove(o) for o in new if o is not arm]; arm.animation_data_clear(); [setattr(q, "matrix_basis", Matrix()) for q in arm.pose.bones]; say("shared armature", [round(v, 3) for v in (*arm.location, *arm.rotation_euler, *arm.scale)]); keepset = {arm} | {v[0] for v in GEO.values()}
for o in list(O):
    if o not in keepset: O.remove(o)
arm.name = "Armature"; select(arm); bpy.ops.object.mode_set(mode="EDIT"); eb = arm.data.edit_bones; vec = {}
for e in eb: e.use_connect = False; vec[e.name] = (e.tail - e.head).copy()
for e in eb:
    if e.name in N_: e.head = N_[e.name]; e.tail = Vector(N_[e.name]) + vec[e.name]
bpy.ops.object.mode_set(mode="OBJECT")
for n, (o, W, X) in GEO.items():
    o.data.vertices.foreach_set("co", ((X + shift) / K).astype(np.float32).ravel()); o.vertex_groups.clear()
    for i, b in enumerate(DEF):
        k = np.where(W[:, i] > 0)[0]
        if len(k):
            g = o.vertex_groups.new(name=b); q = np.round(W[k, i], 3); s = np.argsort(q); u, c0 = np.unique(q[s], return_index=True)
            for v, idx in zip(u, np.split(k[s], c0[1:])): g.add(idx.tolist(), float(v), "REPLACE")
    if n in NRM: o.data.normals_split_custom_set_from_vertices(NRM[n].tolist())
    o.data.update(); o.parent = arm; o.modifiers.clear(); o.modifiers.new("Armature", "ARMATURE").object = arm; o.name = WHO.title() + "_" + n.split(".")[0]; o.hide_render = False
LOD = dict(Skin=3300, Jersey=1900, Trousers=1300, Shoes=800, Gloves=1700, Pads=1500, Helmet=800, Band=120, Socks=120, LowEyeL=90, LowEyeR=90, Grille=260); LOD.update(dict(Skin=1900, Jersey=1100, Trousers=850, Shoes=380, Socks=60, LowEyeL=60, LowEyeR=60) if LEAN else dict(Helmet=560) if PLAIN else {}); light = 0
for n, (o, W, X) in list(GEO.items()):                                          # what a far camera sees; lashes, laces, teeth and tongue are left out there
    n = n.split(".")[0]
    if n not in LOD and n not in ("Hair", "Beard"): continue
    q = copy(o, o.name + "_LOD1"); q.modifiers.clear(); q.parent = None; q.matrix_world = Matrix()
    if n in LOD: decimate(q, LOD[n]); select(q); bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4); bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    else:                                                                       # every third card, made wider
        import bmesh; bm = bmesh.new(); bm.from_mesh(q.data); bm.verts.ensure_lookup_table(); isl = -np.ones(len(bm.verts), int); k = 0; mv = {}
        for i in range(0, len(bm.verts), 2):                                    # points come in pairs across the card
            a, b = bm.verts[i], bm.verts[i + 1]
            if i and not any(e.other_vert(a) == bm.verts[i - 2] for e in a.link_edges): k += 1
            isl[i:i + 2] = k; m_ = (a.co + b.co) / 2; mv[i] = m_ + (a.co - m_) * 1.9; mv[i + 1] = m_ + (b.co - m_) * 1.9
        for i, v in mv.items(): bm.verts[i].co = v
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(isl % 3 != 0)[0]], context="VERTS"); bm.to_mesh(q.data); bm.free()
    q.parent = arm; q.modifiers.new("Armature", "ARMATURE").object = arm; light += tris(q)
say("LOD1 triangles", light)
arm.scale = (K,) * 3; bpy.context.view_layer.update()
if BAT:                                                                         # empty holder where the clips expect the bat; Unity hangs the chosen bat here
    e = bpy.data.objects.new("Bat", None); q = bpy.data.objects.new("BatSweetSpot", None); [sc.collection.objects.link(k) for k in (e, q)]; e.empty_display_size = q.empty_display_size = .04; e.parent = arm; e.parent_type = "BONE"; e.parent_bone = "RightHand"; bpy.context.view_layer.update(); e.matrix_world = arm.matrix_world @ Matrix(BATM.tolist()); q.parent = e; q.matrix_local = Matrix(SWEET.tolist()); bpy.context.view_layer.update(); say("bat holder", np.array(e.matrix_world.translation).round(3), "sweet spot", np.array(q.matrix_world.translation).round(3))
json.dump(dict(height=height, bones={b: dict(head=[round(float(x), 5) for x in N_[b]], parent=PAR[b]) for b in SH}), open(os.path.join(OUT, WHO + "_rig.json"), "w")); bpy.context.view_layer.update()
for n, (o, W, X) in GEO.items():                                                # Unity draws only the front of a face: solid parts must face outward
    if n in ("Hair", "Beard", "Lash"): continue
    ny = np.array([v.normal[1] for v in o.data.vertices]); fr = X[:, 1] < np.percentile(X[:, 1], 15); say(n, "front normal y %.2f" % ny[fr].mean()); o.data.calc_loop_triangles(); T = np.array([t.vertices[:] for t in o.data.loop_triangles]); Q = X[T] - X.mean(0); vol = float((Q[:, 0] * np.cross(Q[:, 1], Q[:, 2])).sum() / 6); say("faces", n, "volume cm3 %.1f" % (vol * 1e6), "" if vol > 0 else "INWARD")
tot = {n: tris(v[0]) for n, v in GEO.items()}; Z = np.concatenate([co(v[0])[:, 2] for v in GEO.values()]); say("TRIS", tot, "total", sum(tot.values()), "height %.3f" % Z.max(), "leg", *[round(K * float(np.linalg.norm(N_["Left" + a] - N_["Left" + b])), 3) for a, b in (("UpLeg", "Leg"), ("Leg", "Foot"), ("Arm", "ForeArm"), ("ForeArm", "Hand"))], "shared", *[round(K * float(np.linalg.norm(H["Left" + a] - H["Left" + b])), 3) for a, b in (("UpLeg", "Leg"), ("Leg", "Foot"), ("Arm", "ForeArm"), ("ForeArm", "Hand"))])
for _ in range(3): bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, WHO + ".blend"), compress=True); say("saved")
# ------------------------------------------------------------------ FBX: rest pose, no movement; read back and checked before it gets its name
f = os.path.join(OUT, WHO + ".fbx"); tmp = os.path.join(OUT, "_tmp_" + WHO + ".fbx"); arm = O["Armature"]
bpy.ops.export_scene.fbx(filepath=tmp, object_types={"ARMATURE", "MESH", "EMPTY"}, use_mesh_modifiers=False, add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y", bake_anim=False, path_mode="RELATIVE", use_tspace=False)
names = {o.name for o in O if o.type == "MESH"}; EM = {o.name: np.array(o.matrix_world) for o in O if o.type == "EMPTY"}; heads = {b.name: np.array(arm.matrix_world @ b.head_local) for b in arm.data.bones}; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=tmp); a2 = next(o for o in bpy.data.objects if o.type == "ARMATURE"); err = max(np.linalg.norm(np.array(a2.matrix_world @ a2.data.bones[b].head_local) - h) for b, h in heads.items()); ms = [o for o in bpy.data.objects if o.type == "MESH"]; mx = max(len([g for g in v.groups if g.weight > .001]) for o in ms for v in o.data.vertices); bare_ = sum(1 for o in ms for v in o.data.vertices if not v.groups); tex = [i.name for i in bpy.data.images if i.size[0] == 0]
emx = max([np.linalg.norm(np.array(bpy.data.objects[n].matrix_world)[:3, 3] - m[:3, 3]) for n, m in EM.items()] or [0]); say("empties", list(EM), "error mm %.2f" % (emx * 1000)); ok = emx < .001 and err < .001 and mx <= 4 and bare_ == 0 and {o.name for o in ms} == names; say("FBX", "PASS" if ok else "FAIL", "meshes", len(ms), "bones", len(heads), "joint error mm %.2f" % (err * 1000), "most weights", mx, "unweighted", bare_, "missing pictures", tex, "MB %.1f" % (os.path.getsize(tmp) / 1e6))
if ok: os.replace(tmp, f)
