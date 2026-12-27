"""
Match pitch, LED wickets and 3D grass for the London Ground. Used by build_stadium_v2.py and by the preview scripts.
Pieces: Pitch, Pitch_Clods, Wicket_<End>_{Stump_L,Stump_M,Stump_R,Bail_L,Bail_R}, Grass_Patch_{A..D}_{High,Normal,Far}.
Wicket origin of every piece is where the game should turn it; custom property "lit" 0-1 is the LED emission (0 = off, the default).
"""
import bpy, math, os
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "stadium_tex")
TOP = .012                                                  # the strip stands 12 mm proud of the turf
GAP = .0953                                                 # stump centre to stump centre: 22.86 cm over all
LEDCOL = (1.0, .012, .006)


def img(name, color=True):
    im = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
    if not color: im.colorspace_settings.name = "Non-Color"
    return im


def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    return m, nt, next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), (lambda t: nt.nodes.new("ShaderNode" + t)), nt.links.new


def pitch_material(look="standard"):
    m, nt, b, A, L = new_mat("SG_Pitch")
    t, n, d, s, g, mx, mp, sep, cmb, nm, inv = A("TexImage"), A("TexImage"), A("TexImage"), A("NewGeometry"), A("VectorMath"), A("Mix"), A("VectorMath"), A("SeparateColor"), A("CombineColor"), A("NormalMap"), A("Math")
    t.image, n.image, d.image = img("sg_pitch_%s.png" % look), img("sg_pitch_%s_n.png" % look, False), img("sg_pitch_detail.png", False)
    mp.operation = "SCALE"; mp.inputs["Scale"].default_value = 2.3; g.operation = "SCALE"; g.inputs["Scale"].default_value = 2.0
    L(s.outputs["Position"], mp.inputs[0]); L(mp.outputs[0], d.inputs[0]); L(d.outputs[0], g.inputs[0])
    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"; mx.inputs[0].default_value = .8; L(t.outputs[0], mx.inputs[6]); L(g.outputs[0], mx.inputs[7]); L(mx.outputs[2], b.inputs["Base Color"])
    L(n.outputs[0], sep.inputs[0]); L(sep.outputs[0], cmb.inputs[0]); L(sep.outputs[1], cmb.inputs[1]); cmb.inputs[2].default_value = .96; L(cmb.outputs[0], nm.inputs["Color"]); nm.inputs["Strength"].default_value = 1.0; L(nm.outputs[0], b.inputs["Normal"])
    inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1; L(sep.outputs[2], inv.inputs[1]); L(inv.outputs[0], b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .3
    return m


def mesh(name, V, F, uv=None, mat=None, col=None, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F)
    if mat: me.materials.append(mat)
    if uv:
        l = me.uv_layers.new(name="UVMap"); l.data.foreach_set("uv", [c for f in uv for p in f for c in p])
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update(); o = bpy.data.objects.new(name, me); (col or bpy.context.scene.collection).objects.link(o); return o


def build_pitch(col=None, look="standard"):
    r = np.random.default_rng(3); mat = pitch_material(look); N = 120; V, F, U = [], [], []
    uv = lambda x, y: (x / 4 + .5, y / 24 + .5)
    ys = np.linspace(-11.75, 11.75, N + 1); xl, xr = (-1.525 - r.uniform(-.03, .05, N + 1)), (1.525 + r.uniform(-.03, .05, N + 1))
    xl[0] += .3; xr[0] -= .3; xl[-1] += .3; xr[-1] -= .3
    for i, y in enumerate(ys): V += [(xl[i] - .035, y, -.004), (xl[i], y, TOP), (0, y, TOP + .004), (xr[i], y, TOP), (xr[i] + .035, y, -.004)]
    for i in range(N):
        for k in range(4):
            a = i * 5 + k; f = (a, a + 1, a + 6, a + 5); F.append(f); U.append([uv(V[q][0], V[q][1]) for q in f])
    for sy in (-1, 1):                                                         # the popping crease runs on over the turf
        for sx in (-1, 1):
            q0 = len(V); q = [(sx * 1.50, sy * 8.84 - .034), (sx * 1.835, sy * 8.84 - .034), (sx * 1.835, sy * 8.84 + .034), (sx * 1.50, sy * 8.84 + .034)]; q = q if sx > 0 else q[::-1]
            V += [(x, y, .0015) for x, y in q]; F.append((q0, q0 + 1, q0 + 2, q0 + 3)); U.append([uv(x, y) for x, y in q])
    p = mesh("Pitch", V, F, U, mat, col, True)
    V, F, U = [], [], []                                                       # loose clods and crumbs where feet land
    for _ in range(260):
        s = r.choice((-1, 1)); k = r.random()
        x, y = (r.normal(0, .17), s * (10.06 + r.normal(0, .05))) if k < .22 else (r.choice((-1, 1), p=(.6, .4)) * r.normal(.72, .2), s * r.normal(8.75, .3)) if k < .6 else (r.normal(0, .6), s * r.normal(9.6, .7))
        z = min(r.gamma(2.0, .0017) + .0012, .011); n0 = len(V); a0 = r.uniform(0, 6)
        for q in range(4): e = z * r.uniform(.8, 1.35); V.append((x + math.cos(a0 + q * 1.571) * e, y + math.sin(a0 + q * 1.571) * e, TOP - .001))
        for q in range(4): e = z * r.uniform(.45, .85); V.append((x + math.cos(a0 + .7 + q * 1.571) * e, y + math.sin(a0 + .7 + q * 1.571) * e, TOP + z * r.uniform(.45, .8)))
        for q in range(4): F += [(n0 + q, n0 + (q + 1) % 4, n0 + 4 + q), (n0 + (q + 1) % 4, n0 + 4 + (q + 1) % 4, n0 + 4 + q)]
        F.append((n0 + 4, n0 + 5, n0 + 6, n0 + 7))
        for f in F[-9:]: U.append([uv(V[w][0], V[w][1]) for w in f])
    return p, mesh("Pitch_Clods", V, F, U, mat, col, True)


# --- wicket ---------------------------------------------------------------------------------------------------
def wicket_material():
    m, nt, b, A, L = new_mat("SG_Wicket"); t, k, sep, inv, at, mu, em = A("TexImage"), A("TexImage"), A("SeparateColor"), A("Math"), A("Attribute"), A("Math"), A("Mix")
    t.image, k.image = img("sg_wicket.png"), img("sg_wicket_m.png", False); L(t.outputs[0], b.inputs["Base Color"]); L(k.outputs[0], sep.inputs[0])
    inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1; L(sep.outputs[1], inv.inputs[1]); L(inv.outputs[0], b.inputs["Roughness"])
    at.attribute_type, at.attribute_name = "OBJECT", "lit"; mu.operation = "MULTIPLY"; L(sep.outputs[0], mu.inputs[0]); L(at.outputs["Fac"], mu.inputs[1])
    pw = A("Math"); pw.operation = "MULTIPLY"; pw.inputs[1].default_value = 1.6; L(mu.outputs[0], pw.inputs[0]); L(pw.outputs[0], b.inputs["Emission Strength"])
    em.data_type = "RGBA"; em.inputs[6].default_value = (*LEDCOL, 1); em.inputs[7].default_value = (1.0, .05, .02, 1); hot = A("Math"); hot.operation = "POWER"; hot.inputs[1].default_value = 9; L(sep.outputs[0], hot.inputs[0]); L(hot.outputs[0], em.inputs[0]); L(em.outputs[2], b.inputs["Emission Color"])
    dk = A("Mix"); dk.data_type, dk.blend_type = "RGBA", "MULTIPLY"; dk.inputs[7].default_value = (.55, .012, .006, 1)       # lit: the milky shell itself turns red, so lamps cannot wash it out
    cl = A("Math"); cl.operation, cl.use_clamp = "MULTIPLY", True; cl.inputs[1].default_value = 2.4; L(mu.outputs[0], cl.inputs[0]); L(cl.outputs[0], dk.inputs[0]); L(t.outputs[0], dk.inputs[6]); L(dk.outputs[2], b.inputs["Base Color"])
    b.inputs["Coat Weight"].default_value = .25; b.inputs["Coat Roughness"].default_value = .2; return m


def lathe(prof, n, uvf, notch=0.0):
    """prof = (radius, height); the last ring is closed with a cap. notch lowers the crown where the bails lie."""
    V, F, U = [], [], []
    for r, z in prof:
        for k in range(n):
            a = 2 * math.pi * (k + .5) / n; y = math.sin(a) * r; V.append((math.cos(a) * r, y, z - (notch if notch and z > prof[-3][1] and abs(y) < .0062 else 0)))
    for i in range(len(prof) - 1):
        for k in range(n): F.append((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k)); U.append([uvf(k, prof[i]), uvf(k + 1, prof[i]), uvf(k + 1, prof[i + 1]), uvf(k, prof[i + 1])])
    e = (len(prof) - 1) * n
    for k in range(1, n - 1): F.append((e, e + k, e + k + 1)); U.append([uvf(q, prof[-1]) for q in (0, k, k + 1)])
    return V, F, U


def build_wicket(name, y, col=None, mat=None):
    mat = mat or bpy.data.materials.get("SG_Wicket") or wicket_material(); out = []; n = 16; face = -1 if y > 0 else 1       # the name faces the other end
    st = [(.002, -.105), (.012, -.03), (.0165, -.004), (.0165, .0), (.0188, .006), (.0190, .20), (.0190, .45), (.0190, .67), (.0184, .690), (.0165, .702), (.0125, .709), (.006, .711)]
    def su(k, p): return (.75 * .98, .25) if p[1] < -.001 else ((k + .5) / n * .5, max(.001, min(.999, p[1] / .711)))
    for i, s in enumerate("LMR"):
        V, F, U = lathe(st, n, su, .006); o = mesh("Wicket_%s_Stump_%s" % (name, s), V, F, U, mat, col, True); o.location = ((i - 1) * GAP, y, TOP); o.rotation_euler = (0, 0, math.pi if face > 0 else 0)
        if s == "M":                                                              # camera window, facing the bowler and the batter
            V, F, U = [], [], []
            for sg in (-1, 1):
                q0 = len(V); V.append((0, sg * .0197, .655)); V += [(math.cos(a) * .0062, sg * .0193, .655 + math.sin(a) * .0085) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
                for k in range(8): F.append((q0, q0 + 1 + k, q0 + 1 + (k + 1) % 8) if sg < 0 else (q0, q0 + 1 + (k + 1) % 8, q0 + 1 + k)); U.append([(.84 + .02 * c, .22) for c in (0, 1, 2)])
            w = mesh("cam", V, F, U, mat, col); w.location = o.location; w.rotation_euler = o.rotation_euler; bpy.context.view_layer.update(); bpy.ops.object.select_all(action="DESELECT"); w.select_set(True); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.join()
        out.append(o)
    bl = [(.0028, -.0547), (.0048, -.0535), (.0048, -.030), (.0062, -.0285), (.0095, -.0262), (.0095, -.018), (.0082, -.014), (.0092, 0), (.0082, .014), (.0095, .018), (.0095, .0262), (.0062, .0285), (.0048, .030), (.0048, .0535), (.0028, .0547)]
    for s, x in (("L", -.0549), ("R", .0549)):
        V, F, U = lathe(bl, 10, lambda k, p: (.5 + .5 * k / 10, .75 + p[1] / .1094 * .48)); V = [(c, b_, -a) for a, b_, c in V]
        e = [tuple(reversed(range(10)))]; F += e; U += [[(.6, .52)] * 10]
        o = mesh("Wicket_%s_Bail_%s" % (name, s), V, F, U, mat, col, True); o.location = (x, y, TOP + .7118); out.append(o)
    for o in out:
        o.data.set_sharp_from_angle(angle=math.radians(50)); o["lit"] = 0.0; o["collider"] = "capsule" if "Stump" in o.name else "box"
    return out


# --- grass ----------------------------------------------------------------------------------------------------
DENS = {"High": 9000, "Mid": 2600, "Normal": 800, "Far": 300}            # blades per square metre; one triangle each
def grass_material():
    m, nt, b, A, L = new_mat("SG_GrassBlades"); g, mp, t, vc, mx, tr, ms, ou = A("NewGeometry"), A("VectorMath"), A("TexImage"), A("VertexColor"), A("Mix"), A("BsdfTranslucent"), A("MixShader"), next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    mp.operation = "MULTIPLY_ADD"; mp.inputs[1].default_value, mp.inputs[2].default_value = (1 / 200, 1 / 200, 0), (.5, .5, 0); t.image = img("sg_ground.png"); L(g.outputs["Position"], mp.inputs[0]); L(mp.outputs[0], t.inputs[0])
    vc.layer_name = "Tint"; mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"; mx.inputs[0].default_value = 1; L(t.outputs[0], mx.inputs[6]); L(vc.outputs[0], mx.inputs[7])
    k = A("VectorMath"); k.operation = "SCALE"; k.inputs["Scale"].default_value = 2.5; L(mx.outputs[2], k.inputs[0]); col = k.outputs[0]
    pa = A("Mix"); pa.data_type = "RGBA"; pa.inputs[6].default_value = (.80, .79, .74, 1); L(vc.outputs[1], pa.inputs[0])          # alpha 0 = blade painted with the crease
    import stadium_turf; col = stadium_turf.stripes(nt, g, col)
    L(col, pa.inputs[7]); col = pa.outputs[2]; L(col, b.inputs["Base Color"]); L(col, tr.inputs[0]); b.inputs["Roughness"].default_value = .55; b.inputs["Specular IOR Level"].default_value = .25
    ms.inputs[0].default_value = .35; L(b.outputs[0], ms.inputs[1]); L(tr.outputs[0], ms.inputs[2]); L(ms.outputs[0], ou.inputs[0]); return m


def blades(name, x, y, hgt, wid, lean, az, tone, dry, mat, col, bend=False, paint=None):
    """One triangle per blade (two when bend), opaque. Vertex colour: dark foot, light tip, a few straw ones."""
    n = len(x); ca, sa = np.cos(az), np.sin(az); r = np.random.default_rng(1); f = r.uniform(0, 2 * np.pi, n); wx, wy = np.cos(f) * wid / 2, np.sin(f) * wid / 2
    tipx, tipy = x + ca * hgt * np.sin(lean), y + sa * hgt * np.sin(lean); z = hgt * np.cos(lean); lo = np.full(n, -.002)
    A, B, T = np.c_[x - wx, y - wy, lo], np.c_[x + wx, y + wy, lo], np.c_[tipx, tipy, z]
    foot = np.array((.62, .66, .56))[None] * tone[:, None]; tip = np.array((1.38, 1.36, 1.24))[None] * tone[:, None]; st = np.array((1.40, 1.10, 1.35)); tip = np.where(dry[:, None], tip * st, tip); foot = np.where(dry[:, None], foot * st, foot)
    if bend:                                                                      # near blades: a kink half way up gives them body
        q = .55; Ma, Mb = np.c_[x - wx * .8 + (tipx - x) * .36, y - wy * .8 + (tipy - y) * .36, z * q], np.c_[x + wx * .8 + (tipx - x) * .36, y + wy * .8 + (tipy - y) * .36, z * q]; md = foot * .4 + tip * .6
        V = np.stack([A, B, Mb, Ma, T], 1).reshape(-1, 3); C = np.stack([foot, foot, md, md, tip], 1).reshape(-1, 3); i = np.arange(n) * 5; I = np.stack([i, i + 1, i + 2, i, i + 2, i + 3, i + 3, i + 2, i + 4], 1).reshape(-1)
    else: V = np.stack([A, B, T], 1).reshape(-1, 3); C = np.stack([foot, foot, tip], 1).reshape(-1, 3); I = np.arange(3 * n)
    m = len(I) // 3; me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel()); me.loops.add(len(I)); me.loops.foreach_set("vertex_index", I); me.polygons.add(m); me.polygons.foreach_set("loop_start", np.arange(m) * 3)
    me.materials.append(mat); me.update(calc_edges=True); a = me.color_attributes.new("Tint", "BYTE_COLOR", "POINT"); a.data.foreach_set("color", np.c_[np.clip(C * .4, 0, 1), np.ones(len(C)) if paint is None else np.repeat(1.0 - paint, len(C) // n)].ravel())
    me.polygons.foreach_set("use_smooth", np.ones(m, bool)); nr = np.tile(np.array((0, 0, 1.0)), (len(V), 1)); d = (V - np.repeat(np.c_[x, y, np.zeros(n)], len(V) // n, 0)); nr[:, :2] += np.clip(d[:, :2] * 22, -.7, .7); nr /= np.linalg.norm(nr, axis=1)[:, None]; me.normals_split_custom_set_from_vertices(nr.tolist())
    o = bpy.data.objects.new(name, me); (col or bpy.context.scene.collection).objects.link(o); return o


def scatter(r, n, level, clump=None):
    """Blade data for a 1 x 1 m patch: tufts, not an even carpet."""
    k = max(8, n // 11); cx, cy, ch = r.random(k), r.random(k), r.uniform(.75, 1.25, k); i = r.integers(0, k, n); x, y = (cx[i] + r.normal(0, .017, n)) % 1, (cy[i] + r.normal(0, .017, n)) % 1
    ev = r.random(n) < .62; x, y = np.where(ev, r.random(n), x), np.where(ev, r.random(n), y)                         # most stand evenly, the rest in tufts
    w = {"High": .0034, "Mid": .0052, "Normal": .0082, "Far": .0135}[level]; h = r.normal(.0185, .0042, n).clip(.008, .033) * ch[i]
    return x, y, h, w * r.uniform(.75, 1.25, n), np.abs(r.normal(.42, .25, n)), r.uniform(0, 2 * np.pi, n), r.uniform(.84, 1.16, n) * (.9 + .1 * ch[i]), r.random(n) < .05


def patches(col=None):
    mat = bpy.data.materials.get("SG_GrassBlades") or grass_material(); out = {}
    for lv, n in DENS.items(): out[lv] = [blades("Grass_Patch_%s_%s" % ("ABCD"[k], lv), *scatter(np.random.default_rng(70 + k), n, lv), mat, col, False) for k in range(4)]
    return out


USED = ((-9.15, .42), (9.15, .5), (-15.2, .25), (15.2, .3))
RINGS = {"High": ((2.4, "High"), (6.5, "Mid"), (13, "Normal"), (22, "Far")), "Normal": ((11.5, "Normal"), (17, "Far"))}          # metres from the camera


def place(cam, look, quality="Normal", fov=40, col=None, vfov=60):
    """Grid of 1 m patches in view of the camera: dense near, thin far, lower towards the end so no ring shows. The same rule goes into the game."""
    P = patches(col); H_ = bpy.data.collections.new("GrassPatches"); bpy.context.scene.collection.children.link(H_); r = np.random.default_rng(8); tris = 0; rings = RINGS[quality]; far = rings[-1][0]
    f_ = (Vector(look) - Vector(cam)).normalized(); rt = f_.cross(Vector((0, 0, 1))).normalized(); up = rt.cross(f_); th, tv = math.tan(math.radians(fov / 2)), math.tan(math.radians(vfov / 2))
    for ob in sum(P.values(), []): ob.hide_render = True
    for gx in range(-14, 14):
        for gy in range(-45, 45):
            L_ = math.hypot(gx + .5 - cam[0], gy + .5 - cam[1])
            if L_ > far or (abs(gx + .5) < 1.4 and abs(gy + .5) < 11.5): continue
            C = [Vector((gx + i, gy + j, 0)) - Vector(cam) for i in (0, .5, 1) for j in (0, .5, 1)]
            if not any((d := c.dot(f_)) > 0 and abs(c.dot(rt)) < d * th + .12 and abs(c.dot(up)) < d * tv + .12 for c in C): continue
            lv = next(n for q, n in rings if L_ <= q); o = P[lv][r.integers(0, 4)]; e0 = far * .55
            q = bpy.data.objects.new("GP", o.data); s = 1 if L_ < e0 else max(.3, 1 - (L_ - e0) / (far - e0) * .85); a = r.integers(0, 4) * math.pi / 2
            q.matrix_world = Matrix.Translation((gx + .5, gy + .5, 0)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Scale(s, 4, (0, 0, 1)) @ Matrix.Translation((-.5, -.5, 0)); H_.objects.link(q); tris += len(o.data.polygons)
    f = fringe(cam, quality, col); print("GRASS", quality, "patches", len(H_.objects), "tris", tris, "+ edge", len(f.data.polygons)); return tris


def fringe(cam, quality="Normal", col=None):
    """Uneven tufts over the cut edge of the strip, both sides and the ends."""
    r = np.random.default_rng(21); mat = bpy.data.materials["SG_GrassBlades"]; per = dict(High=1500, Normal=190)[quality]; X, Y, H_, K = [], [], [], []
    for s in (-1, 1):
        n = int(23.6 * per / 13); ty = r.uniform(-11.8, 11.8, n); reach = r.gamma(1.6, .021, n) - .02; k = r.integers(6, 21, n); i = np.repeat(np.arange(n), k); m = len(i)
        X.append(s * (1.56 - reach[i] + np.abs(r.normal(0, .022, m)) + r.uniform(0, .05, m))); Y.append(ty[i] + r.normal(0, .016, m)); H_.append(r.normal(.026, .007, m).clip(.010, .045) * r.uniform(.6, 1.35, n)[i])
    pc = 700 if quality == "High" else 160; pnt = [np.zeros(len(q)) for q in X]
    for a, b_ in ((a, b) for a in (-1, 1) for b in (-1, 1)): X.append(a * r.uniform(1.54, 1.83, pc)); Y.append(b_ * 8.84 + r.normal(0, .017, pc).clip(-.036, .036)); H_.append(r.normal(.010, .003, pc).clip(.004, .018)); pnt.append((r.random(pc) < .9) * r.uniform(.75, 1, pc))
    pnt = np.concatenate(pnt); x, y, h = map(np.concatenate, (X, Y, H_)); keep = np.hypot(x - cam[0], y - cam[1]) < (22 if quality == "Normal" else 26); x, y, h, pnt = x[keep], y[keep], h[keep], pnt[keep]; m = len(x); w = .0032 if quality == "High" else .0062
    return blades("Grass_PitchEdge_" + quality, x, y, h + .006, w * r.uniform(.7, 1.3, m), np.abs(r.normal(.5, .3, m)), r.uniform(0, 6.28, m), r.uniform(.8, 1.2, m), r.random(m) < .16, mat, col, False, pnt)
