"""HD playing shirt for one player: a clean cut over his own body, folds from a cloth simulation, 2048 colour + depth map with knit, seams and raised print.
blender --background --python kit_cloth.py -- faris     -> out/kit/faris_cloth.blend, faris_Shirt.png, faris_Shirt_normal.png
"""
import bpy, bmesh, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); WHO = sys.argv[sys.argv.index("--") + 1]; OUTK = os.path.join(HERE, "out", "kit"); T0 = time.time(); say = lambda *a: print("KIT %3ds" % (time.time() - T0), *a, flush=True)
TEAM = json.load(open(os.path.join(HERE, "team_kits.json"), encoding="utf8")); sys.path.insert(0, HERE); import kit_designs as KD; KIT, SHIRT = KD.kit_of(TEAM, WHO); OWN = SHIRT.get("own"); BODYOF = (OWN or {}).get("body") or WHO; MAIN, DARK, TRIM = [np.array(KIT[k], float) for k in ("main", "dark", "trim")]; WHITE = np.array((.82, .82, .79)); LET = np.array(KIT["letters"], float); INK = LET if OWN else WHITE; LIGHT = np.array(KIT.get("light", KIT["main"]), float); LEGS = DARK * 1.1 if OWN and OWN["legs"] == "d" else MAIN * .78 if not OWN else MAIN * .85
SZ = 2048; pi = math.pi; un = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); mix = lambda c, col, w: c * (1 - w[..., None]) + np.asarray(col) * w[..., None]; line = lambda d, w, s=.0004: ss(w + s, w - s, np.abs(d))
bpy.ops.wm.read_factory_settings(use_empty=True); _old = os.path.join(HERE, "out/players/_%s_oldkit" % BODYOF); SRC = _old + ".fbx" if os.path.exists(_old + ".fbx") and BODYOF != "faris" else os.path.join(ROOT, "Assets/MODELS/Players", BODYOF, BODYOF + ".fbx"); bpy.ops.import_scene.fbx(filepath=SRC); sc = bpy.context.scene
A = next(o for o in bpy.data.objects if o.type == "ARMATURE"); KS = A.scale[0]; A.scale = (1, 1, 1); bpy.context.view_layer.update(); BN = {b.name: np.array(A.matrix_world @ b.head_local) for b in A.data.bones}       # the common size all clips use
def grab(n): o = bpy.data.objects[BODYOF.title() + "_" + n]; M = np.array(o.matrix_world); V = np.array([v.co for v in o.data.vertices]) @ M[:3, :3].T + M[:3, 3]; return o, V, [tuple(p.vertices) for p in o.data.polygons]
JO, JV, JF = grab("Jersey"); TO, TV, TF = grab("Trousers"); NAMES = [g.name for g in JO.vertex_groups]; NAMES += [g.name for g in TO.vertex_groups if g.name not in NAMES]; JW = np.zeros((len(JV), len(NAMES)))
for v in JO.data.vertices:
    for g in v.groups: JW[v.index, g.group] = g.weight
jt, tt = BVHTree.FromPolygons(JV.tolist(), JF), BVHTree.FromPolygons(TV.tolist(), TF); hit = lambda tree, c, d, m=.4: tree.ray_cast(Vector(c), Vector(d), m)[3]
def gs(X, s, axis, wrap=False):                                                 # gaussian blur of a grid
    if s <= 0: return X
    r = int(3 * s + 1); k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum(); X = np.moveaxis(np.asarray(X, float), axis, 0); n = len(X); i = np.arange(n)[:, None] + np.arange(-r, r + 1); i = i % n if wrap else np.clip(i, 0, n - 1); return np.moveaxis(np.tensordot(X[i], k, axes=(1, 0)) if X.ndim == 1 else np.einsum("ij...,j->i...", X[i], k), 0, axis)
# ------------------------------------------------------------------ the cut: grids of points, rows x columns round
NT, NR, LO = 192, 128, 4; TH = np.arange(NT) * 2 * pi / NT - pi / 2                # column 0 at the front middle, going round over the left side (+x)
cnt = {}
for f in JF:
    for a, b in zip(f, f[1:] + f[:1]): cnt[(min(a, b), max(a, b))] = cnt.get((min(a, b), max(a, b)), 0) + 1
rim = JV[sorted({i for k, c in cnt.items() if c == 1 for i in k})]; rim = rim[(rim[:, 2] > 1.42) & (np.abs(rim[:, 0]) < .13)]; NC = np.array((0, rim[:, 1].mean())); ra = np.arctan2(rim[:, 1] - NC[1], rim[:, 0]); o_ = np.argsort(ra); per = lambda th, v: np.interp((th + pi) % (2 * pi) - pi, np.r_[ra[o_][-1] - 2 * pi, ra[o_], ra[o_][0] + 2 * pi], np.r_[v[o_][-1], v[o_], v[o_][0]])
rr = np.hypot(rim[:, 0], rim[:, 1] - NC[1]); NR_ = gs(per(TH, rr), 9, 0, True); NZ = gs(per(TH, rim[:, 2]), 9, 0, True); NR_ = (NR_ + NR_[(-np.arange(NT)) % NT]) / 2 - .003; NZ = (NZ + NZ[(-np.arange(NT)) % NT]) / 2; NECK = np.stack((NR_ * np.cos(TH), NC[1] + NR_ * np.sin(TH), NZ), 1); say("neck: half width %.3f, front z %.3f, back z %.3f" % (NECK[:, 0].max(), NZ[0], NZ[NT // 2]))
Z0, ZA = .925, BN["LeftArm"][2] - .165; nl = 78; rows = []
for z in np.linspace(Z0, ZA, nl):
    c = np.array((0, -.012, z)); r = []
    for t in TH: d = (math.cos(t), math.sin(t), 0); h = [hit(jt, c + (0, 0, q), d) for q in (-.012, 0, .012)]; h = [q for q in h if q and q < .235]; w = hit(tt, c, d) or 0; r.append((np.median(h) if h else np.nan, w))
    rows.append(r)
Rj, Rt = np.array(rows)[..., 0], np.array(rows)[..., 1]
for i in range(nl): q = np.isfinite(Rj[i]); Rj[i] = np.interp(np.arange(NT), np.where(q)[0], Rj[i][q], period=NT) if q.sum() > 20 else np.nan
ok = np.isfinite(Rj).all(1); Rj = np.stack([np.interp(np.arange(nl), np.where(ok)[0], Rj[ok, j]) for j in range(NT)], 1); mir = (-np.arange(NT)) % NT; Rj = (Rj + Rj[:, mir]) / 2; Rj = gs(gs(Rj, 7, 1, True), 7, 0); Rt = gs(gs(np.maximum(Rt, Rt[:, mir]), 4, 1, True), 5, 0)
zz = np.linspace(Z0, ZA, nl)[:, None]; fit = 1 - .055 * np.exp(-((zz - 1.13) / .10) ** 2) - .030 * np.exp(-((zz - .98) / .07) ** 2); BODY = np.maximum(Rj * fit, (Rt + .013) * (zz < 1.10)); low = np.stack([np.stack((BODY[i] * np.cos(TH), -.012 + BODY[i] * np.sin(TH), np.full(NT, zz[i, 0])), 1) for i in range(nl)])
C0 = np.array((0., .010, ZA)); XS = lambda z: np.interp(z, (ZA, ZA + .07, 1.52, 1.60), (.172, .166, .170, .176)); d0, d1 = un(low[-1] - C0), un(NECK - C0); up = []; nu = NR - nl
for k in range(1, nu + 1):
    q = k / nu; d = un(d0 * (1 - q) + d1 * q); r = []
    for j in range(NT): h = hit(jt, C0, d[j]); r.append(h if h else np.nan)
    up.append((d, r))
D = np.stack([q[0] for q in up]); R = np.array([q[1] for q in up]); 
for j in range(NT):
    for k in range(nu):                                                         # the armhole is closed by an upright panel, the sleeve sits over it
        lim = XS((C0 + D[k, j] * min(R[k, j] if np.isfinite(R[k, j]) else .3, .3))[2]) / max(abs(D[k, j, 0]), 1e-6); R[k, j] = min(R[k, j], lim) if np.isfinite(R[k, j]) else (lim if abs(D[k, j, 0]) > .5 else np.nan)
R[-1] = np.linalg.norm(NECK - C0, axis=1); R = np.stack([np.interp(np.arange(nu), np.where(np.isfinite(R[:, j]))[0], R[np.isfinite(R[:, j]), j]) for j in range(NT)], 1); R = (R + R[:, mir]) / 2; R0 = np.linalg.norm(low[-1] - C0, axis=1)
S_ = gs(gs(np.vstack((np.tile(R0, (12, 1)), R)), 3.0, 1, True), 2.6, 0)[12:]; w = np.clip((np.arange(1, nu + 1)[:, None] - (nu - 8)) / 8, 0, 1); R = S_ * (1 - w) + np.linalg.norm(NECK - C0, axis=1) * w; TORSO = np.concatenate((low, C0 + D * R[..., None]))
b_ = 6; seam = TORSO[nl - b_:nl + b_].copy(); sm = gs(TORSO, 2.5, 0); w = np.exp(-((np.arange(NR) - nl) / 5.) ** 2)[:, None, None]; TORSO = TORSO * (1 - w) + sm * w
NS, SR = 96, 48; TS = np.arange(NS) * 2 * pi / NS; SLV = {}
for sd, sg in (("Left", 1), ("Right", -1)):
    a, e = BN["LeftArm"].copy(), BN["LeftForeArm"].copy(); ar = np.linalg.norm(e - a); d = (e - a) / ar; out = np.array((1., 0, 0)); out = un(out - d * (out @ d)); fr = np.cross(d, out); L_ = .222
    def rad_(t): r = np.array([hit(jt, a + d * t, out * math.cos(q) + fr * math.sin(q), .16) or np.nan for q in TS]); g = np.isfinite(r) & (r < .10); return np.interp(np.arange(NS), np.where(g)[0], r[g], period=NS) if g.sum() > 10 else np.full(NS, np.nan)
    tq = np.linspace(.05, .19, 14); RR = np.array([rad_(t) for t in tq]); RR = gs(gs(RR, 8, 1, True), 1.5, 0); G = []
    ps = np.array([(XS(1.455 + .106 * math.cos(q)) + .0045, .030 + .080 * math.sin(q) * (1 if fr[1] > 0 else -1), 1.458 + .106 * math.cos(q)) for q in TS])       # the armhole in the panel
    for k in range(SR):
        q = k / (SR - 1); t = -.012 + (L_ + .012) * q; r = np.array([np.interp(t, tq, RR[:, j]) for j in range(NS)]); r = r * .5 + r.mean() * .5; r = (np.minimum(r, .078) + .004) * np.interp(q, (0, .35, 1), (1.02, 1.0, 1.03)); ringp = a + d * t + (out * np.cos(TS)[:, None] + fr * np.sin(TS)[:, None]) * r[:, None]; w = ss(0, .40, q); cap = np.sin(pi * np.clip(q / .40, 0, 1)) * .010 * np.clip(np.cos(TS), 0, 1)[:, None] * out; G.append(ps * (1 - w) + ringp * w + cap)
    G = gs(np.array(G), 1.2, 0); G[0] = ps; G[..., 0] *= sg; SLV[sd] = G
# ------------------------------------------------------------------ folds: a slightly generous cloth falls on the body
def grid_mesh(name, G):
    n, m = G.shape[:2]; F = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)]; me = bpy.data.meshes.new(name); me.from_pydata(G.reshape(-1, 3).tolist(), [], F); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def normals(G):
    du = np.roll(G, -1, 1) - np.roll(G, 1, 1); dv = np.gradient(G, axis=0); return un(np.cross(du, dv))
def outward(G, c): n = normals(G); return n if ((n * (G - c)).sum(-1)).mean() > 0 else -n
for o in list(bpy.data.objects):
    if o.type == "MESH": o.hide_viewport = True
def simulate(name, G, gap, pin, extra, frames=34):
    n = outward(G, G.mean((0, 1)) if name == "torso" else G.mean(1, keepdims=True)); body = grid_mesh(name + "_body", G - n * gap[..., None]); body.modifiers.new("C", "COLLISION"); body.collision.thickness_outer = .002; body.collision.cloth_friction = 12; o = grid_mesh(name, G); g = o.vertex_groups.new(name="pin")
    for i, w in enumerate(pin.ravel()):
        if w > .01: g.add([i], float(w), "REPLACE")
    m = o.modifiers.new("Cloth", "CLOTH"); s = m.settings; s.quality = 6; s.mass = .16; s.tension_stiffness = s.compression_stiffness = 18; s.shear_stiffness = 6; s.bending_stiffness = .16; s.vertex_group_mass = "pin"; s.pin_stiffness = 1.; s.shrink_min = -extra; m.collision_settings.distance_min = .0015; m.collision_settings.collision_quality = 3; m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    for f in range(1, frames + 1): sc.frame_set(f)
    P = np.array([v.co for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices]).reshape(G.shape); bpy.data.objects.remove(o); bpy.data.objects.remove(body); off = P - G; say(name, "folds: largest move mm %.0f, typical %.1f" % (np.linalg.norm(off, axis=-1).max() * 1000, np.linalg.norm(off, axis=-1).mean() * 1000)); return P
row = np.arange(NR)[:, None]; zt = TORSO[..., 2]; gap = np.clip(.005 + .024 * ss(1.44, 1.18, zt), 0, .029) * np.interp(zt, (.99, 1.10), (.08, 1)); arm_ = ss(.150, .164, np.abs(TORSO[..., 0])) * ss(ZA + .005, ZA + .03, zt); pin = np.maximum(ss(1.47, 1.53, zt), arm_); pin = np.maximum(pin, 0)
k = np.arange(SR)[:, None] * np.ones(NS); MI = np.array((-1., 1, 1)); import hashlib; _k = hashlib.md5(np.round(np.concatenate((TORSO.ravel(), gap.ravel(), pin.ravel(), SLV["Left"].ravel())), 5).tobytes() + b"v3").hexdigest()[:10]; _c = os.path.join(OUTK, "%s_folds_%s.npz" % (BODYOF, _k))
if os.path.exists(_c): z_ = np.load(_c); TH_, SH = z_["t"], dict(Left=z_["l"], Right=z_["r"]); say("folds from the last run")
else:
    TH_ = simulate("torso", TORSO, gap, pin, .058, 30); SH = dict(Left=simulate("sleeveL", SLV["Left"], np.full((SR, NS), .009), ss(9, 3, k), .058, 26), Right=simulate("sleeveR", SLV["Right"] * MI, np.full((SR, NS), .008), ss(10, 4, k), .064, 24) * MI); np.savez(_c, t=TH_, l=SH["Left"], r=SH["Right"])
# ------------------------------------------------------------------ pieces with their light meshes, weights and layout
kd = KDTree(len(JV)); [kd.insert(v, i) for i, v in enumerate(JV)]; kd.balance(); armw = sum(JW[:, NAMES.index(s + b)] for s in ("Left", "Right") for b in ("Arm", "ForeArm"))
def weights(P, torso):
    W = np.zeros((len(P), len(NAMES)))
    for i, p in enumerate(P):
        q = kd.find_n(p, 14); q = [(j, d) for _, j, d in q if not torso or armw[j] < .55 or p[2] > ZA + .05] or [(j, d) for _, j, d in q]; w_ = np.array([1 / (d + .004) ** 2 for _, d in q[:8]]); W[i] = (JW[[j for j, _ in q[:8]]] * w_[:, None]).sum(0) / w_.sum()
    return W
TW = np.zeros((len(TV), len(NAMES))); tn = [g.name for g in TO.vertex_groups]; kt = KDTree(len(TV)); [kt.insert(v, i) for i, v in enumerate(TV)]; kt.balance()
for v in TO.data.vertices:
    for g in v.groups: TW[v.index, NAMES.index(tn[g.group])] = g.weight
def hem(P, W):
    for i, p in enumerate(P):
        k = .97 * float(ss(1.13, .99, p[2]))
        if k > 0: q = kt.find_n(p, 8); w_ = np.array([1 / (d + .01) for _, _, d in q]); W[i] = W[i] * (1 - k) + k * (TW[[j for _, j, _ in q]] * w_[:, None]).sum(0) / w_.sum()
    return W
P_ = []                                                                         # name, high grid, low grid, extra low rows (inside of hem), layout rectangle
def low_of(H, lr, lc, s=1.3): return gs(gs(H, s, 1, True), s, 0)[::lr, ::lc]
TH_ = np.concatenate((TH_, TH_[-1:])); L0 = low_of(TH_, LO, LO); L0[-1] = NECK[::LO]; P_.append(["torso", TH_, L0])
for sd in SH: H = np.concatenate((SH[sd], SH[sd][-1:])); P_.append(["sleeve" + sd, H, low_of(H, LO, LO)])
# collar: stand, fold and leaf with points at the front; open at the throat
NCOL = 45; tc = np.linspace(.17, 2 * pi - .17, NCOL) - pi / 2; ci = lambda A_: np.stack([np.interp(tc, np.r_[TH, TH[0] + 2 * pi], np.r_[A_[:, i], A_[0, i]]) for i in range(A_.shape[1])], 1); NN = ci(NECK); od = np.stack((np.cos(tc), np.sin(tc), 0 * tc), 1); fr_ = np.exp(-((np.minimum(tc + pi / 2, 1.5 * pi - tc)) / .55) ** 2); up_ = np.array((0, 0, 1.)); drop = .006 + .034 * fr_; lean = .020 + .012 * fr_; tan_ = un(np.gradient(NN, axis=0)); pt = tan_ * (np.where(np.arange(NCOL) < NCOL // 2, 1, -1) * .012 * fr_)[:, None] * -1
prof = [NN - od * .002 - up_ * .004, NN - od * .006 + up_ * .016, NN - od * .0055 + up_ * .029, NN - od * .001 + up_ * .033, NN + od * .006 + up_ * .029, NN + od * (lean * .62)[:, None] + up_ * (.014 - drop * .45)[:, None], NN + od * lean[:, None] - up_ * drop[:, None] + pt, NN + od * (lean - .004)[:, None] - up_ * (drop - .001)[:, None] + pt, NN + od * .004 + up_ * .016]
def sit(P): q = jt.find_nearest(Vector(P)); return P                                      # (kept simple: the leaf rests just above the shirt)
COL = np.array(prof)
for i in (5, 6, 7):
    for j in range(NCOL):
        q, n, _, d_ = BVT.find_nearest(Vector(COL[i, j])) if (BVT := globals().get("BVT_") or globals().setdefault("BVT_", BVHTree.FromPolygons(L0.reshape(-1, 3).tolist(), [(r_ * 48 + c_, r_ * 48 + (c_ + 1) % 48, (r_ + 1) * 48 + (c_ + 1) % 48, (r_ + 1) * 48 + c_) for r_ in range(len(L0) - 1) for c_ in range(48)]))) else 0
        n = np.array(n); n = n if n @ (np.array(q) - (0, .02, 1.40)) > 0 else -n; s_ = (COL[i, j] - np.array(q)) @ n; COL[i, j] += n * max(0, (.0050 if i < 7 else .0025) - s_)
arc = lambda G, ax, wrap: float(np.linalg.norm(np.diff(np.concatenate((G, G[:, :1]), 1) if wrap else G, axis=ax), axis=2).sum(ax).mean())
RECT = {}; dim = {n: (arc(H, 1, True), arc(H, 0, False)) for n, H, L in P_}; dim["collar"] = (arc(COL, 1, False), arc(COL, 0, False)); ppm = min((SZ - 16) / dim["torso"][0], (SZ - 70) / (dim["torso"][1] + dim["sleeveLeft"][1] + dim["collar"][1])); tw, th = dim["torso"]; RECT["torso"] = (8, 8, int(tw * ppm), int(th * ppm)); y = RECT["torso"][3] + 24; x = 8
for sd in ("Left", "Right"): w_, h_ = dim["sleeve" + sd]; RECT["sleeve" + sd] = (x, y, int(w_ * ppm), int(h_ * ppm)); x += int(w_ * ppm) + 16
y += RECT["sleeveLeft"][3] + 16; w_, h_ = dim["collar"]; RECT["collar"] = (8, y, int(w_ * ppm), int(h_ * ppm)); say("layout px/cm %.1f, used height %d of %d" % (ppm / 100, y + h_ * ppm, SZ)); assert y + h_ * ppm < SZ
# ------------------------------------------------------------------ words
def words(txt, bold=.03, sp=1.06):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = txt; cu.offset = bold; cu.space_character = sp; o = bpy.data.objects.new("t", cu); sc.collection.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles(); V = np.array([v.co[:2] for v in me.vertices]); T = np.array([t.vertices[:] for t in me.loop_triangles]); bpy.data.objects.remove(o); lo, hi = V.min(0), V.max(0); w = 1024; h = min(2048, int(w * (hi - lo)[1] / (hi - lo)[0])); V = (V - lo) / (hi - lo) * (w, h); m = np.zeros((h, w), np.float32)
    for t in T: a = V[t]; l = np.maximum(np.floor(a.min(0)).astype(int), 0); u = np.minimum(np.ceil(a.max(0)).astype(int), (w - 1, h - 1)); X, Y = np.meshgrid(np.arange(l[0], u[0] + 1), np.arange(l[1], u[1] + 1)); g = lambda p, q: (q[0] - p[0]) * (Y + .5 - p[1]) - (q[1] - p[1]) * (X + .5 - p[0]); e = np.stack((g(a[0], a[1]), g(a[1], a[2]), g(a[2], a[0]))); m[Y, X] = np.maximum(m[Y, X], (e >= 0).all(0) | (e <= 0).all(0))
    return m, w / h
def fat(m, w_px):                                                               # outline: the letters grown by some pixels
    q = np.pad(m, w_px + 2); r = q.copy()
    for a in np.linspace(0, 2 * pi, 28, endpoint=False): r = np.maximum(r, np.roll(np.roll(q, int(round(w_px * math.cos(a))), 1), int(round(w_px * math.sin(a))), 0))
    return r
def put(m, u, v, ww, hh):                                                       # u, v metres from the middle
    h, w = m.shape; x, y = (u / ww + .5) * w - .5, (v / hh + .5) * h - .5; ok = (x > 0) & (x < w - 1) & (y > 0) & (y < h - 1); x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001); i, j = x.astype(int), y.astype(int); a, b = x - i, y - j; return ok * ((m[j, i] * (1 - a) + m[j, i + 1] * a) * (1 - b) + (m[j + 1, i] * (1 - a) + m[j + 1, i + 1] * a) * b)
def label(c, h, txt, u, v, hh, col, maxw=9, edge=None, raise_=.0003, sx=1., bold=.03):
    m, r = words(txt, bold); ww = min(hh * r * sx, maxw); 
    if edge is not None: px = max(2, int(.0045 / ww * m.shape[1])); f = fat(m, px); q = put(f, u, v, ww * f.shape[1] / m.shape[1], hh * f.shape[0] / m.shape[0]); c = mix(c, edge, q); h = h + raise_ * .5 * q
    q = put(m, u, v, ww, hh); return mix(c, col, q), h + raise_ * q
# ------------------------------------------------------------------ painting: every texel knows its place on the body
def knit(S, T): p = .0027; a, b = S / p, T / p; return (np.cos(2 * pi * a) * np.cos(2 * pi * b)) * .00007 + np.cos(2 * pi * (a + b) * 2) * .00002
def thread(d, along): return ss(.0007, .0003, np.abs(d)) * ss(0, .1, .36 - np.abs(np.modf(np.abs(along) / .0036)[0] - .5))
def crest(c, h, u, v, k=1.):
    u, v = u / k, v / k; r = np.where(v > 0, np.maximum(np.abs(u) * 1.02, v * .92), np.maximum(np.abs(u) * 1.02, np.hypot(u * .75, v * .78))); c = mix(c, TRIM, ss(.0218, .0211, r)); c = mix(c, DARK * .8, ss(.0196, .0190, r)); c = mix(c, MAIN * 1.4, ss(.0180, .0174, r) * (np.modf((u + v + 1) / .0062)[0] < .5) * (v < .001)); h = h + .0006 * ss(.0218, .0205, r)
    tt = np.clip((.0162 - v) / .0150, 0, 1); leaf = np.where((v > .0012) & (v < .0162), .0056 * np.minimum(tt / .62, (1 - tt) / .38), np.where((v <= .001) & (v > -.0165), .0011, 0)); q = ss(.0003, -.0003, np.abs(u) - leaf) * (leaf > 0); q = np.maximum(q, line(v + .0005, .0009, .0003) * (np.abs(u) < .0088)); c = mix(c, WHITE, q * (r < .0185)); return c, h + .0003 * q
EDGE = None if not OWN else (DARK * .8 if LET.mean() > .35 else np.maximum(LIGHT, MAIN))
def paint_torso(S, T, U, P, L, W):
    x, y, z = np.moveaxis(P, 2, 0); f = U * W; fu = np.where(f > W / 2, f - W, f); bu = f - W / 2; h = knit(S, T); c = np.broadcast_to(MAIN * 1.05, S.shape + (3,)).copy(); front = np.abs(fu) < W / 4
    if OWN: c = KD.body(WHO, np.where(front, fu, -bu), z, MAIN, LIGHT, DARK, TRIM)
    else:
        fade = ss(1.30, .96, z); c = mix(c, DARK * 1.25, fade * .82)                       # green sinking into dark towards the hem
        t = np.abs(fu if 0 else np.where(front, fu, bu)); ch = np.modf((z - t * .85 + 3) / .046)[0]; tone = ss(.0, .06, ch) * ss(.46, .40, ch); c = c * (1 + (.34 * tone - .10) * ss(.94, 1.10, z) * ss(1.46, 1.26, z))[..., None]       # chevrons, tone on tone
    side = W / 4 - np.abs(np.abs(np.where(front, fu, bu)) - 0); sw = .038 + .020 * ss(1.30, .95, z); pan = ss(-.0008, .0008, sw - side) * (z < 1.6); c = mix(c, DARK * .9, pan); pip = side - sw; c = mix(c, TRIM, line(pip, .0021) * ((np.abs(x) < .148) | (z < ZA - .01))); c = mix(c, DARK * .9, ss(.147, .150, np.abs(x)) * (z > ZA + .005)); h = h + .0007 * ss(.0030, .0008, np.abs(pip)) - .0003 * line(np.abs(pip) - .0040, .0006); st = thread(np.abs(pip) - .0068, S); c = mix(c, c * 1.8 + .01, st * .7); h = h + .00018 * st
    m_ = np.modf(S / .0030)[0]; m2 = np.modf(T / .0030 + np.floor(S / .0030) % 2 * .5)[0]; ho = ss(.26, .16, np.hypot(m_ - .5, m2 - .5)) * pan; c = c * (1 - .5 * ho)[..., None]; h = h - .00015 * ho                        # airy net at the sides
    e = S; c = mix(c, DARK, ss(.0006, -.0006, e - .0125) * 0); st = thread(e - .020, T) + thread(e - .0235, T); c = mix(c, c * 1.7 + .012, st * .8); h = h - .0004 * ss(.0014, 0, np.abs(e - .0245)) + .0002 * st
    # placket with two buttons
    zn = float(NZ[0]); pl = (np.abs(fu) < .0155) & (z > zn - .118) & front; ed = np.minimum(.0155 - np.abs(fu), z - (zn - .118)); pw = pl * 1.; c = mix(c, DARK, pw); c = mix(c, TRIM, line(ed - .0009, .0008) * (ed > -.0006) * front * (np.abs(fu) < .017) * (z > zn - .120)); h = h + .0006 * ss(0, .0012, ed) * pw; st = thread(ed - .0036, z + fu) * pw; c = mix(c, TRIM * .7, st * .6)
    for q in (.036, .084): r = np.hypot(fu, z - (zn - q)); c = mix(c, TRIM * .9, ss(.0052, .0047, r) * front); c = mix(c, DARK * .4, ss(.0010, .0007, np.hypot(np.abs(fu) - .0015, np.abs(z - (zn - q)) - .0015)) * front); h = h + .0011 * ss(.0053, .0043, r) * front - .0006 * ss(.0034, .0028, r) * front
    F = lambda A_: A_ + 9. * (~front)                                              # front only / back only
    c, h = crest(c, h, F(fu - .083), z - 1.405, 1.2); c, h = label(c, h, "KESTREL", F(fu + .083), z - 1.405, .0120, INK, 9, EDGE); c, h = label(c, h, SHIRT.get("front", KIT["name"].split()[-1]).upper(), F(fu), z - 1.300, .046, INK, .232, EDGE, .0004, .92, .045); c, h = label(c, h, SHIRT.get("city", KIT["name"].split()[0]).upper(), F(fu), z - 1.349, .0135, INK if OWN else TRIM * 1.05, .2, EDGE, .0003, 1.25)
    B_ = lambda A_: A_ + 9. * front; zb = float(NZ[NT // 2]); c, h = label(c, h, SHIRT["name"].upper(), B_(bu), z - (zb - .118), .040, INK, .245, EDGE, .0004, 1., .035); c, h = label(c, h, str(SHIRT["number"]), B_(bu), z - (zb - .282), .215, INK, .24, EDGE if OWN else TRIM, .0005, .92, .05 if not OWN else .026)
    d = np.sqrt(((P - NECKD(P)) ** 2).sum(-1)); st = thread(d - .0125, T); c = mix(c, c * 1.8 + .01, st * .6); h = h + .0002 * st; return c, h
nk = KDTree(NT); [nk.insert(v, i) for i, v in enumerate(NECK)]; nk.balance()
def NECKD(P):                                                                   # nearest point of the neckline, looked up on a coarse grid
    g = P[::16, ::16]; q = np.array([[np.array(nk.find(p)[0]) if p[2] > 1.38 else np.array((0, 0, 9.)) for p in r] for r in g]); return np.repeat(np.repeat(q, 16, 0), 16, 1)[:P.shape[0], :P.shape[1]]
SBG = {"light": DARK, "diag": MAIN}.get(OWN["sleeve"] if OWN else "", DARK); SLOGO = LET if abs(LET.mean() - SBG.mean()) > .25 else (WHITE if SBG.mean() < .4 else DARK); SEDGE = SBG * .9
def paint_sleeve(sg):
    def f(S, T, U, P, L, W):
        c = np.broadcast_to(DARK * 1.15 + .001, S.shape + (3,)).copy(); h = knit(S, T); u = (U if 1 else U) * W; u = np.where(u > W / 2, u - W, u); e = L - S                                       # u = 0 on the outside of the arm
        k = .020 + .030 * ss(0, L, S); on = ss(.0008, -.0008, np.abs(u) - k); c = mix(c, MAIN * 1.15, on); c = mix(c, TRIM, line(np.abs(u) - k, .0016)); h = h + .0005 * line(np.abs(u) - k, .0022, .0008)
        if OWN: c = KD.sleeve(OWN['sleeve'], u, S, L, MAIN, LIGHT, DARK, TRIM)
        c = mix(c, DARK * .8, ss(.0005, -.0005, e - .024)); rib = np.cos(T * 2 * pi / .0030) * .00010; h = np.where(e < .024, rib, h); c = mix(c, TRIM, line(e - .0085, .0020)); c = mix(c, WHITE, line(e - .0145, .0010)); h = h - .0004 * ss(.0014, 0, np.abs(e - .0255)); st = thread(S - .0060, T); c = mix(c, TRIM * .6, st * .6); h = h + .0002 * st
        c, h = label(c, h, "KESTREL", u * sg * SGN, S * 0 + (L * (.60 if not OWN else .42) - S), .0125, INK if not OWN else SLOGO, 9, None if not OWN else SEDGE); return c, h
    return f
def paint_collar(S, T, U, P, L, W):
    c = np.broadcast_to(DARK * .95, S.shape + (3,)).copy(); h = np.cos(T * 2 * pi / .0026) * .00009; i = np.interp(S, CS, np.arange(9)); e = np.abs(S - CS[6]); en = np.minimum(U, 1 - U) * W; leaf = (i > 4) & (i < 6.2); c = mix(c, TRIM, line(CS[6] - S - .0050, .0014) * leaf); c = mix(c, TRIM, line(en - .0050, .0014) * leaf * (S < CS[6] - .004)); return c, h
CS = np.r_[0, np.cumsum(np.linalg.norm(np.diff(COL, axis=0), axis=2).mean(1))]; SGN = -1
# ------------------------------------------------------------------ pictures
bm = bmesh.new(); C = np.zeros((SZ, SZ, 3)); C[:] = DARK; NM = np.zeros((SZ, SZ, 3)); NM[..., 2] = 1; UVF, VW, KEEP = [], [], []; uvl = bm.loops.layers.uv.new("UVMap"); full = []
def sample(G, fi, fj, wrap):
    n, m = G.shape[:2]; i = np.clip(np.floor(fi).astype(int), 0, n - 2); j = np.floor(fj).astype(int); a, b = (fi - i)[..., None], (fj - j)[..., None]; j0, j1 = (j % m, (j + 1) % m) if wrap else (np.clip(j, 0, m - 1), np.clip(j + 1, 0, m - 1)); return (G[i, j0] * (1 - b) + G[i, j1] * b) * (1 - a) + (G[i + 1, j0] * (1 - b) + G[i + 1, j1] * b) * a
def piece(name, H, L, paint, wrap, torso, flip, tuck):
    x, y, w, h = RECT[name]; W_, L_ = dim[name]; n, m = L.shape[:2]; mw = m if wrap else m - 1; vs = [[bm.verts.new(p) for p in r] for r in L]; W = weights(L.reshape(-1, 3), torso); W = (hem(L.reshape(-1, 3), W) if name == "torso" else W).reshape(n, m, -1); W = gs(gs(W, .7, 1, wrap), .7, 0)
    if name == "torso":                                                         # soft joints: hem between the two legs, cloth round the armhole
        zr = L[..., 2:3]; ax_w = ss(.105, .150, np.abs(L[..., :1])) * ss(ZA - .06, ZA, zr); lo_ = ss(1.10, 1.0, zr); W = W * (1 - lo_) + gs(W, 4.5, 1, True) * lo_; W = W * (1 - ax_w) + gs(gs(W, 1.6, 1, True), 1.8, 0) * ax_w
    
    if name.startswith("sleeve"):                                               # the sleeve belongs to the upper arm, only its seam to the shoulder
        W = gs(gs(W, 1.2, 1, True), 1.2, 0); k = ss(0, .72, np.linspace(0, 1, n))[:, None, None]; one = np.zeros(len(NAMES)); one[NAMES.index(name[6:] + "Arm")] = 1; W = W * (1 - k) + one * k
    [VW.append((vs[i][j], W[i, j])) for i in range(n) for j in range(m)]
    def face(q, uv):
        f = bm.faces.new(q[::-1] if flip else q); f.smooth = True
        for l, t in zip(f.loops, uv[::-1] if flip else uv): l[uvl].uv = ((x + t[0] * w) / SZ, (y + t[1] * h) / SZ)
    for i in range(n - 1):
        for j in range(mw): face((vs[i][j], vs[i][(j + 1) % m], vs[i + 1][(j + 1) % m], vs[i + 1][j]), [(j / mw, i / (n - 1)), ((j + 1) / mw, i / (n - 1)), ((j + 1) / mw, (i + 1) / (n - 1)), (j / mw, (i + 1) / (n - 1))])
    for i0, inn, dz in tuck:                                                    # turned-in edge: nobody sees through the hem or the cuff
        c0 = L[i0].mean(0); r2 = [bm.verts.new(p + (c0 - p) * inn + np.array(dz)) for p in L[i0]]; [VW.append((r2[j], W[i0, j])) for j in range(m)]; v0 = i0 % n / (n - 1) if i0 >= 0 else 1.; a_ = vs[i0]
        for j in range(mw): q = (a_[j], a_[(j + 1) % m], r2[(j + 1) % m], r2[j]); face(q[::-1] if i0 == 0 else q, [(j / mw, v0)] * 4)
    full.append((name, vs, r_ := (x, y, w, h)));  return vs
def texture(name, H, L, paint, wrap, Nl):
    x, y, w, h = RECT[name]; W_, L_ = dim[name]; g = 6; gx, gy = np.meshgrid((np.arange(-g, w + g) + .5) / w, (np.arange(-g, h + g) + .5) / h); ux, uy = np.clip(gx, 0, 1), np.clip(gy, 0, 1); nH, mH = H.shape[:2]; nL, mL = L.shape[:2]; mm = lambda m: m if wrap else m - 1; at = lambda G: sample(G, uy * (len(G) - 1), ux * mm(G.shape[1]), wrap)
    Pl = at(L); c, ht = paint(uy * L_, ux * W_, ux, Pl, L_, W_); Hs = gs(H, .8, 1, wrap) if name != "collar" else H; du = (np.roll(Hs, -1, 1) - np.roll(Hs, 1, 1)) if wrap else np.gradient(Hs, axis=1); dv = np.gradient(Hs, axis=0); nh = un(np.cross(du, dv)); nh = nh * np.sign((sample(Nl, np.linspace(0, nL - 1, nH)[:, None] * np.ones(mH), np.arange(mH)[None] * mm(mL) / mm(mH) * np.ones((nH, 1)), wrap) * nh).sum(-1, keepdims=True)); Nh = un(at(nh)); N0 = un(at(Nl))
    tu = at((np.roll(L, -1, 1) - np.roll(L, 1, 1)) if wrap else np.gradient(L, axis=1)); tv = at(np.gradient(L, axis=0)); T_ = un(tu - N0 * (tu * N0).sum(-1, keepdims=True)); B_ = np.cross(N0, T_); B_ = B_ * np.sign((B_ * tv).sum(-1, keepdims=True)); gyh, gxh = np.gradient(ht); fold = np.stack([(Nh * q).sum(-1) for q in (T_, B_, N0)], -1); fold[..., 2] = np.maximum(fold[..., 2], .35); fold = un(fold); n = un(np.dstack((fold[..., 0] / fold[..., 2] - gxh / (W_ / w), fold[..., 1] / fold[..., 2] - gyh / (L_ / h), np.ones_like(ht))))
    if name != "collar":                                                        # hollows of the folds, measured as depth under the smoothed cloth
        s = 5; Sm = gs(gs(H, s, 1, wrap), s, 0); dp = ((H - Sm) * nh).sum(-1); dp = at(dp[..., None])[..., 0]; c = c * np.clip(1 + dp / .006 * .42, .55, 1.16)[..., None]
    X0, Y0 = x - g, y - g; a, b = max(0, -X0), max(0, -Y0); C[Y0 + b:Y0 + c.shape[0], X0 + a:X0 + c.shape[1]] = c[b:, a:]; NM[Y0 + b:Y0 + c.shape[0], X0 + a:X0 + c.shape[1]] = n[b:, a:]
jobs = [("torso", TH_, L0, paint_torso, True, True, False, [(0, .03, (0, 0, .016))])]
for (nm, H, L), sg in zip(P_[1:], (1, -1)): jobs.append((nm, H, L, paint_sleeve(sg), True, False, sg > 0, [(-1, .06, (-.012 * sg, 0, .022)), (0, .25, (-.004 * sg, 0, 0))]))
jobs.append(("collar", COL, COL, paint_collar, False, True, False, []))
for q in jobs: piece(*q)
bm.verts.index_update(); bm.normal_update()
for nm, vs, _ in full:                                                          # every piece faces away from the body
    c0 = np.mean([v.co for r in vs for v in r], 0); nn = np.array([[v.normal for v in r] for r in vs]); pp = np.array([[v.co for v in r] for r in vs]); q = (nn * (pp - (pp.mean(1, keepdims=True) if nm != "collar" else np.array((0, NC[1], 1.5))))); s = q.sum(-1)[1:-1] if nm != "collar" else q.sum(-1)[5:7]; say(nm, "faces outward" if s.mean() > 0 else "FLIPPED")
    if s.mean() < 0:
        sv = {v for r in vs for v in r}; fs = {f for v in sv for f in v.link_faces}; bmesh.ops.reverse_faces(bm, faces=list(fs))
bm.normal_update()
for q, (nm, vs, _) in zip(jobs, full): texture(q[0], q[1], q[2], q[3], q[4], np.array([[v.normal for v in r] for r in vs], float)); say("painted", nm)
def save(name, A_, data):
    A_ = A_ * .5 + .5 if data else np.where(A_ < .0031308, A_ * 12.92, 1.055 * np.maximum(A_, 1e-9) ** (1 / 2.4) - .055); im = bpy.data.images.new(name, SZ, SZ, is_data=data); im.pixels.foreach_set(np.concatenate((np.clip(A_, 0, 1), np.ones((SZ, SZ, 1))), 2).astype(np.float32).ravel()); im.filepath_raw = os.path.join(OUTK, name + ".png"); im.file_format = "PNG"; im.save(); return im
IC, IN = save(WHO + "_Shirt", C, False), save(WHO + "_Shirt_normal", NM, True)
bm.verts.index_update(); wt = [(v.index, w) for v, w in VW]; me = bpy.data.meshes.new("HD_Jersey"); m = bpy.data.materials.new("Shirt"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .78; b.inputs["Specular IOR Level"].default_value = .25; t = nt.nodes.new("ShaderNodeTexImage"); t.image = IC; nt.links.new(t.outputs[0], b.inputs["Base Color"]); t = nt.nodes.new("ShaderNodeTexImage"); t.image = IN; q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t.outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"]); me.materials.append(m); bm.to_mesh(me); o = bpy.data.objects.new("HD_Jersey", me); sc.collection.objects.link(o)
for n in NAMES: o.vertex_groups.new(name=n)
for i, w in wt:
    k = np.argsort(-w)[:4]; q = w[k] / w[k].sum()
    for a, b in zip(k, q):
        if b > .002: o.vertex_groups[NAMES[a]].add([i], float(b), "REPLACE")
me.calc_loop_triangles(); say("Jersey triangles", len(me.loop_triangles))
# ------------------------------------------------------------------ trousers: his own cut, new cloth
import bmesh as _b
SZT = 2048; bt = _b.new(); bt.from_mesh(TO.data); bt.verts.ensure_lookup_table(); X = TV.copy(); jz = BVHTree.FromPolygons(L0.reshape(-1, 3).tolist(), [(r_ * 48 + c_, r_ * 48 + (c_ + 1) % 48, (r_ + 1) * 48 + (c_ + 1) % 48, (r_ + 1) * 48 + c_) for r_ in range(len(L0) - 1) for c_ in range(48)])
k_ = ss(.875, .945, X[:, 2]); cy = X[X[:, 2] > .95][:, 1].mean(); ax_ = np.stack((0 * X[:, 0], 0 * X[:, 0] + cy, X[:, 2]), 1); X = ax_ + (X - ax_) * (1 - .15 * k_)[:, None]                          # tucked in under the shirt
for v, p in zip(bt.verts, X): v.co = p
_b.ops.delete(bt, geom=[f for f in bt.faces if min(v.co.z for v in f.verts) > .985], context="FACES"); bt.normal_update(); mt = bpy.data.meshes.new("HD_Trousers"); bt.to_mesh(mt); bt.free(); ot = bpy.data.objects.new("HD_Trousers", mt); sc.collection.objects.link(ot)
for g in TO.vertex_groups: ot.vertex_groups.new(name=g.name)
mt.calc_loop_triangles(); V = np.array([v.co for v in mt.vertices]); N_ = np.array([v.normal for v in mt.vertices]); LT = np.array([t.loops[:] for t in mt.loop_triangles]); VT = np.array([t.vertices[:] for t in mt.loop_triangles]); uv = np.array([q.uv for q in mt.uv_layers[0].data])[LT]; bv = BVHTree.FromPolygons(V.tolist(), VT.tolist()); ray = un(np.random.default_rng(2).normal(size=(32, 3))); ao = np.array([np.mean([1 if h is None else h / .05 for h in (bv.ray_cast(Vector(p + n * .001), Vector(q), .05)[3] for q in un(ray + n * 1.02))]) for p, n in zip(V, N_)])
def raster(tri, val, size):
    P = np.zeros((size, size, val.shape[2]), np.float32); M = np.zeros((size, size), bool)
    for a, w in zip(tri * size, val):
        l = np.maximum(np.floor(a.min(0) - 2).astype(int), 0); u = np.minimum(np.ceil(a.max(0) + 2).astype(int), size - 1); x, y = np.meshgrid(np.arange(l[0], u[0] + 1), np.arange(l[1], u[1] + 1)); d = (a[1, 1] - a[2, 1]) * (a[0, 0] - a[2, 0]) + (a[2, 0] - a[1, 0]) * (a[0, 1] - a[2, 1])
        if abs(d) < 1e-9: continue
        p = ((a[1, 1] - a[2, 1]) * (x + .5 - a[2, 0]) + (a[2, 0] - a[1, 0]) * (y + .5 - a[2, 1])) / d; q = ((a[2, 1] - a[0, 1]) * (x + .5 - a[2, 0]) + (a[0, 0] - a[2, 0]) * (y + .5 - a[2, 1])) / d; b = np.stack((p, q, 1 - p - q), -1); inn = (b >= 0).all(-1); e = (b > -2.2 / max(math.sqrt(abs(d)), 2.2)).all(-1) & (inn | ~M[y, x]); P[y[e], x[e]] = b[e] @ w; M[y[e], x[e]] |= inn[e]
    return P, M | (np.abs(P).sum(-1) > 0)
leg = np.zeros(len(V)); 
for sd, sg in (("Left", 1), ("Right", -1)):                                     # metres round the leg from its outer seam
    a, k, f = BN[sd + "UpLeg"], BN[sd + "Leg"], BN[sd + "Foot"]; m_ = V[:, 0] * sg > 0; ax = np.stack([np.interp(V[:, 2], (f[2], k[2], a[2]), (f[i], k[i], a[i])) for i in (0, 1)], 1); q = V[:, :2] - ax; r = np.hypot(q[:, 0], q[:, 1]); leg = np.where(m_, np.arctan2(q[:, 1] - .10 * r, q[:, 0] * sg) * np.clip(r, .05, .12), leg)
P, M = raster(uv, np.c_[V, ao, leg][VT], SZT); x, y, z, a, u = [P[..., i].astype(float) for i in range(5)]
if OWN:                                                                         # the side stripe straight from the place of every texel: no jumps in folds or at the inner seam
    u = np.full(x.shape, .2)
    for sd, sg in (("Left", 1), ("Right", -1)): q = [BN[sd + b] for b in ("Foot", "Leg", "UpLeg")]; ax = [np.interp(z, [p[2] for p in q], [p[i] for p in q]) for i in (0, 1)]; qx, qy = (x - ax[0]) * sg, y - ax[1]; u = np.where((x * sg > 0) & (qx > 0), np.abs(qy - .10 * np.hypot(qx, qy)), u)
gy, gx = np.meshgrid(np.arange(SZT), np.arange(SZT), indexing="ij"); den = np.median(np.linalg.norm(V[VT[:, 0]] - V[VT[:, 1]], axis=1) / np.maximum(np.linalg.norm(uv[:, 0] - uv[:, 1], axis=1), 1e-6)) / SZT; S, T = gy * den, gx * den
if OWN and BODYOF in ("grace", "mira", "ayla", "tessa"):                                        # wide trousers: a deep fold splits the stripe, so its middle line is a smooth curve down the picture
    v = np.full(u.shape, .2)
    for sg in (1, -1):
        hit_ = (u < .016) & M & (x * sg > 0) & (z > .06); rw = np.where(hit_.sum(1) > 4)[0]; cx = np.array([np.where(hit_[r_])[0].mean() for r_ in rw]); ok = np.ones(len(rw), bool)
        for _ in range(8): k_ = np.polyfit(rw[ok] / SZT, cx[ok], 3); rs = np.abs(cx - np.polyval(k_, rw / SZT)); ok = rs <= max(np.percentile(rs, 70), 4)
        q = np.abs(gx - np.polyval(k_, gy / SZT)) * den; v = np.where(M & (x * sg > 0) & (q < .06), q, v)
    u = v
c = np.broadcast_to(LEGS, S.shape + (3,)).copy(); c = c * (1 + .05 * np.sin(S * 90 + 2 * np.sin(T * 31)) * np.sin(T * 70))[..., None]; w = .017 + .012 * ss(.70, 1.0, z); pan = ss(.0006, -.0006, np.abs(u) - w); c = mix(c, (MAIN if OWN and OWN["legs"] == "d" else DARK) * .95, pan); c = mix(c, TRIM, line(np.abs(u) - w, .0017)); st = thread(np.abs(u) - w - .0050, z) + thread(np.abs(u) - w - .0078, z); c = mix(c, c * 1.8 + .01, st * .6); c = c * (.40 + .60 * np.clip(a / np.percentile(ao, 70), 0, 1))[..., None]
tw = np.sin((S + T) * 2 * pi / .0024) * .00005 + .0005 * line(np.abs(u) - w, .0024, .0008) + .0002 * st; hy, hx = np.gradient(tw); old = bpy.data.images.load(os.path.join(os.path.dirname(SRC) if "_oldkit" not in SRC else SRC[:-4], BODYOF + "_Trousers_normal.png")); old.colorspace_settings.name = "Non-Color"; on = np.empty(old.size[0] * old.size[1] * 4, np.float32); old.pixels.foreach_get(on); on = on.reshape(old.size[1], old.size[0], 4)[..., :3] * 2 - 1; k = SZT // on.shape[0]
on = np.repeat(np.repeat(on, k, 0), k, 1) if k > 1 else on; on = gs(gs(on, k * .6, 0), k * .6, 1) if k > 1 else on; nz = np.maximum(on[..., 2], .3); n = un(np.dstack((on[..., 0] / nz * 1.25 - hx / den, on[..., 1] / nz * 1.25 - hy / den, np.ones_like(nz)))); c[~M] = LEGS
I2, N2 = save(WHO + "_Trouser", c, False), save(WHO + "_Trouser_normal", n, True); m2 = m.copy(); m2.name = "Trouser"; [setattr(q, "image", I2 if q.image == IC else N2) for q in m2.node_tree.nodes if q.type == "TEX_IMAGE"]; mt.materials.clear(); mt.materials.append(m2); [setattr(p, "material_index", 0) for p in mt.polygons]; mt.calc_loop_triangles(); say("Trousers triangles", len(mt.loop_triangles))
bpy.data.libraries.write(os.path.join(OUTK, WHO + "_cloth.blend"), {o, ot}, compress=True); say("saved")
