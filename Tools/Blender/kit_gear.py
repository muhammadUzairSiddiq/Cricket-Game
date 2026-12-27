"""HD batting gloves and leg guards for one player: new geometry on the shared rest pose, one 2048 colour map and one depth (normal) map for both.
blender --background --python kit_gear.py -- faris            -> out/kit/faris_gear.blend, faris_Gear.png, faris_Gear_normal.png
Every piece is a loft, so its layout on the picture is a plain rectangle (rows x points round) and is painted in real metres.
"""
import os, sys, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); WHO = sys.argv[sys.argv.index("--") + 1]; OUTK = os.path.join(HERE, "out", "kit"); os.makedirs(OUTK, exist_ok=True)
_f = os.path.join(HERE, "build_batting.py"); _s = open(_f, encoding="utf8").read(); __file__ = _f; exec(compile(_s[:_s.index("\nbat = build_bat()")], _f, "exec"), globals())
from mathutils.bvhtree import BVHTree
TEAM = json.load(open(os.path.join(HERE, "team_kits.json"), encoding="utf8")); sys.path.insert(0, HERE); import kit_designs as KD; KIT, _sh = KD.kit_of(TEAM, WHO)
MAIN, DARK, TRIM = [np.array(KIT[k], float) for k in ("main", "dark", "trim")]; WHITE = np.array((.80, .80, .765)); CREAM = np.array((.66, .64, .57)); BLACK = np.array((.012, .013, .014))
SZ = 2048
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1)); mix = lambda c, col, w: c * (1 - w[..., None]) + np.asarray(col) * w[..., None]
line = lambda d, w, s=.00035: ss(w + s, w - s, np.abs(d))
bm = bmesh.new(); PATCH = []; WT = []
def loft_uv(rows, key, paint, wt, cap=True, closed=True, hide=()):
    """rows of points -> faces with a rectangle of their own; pieces with the same key (left and right hand) share one rectangle"""
    R = [[Vector(c) for c in r] for r in rows]; m, k = len(R), len(R[0]); vs = [[bm.verts.new(c) for c in r] for r in R]; k2 = k + (1 if closed else 0)
    P = np.array([[tuple(r[j % k]) for j in range(k2)] for r in R]); ds = np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1); dt = np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0); s = np.r_[0, np.cumsum(ds)]; t = np.r_[0, np.cumsum(dt)]
    p = dict(key=key, P=P, s=s, t=t, paint=paint, faces=[], vs=vs, closed=closed)
    for i in range(m - 1):
        for j in range(k if closed else k - 1):
            if (i, j) in hide: continue
            f = bm.faces.new((vs[i][j], vs[i][(j + 1) % k], vs[i + 1][(j + 1) % k], vs[i + 1][j])); f.smooth = True; p["faces"].append((f, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))))
    if cap and closed:
        for r, i in ((vs[0], 0), (vs[-1], m - 1)): f = bm.faces.new(r); f.smooth = True; p["faces"].append((f, tuple((i, j) for j in range(k))))
    for r in vs:
        for v in r: WT.append((v, wt(v.co)))
    PATCH.append(p); return p
# ------------------------------------------------------------------ what the materials look like: functions of S (metres along), T (metres round), U (0..1 along), A (0..1 round) -> colour, height in metres
def leather(S, T, amp=1.):
    n = np.zeros_like(S); r = np.random.default_rng(4)
    for f, a in ((900, .35), (1900, .3), (3400, .2)):
        for _ in range(3): th = r.uniform(0, math.pi); n += a * np.sin((S * math.cos(th) + T * math.sin(th)) * f + r.uniform(0, 6) + 1.6 * np.sin((S * math.sin(th) - T * math.cos(th)) * f * .6))
    return n * .000022 * amp
def mesh_cloth(S, T, p=.0021):                                                  # breathable net: small holes in staggered rows
    i = np.floor(S / p); t = T + (i % 2) * p / 2; d = np.hypot((S / p - i - .5) * p, (np.modf(t / p)[0] - .5) * p); return ss(p * .16, p * .30, d)
def stitch(d, along, w=.00055, pitch=.0032):                                      # a row of thread; d distance from the seam
    return ss(w, w * .4, np.abs(d)) * ss(.0, .12, .5 - np.abs(np.modf(np.abs(along) / pitch)[0] - .5) - .10)
def edge(U, A, S, T, L, W): return np.minimum(S, L - S)
def pad_paint(col, piping=None):
    def f(S, T, U, A, L, W, nx, ny):
        out = ss(-.1, .35, ny); c = np.broadcast_to(np.array(col), S.shape + (3,)).copy(); h = leather(S, T); e = np.minimum(S, L - S)
        side = np.minimum(np.abs(np.abs(nx) - .80), 9) * .012
        st = stitch(e - .0030, T) * out; h = h - .00055 * ss(.0014, .0, np.abs(e - .0030)) * out + .0003 * st; c = mix(c, np.array(col) * .72, ss(.0016, .0, np.abs(e - .0030)) * .55 * out); c = mix(c, WHITE * .95 if sum(col) < 1 else CREAM * .75, st * .8)
        if piping is not None: c = mix(c, piping, ss(.0012, .0008, e))
        return c, h
    return f
def base_paint(S, T, U, A, L, W, nx, ny):                                       # leather palm side, dark net between the rolls
    out = ss(-.25, .05, ny); m = mesh_cloth(S, T); c = np.broadcast_to(CREAM, S.shape + (3,)).copy(); c = mix(c, DARK * 1.4 + .004, out); c = mix(c, DARK * .35, out * (1 - m)); h = leather(S, T, 1.4) * (1 - out) + out * m * .00025; return c, h
def cuff_paint(S, T, U, A, L, W, nx, ny):
    c = np.broadcast_to(WHITE, S.shape + (3,)).copy(); h = leather(S, T, .8); rib = np.sin(T * 2 * math.pi / .0052) * .00016; band = ss(.60, .64, U); c = mix(c, DARK * 1.3, band); h = h * (1 - band) + rib * band
    c = mix(c, TRIM, line(S - .0055, .0012)); st = stitch(S - .0085, T); c = mix(c, CREAM * .8, st); return c, h
_words = {}
def words(txt):
    if txt in _words: return _words[txt]
    cu = bpy.data.curves.new("t", "FONT"); cu.body = txt; cu.offset = .028; cu.space_character = 1.08; o = bpy.data.objects.new("t", cu); scene.collection.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles(); V = np.array([v.co[:2] for v in me.vertices]); T = np.array([t.vertices[:] for t in me.loop_triangles]); bpy.data.objects.remove(o)
    lo, hi = V.min(0), V.max(0); w = 1024; h = int(w * (hi - lo)[1] / (hi - lo)[0]); V = (V - lo) / (hi - lo) * (w, h); m = np.zeros((h, w), np.float32)
    for t in T:
        a = V[t]; l = np.maximum(np.floor(a.min(0)).astype(int), 0); u = np.minimum(np.ceil(a.max(0)).astype(int), (w - 1, h - 1)); X, Y = np.meshgrid(np.arange(l[0], u[0] + 1), np.arange(l[1], u[1] + 1)); g = lambda p, q: (q[0] - p[0]) * (Y + .5 - p[1]) - (q[1] - p[1]) * (X + .5 - p[0]); e = np.stack((g(a[0], a[1]), g(a[1], a[2]), g(a[2], a[0]))); m[Y, X] = np.maximum(m[Y, X], (e >= 0).all(0) | (e <= 0).all(0))
    _words[txt] = (m, w / h); return _words[txt]
def decal(txt, u, v, ww):                                                       # u, v in metres from the middle of the word
    m, r = words(txt); h, w = m.shape; x = (u / ww + .5) * w - .5; y = (v / (ww / r) + .5) * h - .5; ok = (x > 0) & (x < w - 1) & (y > 0) & (y < h - 1); x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001); i, j = x.astype(int), y.astype(int); a, b = x - i, y - j
    return ok * ((m[j, i] * (1 - a) + m[j, i + 1] * a) * (1 - b) + (m[j + 1, i] * (1 - a) + m[j + 1, i + 1] * a) * b)
# ------------------------------------------------------------------ gloves
def build_hd_gloves():
    R0 = HANDLE_R + .0012; box = lambda K, e=.55: [(math.copysign(abs(math.cos(t)) ** e, math.cos(t)), math.copysign(abs(math.sin(t)) ** e, math.sin(t))) for t in ((j + .5) * 2 * math.pi / K for j in range(K))]
    sq8, sq10, sq12 = box(8), box(10), box(12)
    for s in ("Left", "Right"):
        f, u, p = HR[s]; wr = HEAD[s + "Hand"]; a = u * ca + f * sa; e = f * ca - u * sa; g = wr + f * GRIP_F + p * GRIP_P; hand = lambda c: {s + "Hand": 1.}; bend = lambda c: (lambda k: {s + "Hand": k, s + "ForeArm": 1 - k})(smooth01(((c - wr).dot(f) + .032) / .036))
        def sweep(rows, key, paint, sq, wt=hand, cap=True): return loft_uv([[c + wd * (hw * x) + nd * ((ho if y > 0 else hi) * y) for x, y in sq] for c, wd, nd, hw, hi, ho in rows], "G" + key, lambda S, T, U, A, L, W, q=sq: paint(S, T, U, A, L, W, *[np.interp(A, np.linspace(0, 1, len(q) + 1), [z[i] for z in q] + [q[0][i]]) for i in (0, 1)]), wt, cap)
        n_ = lambda ph: e * math.cos(rad(ph)) + p * math.sin(rad(ph))
        # fingers: a slim covered finger round the handle, three separate rolls on each, open joints between them
        for i, end in enumerate((140, 152, 149, 135)):
            st0 = (1.5 - i) * .0226 - .0035; br = [-64, (4, 10, 7, -1)[i], (66, 76, 72, 60)[i], end]; wide = (1., 1.03, 1., .92)[i]; at = lambda ph, lift: g + a * (st0 + .0085 * (ph + 66) / 210) + n_(ph) * (R0 + lift)
            rows = [(at(ph, .0070), a, n_(ph), .0098 * wide * k, .0070, .0068 * k) for ph, k in [(-66 + (end + 66) * q / 9, 1.) for q in range(10)] + [(end + 5, .72)]]; sweep(rows, "finger", base_paint, sq8)
            for k in range(3):
                p0, p1 = br[k] + 3.2, br[k + 1] - 3.2; hi = (.0128, .0120, .0102)[k]; col = (MAIN * 1.15 if k == 1 else WHITE)
                rows = [(at(p0 + (p1 - p0) * q, .0098), a, n_(p0 + (p1 - p0) * q), .01115 * wide * wk, .0030, hi * ok) for q, wk, ok in ((0, .86, .42), (.10, .97, .86), (.34, 1., 1.), (.66, 1., 1.), (.90, .97, .86), (1, .86, .42))]
                sweep(rows, "roll%d" % k, pad_paint(col), sq10)
        # hand: covered with the same net, leather on the palm side
        q100, q66 = n_(-104), n_(-66); rm = R0 + .0125
        spine = [(wr - f * .012, u, -p, .0255, .022, .0195), (wr + f * .007, u, -p, .0335, .025, .0215), (wr + f * .026 + u * .001, (u * .8 + a * .2).normalized(), -p, .039, .0225, .0185), (wr + f * .044 + a * .001, (u * .4 + a * .6).normalized(), -p, .0425, .0185, .016), (g + q100 * rm, a, q100, .0445, .0125, .0140), (g + (q100 + q66).normalized() * rm, a, (q100 + q66).normalized(), .0448, .0125, .0140), (g + q66 * rm, a, q66, .0445, .0115, .0115), (g + (q66 + e * .25).normalized() * rm, a, (q66 + e * .25).normalized(), .0405, .009, .0070)]
        sweep(spine, "hand", base_paint, sq12, bend); P = np.array([[*c, *wd, *nd, hw, hi, ho] for c, wd, nd, hw, hi, ho in spine]); at_ = lambda k: [float(np.interp(k, range(len(P)), P[:, j])) for j in range(12)]
        # back of the hand: four rolls side by side following the fingers, and a wrist bar
        for j in range(4):
            x0 = (1.5 - j) * .5; rows = []
            for q, wk, ok in ((0, .82, .40), (.08, .96, .85), (.35, 1, 1), (.7, 1, 1), (.92, .96, .85), (1, .82, .40)):
                z = at_(1.55 + (5.35 - 1.55) * q); c, wd, nd = Vector(z[:3]), Vector(z[3:6]).normalized(), Vector(z[6:9]).normalized(); hw = z[9] * .243
                rows.append((c + wd * (z[9] * .985 * x0) + nd * (z[11] - .0035 - (.0022 if j in (0, 3) else 0)), (wd - nd * (.20 * (1 if j == 0 else -1) if j in (0, 3) else 0)).normalized(), nd, hw * wk, .004, .0135 * ok))
            def back_col(S, T, U, A, L, W, nx, ny, j=j):
                c, h = pad_paint(WHITE)(S, T, U, A, L, W, nx, ny); d = U - (.56 + .075 * j) + nx * .035; out = ss(-.05, .2, ny); c = mix(c, MAIN * 1.15, ss(-.115, -.110, d) * ss(.115, .110, d) * out); c = mix(c, TRIM, (line(d - .135, .010, .003) + line(d + .135, .010, .003)) * out); return c, h
            sweep(rows, "back%d" % j, back_col, sq10, bend)
        rows = []
        for q, wk, ok in ((0, .9, .4), (.2, 1, .9), (.8, 1, .9), (1, .9, .4)): z = at_(.35 + .85 * q); rows.append((Vector(z[:3]) + Vector(z[6:9]).normalized() * (z[11] - .003), Vector(z[3:6]).normalized(), Vector(z[6:9]).normalized(), z[9] * .94 * wk, .004, .0115 * ok))
        sweep(rows, "bar", pad_paint(DARK * 1.5 + .004, TRIM), sq10, bend)
        # thumb: covered thumb with two rolls
        pts = [(wr + f * .010 + u * .018 + p * .008, .015, .0165, .014, None), (wr + f * .028 + u * .031 + p * .013, .0172, .0168, .0160, None), (wr + f * .045 + u * .041 + p * .017, .0162, .0130, .0150, None)]
        def th(ph): n = n_(ph); q = .0215 + .0125 * smooth01((ph - 140) / 80); over = .0235 * smooth01((186 - ph) / 34); return g + a * q + n * (R0 + .0082 + over), n
        for ph, k in ((210, 1.), (198, 1.), (184, 1.), (168, 1.), (152, .97), (140, .78), (135, .5)): c, n = th(ph); pts.append((c, .0128 * k, .0082 * min(1, k), .0100 * k, n))
        def frames(pts):
            rows = []
            for i, (c, hw, hi, ho, n) in enumerate(pts):
                d = (pts[min(i + 1, len(pts) - 1)][0] - pts[max(i - 1, 0)][0]).normalized(); q = c - g; n = n or (q - a * q.dot(a)).normalized(); n = (n - d * n.dot(d)).normalized(); rows.append((c, d.cross(n).normalized(), n, hw, hi, ho))
            return rows
        sweep(frames(pts), "thumb", base_paint, sq10, bend)
        for key, p0, p1, hw, hh, col in (("tpad0", 212, 184, .0150, .0128, WHITE), ("tpad1", 178, 143, .0140, .0118, MAIN * 1.15)):
            pp = []
            for q, wk, ok in ((0, .84, .4), (.12, .97, .86), (.4, 1, 1), (.72, 1, 1), (.92, .95, .82), (1, .78, .36)): c, n = th(p0 + (p1 - p0) * q); pp.append((c + n * .0050, hw * wk, .003, hh * ok, n))
            sweep(frames(pp), key, pad_paint(col), sq10)
        # cuff and strap
        k = 20; ring = lambda d, hu, hp: [wr + f * d + u * (hu * math.cos(j * 2 * math.pi / k)) + p * (hp * math.sin(j * 2 * math.pi / k)) for j in range(k)]
        loft_uv([ring(*q) for q in ((-.088, .0345, .032), (-.091, .0385, .0360), (-.087, .0402, .0376), (-.076, .0392, .0366), (-.060, .0378, .0350), (-.040, .0366, .0333), (-.022, .0365, .0330), (-.004, .0385, .0320), (.001, .0378, .0308), (.001, .033, .025))], "Gcuff", lambda *q: cuff_paint(*q, 0, 1), bend, cap=False)
        def strap(S, T, U, A, L, W, s=s):
            c = np.broadcast_to(DARK * 1.3 + .003, S.shape + (3,)).copy(); h = np.sin(S * 2 * math.pi / .0012) * .00005 + np.sin(T * 2 * math.pi / .0012) * .00005; e_ = np.minimum(S, L - S); c = mix(c, TRIM, line(e_ - .0030, .0007)); h = h + .0003 * line(e_ - .0030, .0007)
            sgn = -1 if s == "Left" else 1
            for a0 in (.75, .25): w_ = decal("KESTREL", sgn * (A - a0) * W * (1), (L / 2 - S) * (1), .046) * 1.; c = mix(c, WHITE, w_); h = h + .00025 * w_
            return c, h
        loft_uv([ring(*q) for q in ((-.0725, .0386, .0360), (-.0720, .0424, .0398), (-.0700, .0428, .0402), (-.0480, .0406, .0378), (-.0460, .0402, .0372), (-.0455, .0366, .0335))], "Gstrap" + s, strap, bend, cap=False)
    # the bare hand inside is taken out by the game file; nothing to do here
# ------------------------------------------------------------------ leg guards
def build_hd_pads():
    surf = leg_surface(); N = 33; ANG = [rad(5 * i) for i in range(72)]
    CANE = 7                                                                    # upright rolls across the front
    for s, sx in (("Left", 1), ("Right", -1)):
        kn, an = HEAD[s + "Leg"], HEAD[s + "Foot"]; K = kn.z; hit = lambda c, a: (surf[s].ray_cast(c, Vector((math.cos(a), math.sin(a), 0)), .25)[3] or .055); ax = lambda q: kn + (an - kn) * ((kn.z - q) / (kn.z - an.z))
        def section(z):
            zz = max(z, .25); c = ax(zz); c.z = zz; c = c + Vector(((hit(c, 0) - hit(c, math.pi)) / 2, (hit(c, math.pi / 2) - hit(c, -math.pi / 2)) / 2, 0)); r = [hit(c, a) for a in ANG]; r = [max(r[i], sum(r[(i + k) % 72] for k in range(-3, 4)) / 7) for i in range(72)]; d = ax(z) - ax(zz); return c + Vector((d.x, d.y, z - zz)), r
        ZG = np.linspace(.10, K + .165, 34); SE = [section(z) for z in ZG]; CG = np.array([tuple(q[0]) for q in SE]); RG = np.array([q[1] for q in SE]); RG = np.stack([RG[max(0, i - 2):i + 3].mean(0) for i in range(len(ZG))])
        def at(z, a): c = np.array([np.interp(z, ZG, CG[:, i]) for i in range(3)]); c[2] = z; r0 = np.array([np.interp(z, ZG, RG[:, j]) for j in range(72)]); return c, float(np.interp(a % (2 * math.pi), ANG + [2 * math.pi], np.append(r0, r0[0])))
        wt = lambda c: (lambda k: {s + "Leg": 1 - k, s + "UpLeg": k})(.42 * float(mj_((c.z - (K - .01)) / .10))); wl = lambda c: {s + "Leg": 1.}
        # v: 0 bottom .. 1 top. Below the knee straight canes, three knee rolls, then the top wing with a rounded edge
        KZ0, KZ1 = K - .058, K + .062; lowz = lambda q: .100 + .030 * abs(q) ** 2.2; topz = lambda q: K + .160 - .072 * abs(q) ** 2.4
        rowsv = [("s", x) for x in (0, .012, .05, .14, .28, .44, .60, .76, .90, .985)] + [("k", (i + x) / 3) for i in range(3) for x in (.0, .16, .5, .84)] + [("t", x) for x in (0, .06, .25, .5, .72, .88, .97, 1)]
        def surface(part, v, q, inner=False):
            z = {"s": lambda: lowz(q) + (KZ0 - lowz(q)) * v, "k": lambda: KZ0 + (KZ1 - KZ0) * v, "t": lambda: KZ1 + (topz(q) - KZ1) * v}[part](); o_ = q * sx                              # o_ > 0: the outer side of the leg
            span = rad(np.interp(z, (.10, .20, K - .10, K, K + .16), (66, 84, 98, 100, 82))) * (1.04 if o_ > 0 else .97); a = -math.pi / 2 + span * q; c, r = at(z, a); r += .004
            flare = .012 * max(0, abs(q) - .74) / .26 * np.interp(z, (.12, .25, K, K + .15), (.3, .7, 1, 1.4)); r += flare                                                                  # the wings stand off the leg a little
            if z < .21: r += .014 * (1 - (z - .10) / .11) * max(0, math.cos(q * 1.4))
            if inner: return Vector(c) + Vector((math.cos(a), math.sin(a), 0)) * r
            th = .0065 + .0195 * max(0, math.cos(q * 1.42)) ** .75
            if part == "s": x = abs(math.cos(q * CANE * math.pi / 2)); th += (.0052 * x ** .45 - .0040) * (1 if abs(q) < .93 else .3) * smooth01(v / .06)
            if part == "k": x = abs(math.sin(v * 3 * math.pi)); th += .0135 * x ** .5 - .0035
            if part == "t": th += .0035 * math.sin(math.pi * min(1, v * 1.05)) - .001; th *= 1 - .45 * v ** 3
            if (part, v) in (("s", 0), ("t", 1)): th *= .35
            if abs(q) > .99: th *= .35
            return Vector(c) + Vector((math.cos(a), math.sin(a), 0)) * (r + th)
        QS = np.linspace(-1, 1, N); parts = [p for p, _ in rowsv]; vv = np.array([v for _, v in rowsv])
        def front(S, T, U, A, L, W, sx=sx, s=s):
            ri = U * 0; m = len(rowsv); ui = np.interp(S, PATCH_S[s], np.arange(m)); i0 = np.clip(ui.astype(int), 0, m - 2); fr = ui - i0; q = A * 2 - 1; isS, isK, isT = ui < 9.5, (ui >= 9.5) & (ui < 21.5), ui >= 21.5; x = (q * W / 2)
            h = leather(S, T, 1.3); face = MAIN * 1.12; c = np.broadcast_to(face, S.shape + (3,)).copy()
            can = np.abs(np.modf(np.abs(q * CANE / 2 + 50.5))[0] - .5) * 2 / CANE * W / 2                                # metres from the middle of a groove .. see below
            g = (np.modf(q * CANE / 2 + 50)[0]); dg = np.minimum(g, 1 - g) * 2 / CANE * W / 2; dg = np.abs(np.abs(np.modf(q * CANE / 2 + 50.5)[0] - .0) - 0) * 2 / CANE * W / 2 * 0 + np.abs(np.modf(q * CANE / 2 + 50.5)[0] - .0) * 0 + np.minimum(np.modf(q * CANE / 2 + 50.5)[0], 1 - np.modf(q * CANE / 2 + 50.5)[0]) * 2 / CANE * W / 2
            inn = (np.abs(q) < .94) & isS; h = h - .0011 * ss(.0030, 0, dg) * inn; c = mix(c, TRIM, line(dg, .00085) * inn); c = mix(c, face * .55, ss(.0045, .0015, dg) * (1 - line(dg, .00085)) * inn * .55)
            st = stitch(dg - .0042, S) * inn; c = mix(c, WHITE * .8, st * .75); h = h + .00025 * st
            dk = DARK * 1.5 + .004; c = mix(c, dk, isK * 1.); kk = np.modf(np.clip((ui - 10) / 4, 0, 2.999))[0]; dk_ = np.minimum(kk, 1 - kk) * .040; c = mix(c, TRIM, line(dk_, .0008) * isK); st = stitch(dk_ - .0045, T) * isK; c = mix(c, TRIM * .8, st * .7); h = h - .0009 * ss(.0028, 0, dk_) * isK + .00025 * st
            v_ = np.clip((ui - 22) / 7, 0, 1); d1 = S - PATCH_S[s][22]; c = mix(c, TRIM, line(d1 - .012, .0016) * isT); ed = np.minimum(np.minimum(A, 1 - A) * W, np.minimum(S, L - S)); c = mix(c, dk, ss(.0085, .0075, ed)); c = mix(c, TRIM, line(ed - .0092, .0008)); st = stitch(ed - .0055, S + T); c = mix(c, WHITE * .7, st * .7); h = h + .0005 * ss(.0085, .0070, ed) + .0002 * st
            w_ = decal("KESTREL", x, S - (PATCH_S[s][22] + .050), .088) * isT; c = mix(c, WHITE, w_); h = h + .0004 * w_
            zc = (PATCH_S[s][2] + PATCH_S[s][8]) / 2; w_ = decal("KESTREL", S - zc, -x, .185) * isS; c = mix(c, WHITE, w_); h = h + .0004 * w_          # the maker's name up the middle roll
            c = c * (1 + .07 * np.sin(S * 61 + 3 * np.sin(T * 23)) * np.sin(T * 47 + 2 * np.sin(S * 19)))[..., None]
            return c, h
        rows = [[surface(p_, v, q) for q in QS] for p_, v in rowsv]; P_ = np.array([[tuple(c) for c in r] for r in rows]); PATCH_S[s] = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P_, axis=0), axis=2).mean(1))]
        loft_uv(rows, "Pfront", front, wt, closed=False); fr = PATCH[-1]
        # lining: the side against the leg, coarser; its rim shares the points of the front so there is no gap
        def lining(S, T, U, A, L, W): m = mesh_cloth(S, T, .0030); c = np.broadcast_to(CREAM * .9, S.shape + (3,)).copy(); c = mix(c, CREAM * .5, 1 - m); return c, m * .0002
        inner = [[surface(p_, v, q, True) for q in QS[::2]] for p_, v in rowsv[::2] + ([rowsv[-1]] if len(rowsv) % 2 == 0 else [])]; loft_uv([r[::-1] for r in inner], "Plining", lining, wt, closed=False); li = PATCH[-1]
        rim = lambda S, T, U, A, L, W: (np.broadcast_to(DARK * 1.5 + .004, S.shape + (3,)).copy(), leather(S, T))
        fv, lv = fr["vs"], [r[::-1] for r in li["vs"]]; ro = [v.co for v in fv[0]] + [r[-1].co for r in fv[1:]] + [v.co for v in fv[-1][-2::-1]] + [r[0].co for r in fv[-2:0:-1]]
        def near(c): return min((v for r in lv for v in (r if r in (lv[0], lv[-1]) else (r[0], r[-1]))), key=lambda v: (v.co - c).length).co
        loft_uv([ro, [near(c) for c in ro]], "Prim", rim, wt, cap=False)
        # three straps round the calf and over the back of the knee, each with a tab
        for i_, (z, hw) in enumerate(((.200, .0135), (.335, .0150), (K - .075, .0150))):
            def sp(S, T, U, A, L, W):
                c = np.broadcast_to(DARK * 1.2 + .003, S.shape + (3,)).copy(); e_ = np.minimum(S, L - S); h = (np.sin(S * 2 * math.pi / .0014) + np.sin(T * 2 * math.pi / .0014)) * .00006; c = mix(c, TRIM, line(e_ - .0040, .0007)); tab = (np.abs(A - .30) * W < .030) * ss(.0018, .0026, e_); c = mix(c, WHITE * .92, tab); h = h + .0006 * tab; w_ = decal("KESTREL", (A - .30) * W, S - L / 2, .046) * tab; c = mix(c, MAIN * .8, w_); return c, h
            rr = []
            for dz, o_ in ((-hw, .0022), (-hw * .82, .0062), (0, .0072), (hw * .82, .0062), (hw, .0022)): rr.append([Vector(at(z + dz, a)[0]) + Vector((math.cos(a), math.sin(a), 0)) * (at(z + dz, a)[1] + o_) for a in [ANG[k] for k in range(0, 72, 3)]])
            loft_uv(rr, "Pstrap%d" % i_, sp, wl, cap=False)
PATCH_S = {}
build_hd_gloves(); nG = len(PATCH); build_hd_pads(); print("KIT pieces: gloves", nG, "pads", len(PATCH) - nG)
# ------------------------------------------------------------------ layout: one scale for everything, shelves from tall to low
keys = {}
for p in PATCH: keys.setdefault(p["key"], p)
def pack(ppm):
    items = sorted(((k, max(6, int(p["t"][-1] * ppm * SC(k))), max(6, int(p["s"][-1] * ppm * SC(k)))) for k, p in keys.items()), key=lambda q: -q[2]); x = y = G; hh = 0; out = {}
    for k, w, h in items:
        if w > SZ - 2 * G: return None
        if x + w + G > SZ: x = G; y += hh + 2 * G; hh = 0
        if y + h + G > SZ: return None
        out[k] = (x, y, w, h); x += w + 2 * G; hh = max(hh, h)
    return out
G = 5; SC = lambda k: dict(Plining=.30, Prim=.35, Ghand=.8, Gfinger=.9).get(k, 1.7 if k[0] == "G" else 1.); ppm = 9000
while not (LAY := pack(ppm)): ppm *= .985
print("KIT texture density: pads %.1f px/cm, gloves %.1f px/cm" % (ppm / 100, ppm * 1.7 / 100))
bm.verts.index_update(); bm.normal_update(); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()
# hollows are darker: rays against the finished kit
VX = [v.co.copy() for v in bm.verts]; tree = BVHTree.FromBMesh(bm); ray = np.random.default_rng(1).normal(size=(40, 3)); ray /= np.linalg.norm(ray, axis=1)[:, None]
def ao_of(p):
    m, k = p["P"].shape[:2]; o = np.ones((m, k))
    for i in range(m):
        for j in range(k):
            v = p["vs"][i][j % len(p["vs"][i])]; n = v.normal; q = 0
            for d in ray:
                d = (Vector(d) + n * 1.02).normalized(); h = tree.ray_cast(v.co + n * .0008, d, .022)[3]; q += 1 if h is None else h / .022
            o[i, j] = q / len(ray)
    return o
C = np.zeros((SZ, SZ, 3)); HT = np.zeros((SZ, SZ)); NM = np.zeros((SZ, SZ, 3)); NM[..., 2] = 1; C[:] = DARK
for k, p in keys.items():
    x, y, w, h = LAY[k]; L, W = p["s"][-1], p["t"][-1]; gx, gy = np.meshgrid((np.arange(-G + 1, w + G - 1) + .5) / w, (np.arange(-G + 1, h + G - 1) + .5) / h); ux, uy = np.clip(gx, 0, 1), np.clip(gy, 0, 1)
    c, ht = p["paint"](uy * L, ux * W, uy, ux, L, W); ao = ao_of(p); fi = np.interp(uy * L, p["s"], np.arange(len(p["s"]))); fj = np.interp(ux * W, p["t"], np.arange(len(p["t"]))); i, j = np.minimum(fi.astype(int), len(p["s"]) - 2), np.minimum(fj.astype(int), len(p["t"]) - 2); a, b = fi - i, fj - j
    o = (ao[i, j] * (1 - b) + ao[i, j + 1] * b) * (1 - a) + (ao[i + 1, j] * (1 - b) + ao[i + 1, j + 1] * b) * a; c = c * (.42 + .58 * np.clip(o * 1.2, 0, 1))[..., None]
    dx, dy = W / w, L / h; hy_, hx_ = np.gradient(ht); n = np.dstack((-hx_ / dx, -hy_ / dy, np.ones_like(ht))) * (1, 1, 1); n /= np.linalg.norm(n, axis=2)[..., None]
    Y0, X0 = y - G + 1, x - G + 1; C[Y0:Y0 + c.shape[0], X0:X0 + c.shape[1]] = c; NM[Y0:Y0 + c.shape[0], X0:X0 + c.shape[1]] = n
def save(name, A, data):
    if not data: A = np.where(A < .0031308, A * 12.92, 1.055 * np.maximum(A, 1e-9) ** (1 / 2.4) - .055)
    else: A = A * .5 + .5
    im = bpy.data.images.new(name, SZ, SZ, is_data=data); im.pixels.foreach_set(np.concatenate((np.clip(A, 0, 1), np.ones((SZ, SZ, 1))), 2).astype(np.float32).ravel()); im.filepath_raw = os.path.join(OUTK, name + ".png"); im.file_format = "PNG"; im.save(); return im
IC, IN = save(WHO + "_Gear", C, False), save(WHO + "_Gear_normal", NM, True)
uvl = bm.loops.layers.uv.new("UVMap")
for p in PATCH:
    x, y, w, h = LAY[p["key"]]
    for f, ij in p["faces"]:
        q = {}
        vs = p["vs"]
        for i, j in ij: q.setdefault(vs[i][j % len(vs[i])], []).append((i, j))
        for l in f.loops: i, j = q[l.vert][0]; l[uvl].uv = ((x + p["t"][j] / p["t"][-1] * w) / SZ, (y + p["s"][i] / p["s"][-1] * h) / SZ)
bm.verts.index_update(); gl = {v.index for p in PATCH[:nG] for r in p["vs"] for v in r}; wts = {v.index: w for v, w in WT}
me = bpy.data.meshes.new("Gear"); bm.to_mesh(me); m = bpy.data.materials.new("Gear"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .55; t = nt.nodes.new("ShaderNodeTexImage"); t.image = IC; nt.links.new(t.outputs[0], b.inputs["Base Color"]); t = nt.nodes.new("ShaderNodeTexImage"); t.image = IN; q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t.outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"]); me.materials.append(m)
for name, want in (("Gloves", True), ("Pads", False)):
    b2 = bmesh.new(); b2.from_mesh(me); b2.verts.ensure_lookup_table(); lay = b2.verts.layers.int.new("old")
    for v in b2.verts: v[lay] = v.index
    bmesh.ops.delete(b2, geom=[v for v in b2.verts if (v.index in gl) != want], context="VERTS"); m2 = bpy.data.meshes.new("HD_" + name); m2.materials.append(m); b2.to_mesh(m2); b2.free(); o = bpy.data.objects.new("HD_" + name, m2); scene.collection.objects.link(o); at = m2.attributes["old"].data
    for v in m2.vertices:
        for bn, k in wts[at[v.index].value].items():
            if k > 1e-4: (o.vertex_groups.get(bn) or o.vertex_groups.new(name=bn)).add([v.index], k, "REPLACE")
    m2.attributes.remove(m2.attributes["old"]); m2.calc_loop_triangles(); print("KIT", name, "triangles", len(m2.loop_triangles))
bpy.data.libraries.write(os.path.join(OUTK, WHO + "_gear.blend"), {bpy.data.objects["HD_Gloves"], bpy.data.objects["HD_Pads"]}, compress=True); print("KIT saved")
