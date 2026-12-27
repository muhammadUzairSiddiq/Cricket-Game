"""Whole player: head from build_hero.py, real body height, rig, draped cricket kit, spiked shoes. All players are invented.
Run with BLENDER_USER_RESOURCES=D:/Tools/Blender/mpfb_profile
  blender --background --python build_player.py -- --lib --player idris --out DIR [--shots front,three_quarter,full,back,shoes,hand] [--px 1080] [--spp 96] [--clay] [--nohair] [--save FILE]"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector, Matrix
if "--lib" not in sys.argv: sys.argv.append("--lib")
import build_hero as H
from build_hero import HS, opt, A, PL, ss, simple, N, set_attr
FILE = PL["name"].split()[0]; KIT = PL.get("kit", dict(main=(.006, .072, .034), dark=(.003, .020, .012), trim=(.74, .46, .08), trouser=(.005, .062, .030)))
sc = bpy.context.scene; CLO = H.DATA + "clothes/"
def upd(): bpy.context.view_layer.update()
def coords(o, ev=True):
    if ev: e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh()
    else: m = o.data
    a = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", a); a = a.reshape(-1, 3)
    if ev: e.to_mesh_clear()
    return a @ np.array(o.matrix_world.to_3x3()).T + np.array(o.matrix_world.translation)
# ---------------------------------------------------------------- rig and stance
def rig_up(b):
    r = HS.add_builtin_rig(b, "mixamo_unity"); r.name = "Rig"; upd(); print("INFO_ rig", len(r.data.bones), [q.name for q in r.data.bones][:12], "at", tuple(r.location), "scale", tuple(r.scale), "mods", [(m.name, m.type) for m in b.modifiers]); return r
def bn(r, n): return next((p for p in r.pose.bones if p.name.split(":")[-1] == n), None)
def turn(r, n, R):
    p = bn(r, n); h = p.matrix.translation.copy(); p.matrix = Matrix.Translation(h) @ R.to_4x4() @ Matrix.Translation(-h) @ p.matrix; upd()
def aim(r, n, d): p = bn(r, n); turn(r, n, (p.tail - p.head).normalized().rotation_difference(Vector(d).normalized()).to_matrix())
def ball_centre(r, s):
    S = 1 if s == "Left" else -1; h, i, k, m = [bn(r, s + "Hand" + q).head.copy() for q in ("", "Index1", "Pinky1", "Middle1")]; n = (i - h).cross(k - h).normalized(); n = n if n.x * S < 0 else -n; return m * .55 + i * .45 + n * .046 + (m - h).normalized() * .014
def stance(r, w=1., grip="Left"):
    for p in r.pose.bones: p.matrix_basis = Matrix()
    upd()
    for s, S in (("Left", 1), ("Right", -1)):
        turn(r, s + "Shoulder", Matrix.Rotation(math.radians(11 * S * w), 3, "Y")); turn(r, s + "UpLeg", Matrix.Rotation(math.radians(3.2 * S * w), 3, "Y")); turn(r, s + "Foot", Matrix.Rotation(math.radians(-3.2 * S * w), 3, "Y"))
        up, fo = (Vector((S * .20, -.02, -1)), Vector((S * .10, -.26, -1))) if s == grip else (Vector((S * .17, .06, -1)), Vector((S * .11, -.14, -1)))
        q = bn(r, s + "Arm"); aim(r, s + "Arm", (q.tail - q.head).normalized().lerp(up.normalized(), w)); q = bn(r, s + "ForeArm"); aim(r, s + "ForeArm", (q.tail - q.head).normalized().lerp(fo.normalized(), w))
        q = bn(r, s + "Hand"); aim(r, s + "Hand", (q.tail - q.head).normalized().lerp(Vector((S * .02, -.12, -1)).normalized(), w))
        if w < 1: continue
        h, i, k = bn(r, s + "Hand").head, bn(r, s + "HandIndex1").head, bn(r, s + "HandPinky1").head; n = (i - h).cross(k - h).normalized(); n = n if n.x * S < 0 else -n
        C = dict(Index=(22, 26, 14), Middle=(28, 32, 18), Ring=(34, 38, 22), Pinky=(38, 40, 24)) if s != grip else dict(Index=(36, 46, 28), Middle=(38, 48, 28), Ring=(48, 54, 32), Pinky=(52, 54, 32))
        for f, an in C.items():
            for j, a in enumerate(an, 1): q = bn(r, f"{s}Hand{f}{j}"); d = (q.tail - q.head).normalized(); ax = d.cross(n).normalized(); turn(r, f"{s}Hand{f}{j}", Matrix.Rotation(math.radians(a), 3, ax))
        q = bn(r, s + "HandThumb1"); d = (q.tail - q.head).normalized(); turn(r, s + "HandThumb1", Matrix.Rotation(math.radians(12 if s != grip else 22), 3, d.cross((n * .6 + (h - i).normalized() * -.2)).normalized()))
        if s == grip:                                                           # thumb laid on the ball
            c = ball_centre(r, s); e = (i - k).normalized(); T1 = c + (e * .80 + n * .45).normalized() * .046; T2 = c + (e * .52 + n * .82).normalized() * .044; aim(r, s + "HandThumb1", c + (e * 1. + n * .05).normalized() * .050 - bn(r, s + "HandThumb1").head); aim(r, s + "HandThumb2", T1 - bn(r, s + "HandThumb2").head); aim(r, s + "HandThumb3", T2 - bn(r, s + "HandThumb3").head); continue
        for j in (2, 3): q = bn(r, f"{s}HandThumb{j}"); d = (q.tail - q.head).normalized(); turn(r, f"{s}HandThumb{j}", Matrix.Rotation(math.radians(16), 3, d.cross(n).normalized()))
# ---------------------------------------------------------------- clothes
def asset(b, name): before = set(bpy.data.objects); HS.add_mhclo_asset(CLO + f"{name}/{name}.mhclo", b, asset_type="Clothes", subdiv_levels=0, set_up_rigging=True); o = [q for q in bpy.data.objects if q not in before and q.type == "MESH"][0]; upd(); return o
def islands(o):
    n = len(o.data.vertices); lab = np.arange(n); E = np.empty(len(o.data.edges) * 2, int); o.data.edges.foreach_get("vertices", E); E = E.reshape(-1, 2)
    while True:
        m = np.minimum(lab[E[:, 0]], lab[E[:, 1]]); l2 = lab.copy(); np.minimum.at(l2, E[:, 0], m); np.minimum.at(l2, E[:, 1], m)
        if (l2 == lab).all(): return lab
        lab = l2
def keep(o, mask, name):
    import bmesh
    q = o.copy(); q.data = o.data.copy(); q.name = name; sc.collection.objects.link(q); bm = bmesh.new(); bm.from_mesh(q.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not mask[v.index]], context="VERTS"); bm.to_mesh(q.data); bm.free(); return q
def paint(o, name, fn, size=2048):
    """Colour map painted from where each texel lies on the garment; only this image changes from team to team."""
    me = o.data; me.calc_loop_triangles(); uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2) % 1.0000001; T = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("loops", T); T = T.reshape(-1, 3); LV = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", LV); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
    P = np.zeros((size, size, 3), np.float32); M = np.zeros((size, size), bool)
    for t in T:
        a = uv[t] * size; lo = np.maximum(np.floor(a.min(0) - 1.5).astype(int), 0); hi = np.minimum(np.ceil(a.max(0) + 1.5).astype(int), size - 1); X, Y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1)); d = (a[1, 1] - a[2, 1]) * (a[0, 0] - a[2, 0]) + (a[2, 0] - a[1, 0]) * (a[0, 1] - a[2, 1])
        if abs(d) < 1e-9: continue
        w0 = ((a[1, 1] - a[2, 1]) * (X + .5 - a[2, 0]) + (a[2, 0] - a[1, 0]) * (Y + .5 - a[2, 1])) / d; w1 = ((a[2, 1] - a[0, 1]) * (X + .5 - a[2, 0]) + (a[0, 0] - a[2, 0]) * (Y + .5 - a[2, 1])) / d; w = np.stack((w0, w1, 1 - w0 - w1), -1); e = 1.6 / max(np.sqrt(abs(d)), 1.6); q = (w > -e).all(-1); inn = (w >= 0).all(-1); q &= inn | ~M[Y, X]
        P[Y[q], X[q]] = w[q] @ V[LV[t]]; M[Y[q], X[q]] |= inn[q]
    C = fn(P.reshape(-1, 3).astype(float)).reshape(size, size, 3); C = np.where(C < .0031308, C * 12.92, 1.055 * np.maximum(C, 1e-9) ** (1 / 2.4) - .055); im = bpy.data.images.new(name, size, size); im.pixels.foreach_set(np.concatenate((C, np.ones((size, size, 1))), 2).astype(np.float32).ravel()); im.pack(); return im
def cloth_mat(name, im, weave=1500., rough=.62, seams=0.):
    s = N(name); uvn = s.n("ShaderNodeTexCoord").outputs["UV"]; ob = s.n("ShaderNodeAttribute", attribute_name="flat").outputs["Vector"]; t = s.n("ShaderNodeTexImage", image=im, i={"Vector": uvn}); w = s.n("ShaderNodeTexVoronoi", i={"Vector": ob, "Scale": weave * .42, "Randomness": .15}).outputs[0]; f = s.n("ShaderNodeTexNoise", i={"Vector": ob, "Scale": 55., "Detail": 4.}).outputs[0]
    nin = {}
    if seams: ni = bpy.data.images.load(CLO + "male_casualsuit06/male_casualsuit06_normal.png", check_existing=True); ni.colorspace_settings.name = "Non-Color"; nin = {"Normal": s.n("ShaderNodeNormalMap", i={"Strength": seams, "Color": s.n("ShaderNodeTexImage", image=ni, i={"Vector": uvn}).outputs[0]}).outputs[0]}
    b1 = s.n("ShaderNodeBump", i={"Strength": .22, "Distance": .0005, "Height": w, **nin}); b2 = s.n("ShaderNodeBump", i={"Strength": .25, "Distance": .0022, "Height": f, "Normal": b1.outputs[0]}); s.put(s.out.inputs[0], s.n("ShaderNodeBsdfPrincipled", i={"Base Color": t.outputs[0], "Roughness": rough, "Sheen Weight": .04, "Sheen Roughness": .4, "Normal": b2})); return s.m
mixc = lambda c, col, w: c * (1 - w[:, None]) + np.array(col) * w[:, None]
line = lambda d, w, s=.0008: ss(w + s, w - s, np.abs(d))
def boundary(o, cond):
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); p = np.array([e.verts[0].co.lerp(e.verts[1].co, t) for e in bm.edges if e.is_boundary and cond(e.verts[0].co) and cond(e.verts[1].co) for t in np.linspace(0, 1, 16)]); bm.free(); return p
def near(p, q, chunk=200000):
    from mathutils.kdtree import KDTree
    kd = KDTree(len(q)); [kd.insert(v, i) for i, v in enumerate(q)]; kd.balance(); return np.array([kd.find(v)[2] for v in p])
def jersey_paint(o):
    neck = boundary(o, lambda c: c.z > 1.33 and abs(c.x) < .15); V = coords(o, False); arm = max(V[:, 0]); print("INFO_ neck edge", len(neck), "shirt", V.min(0).round(3), V.max(0).round(3))
    def f(p):
        x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; c = np.tile(np.array(KIT["main"], float), (len(p), 1)); on = np.abs(p).sum(1) > 0
        ch = z - 1.12 + .45 * x; tone = ss(.0, .02, ch % .060) * ss(.060, .040, ch % .060); c = c * (1 - .16 * tone * ss(1.36, 1.10, z))[:, None]                    # quiet chevrons
        ed = np.radians(np.degrees(np.arctan2(x, -(y + .015))) - 90 + 0) ; ed = (.40 - .10 * ss(1.0, 1.22, z) - np.abs(ed)) * .150; body = (z < 1.27) & (x < .235 - .25 * np.maximum(0, z - 1.18)); c = mixc(c, KIT["dark"], ss(-.001, .001, ed) * body); c = mixc(c, KIT["trim"], line(ed, .0022) * body)
        al = (x - .20) * .66 - (z - 1.38) * .75; top = al.max(); return c, al, on, x, y, z, p
    def g(p):
        c, al, on, x, y, z, p = f(p); sl = (x > .235) & (z > 1.0); e = al[on & sl].max() - .012; c = mixc(c, KIT["dark"], ss(e - .034, e - .032, al) * sl); c = mixc(c, KIT["trim"], line(al - e + .040, .0024) * sl)
        k = np.where(on & (x < .19) & (z > 1.28))[0]; d = np.full(len(p), 1.); d[k] = near(p[k], neck); c = mixc(c, KIT["dark"], ss(.0205, .0190, d)); c = mixc(c, KIT["trim"], line(d - .0235, .0016))
        u, v = p[:, 0] - .078, z - 1.262; r = np.maximum(np.abs(u) * 1.0 + 0, np.abs(u) * .5 + np.abs(v) * .866); fr = (y < 0); c = mixc(c, KIT["trim"], ss(.0205, .0197, r) * fr); c = mixc(c, KIT["dark"], ss(.0178, .0170, r) * fr); st = np.abs(v + .35 * np.abs(u) * -1 - .000); c = mixc(c, KIT["trim"], (ss(.0135, .0128, r) * fr) * (np.cos((v - .8 * np.abs(u)) * 2 * np.pi / .0095) > .1)); return c
    return g
def trouser_paint(p):
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]; cx = np.interp(z, [-.14, .34, .80, .95], [.216, .165, .105, .06]); cy = np.interp(z, [-.14, .34, .85], [.02, .0, -.01]); a = np.degrees(np.arctan2(y - cy, x - cx)); r = np.interp(z, [-.14, .34, .8], [.055, .07, .10]); d = np.radians(np.abs(a)) * r; c = np.tile(np.array(KIT["trouser"], float), (len(p), 1)); c = mixc(c, KIT["dark"], ss(.0165, .0155, d)); return mixc(c, KIT["trim"], line(d - .0195, .0018))
def flat_attr(o): set_attr(o.data, "flat", coords(o, False), True)
def subdivide(o, k):
    m = o.modifiers.new("Sub", "SUBSURF"); m.levels = m.render_levels = k; o.modifiers.move(len(o.modifiers) - 1, 0); dg = bpy.context.evaluated_depsgraph_get()
    arms = [q for q in o.modifiers if q.type != "SUBSURF"]; vis = [q.show_viewport for q in arms]
    for q in arms: q.show_viewport = False
    upd(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
    for q, v in zip(arms, vis): q.show_viewport = v
    o.modifiers.remove(m); o.data = me; upd()
def inflate(o, d):
    me = o.data; V = coords(o, False); n = np.empty(len(V) * 3); me.vertices.foreach_get("normal", n); me.vertices.foreach_set("co", (V + n.reshape(-1, 3) * (d[:, None] if hasattr(d, "__len__") else d)).ravel()); me.update()
def follow(b, r, V, k=12):
    """Points near the body in the build pose, carried into the present pose by the body's own skin weights."""
    from mathutils.kdtree import KDTree
    names = [p.name for p in r.pose.bones]; ix = {b.vertex_groups[n].index: i for i, n in enumerate(names) if n in b.vertex_groups}; bd = b.vertex_groups["body"].index; B0 = CO0; kd = KDTree(len(B0)); W = np.zeros((len(B0), len(names)))
    for v in b.data.vertices:
        if not any(e.group == bd for e in v.groups): continue
        for e in v.groups:
            if e.group in ix: W[v.index, ix[e.group]] = e.weight
        if W[v.index].sum() > .01: kd.insert(B0[v.index], v.index)
    kd.balance(); W /= np.maximum(W.sum(1), 1e-6)[:, None]; M = np.array([np.array(r.matrix_world @ p.matrix @ p.bone.matrix_local.inverted() @ r.matrix_world.inverted()) for p in r.pose.bones]); out = np.empty_like(V); G = np.empty((len(V), len(names)))
    for i, q in enumerate(V): h = kd.find_n(Vector(q), k); w = np.array([1 / (d + .01) ** 2 for _, _, d in h]); G[i] = (W[[j for _, j, _ in h]] * w[:, None]).sum(0) / w.sum()
    T = np.einsum("ij,jkl->ikl", G, M); return np.einsum("ikl,il->ik", T[:, :3, :3], V) + T[:, :3, 3]
def push_out(o, cols, gap, tag, rounds=4):
    """No cloth point may lie inside the body or closer than the gap."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get(); T = []
    for c in cols: e = c.evaluated_get(dg); m = e.to_mesh(); T.append(BVHTree.FromPolygons([c.matrix_world @ v.co for v in m.vertices], [tuple(q.vertices) for q in m.polygons])); e.to_mesh_clear()
    V = coords(o, False); n = len(V); E = np.empty(len(o.data.edges) * 2, int); o.data.edges.foreach_get("vertices", E); E = E.reshape(-1, 2); deg = np.maximum(np.bincount(E.ravel(), minlength=n), 1)[:, None]; say = None
    for k in range(rounds):
        mv = np.zeros((n, 3)); depth = np.full(n, 1.)
        for t in T:
            for i, q in enumerate(V):
                l, no, _, d = t.find_nearest(Vector(q), .035)
                if l is None: continue
                sd = (Vector(q) - l).dot(no); sd = d if sd >= 0 else -d
                if sd < gap and sd < depth[i]: depth[i] = sd; mv[i] = np.array(l + no * gap) - q
        if say is None: say = (int((depth < 0).sum()), round(float(depth.min()) * 1000, 1), V[int(depth.argmin())].round(2).tolist())
        V = V + mv; hit = (np.abs(mv).sum(1) > 0).astype(float)
        if k < rounds - 1:                                                      # the neighbours follow, so a push leaves no edge
            z = hit.copy(); 
            for _ in range(4): z = np.maximum(z, (np.bincount(E[:, 0], z[E[:, 1]], n) + np.bincount(E[:, 1], z[E[:, 0]], n)) / deg[:, 0])
            for _ in range(5): A_ = np.stack([np.bincount(E[:, 0], V[E[:, 1], j], n) + np.bincount(E[:, 1], V[E[:, 0], j], n) for j in range(3)], 1) / deg; V = V + (A_ - V) * .5 * z[:, None]
    print("INFO_ inside the body", tag, o.name, say); o.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); o.data.update()
def drape(b, r, cl, end=36, extra=None):
    """Cloth simulation on the standing body; the cloth is a little larger than the cut, so gravity makes the folds."""
    col = b.copy(); col.data = b.data.copy(); col.name = "Collider"; sc.collection.objects.link(col); col.shape_key_clear(); [col.modifiers.remove(m) for m in list(col.modifiers) if m.type == "SUBSURF" or (m.type == "MASK" and m.name != "Hide helpers")]; m = col.modifiers.new("C", "COLLISION"); col.collision.thickness_outer = .004; col.collision.thickness_inner = .02; col.collision.cloth_friction = 3; col.hide_render = True
    sc.frame_start, sc.frame_end = 1, end; sc.render.fps = 24
    stance(r, 1.)
    for o, *_ in cl: V = follow(b, r, coords(o, False)); o.modifiers.clear(); o.parent = None; o.matrix_world = Matrix(); o.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); o.data.update()
    upd()
    for o, *_ in cl: push_out(o, [col] + ([extra] if extra else []), .006, "before")
    for o, pin, k in cl:
        g = o.vertex_groups.new(name="Pin"); [g.add([int(i)], float(w), "REPLACE") for i, w in enumerate(pin) if w > .01]; m = o.modifiers.new("Cloth", "CLOTH"); s = m.settings; s.quality = 7; s.mass = .18; s.tension_stiffness = s.compression_stiffness = 14; s.shear_stiffness = 6; s.bending_stiffness = k["bend"]; s.shrink_min = k["shrink"]; s.vertex_group_mass = "Pin"; s.air_damping = 2; m.collision_settings.collision_quality = 3; m.collision_settings.distance_min = .003; m.collision_settings.use_self_collision = False; m.point_cache.frame_start, m.point_cache.frame_end = 1, end
        if k["w"] is not None: g = o.vertex_groups.new(name="Wide"); [g.add([int(i)], float(w), "REPLACE") for i, w in enumerate(k["w"]) if w > .01]; s.vertex_group_shrink = "Wide"; s.shrink_max = k["shrink"]; s.shrink_min = 0.; s.compression_stiffness = 6; s.tension_stiffness = 10
    if extra: m = extra.modifiers.new("C", "COLLISION"); extra.collision.thickness_outer = .004; extra.collision.thickness_inner = .012
    for fr in range(1, end + 1): sc.frame_set(fr)
    for o, *_ in cl:
        V = coords(o); me = o.data; o.modifiers.clear(); o.parent = None; o.matrix_world = Matrix(); 
        if me.shape_keys: o.shape_key_clear()
        me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.update(); print("INFO_ drape", o.name, len(V), "box", V.min(0).round(2), V.max(0).round(2))
    extra and extra.modifiers.remove(extra.modifiers["C"]); col.modifiers.remove(col.modifiers["C"]); upd()
    for o, *_ in cl: push_out(o, [col] + ([extra] if extra else []), .0035, "after", 2)
    bpy.data.objects.remove(col); r.animation_data_clear(); stance(r, 1.)
def finish(o, thick=.0022, sub=1):
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); m = o.modifiers.new("T", "SOLIDIFY"); m.thickness = thick; m.offset = 1; m = o.modifiers.new("S", "SUBSURF"); m.levels = 0; m.render_levels = sub
def long_sleeves(o, r, k=1.30):
    """Sleeves drawn out along the arm to just above the elbow."""
    V = coords(o, False)
    for s in ("Left", "Right"): a, c = [np.array(q) for q in (bn(r, s + "Arm").head, bn(r, s + "Arm").tail)]; L = np.linalg.norm(c - a); d = (c - a) / L; t = (V - a) @ d; ok = (V[:, 0] * a[0] > 0) & (t > .03) & (np.abs(V[:, 0]) > .20); V = V + np.where(ok, (t - .03) * (k - 1), 0)[:, None] * d
    o.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); o.data.update()
def kit(b, r):
    global CO0; CO0 = coords(b, False)
    s6 = asset(b, "male_casualsuit06"); L = islands(s6); T = keep(s6, L == L[0], "Jersey"); P_ = keep(s6, L != L[0], "Trousers"); bpy.data.objects.remove(s6); long_sleeves(T, r); subdivide(T, 1); jp = jersey_paint(T); ji = paint(T, "Jersey_colour", jp); ti = paint(P_, "Trousers_colour", trouser_paint)
    subdivide(P_, 2); flat_attr(T); flat_attr(P_); V = coords(T, False); inflate(T, .004 + .016 * ss(1.25, .98, V[:, 2])); W = coords(P_, False); inflate(P_, .003 + .006 * ss(.90, .55, W[:, 2])); V = coords(T, False); W = coords(P_, False)
    neck = boundary(T, lambda c: c.z > 1.33 and abs(c.x) < .15); d = near(V, neck); drape(b, r, [(P_, ss(.82, .88, W[:, 2]), dict(bend=.4, shrink=-.012, w=None))]); drape(b, r, [(T, ss(.085, .012, d) ** 1.5, dict(bend=.25, shrink=-.035, w=ss(1.30, 1.08, V[:, 2])))], extra=P_)
    for o, m in ((T, cloth_mat("JerseyM", ji)), (P_, cloth_mat("TrousersM", ti, rough=.7, seams=.45))): o.data.materials.clear(); o.data.materials.append(m); finish(o)
    return T, P_
def shoe_paint(o, z0, y1):
    """Our own bowling shoe, drawn in the flat layout of the shoe mesh: X, Y are pixels of a 1024 sheet with the toe at the bottom."""
    keep_ = {}
    def f(p):
        n = int(round(len(p) ** .5)); Y, X = [q.ravel() * 1024. / n for q in np.mgrid[0:n, 0:n]]; Y = 1024 - Y; z = p[:, 2] - z0; sx = np.abs(X - 510); x_ = np.abs(X - 510); W = np.array((.60, .61, .60)); c = np.tile(W, (len(p), 1)); h = np.full(len(p), .6); up = Y > 495; S = lambda d, w=1.2: ss(w, -w, d); st = lambda d, a: S(np.abs(d) - 1.3) * (np.sin(a * 2 * np.pi / 11) > -.3)
        lace = (x_ - (155 - .235 * (Y - 520)) / 1.0) ; tong = S(lace) * (Y > 495) * (Y < 775); c = mixc(c, (.40, .42, .41), tong); h -= .35 * tong; h += .12 * tong * (np.sin(X * 1.1) * np.sin(Y * 1.1)); 
        for d in (lace - 9, lace - 44): q = st(d, Y) * (Y > 520) * (Y < 770); c = mixc(c, (.32, .34, .33), q * .8); h -= .22 * q
        for k in range(6): q = S(np.hypot(x_ - (178 - .235 * (545 + k * 40 - 520)), Y - (545 + k * 40)) - 6); c = mixc(c, (.10, .11, .11), q); h -= .3 * q
        toe = (872 - .0022 * (X - 510) ** 2) - Y; q = S(toe) * up; c = mixc(c, (.46, .48, .47), q); h += .15 * q; q = st(toe + 9, X) * up; c = mixc(c, (.30, .32, .31), q * .8); h -= .2 * q
        gx, gy = (X + 11 * (np.floor(Y / 19) % 2)) % 22 - 11, Y % 19 - 9.5; q = S(np.hypot(gx, gy) - 3.6) * S(785 - Y) * S(-(toe - 14)) * S(x_ - 120); c = mixc(c, (.16, .17, .17), q); h -= .4 * q
        t = Y - 585 - .30 * (x_ - 150); q = S(np.abs(t - 32) - 32) * S(170 - x_) * up; c = mixc(c, KIT["trim"], q); q = S(np.abs(t - 32) - 27) * S(175 - x_) * up; c = mixc(c, KIT["main"], q); h += .12 * q
        hl = p[:, 1] - .40 * z - (y1 - .100); q = ss(-.0006, .0006, hl) * (np.abs(p).sum(1) > 0); c = mixc(c, KIT["dark"], q); h += .1 * q; q = ss(.0011, .0006, np.abs(hl + .0012)); c = mixc(c, KIT["trim"], q)
        inside = S(495 - Y, -1.) * 0 + (Y <= 495) * (Y > 290) * (X > 205) * (X < 800); c = mixc(c, KIT["dark"], inside.astype(float))
        s1 = ss(.0205, .0197, z); c = mixc(c, (.62, .63, .62), s1); h += .30 * s1; c = mixc(c, KIT["main"], ss(.0132, .0126, z)); c = mixc(c, (.055, .06, .058), ss(.0098, .0092, z)); h -= .3 * ss(.0020, .0010, np.abs(z - .0205)); keep_["h"] = np.clip(h, 0, 1); return c
    im = paint(o, "Shoe_colour", f); n = im.size[0]; hi = bpy.data.images.new("Shoe_height", n, n, is_data=True); hi.pixels.foreach_set(np.repeat(keep_["h"][:, None], 4, 1).astype(np.float32).ravel()); hi.pack(); return im, hi
def shoes(b, r):
    o = asset(b, "shoes05"); L = islands(o); n = np.array([(L == l).sum() for l in L]); sock = keep(o, n < 300, "Socks"); shoe = keep(o, n > 300, "Shoes"); bpy.data.objects.remove(o); out = [sock, shoe]
    for q in out: V = coords(q); q.modifiers.clear(); q.parent = None; q.matrix_world = Matrix(); q.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); q.data.update(); q.data.polygons.foreach_set("use_smooth", [True] * len(q.data.polygons)); q.data.materials.clear(); m = q.modifiers.new("S", "SUBSURF"); m.levels = 0; m.render_levels = 2
    V = coords(shoe, False); z0 = V[:, 2].min(); y0, y1 = V[:, 1].min(), V[:, 1].max(); print("INFO_ shoe", V.min(0).round(3), V.max(0).round(3))
    im, hi = shoe_paint(shoe, z0, y1); s = N("ShoeM"); uvn = s.n("ShaderNodeTexCoord").outputs["UV"]; g = s.n("ShaderNodeTexNoise", i={"Scale": 700., "Detail": 2.}).outputs[0]; hh = s.n("ShaderNodeTexImage", image=hi, i={"Vector": uvn}).outputs[0]; s.put(s.out.inputs[0], s.n("ShaderNodeBsdfPrincipled", i={"Base Color": s.n("ShaderNodeTexImage", image=im, i={"Vector": uvn}).outputs[0], "Roughness": .45, "Normal": s.n("ShaderNodeBump", i={"Strength": .2, "Distance": .0006, "Height": g, "Normal": s.n("ShaderNodeBump", i={"Strength": .9, "Distance": .0022, "Height": hh}).outputs[0]})})); shoe.data.materials.append(s.m); sock.data.materials.append(simple("SockM", (.80, .81, .80), .9, **{"Sheen Weight": .2}))
    from mathutils.bvhtree import BVHTree
    e = shoe.evaluated_get(bpy.context.evaluated_depsgraph_get()); tr = BVHTree.FromObject(shoe, bpy.context.evaluated_depsgraph_get()); steel = simple("Spike", (.55, .56, .58), .28, Metallic=1.); lace = simple("Lace", (.86, .87, .86), .75); cv = bpy.data.curves.new("Laces", "CURVE"); cv.dimensions = "3D"; cv.bevel_depth = .0019; cv.bevel_resolution = 3; import bmesh; bm = bmesh.new()
    for S in (1, -1):
        W = V[V[:, 0] * S > 0]; ax = lambda yy: (lambda q: (q[:, 0].min() + q[:, 0].max()) / 2)(W[np.abs(W[:, 1] - yy) < .02]); L_ = y1 - y0
        for fy, fx in ((.12, 0.), (.20, .55), (.20, -.55), (.32, .75), (.32, -.72), (.42, .1), (.76, .5), (.76, -.5), (.92, .35), (.92, -.35)):
            yy = y0 + L_ * fy; x = ax(yy) + fx * .036; h = tr.ray_cast(Vector((x, yy, z0 - .1)), Vector((0, 0, 1)))
            if h[0]: bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=.0052, radius2=.0016, depth=.0095, matrix=Matrix.Translation(h[0] - Vector((0, 0, .0040))) @ Matrix.Rotation(math.pi, 4, "X"))
        R_ = [[], []]
        for k in range(4):
            yy = y0 + L_ * (.36 + .045 * k); pts = []
            for u in np.linspace(-1, 1, 9): h = tr.ray_cast(Vector((ax(yy) + u * (.016 + .001 * k), yy + .004 * u * (-1) ** k, z0 + .3)), Vector((0, 0, -1))); pts.append(h[0] + h[1] * (.0008 + .0010 * (1 - u * u)) if h[0] else None)
            if any(q is None for q in pts): continue
            sl = cv.splines.new("POLY"); sl.points.add(8); [setattr(sl.points[i], "co", (*q, 1)) for i, q in enumerate(pts)]
    me = bpy.data.meshes.new("Spikes"); bm.to_mesh(me); bm.free(); me.materials.append(steel); k = bpy.data.objects.new("Spikes", me); sc.collection.objects.link(k); cv.materials.append(lace); l = bpy.data.objects.new("Laces", cv); sc.collection.objects.link(l); return z0 - .0085
def hide_skin(f, b, r):
    """Skin under the clothes is taken away, so nothing can show through."""
    import bmesh
    nm = {g.index: g.name.split(":")[-1] for g in b.vertex_groups}; bones = {p.name.split(":")[-1] for p in r.pose.bones}; me = f.data; kill = np.zeros(len(me.vertices), bool); seg = {s: (np.array(bn(r, s + "Arm").head), np.array(bn(r, s + "Arm").tail)) for s in ("Left", "Right")}
    for v in me.vertices:
        w = [(e.weight, nm.get(e.group, "")) for e in v.groups if nm.get(e.group, "") in bones]
        if not w: continue
        n = max(w)[1]; z = v.co.z
        if n in ("Hips", "Spine", "Spine1", "LeftBreast", "RightBreast") or n.endswith(("UpLeg", "Leg", "Foot", "ToeBase")): kill[v.index] = True
        elif n in ("Spine2", "LeftShoulder", "RightShoulder"): kill[v.index] = z < 1.335 or abs(v.co.x) > .125
        elif n in ("LeftArm", "RightArm"): a, c = seg[n[:-3]]; kill[v.index] = (np.array(v.co) - a) @ (c - a) / ((c - a) @ (c - a)) < .22
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(kill)[0]], context="VERTS"); bm.to_mesh(me); bm.free(); me.update(); print("INFO_ hidden skin", int(kill.sum()), "of", len(kill))
def ball_in_hand(r, s="Left"):
    with bpy.data.libraries.load("D:/Cricket-Game/Tools/Blender/out/gear/gear.blend") as (src, dst): dst.objects = ["Ball_LOD0"]
    o = dst.objects[0]; sc.collection.objects.link(o); o.parent = None; o.location = ball_centre(r, s); o.rotation_euler = (math.radians(70), math.radians(15), 0); TX = "D:/Cricket-Game/Tools/Blender/gear/tex/"; F = os.listdir(TX); pick = lambda *k: next((TX + f for f in F if f.lower().startswith("ball") and any(q in f.lower() for q in k)), None); F = [f for f in F if "red" in f]; t = N("BallM"); cl, nm = pick("color", "colour", "albedo", "base", "_c."), pick("normal", "_n."); inp = {"Roughness": .32, "Coat Weight": .3, "Coat Roughness": .2}
    print("INFO_ ball textures", cl, nm); uvn = t.n("ShaderNodeTexCoord").outputs["UV"]
    if cl: inp["Base Color"] = t.n("ShaderNodeTexImage", image=bpy.data.images.load(cl), i={"Vector": uvn}).outputs[0]
    if nm: im = bpy.data.images.load(nm); im.colorspace_settings.name = "Non-Color"; inp["Normal"] = t.n("ShaderNodeNormalMap", i={"Color": t.n("ShaderNodeTexImage", image=im, i={"Vector": uvn}).outputs[0]})
    t.put(t.out.inputs[0], t.n("ShaderNodeBsdfPrincipled", i=inp)); o.data.materials.clear(); o.data.materials.append(t.m); return o
def full_light(floor):
    bpy.data.objects.remove(bpy.data.objects["Back"]); V, F = [], []; prof = [(-9, 0)] + [(1.6 + 1.2 * math.sin(a), 1.2 - 1.2 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 12)] + [(2.8, 6)]
    for y, z in prof: V += [(-9, y, floor + z), (9, y, floor + z)]
    F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]; me = bpy.data.meshes.new("Cyc"); me.from_pydata(V, [], F); me.polygons.foreach_set("use_smooth", [True] * len(F)); o = bpy.data.objects.new("Back", me); sc.collection.objects.link(o); me.materials.append(simple("Cyc", (.15, .165, .18), .85))
    def area(loc, size, power, col, tgt):
        l = bpy.data.lights.new("F", "AREA"); l.size = size; l.energy = power; l.color = col; q = bpy.data.objects.new("Full", l); q.location = loc; q.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(q); q.visible_glossy = False
    area((-2.2, -3.0, 2.6), 1.6, 250, (1, .95, .88), (0, 0, .6)); area((2.8, -2.4, 1.6), 2.2, 42, (.88, .94, 1), (0, 0, .6)); area((1.6, 1.5, 2.4), .8, 90, (.95, .97, 1), (0, 0, .9))
SH = dict(front=(0, (0, -.070, 1.600), 1.0, 0, (1, 1.25)), three_quarter=(38, (0, -.070, 1.600), 1.0, 0, (1, 1.25)), full=(18, (0, 0, .765), 5.35, .25, (1, 1.45)), back=(200, (0, 0, .765), 5.35, .25, (1, 1.45)), shoes=(35, (.0, -.05, -.10), 1.6, .45, (1, .8)), hand=(35, (.33, -.10, .72), .9, 0, (1, 1)), chest=(12, (0, 0, 1.15), 2.2, .1, (1, 1.1)))
if __name__ == "__main__" and "--player" in A:
    import time; t0 = time.time(); b, eyes = H.build(); cam = H.studio(); r = rig_up(b); print("INFO_ t head", round(time.time() - t0)); kit(b, r); print("INFO_ t cloth", round(time.time() - t0)); floor = shoes(b, r); ball_in_hand(r); st = H.state("neutral")
    f = H.apply_state(b, eyes, st, 0., "neutral"); [bpy.data.objects.remove(bpy.data.objects[n]) for n in ("Shirt", "Collar")]
    if "--nohair" not in A: H.groom(f)
    H.wet_line(f, eyes); H.pose_head(f, eyes, st["pose"]); hide_skin(f, b, r); r.hide_render = True; done = False
    if "--save" in A: bpy.ops.wm.save_as_mainfile(filepath=opt("--save", ""), compress=True)
    if "--clay" in A: g = simple("Clay", (.5, .5, .5), .7); bpy.context.view_layer.material_override = g
    for s in opt("--shots", "front,three_quarter,full").split(","):
        yaw, tgt, dist, up, asp = SH[s]
        if dist > 1.2 and not done: full_light(floor); done = True
        upd()
        for q in bpy.data.objects:                                              # the back view turns wall and lights round
            if q.name.startswith(("Full", "Back")): q["m0"] = q.get("m0") or [v for w in q.matrix_world for v in w]; M0 = np.array(list(q["m0"])).reshape(4, 4); q.matrix_world = Matrix.Rotation(math.pi if s == "back" else 0, 4, "Z") @ Matrix(M0.tolist())
        a = math.radians(yaw); loc = Vector(tgt) + Vector((math.sin(a) * dist, -math.cos(a) * dist, up)); cam.location = loc; cam.rotation_euler = (Vector(tgt) - loc).to_track_quat("-Z", "Y").to_euler(); sc.render.resolution_x = H.PX; sc.render.resolution_y = int(H.PX * asp[1]); sc.render.filepath = f"{H.OUT}/{FILE}_{s}.png"; bpy.ops.render.render(write_still=True); print("INFO_ t", s, round(time.time() - t0))
