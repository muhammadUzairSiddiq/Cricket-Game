"""
Cricket ball and bat: one bat mesh for every bat, one ball mesh for every ball; the looks are textures from gear_textures.py.
  blender --background --factory-startup --python build_gear.py -- <texture folder> <out folder> <shots, comma separated|none> [samples] [scale]
Bat: metres, toe at z = 0, handle up, face towards -Y. Saves gear.blend and, with shots = export, FBX for the game.
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector, Matrix, Euler
A = sys.argv[sys.argv.index("--") + 1:]; TEX, OUT, SH = A[0], A[1], A[2].split(","); SPP = int(A[3]) if len(A) > 3 else 64; SC = float(A[4]) if len(A) > 4 else 1
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; os.makedirs(OUT, exist_ok=True)
NAMES = ["club", "ember", "frostline", "stormbird", "serpent", "shadow", "crown", "nova"]


def ip(z, pts): return float(np.interp(z, *zip(*pts)))


def smooth(a, b, x): t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


def section(z, nf, nc, ne, nb):
    """One ring of the blade, millimetres: list of (x, y, part, mapped x or y). Starts on the face at the left edge."""
    w = 108.0
    if z < 11: w -= 2 * (11 - math.sqrt(max(0, 121 - (11 - z) ** 2))) * .8                     # rounded toe corners
    e = ip(z, [(0, 25), (12, 30), (90, 37), (260, 39), (400, 34), (500, 27), (560, 24)]); d = ip(z, [(0, 27), (12, 35), (80, 52), (190, 64), (300, 62), (420, 52), (520, 42), (560, 38)])
    hw, r = w / 2, 5.0; P = []
    for i in range(nf): x = -hw + r + (w - 2 * r) * i / (nf - 1); P.append((x, 1.8 * (x / hw) ** 2, "f"))
    y0 = 1.8 * ((hw - r) / hw) ** 2
    for i in range(1, nc): a = math.pi / 2 * i / nc; P.append((hw - r + r * math.sin(a), y0 + r * (1 - math.cos(a)), "f"))
    for i in range(ne): P.append((hw, y0 + r + (e - 2 * r - y0) * i / (ne - 1), "r"))
    for i in range(1, nc): a = math.pi / 2 * i / nc; P.append((hw - r + r * math.cos(a), e - r + r * math.sin(a), "b"))
    for i in range(nb):                                                                          # hollowed back with a rounded spine
        x = hw - r - (w - 2 * r) * i / (nb - 1); s = abs(x) / (hw - r); P.append((x, e + (d - e) * (1 - s) ** 1.35 * (1 - .12 * math.exp(-(s / .13) ** 2)), "b"))
    for i in range(1, nc): a = math.pi / 2 * i / nc; P.append((-(hw - r + r * math.sin(a)), e - r + r * math.cos(a), "b"))
    for i in range(ne): P.append((-hw, e - r - (e - 2 * r - y0) * i / (ne - 1), "l"))
    for i in range(1, nc): a = math.pi / 2 * i / nc; P.append((-(hw - r + r * math.cos(a)), y0 + r - r * math.sin(a), "f"))
    return P


def bat_mesh(name, q):
    """q = (face, corner, edge, back points, blade z list, handle z list)"""
    nf, nc, ne, nb, ZB, ZH = q; V, Fc, UV, rings = [], [], [], []; N = len(section(200, nf, nc, ne, nb)); parts = [p[2] for p in section(200, nf, nc, ne, nb)]
    hc = 18.0

    def add(z, P): rings.append((z, len(V), P)); V.extend(((x / 1000, y / 1000, z / 1000)) for x, y in P)

    def oval(rx, ry): return [((rx * math.cos(t)), hc + ry * math.sin(t)) for t in TH]
    S = section(300, nf, nc, ne, nb); TH = [math.atan2((y - 20) * 1.0, x) for x, y, _ in S]; TH = list(np.unwrap(TH))
    for z in ZB:
        P = [(x, y) for x, y, _ in section(min(z, 560), nf, nc, ne, nb)]; k = smooth(505, 562, z)                 # shoulders run into the handle
        if k > 0:
            sw = 1 - (1 - math.sqrt(max(0, 1 - (min(z, 560) - 505) ** 2 / 55 ** 2))) if z > 505 else 1; wd = max(17.2 / 54, sw); O = oval(17.2, 17.0); k2 = smooth(520, 562, z)
            P = [((x * wd) * (1 - k2) + ox * k2, y * (1 - k2) + oy * k2) for (x, y), (ox, oy) in zip(P, O)]
        bow = 7 * (max(0, z - 200) / 360) ** 2 * 0; P = [(x, y + bow) for x, y in P]; add(z, P)
    nblade = len(rings)
    for z, r in ZH: add(z, oval(r, r * .96))
    pu = lambda px, py: (px / 2048, 1 - py / 2048)
    for a in range(len(rings) - 1):
        z0, i0, P0 = rings[a]; z1, i1, P1 = rings[a + 1]
        for j in range(N):
            k = (j + 1) % N; Fc.append((i0 + j, i0 + k, i1 + k, i1 + j)); g = a >= nblade; pa = parts[j] if parts[j] == parts[k] else (parts[j] if parts[j] in "lr" and False else ("f" if "f" in (parts[j], parts[k]) else "b")); co = []
            for (ix, zz, P) in ((j, z0, P0), (k, z0, P0), (k, z1, P1), (j, z1, P1)):
                x, y = P[ix]
                if g: t = (j if ix == j else j + 1) / N; co.append(pu(1504 + 524 * t, 2048 * (1 - (zz - 572) / (ZH[-1][0] - 572)) * .998 + 1)); continue
                yy = min(max((560 - zz) * 3.5, 1), 1958)
                if pa == "f": co.append(pu(min(max((x + 54) * 5, 1), 539), yy))
                elif pa == "b": co.append(pu(546 + min(max((54 - x) * 5, 1), 539), yy))
                else: co.append(pu((1092 + min(max(200 - y * 5, 1), 198) if pa == "l" else 1298 + min(max(y * 5, 1), 198)), yy))
            UV.append(co)
    i0, P0 = rings[0][1], rings[0][2]; c = len(V); V.append((0, .013, 0)); it, Pt = rings[-1][1], rings[-1][2]; ct = len(V); V.append((0, hc / 1000, rings[-1][0] / 1000 + .003))
    for j in range(N):
        k = (j + 1) % N; Fc.append((c, i0 + k, i0 + j)); UV.append([pu(270, 2004), pu(270 + P0[k][0] * 4.8, 1968 + P0[k][1] * 1.9), pu(270 + P0[j][0] * 4.8, 1968 + P0[j][1] * 1.9)])
        Fc.append((ct, it + j, it + k)); UV.append([pu(1700 + 2 * (j % 3), 2030), pu(1710, 2034), pu(1716, 2034)])
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], Fc); ul = me.uv_layers.new(name="UVMap"); ul.data.foreach_set("uv", np.array([c for f in UV for c in f], "f").ravel()); me.polygons.foreach_set("use_smooth", [True] * len(Fc)); me.update()
    e = me.edges; me.set_sharp_from_angle(angle=math.radians(50)); return me


HI = (15, 5, 4, 25, [0, 1.5, 4, 8, 12, 25, 50, 90, 140, 190, 240, 290, 340, 390, 440, 480, 505, 512, 520, 528, 536, 543, 549, 554, 558, 562, 571],
      [(572, 15.8), (573, 17.8), (580, 17.6), (640, 17.2), (700, 17.4), (760, 17.8), (815, 18.2), (840, 19.2), (848, 19.8), (853, 19.0), (855, 17.0)])
LO = (5, 2, 2, 7, [0, 5, 12, 90, 190, 300, 420, 505, 524, 540, 552, 562, 571], [(572, 17.6), (700, 17.4), (815, 18.2), (846, 19.7), (855, 16.5)])


def ball_mesh(name, nu, lats):
    """Sphere of 36 mm with a slightly raised seam band; seam on the equator, map = longitude/latitude."""
    V, Fc, UV = [], [], []
    for la in lats:
        s = abs(math.radians(la) * 36); R = (36 + .75 * (1 - smooth(1.8, 4.2, s)) + .25 * (1 - smooth(8.2, 10.6, s))) / 1000
        for i in range(nu): t = 2 * math.pi * i / nu; V.append((R * math.cos(math.radians(la)) * math.cos(t), R * math.cos(math.radians(la)) * math.sin(t), R * math.sin(math.radians(la))))
    for a in range(len(lats) - 1):
        for i in range(nu):
            k = (i + 1) % nu; Fc.append((a * nu + i, a * nu + k, (a + 1) * nu + k, (a + 1) * nu + i)); v0, v1 = lats[a] / 180 + .5, lats[a + 1] / 180 + .5; UV.append([(i / nu, v0), ((i + 1) / nu, v0), ((i + 1) / nu, v1), (i / nu, v1)])
    for a, sg, la in ((0, -1, -90), (len(lats) - 1, 1, 90)):
        c = len(V); V.append((0, 0, sg * .036))
        for i in range(nu):
            k = (i + 1) % nu; f = (c, a * nu + i, a * nu + k) if sg > 0 else (c, a * nu + k, a * nu + i); v = lats[a] / 180 + .5; Fc.append(f); UV.append([((i + .5) / nu, .5 + sg * .5), ((i + (sg < 0)) / nu, v), ((i + (sg > 0)) / nu, v)])
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], Fc); me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array([c for f in UV for c in f], "f").ravel()); me.polygons.foreach_set("use_smooth", [True] * len(Fc)); me.update(); return me


def mat(name, base, coat=0.0, nstr=1.0, spec=.5):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]

    def im(k, cs):
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(TEX, f"{base}_{k}.png")); t.image.colorspace_settings.name = cs; return t
    nt.links.new(im("color", "sRGB").outputs[0], b.inputs["Base Color"]); nt.links.new(im("rough", "Non-Color").outputs[0], b.inputs["Roughness"])
    n = nt.nodes.new("ShaderNodeNormalMap"); n.inputs[0].default_value = nstr; n.uv_map = "UVMap"; nt.links.new(im("normal", "Non-Color").outputs[0], n.inputs[1]); nt.links.new(n.outputs[0], b.inputs["Normal"])
    b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = .22; b.inputs["Specular IOR Level"].default_value = spec; return m


hi, lo = bat_mesh("Bat_LOD0", HI), bat_mesh("Bat_LOD1", LO); half = [2.5, 5, 7, 11, 14, 17.5, 24, 32, 42, 54, 66, 78]
bhi = ball_mesh("Ball_LOD0", 64, [-x for x in reversed(half)] + [0] + half); blo = ball_mesh("Ball_LOD1", 28, [-72, -50, -30, -15, -6, 0, 6, 15, 30, 50, 72])
for me in (hi, lo, bhi, blo): me.calc_loop_triangles(); print("TRIS", me.name, len(me.loop_triangles))


def turn(o, spin, tip, roll):
    """Ball pose: spin about the seam axis, tip the upper half to the camera, roll in the picture."""
    o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (Matrix.Rotation(math.radians(roll), 3, "Y") @ Matrix.Rotation(math.radians(tip), 3, "X") @ Matrix.Rotation(math.radians(spin), 3, "Z")).to_quaternion()


def obj(me, m, loc=(0, 0, 0), rot=(0, 0, 0), name=None):
    o = bpy.data.objects.new(name or me.name, me); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = [math.radians(r) for r in rot]
    if not me.materials: me.materials.append(None)
    o.material_slots[0].link = "OBJECT"; o.material_slots[0].material = m; return o


if "export" in SH:
    M = {n: mat("Bat_" + n, "bat_" + n) for n in NAMES}; B = {n: mat("Ball_" + n, "ball_" + n) for n in ("red", "white", "pink", "worn")}
    obs = [obj(hi, M["club"]), obj(lo, M["club"]), obj(bhi, B["red"], (.3, 0, 0)), obj(blo, B["red"], (.3, 0, 0))]
    for o in obs: o.location = (0, 0, 0)
    for m in list(M.values()) + list(B.values()): m.use_fake_user = True
    for a, b in (("Bat", obs[:2]), ("Ball", obs[2:])):
        for o in sc.objects: o.select_set(o in b)
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, a + ".fbx"), use_selection=True, object_types={"MESH"}, use_tspace=True, axis_forward="-Z", axis_up="Y", apply_scale_options="FBX_SCALE_UNITS", path_mode="STRIP")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "gear.blend")); print("EXPORT OK"); sys.exit()

# ---------------------------------------------------------------- pictures
sc.render.engine = "CYCLES"; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.cycles.max_bounces = 5
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True; e = w.node_tree.nodes.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(os.path.join(bpy.utils.system_resource("DATAFILES"), "studiolights", "world", "studio.exr")); w.node_tree.links.new(e.outputs[0], w.node_tree.nodes["Background"].inputs[0]); w.node_tree.nodes["Background"].inputs[1].default_value = .55


def light(loc, to, size, power, col=(1, 1, 1)):
    l = bpy.data.lights.new("L", "AREA"); l.size = size; l.energy = power; l.color = col; o = bpy.data.objects.new("L", l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def camera(loc, to, lens, rx, ry, dof=None, fs=5.6):
    c = bpy.data.cameras.new("C"); c.lens = lens; c.clip_start = .005; o = bpy.data.objects.new("C", c); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.camera = o
    if dof: c.dof.use_dof = True; c.dof.focus_distance = dof; c.dof.aperture_fstop = fs
    sc.render.resolution_x, sc.render.resolution_y = int(rx * SC), int(ry * SC)


def backdrop(col, z=0.0, y=1.2):
    me = bpy.data.meshes.new("Bd"); n = 12; r = min(.8, y * .6); P = [(-9, z)] + [(y - r + r * math.sin(a), z + r - r * math.cos(a)) for a in np.linspace(0, math.pi / 2, n)] + [(y, z + 6)]
    V = [(x, p, q) for p, q in P for x in (-9, 9)]; me.from_pydata(V, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(P) - 1)]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); m = bpy.data.materials.new("Bd"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*col, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .7; me.materials.append(m); o = bpy.data.objects.new("Bd", me); sc.collection.objects.link(o)


def clear():
    for o in list(sc.objects): bpy.data.objects.remove(o)


for s in SH:
    clear()
    if s == "bats":                                                                             # all eight: backs in front, faces behind
        backdrop((.10, .11, .125), 0, 1.6)
        for i, n in enumerate(NAMES):
            m = mat(n, "bat_" + n); x = (i - 3.5) * .27; obj(hi, m, (x - .062, .0, .004), (-6, 0, 14)); obj(hi, m, (x + .068, .16, .004), (6, 0, 194))
        light((-3.2, -1.3, 2.6), (0, 0, .4), 1.2, 150, (1, .96, .9)); light((3.2, -1.2, 1.8), (0, 0, .4), 1.0, 70, (.85, .92, 1)); light((0, .9, 2.8), (0, 0, .5), 1.6, 55); w.node_tree.nodes["Background"].inputs[1].default_value = .35; camera((0, -3.9, .66), (0, 0, .425), 60, 2200, 950)
    elif s == "bat_close":
        backdrop((.10, .11, .125), 0, 1.6); obj(hi, mat("a", "bat_ember"), (-.10, 0, .004), (0, 0, 28)); obj(hi, mat("b", "bat_crown"), (.10, .06, .004), (0, 0, 205))
        light((-1.2, -1.4, 1.5), (0, 0, .4), .7, 34, (1, .96, .9)); light((1.5, -.8, .9), (0, 0, .4), .6, 14, (.85, .92, 1)); light((.2, .9, 1.7), (0, 0, .5), .9, 18); camera((0, -1.75, .52), (0, 0, .425), 58, 1080, 1500)
    elif s == "ball_close":
        backdrop((.045, .05, .055), -.0365, .5); turn(obj(bhi, mat("r", "ball_red", .35)), 172, 14, 24); light((-.35, -.35, .5), (0, 0, 0), .22, 3.4, (1, .97, .92)); light((.45, -.1, .2), (0, 0, 0), .25, 1.1, (.8, .9, 1)); light((0, .4, .45), (0, 0, 0), .3, 1.6); camera((0, -.36, .10), (0, 0, -.001), 105, 1200, 1200)
    elif s == "balls":
        backdrop((.07, .08, .085), -.0365, .6)
        for i, (n, r) in enumerate((("red", (170, 16, 25)), ("white", (185, 20, -20)), ("pink", (200, 60, 10)), ("worn", (150, 5, 32)))): turn(obj(bhi, mat(n, "ball_" + n, .3 if n != "worn" else .05), ((i - 1.5) * .083, 0, 0)), *r)
        light((-.45, -.5, .6), (0, 0, 0), .3, 6, (1, .97, .92)); light((.6, -.2, .3), (0, 0, 0), .3, 2.2, (.8, .9, 1)); light((0, .5, .6), (0, 0, 0), .5, 3.5); camera((0, -.72, .22), (0, 0, -.003), 78, 1800, 800)
    sc.render.filepath = os.path.join(OUT, s + ".png"); bpy.ops.render.render(write_still=True); print("SHOT", s, flush=True)
