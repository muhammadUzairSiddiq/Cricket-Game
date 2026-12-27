"""
London Ground: phone-budget model of the real ground described in docs/design/STADIUM_PLAN.md.

Run:  blender --background --factory-startup --python build_stadium_v2.py -- <out.blend> [<out.fbx>]
Needs stadium_tex/ (made by stadium_textures.py) and stadium_surroundings.json next to this file.

Axes as in build_stadium_hd.py: metres, origin = middle of the pitch at ground level, +Y = Pavilion End, +Z up.
Each stand is one mesh. Materials: SG_Trim (opaque atlas), SG_Cutout (alpha atlas), SG_Ground, SG_Screen.
Also writes stadium_tex/seats.json: every seat (position, facing, section, row, block) and the aisles.
"""
import bpy, json, math, os, random, sys
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "stadium_tex")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_BLEND = argv[0] if argv else os.path.join(HERE, "stadium_v2.blend")
OUT_FBX = argv[1] if len(argv) > 1 else None
random.seed(5)
META = json.load(open(os.path.join(TEX, "strips.json")))
TRIM, CUT = META["trim"], META["cut"]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------------------------------
def image(name, color=True):
    im = bpy.data.images.load(os.path.join(TEX, name))
    if not color:
        im.colorspace_settings.name = "Non-Color"
    return im


def material(name, col, mask=None, alpha=False, emit=0.0, rough=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = image(col)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if mask:
        k = nt.nodes.new("ShaderNodeTexImage"); k.image = image(mask, False)
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        nt.links.new(k.outputs["Alpha"], inv.inputs[1]); nt.links.new(inv.outputs[0], bsdf.inputs["Roughness"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(k.outputs["Color"], sep.inputs[0]); nt.links.new(sep.outputs[0], bsdf.inputs["Metallic"])
    if emit:
        nt.links.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


MATS = [material("SG_Trim", "sg_trim_color.png", "sg_trim_mask.png"), material("SG_Cutout", "sg_cutout.png", alpha=True, rough=0.7),
        material("SG_Ground", "sg_ground.png", rough=0.95), material("SG_Screen", "sg_screen.png", emit=1.2)]
nt = MATS[1].node_tree                                  # thin sheets: some light passes through
b_ = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); tx = next(n for n in nt.nodes if n.type == "TEX_IMAGE"); ou = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
tl, tp, m1, m2 = nt.nodes.new("ShaderNodeBsdfTranslucent"), nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeMixShader")
nt.links.new(tx.outputs[0], tl.inputs[0]); nt.links.new(tx.outputs[1], m1.inputs[0]); nt.links.new(tp.outputs[0], m1.inputs[1]); nt.links.new(tl.outputs[0], m1.inputs[2])
b_.inputs["Emission Strength"].default_value = .10; nt.links.new(tx.outputs[0], b_.inputs["Emission Color"]); m2.inputs[0].default_value = .5; nt.links.new(b_.outputs[0], m2.inputs[1]); nt.links.new(m1.outputs[0], m2.inputs[2]); nt.links.new(m2.outputs[0], ou.inputs[0])
nt = MATS[2].node_tree                                  # fine grass, as the detail map of the game shader
b_ = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); b_.inputs["Specular IOR Level"].default_value = .12
base = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
tc, mp, dt = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeTexImage")
mp.operation = "SCALE"; mp.inputs["Scale"].default_value = 0.45; dt.image = image("sg_grass_detail.png")
mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 0.8
gain = nt.nodes.new("ShaderNodeVectorMath"); gain.operation = "SCALE"; gain.inputs["Scale"].default_value = 3.6
nt.links.new(tc.outputs["Position"], mp.inputs[0]); nt.links.new(mp.outputs[0], dt.inputs["Vector"])
nt.links.new(dt.outputs["Color"], gain.inputs[0]); nt.links.new(base.outputs["Color"], mx.inputs[6])
fn, fs, fg, fm = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeVectorMath")
fs.operation = fg.operation = "SCALE"; fs.inputs["Scale"].default_value, fg.inputs["Scale"].default_value = 1.63, 4.4; fm.operation = "MULTIPLY"; fn.image = dt.image       # the same map again, finer, so it stays sharp up close
nt.links.new(tc.outputs["Position"], fs.inputs[0]); nt.links.new(fs.outputs[0], fn.inputs["Vector"]); nt.links.new(fn.outputs[0], fg.inputs[0]); nt.links.new(gain.outputs[0], fm.inputs[0]); nt.links.new(fg.outputs[0], fm.inputs[1])
nt.links.new(fm.outputs[0], mx.inputs[7])


import sys; sys.path.insert(0, HERE)
import stadium_turf, pitch_v2
nt.links.new(stadium_turf.stripes(nt, tc, mx.outputs[2]), b_.inputs["Base Color"])


STRIP_NAMES = [""] + list(TRIM) + list(CUT)
STRIP_ID = {n: i for i, n in enumerate(STRIP_NAMES)}


class Mesh:
    """Collects faces. A strip name picks the material and the band of the atlas."""

    def __init__(self, name):
        self.name, self.v, self.f, self.uv, self.m, self.sm, self.st = name, [], [], [], [], [], []; self.cur = 0

    def face(self, pts, uvs, mat=0, smooth=False):
        n = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.f.append(tuple(range(n, n + len(pts))))
        self.uv += uvs
        self.m.append(mat)
        self.sm.append(smooth); self.st.append(self.cur); self.cur = 0

    def quad(self, a, b, c, d, st, u0=0.0, u1=None, v=(0.0, 1.0), smooth=False, facing=None):
        """a-b along the strip (bottom), d-c above. u in metres. facing: the way the face must look."""
        a, b, c, d = Vector(a), Vector(b), Vector(c), Vector(d)
        s, mat = (TRIM[st], 0) if st in TRIM else (CUT[st], 1)
        if u1 is None:
            u1 = u0 + ((b - a).length + (c - d).length) / 2
        U0, U1 = u0 / s["tile"], u1 / s["tile"]
        V0, V1 = (s["v0"] + (s["v1"] - s["v0"]) * k for k in v)
        P, T = [a, b, c, d], [(U0, V0), (U1, V0), (U1, V1), (U0, V1)]
        if facing is not None:
            n = (c - a).cross(d - b)
            if n.dot(Vector(facing)) < 0:
                P.reverse(); T.reverse()
        self.cur = STRIP_ID[st]; self.face(P, T, mat, smooth)

    def wall(self, a, b, z0, z1, st, facing=None, u0=0.0, scale=1.0):
        """Vertical wall, split so the strip repeats upwards at its real size."""
        s = TRIM[st]
        hh, z = s["high"] * scale, z0
        L = math.hypot(b[0] - a[0], b[1] - a[1]) / scale
        while z < z1 - 1e-4:
            t = min(z + hh, z1)
            self.quad((a[0], a[1], z), (b[0], b[1], z), (b[0], b[1], t), (a[0], a[1], t), st, u0, u0 + L, (0, (t - z) / hh), facing=facing)
            z = t

    def box(self, c, size, st, top=None, rot=0.0, bottom=False, sides="xXyY", scale=1.0):
        """c = centre of the base."""
        ca, sa = math.cos(rot), math.sin(rot)
        hx, hy, h = size[0] / 2, size[1] / 2, size[2]

        def P(x, y):
            return (c[0] + x * ca - y * sa, c[1] + x * sa + y * ca)
        q = [P(-hx, -hy), P(hx, -hy), P(hx, hy), P(-hx, hy)]
        for k, i in (("y", 0), ("X", 1), ("Y", 2), ("x", 3)):
            if k in sides:
                a, b = q[i], q[(i + 1) % 4]
                out = ((a[0] + b[0]) / 2 - c[0], (a[1] + b[1]) / 2 - c[1], 0)
                if h > TRIM[st]["high"] * 1.6 * scale and st in ("brick", "house") or st.startswith("flats"):
                    self.wall(a, b, c[2], c[2] + h, st, out, scale=scale)
                else:
                    self.quad((*a, c[2]), (*b, c[2]), (*b, c[2] + h), (*a, c[2] + h), st, facing=out)
        t = top or st
        self.quad((*q[0], c[2] + h), (*q[1], c[2] + h), (*q[2], c[2] + h), (*q[3], c[2] + h), t, facing=(0, 0, 1))
        if bottom:
            self.quad((*q[0], c[2]), (*q[1], c[2]), (*q[2], c[2]), (*q[3], c[2]), t, facing=(0, 0, -1))

    def tube(self, p0, p1, r0, st, r1=None, n=6):
        p0, p1 = Vector(p0), Vector(p1)
        r1 = r0 if r1 is None else r1
        d = (p1 - p0).normalized()
        s = d.cross(Vector((0, 0, 1)))
        s = Vector((1, 0, 0)) if s.length < 1e-3 else s.normalized()
        t = s.cross(d)
        for k in range(n):
            a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            da, db = s * math.cos(a) + t * math.sin(a), s * math.cos(b) + t * math.sin(b)
            self.quad(p0 + da * r0, p0 + db * r0, p1 + db * r1, p1 + da * r1, st, 0, 0.3, smooth=True, facing=da + db)

    def beam(self, p0, p1, w, h, st):
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        s = d.cross(Vector((0, 0, 1)))
        s = Vector((1, 0, 0)) if s.length < 1e-3 else s.normalized()
        t = s.cross(d) * (h / 2)
        s = s * (w / 2)
        for a, b in ((s - t, s + t), (s + t, -s + t), (-s + t, -s - t), (-s - t, s - t)):
            self.quad(p0 + a, p1 + a, p1 + b, p0 + b, st, facing=a + b)

    def done(self, col, weld=False):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for m in MATS:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.m)
        me.polygons.foreach_set("use_smooth", self.sm)
        me.attributes.new("strip", "INT", "FACE").data.foreach_set("value", self.st)
        lay = me.uv_layers.new(name="UVMap")
        lay.data.foreach_set("uv", [c for t in self.uv for c in t])
        ob = bpy.data.objects.new(self.name, me)
        col.objects.link(ob)
        if any(self.sm) or weld:
            import bmesh
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
            bm.to_mesh(me); bm.free()
            me.set_sharp_from_angle(angle=math.radians(42))
        me.update()
        return ob


# ---------------------------------------------------------------------------------------------------
# The front line of the seats, measured from the map, clockwise from the pavilion (x shifted by -1.5)
# ---------------------------------------------------------------------------------------------------
RAW = [(-28.2, 80.3), (0, 80.2), (20, 80.1), (39.1, 79.6), (43.6, 78.2), (46.3, 77.0), (49.5, 75.8), (52.5, 74.4), (55.4, 72.5), (57.8, 70.4),
       (59.8, 68.2), (61.4, 66.1), (62.6, 64.1), (64, 61.6), (65.1, 59), (65.9, 55.7), (66.3, 53.2), (66.5, 50), (66.6, 25), (66.7, 0), (66.7, -25),
       (66.8, -47.8), (66.8, -50.6), (66.7, -53.3), (66.1, -56.8), (64.9, -60.3), (63.2, -63.8), (60.8, -67.4), (57.5, -70.8), (53.2, -74),
       (48.4, -76.4), (43.5, -77.9), (38.2, -78.6), (24, -78.9), (7.7, -78.9), (-1.3, -78.9), (-11.2, -78.7), (-17.8, -78.4), (-25.4, -77.4),
       (-31.4, -75.7), (-36.7, -73.3), (-42, -70), (-47.3, -66), (-52.2, -61.6), (-55.9, -57.4), (-58.9, -52.6), (-61.1, -47.5), (-62.5, -42.1),
       (-63.3, -36.8), (-63.6, -14), (-63.8, 8.7), (-64.4, 30), (-64.9, 51.9), (-64.7, 57.1), (-63.8, 61.4), (-62.2, 65.6), (-60.2, 69.2),
       (-57.3, 72.8), (-54.1, 75.7), (-50.5, 77.8), (-46.5, 79.2), (-41, 80), (-33.2, 80.3)]
P = np.array(RAW, float) - (1.5, 0)
D = np.r_[0, np.cumsum(np.hypot(*(np.roll(P, -1, 0) - P).T))]
STEP = 0.25
N = int(D[-1] / STEP)
LEN = D[-1]
sv = np.arange(N) * LEN / N
C = np.vstack([P, P[:1]])
LINE = np.stack([np.interp(sv, D, C[:, i]) for i in (0, 1)], 1)
k = np.exp(-0.5 * (np.arange(-40, 41) * STEP / 2.6) ** 2); k /= k.sum()
LINE = np.stack([np.convolve(np.r_[LINE[-40:, i], LINE[:, i], LINE[:40, i]], k, "valid") for i in (0, 1)], 1)
TAN = np.roll(LINE, -1, 0) - np.roll(LINE, 1, 0)
TAN /= np.hypot(*TAN.T)[:, None]
NRM = np.stack([-TAN[:, 1], TAN[:, 0]], 1)
ANG = np.unwrap(np.arctan2(NRM[:, 1], NRM[:, 0]))


def at(s, r, z=0.0):
    f = (s % LEN) / LEN * N
    i = int(f); j = (i + 1) % N; f -= i
    p, n = LINE[i % N] * (1 - f) + LINE[j] * f, NRM[i % N] * (1 - f) + NRM[j] * f
    return Vector((p[0] + n[0] * r, p[1] + n[1] * r, z))


def out(s):
    i = int((s % LEN) / LEN * N) % N
    return Vector((NRM[i][0], NRM[i][1], 0))


def s_of(x, y):
    return float(np.argmin(np.hypot(LINE[:, 0] - (x - 1.5), LINE[:, 1] - y))) * LEN / N


def cuts(s0, s1, max_len=9.0, max_deg=7.0):
    """Sample points: long steps where the front line is straight, short ones round the corners."""
    if s1 < s0:
        s1 += LEN
    res, last = [s0], s0
    f = lambda s: ANG[int((s % LEN) / LEN * N) % N] - (2 * math.pi if s >= LEN else 0)
    s = s0
    while s < s1 - 0.3:
        s += 0.25
        if s - last >= max_len or abs(f(s) - f(last)) > math.radians(max_deg):
            res.append(s); last = s
    if s1 - res[-1] < 1.0 and len(res) > 1:
        res[-1] = s1
    else:
        res.append(s1)
    return res


def sweep(b, ss, prof, st, v=(0, 1), smooth=False, flip=False, gap=None):
    """Quads along the front line. prof = [(r, z), ...] or f(s) -> list. Front-to-back profiles look up and to the field."""
    for s0, s1 in zip(ss, ss[1:]):
        p0, p1 = (prof(s0), prof(s1)) if callable(prof) else (prof, prof)
        for (a0, a1), (b0, b1) in zip(zip(p0, p0[1:]), zip(p1, p1[1:])):
            A, B = at(s0, *a0), at(s1, *b0)
            E, F = at(s0, *a1), at(s1, *b1)
            q = (A, B, F, E)
            n = (q[2] - q[0]).cross(q[3] - q[1])
            o = out((s0 + s1) / 2)
            dr, dz = a1[0] - a0[0] + b1[0] - b0[0], a1[1] - a0[1] + b1[1] - b0[1]
            want = Vector((-dz * o.x, -dz * o.y, dr)) * (-1 if flip else 1)
            b.quad(*q, st, s0, s1, v, smooth, want)


def cap(b, s, top, bot, st, sign):
    """End wall between two profiles with the same r values. sign: +1 looks along growing s."""
    f = Vector((TAN[int((s % LEN) / LEN * N) % N][0], TAN[int((s % LEN) / LEN * N) % N][1], 0)) * sign
    for (r0, z0), (r1, z1), (q0, y0), (q1, y1) in zip(top, top[1:], bot, bot[1:]):
        b.quad(at(s, q0, y0), at(s, q1, y1), at(s, r1, z1), at(s, r0, z0), st, facing=f)


SEATS, AISLES, LAST, VOMS = [], [], [], []
SEC = {}


def terrace(b, name, s0, s1, r0, z0, n, d=0.8, h=0.32, h2=None, rows=None, seats="seat", aisle=1.2, block=9.0, skip=None):
    """Stepped seating. n rows of depth d; rows(s) -> how many exist there. Returns the profile helper z(row)."""
    h2 = h if h2 is None else h2
    hs = [h + (h2 - h) * k / max(1, n - 1) for k in range(n)]
    zz = list(z0 + np.cumsum(hs))
    sid = SEC.setdefault(name, len(SEC))
    if s1 < s0:
        s1 += LEN
    nb = max(1, round((s1 - s0) / block))
    LAST[:] = [s0, s1, nb]
    for bi in range(nb):
        a0 = s0 + (s1 - s0) * bi / nb
        a1 = s0 + (s1 - s0) * (bi + 1) / nb
        g = aisle / 2
        AISLES.append(dict(sec=sid, block=bi, path=[[round(c, 2) for c in at(a0, r0 + (kk + 0.3) * d, zz[kk])] for kk in (0, n - 1)]))
        inner = cuts(a0 + g, a1 - g, 9.5, 9.0)
        for kk in range(n):
            r, z = r0 + kk * d, zz[kk]
            if rows and kk >= rows((a0 + a1) / 2):
                break
            if skip and skip(bi, kk):
                continue
            hh = hs[kk]
            for x0, x1 in ((a0, a0 + g), (a1 - g, a1)):                   # steps in the aisle
                sweep(b, [x0, x1], [(r, z - hh), (r, z)], "concrete")
                sweep(b, [x0, x1], [(r, z), (r + d, z)], "concrete")
                sweep(b, [x0, x1], [(r - d * 0.45, z - hh), (r - d * 0.45, z - hh / 2), (r, z - hh / 2)], "concrete_dark")
            u = 0.0
            for x0, x1 in zip(inner, inner[1:]):
                sweep(b, [x0, x1], [(r, z - hh), (r, z)], "concrete_dark")
                sweep(b, [x0, x1], [(r, z), (r + d, z)], "concrete")
                p0, p1 = at(x0, r + 0.55), at(x1, r + 0.55)
                L = (p1 - p0).length
                if seats:
                    w = "seat_" if seats == "seat" else None
                    u1 = u + L
                    q = lambda s, rr, zq: at(s, r + rr, z + zq)
                    o = out((x0 + x1) / 2)
                    if w:
                        b.quad(q(x0, .30, .37), q(x1, .30, .37), q(x1, .66, .42), q(x0, .66, .42), "seat_pan", u, u1, facing=(0, 0, 1))
                        b.quad(q(x0, .64, .36), q(x1, .64, .36), q(x1, .77, .82), q(x0, .77, .82), "seat_back", u, u1, facing=-o)
                    else:                                                  # pavilion benches
                        b.quad(q(x0, .30, .42), q(x1, .30, .42), q(x1, .64, .44), q(x0, .64, .44), "white", u, u1, facing=(0, 0, 1))
                        b.quad(q(x0, .66, .58), q(x1, .66, .58), q(x1, .72, .84), q(x0, .72, .84), "white", u, u1, facing=-o)
                    m0 = math.ceil((u - 0.25) / 0.5 - 1e-6)
                    while m0 * 0.5 + 0.25 < u1:
                        f = (m0 * 0.5 + 0.25 - u) / L
                        s = x0 + (x1 - x0) * f
                        p, o1 = at(s, r + 0.5, z + 0.42), out(s)
                        SEATS.append((round(p.x, 2), round(p.y, 2), round(p.z, 2), round(-o1.x, 3), round(-o1.y, 3), sid, kk, bi))
                        m0 += 1
                    u = u1
    return [(r0, z0)] + [(r0 + kk * d, zz[kk]) for kk in range(n)] + [(r0 + n * d, zz[-1])]


def edges(b, s0, s1, top, zb=0.0, st="concrete"):
    bot = [(r, min(zb, z)) for r, z in top]
    cap(b, s0, top, bot, st, -1)
    cap(b, s1, top, bot, st, 1)


def slab(b, ss, r0, r1, z0, z1, st="white", under="concrete", front=None, board=None, h_board=1.15):
    """Floor plate with a front face and a soffit; board = advertising fascia standing on its edge."""
    sweep(b, ss, [(r0, z0), (r0, z1)], front or st)
    sweep(b, ss, [(r1, z0), (r0, z0)], under)
    sweep(b, ss, [(r0, z1), (r1, z1)], "concrete")
    if board:
        sweep(b, ss, [(r0 - 0.12, z0 - 0.02), (r0 - 0.12, z0 + h_board)], board)
        sweep(b, ss, [(r0 - 0.12, z0 + h_board), (r0 + 0.1, z0 + h_board)], "white")
        sweep(b, ss, [(r0 + 0.1, z0 + h_board), (r0 + 0.1, z1)], "white")


def vom(b, s, r, z, w=1.7, d=2.4, h=1.0):
    """Stair mouth: dark opening with white side walls."""
    a0, a1, nb = LAST                                                               # in the middle of a seat block, no seats inside
    s = a0 + (a1 - a0) * (min(nb - 1, max(0, int((s - a0) / (a1 - a0) * nb))) + .5) / nb
    if any(abs(s - q) < .5 and abs(z - e) < .5 for q, e in VOMS):
        return
    VOMS.append((s, z))
    o, t = out(s), Vector((-out(s).y, out(s).x, 0))
    c = at(s, r)
    def free(q):
        e = Vector((q[0] - c.x, q[1] - c.y, 0))
        return not (abs(e.dot(t)) < w / 2 + .25 and -1.1 < e.dot(o) < d + .2 and abs(q[2] - z - .6) < 2.2)
    SEATS[:] = [q for q in SEATS if free(q)]
    f = lambda a, q, zz: c + t * a + o * q + Vector((0, 0, zz))
    b.quad(f(-w / 2, 0.02, z), f(w / 2, 0.02, z), f(w / 2, 0.02, z + 2.0), f(-w / 2, 0.02, z + 2.0), "black", facing=-o)
    for sg in (-1, 1):
        x = sg * w / 2
        for e in (0, 0.14 * sg):
            b.quad(f(x + e, -0.1, z), f(x + e, d, z), f(x + e, d, z + 2.1 + h * 0.3), f(x + e, -0.1, z + 1.9), "white", facing=t * (sg if e else -sg))
        b.quad(f(x, -0.1, z), f(x + 0.14 * sg, -0.1, z), f(x + 0.14 * sg, -0.1, z + 1.9), f(x, -0.1, z + 1.9), "white", facing=-o)
    b.quad(f(-w / 2, -0.05, z + 1.9), f(w / 2, -0.05, z + 1.9), f(w / 2, d, z + 2.1), f(-w / 2, d, z + 2.1), "white", facing=(0, 0, 1))


STADIUM = bpy.data.collections.new("Stadium"); scene.collection.children.link(STADIUM)
AROUND = bpy.data.collections.new("Surroundings"); scene.collection.children.link(AROUND)

S = dict(pav=s_of(-28.2, 80.3), pav1=s_of(39.1, 79.6), grand=s_of(66.5, 50), grand1=s_of(66.8, -50.4), comp1=s_of(7.7, -78.9), edr=s_of(-1.3, -78.9),
         mound=s_of(-47.3, -66), tav=s_of(-63.8, 8.7), allen=s_of(-50.5, 77.8), allen1=s_of(-33.4, 80.3))


def columns(b, s0, s1, every, r, z0, z1, rad=0.28, st="white", n=8):
    if s1 < s0:
        s1 += LEN
    m = max(1, round((s1 - s0) / every))
    for i in range(m + 1):
        s = s0 + (s1 - s0) * i / m
        b.tube(at(s, r, z0), at(s, r, z1), rad, st, n=n)


# ---------------------------------------------------------------------------------------------------
# Grand Stand
# ---------------------------------------------------------------------------------------------------
b = Mesh("Grand_Stand")
s0, s1 = S["grand"] + 0.6, S["grand1"] - 0.6
ss = cuts(s0, s1, 12.5)
t = terrace(b, "grand_low", s0, s1, 1.0, 0.25, 18, h=0.27, h2=0.36, block=9.1)
edges(b, s0, s1, t)
sweep(b, ss, [(0.9, 0), (1.0, 0.25)], "concrete")
ztop = t[-1][1]
sweep(b, ss, [(15.4, ztop), (20.5, ztop)], "concrete"); sweep(b, ss, [(20.5, ztop), (20.5, 8.0)], "glass_box")
slab(b, ss, 10.6, 20.6, 7.7, 8.1, board="fascia_white", h_board=1.15)
t = terrace(b, "grand_box", s0, s1, 10.9, 8.1, 3, h=0.22, block=9.1)
sweep(b, ss, [(13.3, 8.8), (14.2, 8.8), (14.2, 11.6)], "glass_box")
slab(b, ss, 10.4, 21.6, 11.6, 12.0, board="fascia_white", h_board=1.2)
t = terrace(b, "grand_up", s0, s1, 10.7, 12.0, 13, h=0.44, h2=0.54, block=9.1)
for i in range(11):
    vom(b, s0 + (s1 - s0) * (i + 0.5) / 11, 14.6, 13.4)
zt = t[-1][1]
sweep(b, ss, [(21.1, zt), (22.2, zt)], "concrete"); sweep(b, ss, [(21.9, zt), (21.9, zt + 2.0)], "glass_green", v=(0.62, 0.8))
sweep(b, ss, [(22.4, zt), (22.4, 0)], "white")
prof = [(10.4, 11.6)] + t[1:] + [(22.4, zt)]
for s, sg in ((s0, -1), (s1, 1)):
    cap(b, s, prof, [(r, 11.6) for r, z in prof], "white", sg)
    cap(b, s, [(14.2, 11.6), (22.4, 11.6)], [(14.2, 7.7), (22.4, 7.7)], "white", sg)
    cap(b, s, [(15.4, 7.7), (22.4, 7.7)], [(15.4, 0), (22.4, 0)], "white", sg)
columns(b, s0 + 0.4, s1 - 0.4, 50, 11.6, 3, 7.7, 0.55); columns(b, s0 + 0.4, s1 - 0.4, 50, 16.0, 12, 21.2, 0.5)
rf = [(6.6, 20.6), (12, 21.1), (22.6, 22.3)]                                       # the wing
rs = cuts(s0 - 2.0, s1 + 2.0, 12.5)
sweep(b, rs, rf, "roof_white"); sweep(b, rs, [(r, z - 0.32) for r, z in rf[::-1]], "sheet")
sweep(b, rs, [(6.6, 20.28), (6.6, 20.6)], "white"); sweep(b, rs, [(22.6, 22.3), (22.6, 21.98)], "white")
for s, sg in ((rs[0], -1), (rs[-1], 1)):
    cap(b, s, rf, [(r, z - 0.32) for r, z in rf], "white", sg)
mid = (s0 + s1) / 2
for a, e in ((s0 - 1, mid - 1.0), (mid + 1.0, s1 + 1)):                                 # arched trusses
    m = 16
    chord = lambda i, r: at(a + (e - a) * i / m, r, 21.6 + 2.5 * math.sin(math.pi * min(1, max(0, i / m))) ** 0.7)
    for i in range(m):
        for r in (13.2, 15.6):
            b.beam(chord(i, r), chord(i + 1, r), 0.2, 0.2, "white")
            lo0, lo1 = at(a + (e - a) * i / m, r, 21.5), at(a + (e - a) * (i + 1) / m, r, 21.5)
            b.beam(lo0, lo1, 0.2, 0.2, "white")
            b.beam(lo0 if i % 2 else chord(i, r), chord(i + 1, r) if i % 2 else lo1, 0.12, 0.12, "white")
        if 0 < i:
            b.beam(chord(i, 13.2), chord(i, 15.6), 0.12, 0.12, "white")
b.tube(at(mid, 14.4, 12), at(mid, 14.4, 33), 0.42, "white", 0.34, 10); b.tube(at(mid, 14.4, 33), at(mid, 14.4, 41), 0.34, "white", 0.10, 8)
for sg in (-1, 1):
    k = at(mid + sg * 15.5, 14.4, 27.6)
    b.tube(at(mid, 14.4, 34.0), k, 0.07, "white", n=4); b.tube(k, at(mid + sg * 31, 14.4, 23.9), 0.07, "white", n=4); b.tube(k, at(mid + sg * 13, 14.4, 24.0), 0.05, "white", n=4)
fp = at(mid, 14.4, 39.3)
for i in range(4):                                                                 # flag: plain green and gold bands
    f0, f1 = Vector((0.5 * math.sin(i * 1.1) * 0.5, i * 0.7, 0)), Vector((0.5 * math.sin((i + 1) * 1.1) * 0.5, (i + 1) * 0.7, 0))
    for (za, zb), st in (((0, 0.5), "green"), ((0.5, 0.9), "gold"), ((0.9, 1.4), "green")):
        for fc in (1, -1):
            b.quad(fp + f0 + Vector((0, 0, za)), fp + f1 + Vector((0, 0, za)), fp + f1 + Vector((0, 0, zb)), fp + f0 + Vector((0, 0, zb)), st, facing=(fc, 0, 0))
for sg, s in ((-1, s0 - 0.9), (1, s1 + 0.9)):                                        # end stair towers
    for z in range(0, 5):
        A, B = at(s, 16 if z % 2 else 21, z * 3.0), at(s, 21 if z % 2 else 16, z * 3.0 + 3.0)
        b.beam(A, B, 1.2, 0.25, "white")
        b.quad(A + Vector((0, 0, .1)), B + Vector((0, 0, .1)), B + Vector((0, 0, 1.1)), A + Vector((0, 0, 1.1)), "rail")
    b.tube(at(s, 15.5, 0), at(s, 15.5, 21.4), 0.38, "white", n=8)
b.done(STADIUM)

# ---------------------------------------------------------------------------------------------------
# Compton and Edrich: crescents either side of the media centre
# ---------------------------------------------------------------------------------------------------
def smooth(x):
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)


def crescent(name, s0, s1, sU0, sU1, rows_f, wing_end):
    """s0..s1 lower tier, sU0..sU1 upper tiers. rows_f(t) with t = 0 at the outer end, 1 at the media centre."""
    b = Mesh(name)
    key = name.split("_")[0].lower()
    fwd = abs(sU1 - s1) < abs(sU0 - s0) + 1e6 and key == "compton"
    T = lambda s: (s - sU0) / (sU1 - sU0) if fwd else (sU1 - s) / (sU1 - sU0)
    ss, us = cuts(s0, s1, 9), cuts(sU0, sU1, 9, 5)
    low = lambda s: 11 if (T(s) > 1.0) else 19
    t = terrace(b, key + "_low", s0, s1, 1.0, 0.25, 19, h=0.24, h2=0.33, rows=low, block=8.6)
    zl = t[-1][1]
    edges(b, s0, s1, t if False else t[:12])
    sweep(b, us, [(16.2, zl), (21, zl), (21, 7.4)], "concrete_dark"); sweep(b, ss, [(0.9, 0), (1.0, 0.25)], "concrete")
    n = 7
    for i in range(n):
        s = s0 + (s1 - s0) * (i + 0.5) / n
        vom(b, s, 6.3, 1.9)
    slab(b, us, 11.6, 24, 7.1, 7.5, board="fascia_dark")
    terrace(b, key + "_box", sU0, sU1, 11.9, 7.5, 4, h=0.24, block=8.6)
    sweep(b, us, [(15.1, 8.5), (16.6, 8.5), (16.6, 11.2)], "glass_box")
    slab(b, us, 11.2, 24, 11.2, 11.7, board="fascia_dark", h_board=1.2)
    R = lambda s: max(4, int(round(rows_f(T(s)))))
    t = terrace(b, key + "_up", sU0, sU1, 11.5, 11.7, 22, h=0.38, h2=0.50, rows=R, block=8.6)
    fr = lambda s: max(4.0, rows_f(T(s)))
    zrow = lambda q: float(np.interp(q, range(len(t) - 1), [z for r, z in t[:-1]]))
    back = lambda s: (11.5 + fr(s) * 0.8, zrow(fr(s)))
    for i in range(7):
        s = sU0 + (sU1 - sU0) * (i + 0.7) / 7.4
        if fr(s) > 9:
            vom(b, s, 15.6, 13.6)
    # back wall, soffit behind, outer walls
    ends = [e for e in ((0.27, 0.46) if wing_end else (0.0, 0.24))]
    fine = cuts(sU0, sU1, 2.6, 4)
    ts = [ends[0] + (ends[1] - ends[0]) * q for q in (0.0, .01, .03, .07, .13, .22)] + [1 - q for q in (.0, .02, .05, .09)]
    fine = sorted(set(fine + [min(sU1, max(sU0, sU0 + (sU1 - sU0) * t if fwd else sU1 - (sU1 - sU0) * t)) for t in ts]))
    fine = [q for k_, q in enumerate(fine) if k_ == 0 or q - fine[k_ - 1] > .05]
    outer = lambda s: max(back(s)[0] + 1.2, 19.5)
    sweep(b, fine, lambda s: [back(s), (back(s)[0] + 0.3, back(s)[1] + 0.0), (back(s)[0] + 0.3, back(s)[1] + 1.0)], "white")
    sweep(b, fine, lambda s: [(outer(s), 11.2), (12.0, 11.2)], "concrete")
    sweep(b, fine, lambda s: [(outer(s) - 0.6, 11.4), (outer(s) - 1.6, 4.6)], "glass_box")
    sweep(b, fine, lambda s: [(outer(s) - 1.6, 4.6), (outer(s) + 0.6, 4.6), (outer(s) + 0.6, 4.2), (16, 4.2)], "white")
    # crescent roof: shell leaning out behind, over the top, timber underneath
    lip = lambda s: 1.0 if not wing_end else smooth((T(s) - 0.268) / 0.02)
    big = lambda s: smooth((fr(s) - 5) / 13) * lip(s)
    top = lambda s: back(s)[1] + 1.1 + 1.7 * lip(s)
    inr = lambda s: (back(s)[0] - (1.0 + 6.4 * big(s)), top(s) + 0.25 + 0.55 * big(s))
    shell = lambda s: [inr(s), (back(s)[0] - 1.5 * big(s) + 0.2, top(s) + 0.55), (back(s)[0] + 1.6, top(s) - 0.4), (outer(s) + 1.5, max(top(s) - 5.5, 12.6)), (outer(s) + 0.2, 11.2)]
    sweep(b, fine, shell, "roof_white", smooth=True)
    ins = lambda s: [(back(s)[0] + 0.5, back(s)[1] + 1.0), (back(s)[0] + 0.5, top(s) - 0.5), (back(s)[0] - 1.4 * big(s), top(s) + 0.15), (inr(s)[0], inr(s)[1] - 0.4)]
    sweep(b, fine, ins, "timber", smooth=True)
    sweep(b, fine, lambda s: [(inr(s)[0], inr(s)[1] - 0.4), inr(s)], "white")
    m = int((sU1 - sU0) / 3.1)
    for i in range(m + 1):                                                          # ribs
        s = sU0 + 0.5 + (sU1 - sU0 - 1) * i / m
        if lip(s) > 0.9:
            q = ins(s)
            for a, e in zip(q, q[1:]):
                b.beam(at(s, a[0] - 0.05, a[1] - 0.22), at(s, e[0] - 0.05, e[1] - 0.22), 0.22, 0.5, "timber")
    for s, sg in ((sU0, -1), (sU1, 1)):
        k = R(s)
        prof = [(11.2, 11.2)] + t[1:k + 1] + [(outer(s) + 0.2, t[k][1])]
        cap(b, s, prof, [(r, 11.2) for r, z in prof], "white", sg)
        cap(b, s, [(16.6, 11.2), (outer(s) - .6, 11.2)], [(16.6, 7.1), (outer(s) - .6, 7.1)], "white", sg)
        sh, hh = shell(s), ins(s)
        cap(b, s, [sh[0], sh[1], sh[2], sh[2]], [(hh[3][0], hh[3][1]), (hh[2][0], hh[2][1]), (hh[1][0], hh[1][1]), (hh[0][0], hh[0][1])], "white", sg)
        cap(b, s, [sh[2], sh[3]], [(back(s)[0] + 0.5, back(s)[1]), (outer(s) - 0.2, 11.2)], "white", sg)
    columns(b, sU0 + 1.5, sU1 - 1.5, 8.6, 12.6, 3.6, 7.1, 0.26); columns(b, sU0 + 1, sU1 - 1, 7, 22, 0, 11.2, 0.35)
    columns(b, sU0 + 1.5, sU1 - 1.5, 8.6, 12.8, 8, 11.2, 0.16)
    return b.done(STADIUM), dict(sU0=sU0, sU1=sU1)


def ell(x):
    x = min(1, max(0, x)); return math.sqrt(max(0, 1 - x * x))


def rows_compton(t):                                       # open wing, quick rounded shoulder, long falling arc
    if t < 0.27: return 9.0
    if t < 0.46: return 9.0 + 12.3 * ell(1 - (t - 0.27) / 0.19)
    return 5.0 + 16.3 * ell((t - 0.46) / 0.60)


def rows_edrich(t):
    if t < 0.24: return 7.0 + 14.3 * ell(1 - t / 0.24)
    return 5.0 + 16.3 * ell((t - 0.24) / 0.82)


crescent("Compton_Stand", S["grand1"] + 0.6, S["comp1"], S["grand1"] + 3.0, s_of(25.0, -78.9), rows_compton, True)
crescent("Edrich_Stand", S["edr"], S["mound"] - 0.6, s_of(-19.0, -78.3), S["mound"] - 1.6, rows_edrich, False)

# ---------------------------------------------------------------------------------------------------
# Mound Stand
# ---------------------------------------------------------------------------------------------------
b = Mesh("Mound_Stand")
s0, s1 = S["mound"] + 0.6, S["tav"] - 2.6
ss = cuts(s0, s1, 9, 6)
t = terrace(b, "mound_low", s0, s1, 1.0, 0.25, 21, h=0.24, h2=0.32, block=8.4)
edges(b, s0, s1, t)
sweep(b, ss, [(0.9, 0), (1.0, 0.25)], "concrete"); zl = t[-1][1]
sweep(b, ss, [(17.8, zl), (24, zl)], "concrete"); sweep(b, ss, [(24, zl), (24, zl + 1.1)], "rail")
for i in range(5):
    vom(b, s0 + (s1 - s0) * (i + 0.5) / 5, 9.0, 2.9)
slab(b, ss, 11.8, 24, 8.0, 8.4, board="fascia_white", h_board=1.1)
terrace(b, "mound_box", s0, s1, 12.1, 8.4, 2, h=0.2, block=8.4)
sweep(b, ss, [(13.7, 8.8), (15.2, 8.8), (15.2, 11.6)], "glass_box")
slab(b, ss, 12.0, 24, 11.6, 12.0, board="fascia_white", h_board=1.15)
m = int((s1 - s0) / 2.8)
for i in range(m):                                                                 # box awnings
    a, e = s0 + (s1 - s0) * (i + 0.05) / m, s0 + (s1 - s0) * (i + 0.95) / m
    if i % 7 != 3:
        sweep(b, [a, e], [(10.9, 10.95), (13.0, 11.55)], "canvas"); sweep(b, [a, e], [(13.0, 11.55), (10.9, 10.95)], "canvas")
        sweep(b, [a, e], [(10.88, 10.80), (10.88, 10.98)], "red")
t = terrace(b, "mound_up", s0, s1, 12.3, 12.0, 7, h=0.40, block=8.4)
zt = t[-1][1]
sweep(b, ss, [(17.9, zt), (24, zt)], "concrete"); sweep(b, ss, [(21.5, zt), (21.5, zt + 2.6)], "glass_green", v=(0.0, 0.45))
sweep(b, ss, [(24, zt + 1.0), (24, 6.8), (26.5, 6.6), (26.5, 0)], "white")
for s, sg in ((s0, -1), (s1, 1)):
    prof = [(12, 11.6)] + t[1:] + [(24, zt)]
    cap(b, s, prof, [(r, 11.6) for r, z in prof], "white", sg); cap(b, s, [(15.2, 11.6), (24, 11.6)], [(15.2, 8), (24, 8)], "white", sg)
nb = 7                                                                             # tent: 7 bays, mast peak then hung peak
wid = (s1 - s0) / nb
R0, R1 = 10.2, 26.5
def tent(s, r):
    z = 15.9 + 0.35 * math.sin((r - R0) / (R1 - R0) * math.pi)
    for i in range(nb + 1):                                                        # masts, slim peaks
        q = math.hypot(s - (s0 + wid * i), (r - 16.8) * 0.8)
        z += 2.6 * math.exp(-q / 1.55)
    for i in range(nb):                                                            # hung peaks between them
        q = math.hypot((s - (s0 + wid * (i + 0.5))) * 0.86, (r - 18.4) * 0.72)
        z += 4.1 * math.exp(-max(0, q - 0.35) / 2.1)
    e = min((s - s0) % wid, wid - (s - s0) % wid)
    return z + (0.0 if R0 + 0.5 < r < R1 - 0.5 else 0.30 * math.cos(2 * math.pi * e / wid * 2))
sg_ = [s0 - 1.0 + (s1 - s0 + 2.0) * i / (nb * 14) for i in range(nb * 14 + 1)]
rg = [R0 - 0.0, 12.0, 13.6, 14.9, 15.8, 16.4, 16.8, 17.3, 17.9, 18.4, 19.0, 19.8, 21.0, 22.6, 24.4, R1]
def rr(s, i, r):                                                                    # scalloped front and rear edges
    e = min((s - s0) % (wid / 2), wid / 2 - (s - s0) % (wid / 2)) / (wid / 4)
    return r + (0.9 * e if i == 0 else -0.9 * e if i == len(rg) - 1 else 0)
for a, e in zip(sg_, sg_[1:]):
    for i in range(len(rg) - 1):
        q = [(a, rr(a, i, rg[i])), (e, rr(e, i, rg[i])), (e, rr(e, i + 1, rg[i + 1])), (a, rr(a, i + 1, rg[i + 1]))]
        pt = [at(s, r, tent(s, r)) for s, r in q]
        b.quad(*pt, "canvas", a, e, (rg[i] / 30, rg[i + 1] / 30), True, (0, 0, 1))
for a, e in zip(sg_[::7], sg_[7::7]):                                                # underside, coarse
    for r, q in zip((R0 + 0.5, 14.5, 18.6, 22.5), (14.5, 18.6, 22.5, R1 - 0.5)):
        b.quad(*[at(s, x, tent(s, x) - 0.08) for s, x in ((a, r), (e, r), (e, q), (a, q))], "canvas", a, e, (0.2, 0.7), True, (0, 0, -1))
for i in range(nb + 1):
    s = s0 + wid * i
    b.tube(at(s, 16.8, 12), at(s, 16.8, 21.6), 0.13, "white", n=6); b.tube(at(s, 16.8, 21.6), at(s, 16.8, 21.8), 0.45, "white", 0.45, 6)
    for r in (R0, R1):
        b.tube(at(s, 16.8, 21.3), at(s, r, tent(s, r)), 0.035, "steel", n=3)
    if i < nb:
        c = s + wid / 2
        z = tent(c, 18.4)
        b.tube(at(c, 18.4, z - 0.05), at(c, 18.4, z + 0.35), 0.5, "white", 0.42, 8)
        for q in (-1, 1):
            b.tube(at(s + wid * (0 if q < 0 else 1), 16.8, 20.0), at(c, 18.4, z + 0.2), 0.05, "white", n=3)
    if i % 3 == 1:                                                                  # pennants
        p = at(s, 16.8, 21.8)
        b.tube(p, p + Vector((0, 0, 3.2)), 0.05, "white", n=4)
        for fc in (1, -1):
            b.quad(p + Vector((0, 0, 2.4)), p + Vector((.2, 1.4, 2.5)), p + Vector((.2, 1.4, 3.1)), p + Vector((0, 0, 3.2)), "red" if i % 2 else "green", facing=(fc, 0, 0))
columns(b, s0 + 0.5, s1 - 0.5, wid, 12.9, 3.6, 8.0, 0.22); columns(b, s0 + 0.5, s1 - 0.5, wid / 2, 23, 0, 12, 0.3)
b.done(STADIUM)

# clock tower and an original weather vane (a hare in full run over an arrow)
b = Mesh("Clock_Tower")
s = S["tav"] - 1.0
c, o = at(s, 13.0), out(s)
rot = math.atan2(o.y, o.x) - math.pi / 2
b.box((c.x, c.y, 0), (3.4, 3.0, 22.4), "white", rot=rot); b.box((c.x, c.y, 22.4), (3.8, 3.4, 0.35), "white", rot=rot)
sgn = at(s, 11.38)
tv = Vector((math.cos(rot), math.sin(rot), 0))
def disc(r, z, off, st, n=20):
    q = sgn - o * off + Vector((0, 0, z))
    for i in range(n):
        a, e = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        A, B = q + (tv * math.cos(a) + Vector((0, 0, math.sin(a)))) * r, q + (tv * math.cos(e) + Vector((0, 0, math.sin(e)))) * r
        b.quad(q, A, B, q, st, 0, 0.2, facing=-o)
disc(1.38, 20.4, 0.06, "black"); disc(1.2, 20.4, 0.09, "canvas")
for i in range(12):
    a = math.pi * i / 6
    d = tv * math.cos(a) + Vector((0, 0, math.sin(a)))
    b.beam(sgn - o * 0.11 + Vector((0, 0, 20.4)) + d * 0.88, sgn - o * 0.11 + Vector((0, 0, 20.4)) + d * 1.1, 0.07, 0.04, "black")
for a, L in ((0.9, 0.95), (2.6, 0.65)):
    b.beam(sgn - o * 0.13 + Vector((0, 0, 20.4)), sgn - o * 0.13 + Vector((0, 0, 20.4)) + (tv * math.cos(a) + Vector((0, 0, math.sin(a)))) * L, 0.1, 0.04, "black")
f = sgn - o * 0.35
b.quad(f - tv * 3.2 + Vector((0, 0, 9.4)), f + tv * 3.2 + Vector((0, 0, 9.4)), f + tv * 3.2 + Vector((0, 0, 10.6)), f - tv * 3.2 + Vector((0, 0, 10.6)), "fascia_dark", 0, 8, facing=-o)
b.box((c.x - o.x * .9, c.y - o.y * .9, 5.2), (6.4, 2.2, 5.6), "white", rot=rot, bottom=True)
v = c + Vector((0, 0, 22.7))
b.tube(v, v + Vector((0, 0, 1.5)), 0.05, "black", n=5)
hare = [(-1.0, .1), (-.95, .3), (-.6, .62), (0, .6), (.45, .72), (.62, .95), (.5, 1.35), (.66, 1.36), (.8, 1.0), (1.02, .84), (1.0, .68), (.7, .52), (1.2, .16), (1.12, .08), (.5, .36), (-.35, .30), (-.85, .02)]
def flatpoly(pts, st):
    base_ = v + Vector((0, 0, 1.45))
    q = [base_ + tv * x + Vector((0, 0, y)) for x, y in pts]
    s_ = TRIM[st]; uv_ = [(0.5, (s_["v0"] + s_["v1"]) / 2)] * len(q)
    b.face(q, uv_, 0); b.face(q[::-1], uv_, 0)
flatpoly(hare, "black"); flatpoly([(-1.5, -.12), (1.25, -.12), (1.25, -.28), (1.7, -.02), (1.25, .2), (1.25, .0), (-1.5, .0)], "black")
b.done(STADIUM)

# ---------------------------------------------------------------------------------------------------
# Tavern Stand
# ---------------------------------------------------------------------------------------------------
b = Mesh("Tavern_Stand")
s0, s1 = S["tav"] + 2.6, S["allen"] - 0.8
ss = cuts(s0, s1, 9, 6)
t = terrace(b, "tavern_low", s0, s1, 1.0, 0.25, 15, h=0.22, h2=0.32, block=8.7)
edges(b, s0, s1, t); zl = t[-1][1]
sweep(b, ss, [(0.9, 0), (1.0, 0.25)], "concrete"); sweep(b, ss, [(13, zl), (18, zl), (18, 5.8)], "concrete_dark")
slab(b, ss, 8.6, 19.5, 5.7, 6.1, board="fascia_dark", h_board=1.1)
terrace(b, "tavern_box", s0, s1, 8.9, 6.1, 3, h=0.22, block=8.7)
sweep(b, ss, [(11.3, 6.8), (12.6, 6.8), (12.6, 9.5)], "glass_box")
slab(b, ss, 8.9, 19.5, 9.5, 9.9, board="fascia_white", h_board=1.15)
t = terrace(b, "tavern_up", s0, s1, 9.2, 9.9, 10, h=0.38, h2=0.46, block=8.7)
for i in range(4):
    vom(b, s0 + (s1 - s0) * (i + 0.5) / 4, 12.4, 11.1)
zt = t[-1][1]
sweep(b, ss, [(17.2, zt), (19.5, zt)], "concrete"); sweep(b, ss, [(18.8, zt), (18.8, 16.9)], "white")
sweep(b, ss, [(20.4, 17.0), (20.4, 9), (19.9, 9), (19.9, 0)], "white")
rf = [(9.8, 16.3), (20.8, 17.5)]
rs = cuts(s0 - 0.6, s1 + 0.8, 9, 6)
sweep(b, rs, rf, "roof_dark"); sweep(b, rs, [(20.8, 17.0), (9.8, 15.75)], "white"); sweep(b, rs, [(9.8, 15.75), (9.8, 16.3)], "white"); sweep(b, rs, [(20.8, 17.5), (20.8, 17.0)], "white")
for s, sg in ((s0, -1), (s1, 1)):
    prof = [(8.9, 9.5)] + t[1:] + [(20.4, zt)]
    cap(b, s, prof, [(r, 9.5) for r, z in prof], "white", sg); cap(b, s, [(12.6, 9.5), (20, 9.5)], [(12.6, 0), (20, 0)], "white", sg)
    cap(b, s, [(17, 17.0), (20.4, 17.3)], [(17, zt), (20.4, zt)], "white", sg)
for s, sg in ((rs[0], -1), (rs[-1], 1)):
    cap(b, s, rf, [(9.8, 15.75), (20.8, 17.0)], "white", sg)
m = 16
for i in range(m + 1):
    s = rs[0] + (rs[-1] - rs[0]) * i / m
    b.beam(at(s, 10.0, 15.62), at(s, 18.8, 16.6), 0.16, 0.34, "white")
columns(b, s0 + 1, s1 - 1, 8.7, 9.8, 2.8, 5.7, 0.26); columns(b, s0 + 1, s1 - 1, 8.7, 9.4, 6.4, 9.5, 0.14); columns(b, s0 + 1, s1 - 1, 17, 18.4, 13, 16.6, 0.2)
b.done(STADIUM)

# ---------------------------------------------------------------------------------------------------
# Allen Stand (new building)
# ---------------------------------------------------------------------------------------------------
b = Mesh("Allen_Stand")
s0, s1 = S["allen"] + 0.6, S["allen1"]
ss = cuts(s0, s1, 6, 6)
t = terrace(b, "allen_low", s0, s1, 1.0, 0.25, 13, h=0.24, h2=0.30, block=6)
edges(b, s0, s1, t); sweep(b, ss, [(0.9, 0), (1.0, 0.25)], "concrete"); zl = t[-1][1]
sweep(b, ss, [(11.4, zl), (12.4, zl), (12.4, 6.2)], "glass_box")
slab(b, ss, 7.2, 13, 6.2, 6.6, board="fascia_white"); terrace(b, "allen_box", s0, s1, 7.5, 6.6, 3, h=0.24, block=6)
sweep(b, ss, [(9.9, 7.3), (11.4, 7.3), (11.4, 10.0)], "glass_box")
slab(b, ss, 6.4, 18.5, 10.0, 10.4, board="fascia_white"); t = terrace(b, "allen_up", s0, s1, 6.7, 10.4, 9, h=0.42, h2=0.48, block=6)
zt = t[-1][1]
sweep(b, ss, [(13.9, zt), (18.5, zt)], "concrete"); sweep(b, ss, [(15.5, zt), (15.5, zt + 2.7)], "white"); sweep(b, ss, [(18.5, zt + 1), (18.5, 0)], "glass_box")
for s, sg in ((s0, -1), (s1, 1)):
    prof = [(6.4, 10.0)] + t[1:] + [(18.5, zt)]
    cap(b, s, prof, [(r, 10.0) for r, z in prof], "white", sg); cap(b, s, [(11.4, 10), (18.5, 10)], [(11.4, 0), (18.5, 0)], "white", sg)
bays, g = 3, 10
wid = (s1 - s0 + 1.6) / bays
def arch(i, u, r):
    return at(s0 - 0.8 + wid * (i + u), r, 17.7 + 0.055 * (13 - r) * 2 + 1.55 * math.sin(math.pi * u) * (1.15 - (r - 3.4) / 26))
for i in range(bays):
    for j in range(g):
        u, w = j / g, (j + 1) / g
        for (r, q), v in (((3.4, 9.5), (0, 0.5)), ((9.5, 16.8), (0.5, 1))):
            for fc in (1, -1):
                b.quad(arch(i, u, r), arch(i, w, r), arch(i, w, q), arch(i, u, q), "canvas", u * wid, w * wid, v, True, (0, 0, fc))
        for r in (3.4, 16.8):
            b.beam(arch(i, u, r), arch(i, w, r), 0.22, 0.28, "white")
        if j % 2 == 0:
            b.beam(arch(i, u, 3.5) - Vector((0, 0, .1)), arch(i, u, 16.8) - Vector((0, 0, .1)), 0.07, 0.12, "white")
    col = at(s0 - 0.8 + wid * (i + 0.5), 13.2, 0)
    b.tube((col.x, col.y, zt), (col.x, col.y, 17.0), 0.26, "white", n=8)
    for u in (0.02, 0.98):
        b.beam((col.x, col.y, 16.9), arch(i, u, 3.8) - Vector((0, 0, .25)), 0.28, 0.5, "timber")
        b.beam((col.x, col.y, 16.9), arch(i, u, 16.6) - Vector((0, 0, .25)), 0.28, 0.4, "timber")
b.done(STADIUM)

# ---------------------------------------------------------------------------------------------------
# Warner Stand
# ---------------------------------------------------------------------------------------------------
b = Mesh("Warner_Stand")
s0, s1 = S["pav1"] + 0.8, S["grand"] - 0.6
ss = cuts(s0, s1, 6, 5)
t = terrace(b, "warner_low", s0, s1, 1.0, 0.25, 17, h=0.25, h2=0.33, block=7.4)
edges(b, s0, s1, t); sweep(b, ss, [(0.9, 0), (1.0, 0.25)], "concrete"); zl = t[-1][1]
sweep(b, ss, [(14.6, zl), (19, zl), (19, 8.6)], "glass_box")
for i in range(5):
    vom(b, s0 + (s1 - s0) * (i + 0.5) / 5, 6.2, 1.9)
sweep(b, ss, [(20, 8.5), (11.2, 7.9), (11.2, 8.7), (12, 8.7)], "concrete"); sweep(b, ss, [(11.15, 8.7), (11.15, 9.7)], "rail")
t = terrace(b, "warner_up", s0, s1, 11.4, 8.7, 13, h=0.36, h2=0.42, block=7.4)
zt = t[-1][1]
for i in range(5):
    vom(b, s0 + (s1 - s0) * (i + 0.5) / 5, 16.2, 10.6)
sweep(b, ss, [(21.8, zt), (25, zt)], "concrete")
w0, w1 = s0 + (s1 - s0) * 0.17, s0 + (s1 - s0) * 0.88
ws = cuts(w0, w1, 6, 5)
sweep(b, ws, [(22.4, zt), (22.4, zt + 3.4)], "glass_box")
sweep(b, ss, [(25.2, zt + 1.1), (25.2, 0)], "white"); sweep(b, ws, [(24.4, zt + 3.6), (24.4, zt)], "white")
for s, sg in ((s0, -1), (s1, 1)):
    prof = [(11.2, 7.9)] + t[1:] + [(25.2, zt)]
    cap(b, s, prof, [(r, 7.9) for r, z in prof], "concrete", sg); cap(b, s, [(19, 8), (25.2, 8)], [(19, 0), (25.2, 0)], "white", sg)
nb = 11
f0, f1 = s0 - 2.0, s1 + 1.0
wb = (f1 - f0) / (nb - 1)
def fan(i, u, r):
    s = f0 + wb * (i + u)
    k = (r - 6.8) / (25.5 - 6.8)
    m = abs((s - (f0 + f1) / 2) / ((f1 - f0) / 2))
    rq = r + (1 - k) * 3.8 * m ** 2.2
    return at(s, rq, 18.9 - 0.9 * k - 0.35 * m + math.sin(math.pi * u) * (0.95 * (1 - k) + 0.35))
for i in range(nb - 1):
    for j in range(6):
        u, w = j / 6, (j + 1) / 6
        for (r, q), v in (((6.8, 13), (0, 0.33)), ((13, 19), (0.33, 0.66)), ((19, 25.5), (0.66, 1))):
            for fc in (1, -1):
                b.quad(fan(i, u, r), fan(i, w, r), fan(i, w, q), fan(i, u, q), "canvas", u * wb, w * wb, v, True, (0, 0, fc))
        b.beam(fan(i, u, 6.8), fan(i, w, 6.8), 0.16, 0.2, "white")
for i in range(nb):
    a, m_, e = fan(i, 0, 7.2) - Vector((0, 0, .25)), fan(i, 0, 21.5) - Vector((0, 0, .75)), fan(i, 0, 25.3) - Vector((0, 0, .5))
    b.beam(a, m_, 0.35, 0.75, "timber"); b.beam(m_, e, 0.35, 0.75, "timber")
    p = fan(i, 0, 21.9)
    b.tube((p.x, p.y, zt), (p.x, p.y, p.z - 1.0), 0.17, "white", n=6)
columns(b, s0 + 2, s1 - 2, 8, 12.8, 3.8, 8.0, 0.32, "concrete")
b.done(STADIUM)

# ---------------------------------------------------------------------------------------------------
# Media centre
# ---------------------------------------------------------------------------------------------------
b = Mesh("Media_Centre")
MX, MY, NS = 2.15, -89.3, 44
def ring(hw, z0, z1, y, e=2.05, lean=0.0):
    zc, hh, q = (z0 + z1) / 2, (z1 - z0) / 2, []
    rad_ = min(hh, hw)
    for i in range(NS):                                                             # stadium-shaped section
        a = 2 * math.pi * (i + 0.5) / NS
        c, s = math.cos(a), math.sin(a)
        x = (hw - rad_) * max(-1, min(1, c * 2.2)) + rad_ * math.copysign(abs(c) ** (2 / e), c)
        z = hh * math.copysign(abs(s) ** (2 / e), s)
        q.append(Vector((MX + x, y + lean * z / hh, zc + z)))
    return q
def loft(rings, st, u=1.0, smooth_=True, inward=False, vv=(0.1, 0.9)):
    for A, B in zip(rings, rings[1:]):
        ca = sum(A, Vector()) / NS
        for i in range(NS):
            j = (i + 1) % NS
            mid_ = (A[i] + A[j] + B[i] + B[j]) / 4
            d = mid_ - Vector((ca.x + max(-12, min(12, mid_.x - ca.x)), mid_.y, ca.z))
            if d.length < .05: d = Vector((0, -1, 0))
            b.quad(A[i], A[j], B[j], B[i], st, i * u, (i + 1) * u, vv, smooth_, -d if inward else d)
body = [ring(18.9, 14.55, 21.5, MY + 0.55, lean=0.6), ring(19.6, 14.0, 22.05, MY + 0.35, lean=0.5), ring(20.3, 13.6, 22.4, MY - 0.3, lean=0.4), ring(20.7, 13.4, 22.65, MY - 2.2), ring(20.7, 13.4, 22.8, MY - 5), ring(20.1, 13.6, 22.8, MY - 9),
        ring(18.4, 13.9, 22.5, MY - 13), ring(15.6, 14.5, 22.4, MY - 16.6), ring(12.0, 15.3, 21.4, MY - 19.4), ring(7.2, 16.5, 20.0, MY - 21.2), ring(1.5, 17.9, 18.6, MY - 21.8)]
loft(body, "sheet", 0.05, vv=(0.3, 0.7))
glass = ring(18.4, 14.9, 21.2, MY - 0.9, lean=0.9)
loft([body[0], glass], "sheet", 0.05, inward=True, vv=(0.3, 0.7))
zs = [p.z for p in glass]; zmin, zmax = min(zs), max(zs)
half = NS // 2
for i in range(NS // 4 * 2):                                                         # glazing, columns between top and bottom
    pass
top_ = sorted([p for p in glass if p.z > (zmin + zmax) / 2], key=lambda p: p.x); bot_ = sorted([p for p in glass if p.z <= (zmin + zmax) / 2], key=lambda p: p.x)
for (a, a2), (c, c2) in zip(zip(bot_, bot_[1:]), zip(top_, top_[1:])):
    s_ = TRIM["glass_green"]; V = lambda p: s_["v0"] + (s_["v1"] - s_["v0"]) * (p.z - zmin) / (zmax - zmin)
    b.face([a2, a, c, c2], [((q.x - MX) / 16, V(q)) for q in (a2, a, c, c2)], 0)
b.quad((MX + 16.6, MY - 0.7, 12.3), (MX - 16.6, MY - 0.7, 12.3), (MX - 16.6, MY - 0.7, 13.3), (MX + 16.6, MY - 0.7, 13.3), "fascia_dark", 0, 33, facing=(0, 1, 0))
b.box((MX, MY - 4.4, 12.1), (34, 7.2, 0.35), "white", bottom=True)
for sx in (-1, 1):
    b.box((MX + sx * 18.2, MY - 2.5, 12.3), (3.4, 2.4, 1.5), "sheet", bottom=True)
    b.box((MX + sx * 10.3, MY - 7.0, 0), (3.6, 7.5, 14.8), "white")                    # the two cores
    b.box((MX + sx * 13.2, MY - 7.5, 0), (2.0, 5.0, 13.8), "glass_box")
    b.beam((MX + sx * 9, MY - 1.6, 9.3), (MX + sx * 3.5, MY - 1.6, 12.1), 0.3, 0.3, "white")
b.box((MX, MY - 6.0, 6.8), (30, 9, 0.5), "white", "concrete", bottom=True)
fy = MY - 3.24                                                                          # field side of the cores
for sx in (-1, 1):
    cx = MX + sx * 10.3
    for z_ in (2.9, 5.8, 8.7, 11.6): b.quad((cx - 1.8, fy + .01, z_), (cx + 1.8, fy + .01, z_), (cx + 1.8, fy + .01, z_ + .07), (cx - 1.8, fy + .01, z_ + .07), "black", facing=(0, 1, 0))
    b.quad((cx + sx * .5, fy + .02, 7.4), (cx + sx * 1.3, fy + .02, 7.4), (cx + sx * 1.3, fy + .02, 11.3), (cx + sx * .5, fy + .02, 11.3), "glass_box", 0, .8, facing=(0, 1, 0))
    b.box((cx - sx * .6, fy + .05, 7.3), (1.1, .12, 2.2), "steel"); b.box((cx - sx * .6, fy + .5, 9.7), (1.6, 1.0, .1), "steel", bottom=True)
    for k in range(5):                                                                 # stair flights on the outer side
        x0, x1, z0 = MX + sx * (14.5 if k % 2 else 17.9), MX + sx * (17.9 if k % 2 else 14.5), .2 + k * 2.4
        b.beam((x0, MY - 5.4, z0), (x1, MY - 5.4, z0 + 2.4), 1.1, .22, "concrete"); b.beam((x0, MY - 4.85, z0 + 1.0), (x1, MY - 4.85, z0 + 3.4), .06, .06, "steel"); b.box((x1, MY - 5.9, z0 + 2.3), (1.3, 2.2, .18), "concrete", bottom=True)
    b.tube((MX + sx * 18.7, MY - 4.7, 0), (MX + sx * 18.7, MY - 4.7, 12.4), .13, "steel", n=6); b.tube((MX + sx * 14.0, MY - 3.4, 0), (MX + sx * 14.0, MY - 3.4, 12.2), .30, "white", n=8)
    b.tube((cx + sx * 1.95, fy + .1, 0), (cx + sx * 1.95, fy + .1, 13.6), .07, "steel", n=5)     # rain pipe
    b.quad((MX + sx * .4, MY - 1.6, 7.3), (MX + sx * 14.9, MY - 1.6, 7.3), (MX + sx * 14.9, MY - 1.6, 8.35), (MX + sx * .4, MY - 1.6, 8.35), "rail", facing=(0, 1, 0))
for x_ in np.arange(-15, 15.1, 3.0):                                                    # ribs and lamps under the pod
    b.box((MX + x_, MY - 4.4, 11.72), (.18, 7.0, .4), "steel", bottom=True); b.box((MX + x_ + 1.5, MY - 2.4, 12.02), (.9, .25, .08), "lamp", bottom=True)
b.quad((MX - 8.4, MY - 9.5, 0), (MX + 8.4, MY - 9.5, 0), (MX + 8.4, MY - 9.5, 6.8), (MX - 8.4, MY - 9.5, 6.8), "concrete_dark", facing=(0, 1, 0)); b.quad((MX - 8.4, MY - 9.5, 7.3), (MX + 8.4, MY - 9.5, 7.3), (MX + 8.4, MY - 9.5, 12.1), (MX - 8.4, MY - 9.5, 12.1), "glass_box", facing=(0, 1, 0))
b.done(STADIUM)

b = Mesh("Nursery_Sightscreen")                                                       # white sheeting behind the bowler's arm
sy = -84.6
b.quad((-5.2, sy + 0.3, 4.6), (5.2, sy + 0.3, 4.6), (5.2, sy + 0.3, 10.6), (-5.2, sy + 0.3, 10.6), "canvas", 0, 10, (.2, .6), facing=(0, 1, 0))
b.box((0, sy, 4.5), (10.6, 0.5, 6.2), "steel")
for sx in (-1, 1):
    b.quad((sx * 5.3, sy, 5.0), (sx * 12.6, sy, 5.0), (sx * 12.6, sy, 8.6), (sx * 5.3, sy, 8.6), "sheet", 0, 14, facing=(0, 1, 0))
    b.quad((sx * 2.4, -79.6, 1.1), (sx * 7.6, -79.6, 1.1), (sx * 7.6, sy + .2, 4.7), (sx * 2.4, sy + .2, 4.7), "canvas", 0, 5, facing=(0, 0, 1))
    b.quad((sx * 7.6, -79.6, 0), (sx * 7.6, sy, 0), (sx * 7.6, sy, 4.7), (sx * 7.6, -79.6, 1.1), "canvas", 0, 5, facing=(sx, 0, 0))
for x_ in (-5.3, -2.65, 0, 2.65, 5.3): b.box((x_, sy + .32, 4.5), (.10, .08, 6.2), "steel")           # screen frame, feet and side posts
for z_ in (4.55, 7.6, 10.6): b.box((0, sy + .33, z_), (10.7, .08, .10), "steel")
for sx in (-1, 1):
    for x_ in (5.6, 7.9, 10.2, 12.5): b.box((sx * x_, sy + .06, 0), (.12, .12, 8.7), "steel")
    for z_ in (5.0, 6.8, 8.6): b.box((sx * 8.95, sy + .06, z_), (7.3, .08, .08), "steel")
    b.beam((sx * 12.5, sy + .1, 5.0), (sx * 10.2, sy + .1, 8.6), .05, .05, "steel")
b.quad((-2.4, sy + .4, 0), (2.4, sy + .4, 0), (2.4, sy + .4, 4.6), (-2.4, sy + .4, 4.6), "sheet", 0, 5, facing=(0, 1, 0))
b.box((0, -75.9, 0), (31, 1.6, 0.75), "white", "canvas")                                # rolled pitch covers
b.done(STADIUM)

# ---------------------------------------------------------------------------------------------------
# Pavilion (straight front, faces -Y)
# ---------------------------------------------------------------------------------------------------
b = Mesh("Pavilion")
PX, FY = -0.75, 89.0
TW, HALF = 10.6, 29.0
xl, xr = PX - HALF + TW, PX + HALF - TW                                                  # inner faces of the towers
F = (0, -1, 0)


def rect(x0, x1, y, z0, z1, st, fc=F, u0=0.0, v=(0, 1)):
    b.quad((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1), st, u0, None, v, facing=fc)


def moulding(x0, x1, y, z, h, d, st="terracotta", ends=True):
    rect(x0, x1, y - d, z, z + h, st)
    b.quad((x0, y - d, z + h), (x1, y - d, z + h), (x1, y, z + h), (x0, y, z + h), st, facing=(0, 0, 1))
    b.quad((x0, y - d, z), (x1, y - d, z), (x1, y, z), (x0, y, z), st, facing=(0, 0, -1))
    if ends:
        for x, q in ((x0, -1), (x1, 1)):
            b.quad((x, y - d, z), (x, y, z), (x, y, z + h), (x, y - d, z + h), st, facing=(q, 0, 0))


def sash(cx, y, z, w, h, n=1, rec=0.22):
    """n sash windows side by side with a reveal and a sill."""
    x0, x1 = cx - w / 2, cx + w / 2
    b.quad((x0, y + rec, z), (x1, y + rec, z), (x1, y + rec, z + h), (x0, y + rec, z + h), "sash", 0, 2.0 * n, facing=F)
    for x, q in ((x0, 1), (x1, -1)):
        b.quad((x, y, z), (x, y + rec, z), (x, y + rec, z + h), (x, y, z + h), "terracotta", facing=(q, 0, 0))
    b.quad((x0, y, z + h), (x1, y, z + h), (x1, y + rec, z + h), (x0, y + rec, z + h), "terracotta", facing=(0, 0, -1))
    moulding(x0 - 0.15, x1 + 0.15, y, z - 0.18, 0.18, 0.16)


def wall_with(x0, x1, y, z0, z1, holes, st="brick"):
    """Brick wall split around rectangular openings (x centre, sill, width, height)."""
    xs = sorted({x0, x1, *[h[0] - h[2] / 2 for h in holes], *[h[0] + h[2] / 2 for h in holes]})
    for a, c in zip(xs, xs[1:]):
        m = (a + c) / 2
        hs = sorted((h[1], h[1] + h[3]) for h in holes if abs(h[0] - m) < h[2] / 2)
        z = z0
        for p, q in hs + [(z1, z1)]:
            if p > z + 0.01:
                b.wall((a, y), (c, y), z, p, st, F, u0=a - x0)
            z = q


# members' terrace: white benches, low brick front wall, picket fence is added with the ground fence
FL = 2.3                                                                                 # Long Room floor
n = 9
for kk in range(n):
    r = kk * 0.86
    z = 0.55 + kk * 0.22
    y = 81.0 + r
    x0, x1 = PX - HALF + 0.3, PX + HALF - 0.6
    b.quad((x0, y, z - .22), (x1, y, z - .22), (x1, y, z), (x0, y, z), "concrete_dark", facing=F)
    b.quad((x0, y, z), (x1, y, z), (x1, y + .86, z), (x0, y + .86, z), "concrete", facing=(0, 0, 1))
    xs = [x0, xl - 1, PX - 1.6, PX + 1.6, xr + 1, x1]
    for i, (a, c) in enumerate(((x0, xl - 1.2), (xl + .1, PX - 8.5), (PX - 7.3, PX - 1.7), (PX + 1.7, PX + 7.3), (PX + 8.5, xr - .1), (xr + 1.2, x1))):
        b.quad((a, y + .3, z + .42), (c, y + .3, z + .42), (c, y + .66, z + .44), (a, y + .66, z + .44), "white", facing=(0, 0, 1))
        b.quad((a, y + .3, z + .30), (c, y + .3, z + .30), (c, y + .3, z + .42), (a, y + .3, z + .42), "white", facing=F)
        b.quad((a, y + .7, z + .60), (c, y + .7, z + .60), (c, y + .76, z + .88), (a, y + .76, z + .88), "white", facing=F)
        sid = SEC.setdefault("pav_low", len(SEC))
        x = a + 0.3
        while x < c - 0.2:
            SEATS.append((round(x, 2), round(y + .5, 2), round(z + .44, 2), 0.0, -1.0, sid, kk, i)); x += 0.52
for q in (-1, 1):
    x = PX + q * HALF + (0.3 if q < 0 else -0.6)
    b.quad((x, 81, 0), (x, FY, 0), (x, FY, FL + .1), (x, 81, .55), "brick", facing=(q, 0, 0))
rect(PX - HALF, PX + HALF, 81.0, 0, 0.35, "brick")

# centre block: Long Room, first balcony, stepped upper tier under the veranda
bays = 9
bw_ = (xr - xl) / bays
holes = [(xl + bw_ * (i + .5), FL + (0.0 if i in (2, 4, 6) else 0.75), 1.9 if i in (2, 4, 6) else 2.7, 4.1 if i in (2, 4, 6) else 3.35) for i in range(bays)]
wall_with(xl, xr, FY, FL - 0.3, 7.4, holes)
for h in holes:
    sash(h[0], FY, h[1], h[2], h[3])
for i in range(bays + 1):
    x = xl + bw_ * i
    b.box((x, FY - 0.1, FL - .3), (0.5, 0.3, 5.0), "terracotta", sides="xXy")
moulding(xl, xr, FY, 6.75, 0.35, 0.28, ends=False)
BY1 = FY - 3.6                                                                           # first balcony
b.quad((xl - .2, BY1, 7.35), (xr + .2, BY1, 7.35), (xr + .2, FY + 1.2, 7.35), (xl - .2, FY + 1.2, 7.35), "white", facing=(0, 0, -1))
b.quad((xl - .2, BY1, 7.7), (xr + .2, BY1, 7.7), (xr + .2, FY + 1.2, 7.7), (xl - .2, FY + 1.2, 7.7), "concrete", facing=(0, 0, 1))
rect(xl - .2, xr + .2, BY1, 7.3, 7.75, "white")
for i in range(bays + 1):
    x = xl + bw_ * i
    b.tube((x, BY1 + .35, 1.4), (x, BY1 + .35, 7.35), 0.09, "white", n=6)
    b.beam((x, BY1 + .4, 6.6), (x, BY1 + 1.5, 7.3), 0.08, 0.1, "white")


def bench_rows(tag, x0, x1, y0, z0, n, d, h, gaps):
    for kk in range(n):
        y, z = y0 + kk * d, z0 + kk * h
        b.quad((x0, y, z - h), (x1, y, z - h), (x1, y, z), (x0, y, z), "concrete_dark", facing=F)
        b.quad((x0, y, z), (x1, y, z), (x1, y + d, z), (x0, y + d, z), "concrete_dark", facing=(0, 0, 1))
        sid = SEC.setdefault(tag, len(SEC))
        for i in range(gaps):
            a, c = x0 + (x1 - x0) * i / gaps + .55, x0 + (x1 - x0) * (i + 1) / gaps - .55
            b.quad((a, y + .28, z + .42), (c, y + .28, z + .42), (c, y + .62, z + .44), (a, y + .62, z + .44), "white", facing=(0, 0, 1))
            b.quad((a, y + .64, z + .36), (c, y + .64, z + .36), (c, y + .72, z + .86), (a, y + .72, z + .86), "white", facing=F)
            x = a + .3
            while x < c - .2:
                SEATS.append((round(x, 2), round(y + .48, 2), round(z + .44, 2), 0.0, -1.0, sid, kk, i)); x += .54


bench_rows("pav_mid", xl, xr, BY1 + .5, 7.75, 3, 0.85, 0.2, 5)
b.quad((xl - .2, BY1 + .02, 7.7), (xr + .2, BY1 + .02, 7.7), (xr + .2, BY1 + .02, 8.75), (xl - .2, BY1 + .02, 8.75), "iron")
W2 = FY + 1.0                                                                            # wall behind the first balcony
holes = [(xl + bw_ * (i + .5) + q * .95, 8.75, 1.0, 1.75) for i in range(bays) for q in (-1, 0, 1)]
wall_with(xl, xr, W2, 7.7, 10.9, holes, "terracotta")
for h in holes:
    rect(h[0] - .5, h[0] + .5, W2 + .12, h[1], h[1] + h[3], "sash", v=(0.0, 0.6))
BY2 = FY - 1.6                                                                           # upper tier
b.quad((xl - .2, BY2, 10.75), (xr + .2, BY2, 10.75), (xr + .2, W2, 10.75), (xl - .2, W2, 10.75), "white", facing=(0, 0, -1))
rect(xl - .2, xr + .2, BY2, 10.65, 11.15, "white")
for i in range(bays + 1):
    x = xl + bw_ * i
    b.beam((x, W2, 9.7), (x, BY2 + .2, 10.7), 0.14, 0.2, "white")
b.quad((xl - .2, BY2, 11.1), (xr + .2, BY2, 11.1), (xr + .2, BY2, 12.15), (xl - .2, BY2, 12.15), "iron")
bench_rows("pav_up", xl, xr, BY2 + .5, 11.2, 12, 0.82, 0.38, 6)
yb = BY2 + .5 + 12 * .82
zb = 11.2 + 11 * .38
b.quad((xl, yb, zb), (xr, yb, zb), (xr, yb + 4.5, zb), (xl, yb + 4.5, zb), "concrete", facing=(0, 0, 1))
rect(xl, xr, yb + 3.4, zb, zb + 2.9, "glass_box")
VY0, VY1 = BY2 + 5.6, yb + 5.0                                                            # veranda roof
b.quad((xl - .5, VY0, 17.35), (xr + .5, VY0, 17.35), (xr + .5, VY1 - 3.5, 19.5), (xl - .5, VY1 - 3.5, 19.5), "roof_grey", facing=F and (0, -.4, 1))
b.quad((xl - .5, VY1 - 3.5, 19.5), (xr + .5, VY1 - 3.5, 19.5), (xr + .5, VY1 + 1, 18.2), (xl - .5, VY1 + 1, 18.2), "roof_grey", facing=(0, .4, 1))
b.quad((xl - .5, VY0, 17.2), (xr + .5, VY0, 17.2), (xr + .5, VY1, 18.2), (xl - .5, VY1, 18.2), "white", facing=(0, 0, -1))
rect(xl - .5, xr + .5, VY0, 17.1, 17.4, "white")
for i in range(8):
    x = xl + 1.2 + (xr - xl - 2.4) * i / 7
    b.tube((x, VY0 + .5, 13.6), (x, VY0 + .5, 17.2), 0.08, "white", n=6); b.tube((x, yb + .4, zb), (x, yb + .4, 17.9), 0.08, "white", n=6)

# towers
for q in (-1, 1):
    cx = PX + q * (HALF - TW / 2)
    ty, tb = FY - 1.9, FY + 9.5
    x0, x1 = cx - TW / 2, cx + TW / 2
    big, pan = (cx, FL + 1.1, 3.9, 3.0), [(cx + e * 3.75, FL + 1.1, 1.25, 3.0) for e in (-1, 1)]
    wall_with(x0, x1, ty, 0, 7.4, [big] + pan)
    sash(*[big[0], ty, big[1], big[2], big[3]], n=2)
    for h in pan:
        sash(h[0], ty, h[1], h[2], h[3], n=.5)
    side = [(cx + e * 3.75 + g * .42, 8.7, .62, 1.7) for e in (-1, 1) for g in (-1, 1)]
    wall_with(x0, x1, ty, 7.7, 11.3, side + [(cx, 7.9, 3.6, 2.9)])
    for h in side:
        sash(h[0], ty, h[1], h[2], h[3], n=.4)
    # arched balcony window
    rect(cx - 1.8, cx + 1.8, ty + .5, 7.9, 10.8, "terracotta"); b.quad((cx - .75, ty + .45, 7.9), (cx + .75, ty + .45, 7.9), (cx + .75, ty + .45, 10.2), (cx - .75, ty + .45, 10.2), "sash", 0, 1, facing=F)
    for e in (-1, 1):
        b.quad((cx + e * 1.0 - .3, ty + .45, 8.5), (cx + e * 1.0 + .3, ty + .45, 8.5), (cx + e * 1.0 + .3, ty + .45, 9.8), (cx + e * 1.0 - .3, ty + .45, 9.8), "sash", 0, .8, facing=F)
    seg = 12
    for i in range(seg):                                                               # arch: brick spandrels, moulded ring
        a, c = math.pi * i / seg, math.pi * (i + 1) / seg
        P0, P1 = (cx + 1.8 * math.cos(a), 9.0 + 1.8 * math.sin(a)), (cx + 1.8 * math.cos(c), 9.0 + 1.8 * math.sin(c))
        Q0, Q1 = (cx + 2.2 * math.cos(a), 9.0 + 2.2 * math.sin(a)), (cx + 2.2 * math.cos(c), 9.0 + 2.2 * math.sin(c))
        b.quad((P0[0], ty - .01, P0[1]), (P1[0], ty - .01, P1[1]), (P1[0], ty - .01, 10.8), (P0[0], ty - .01, 10.8), "brick", P0[0] - x0, P1[0] - x0, facing=F)
        b.quad((P0[0], ty - .14, P0[1]), (P1[0], ty - .14, P1[1]), (Q1[0], ty - .14, Q1[1]), (Q0[0], ty - .14, Q0[1]), "terracotta", facing=F)
        b.quad((P0[0], ty - .14, P0[1]), (P1[0], ty - .14, P1[1]), (P1[0], ty + .5, P1[1]), (P0[0], ty + .5, P0[1]), "terracotta", facing=(cx - P0[0], 0, 9 - P0[1]))
    b.box((cx, ty - .75, 7.5), (4.4, 1.5, .3), "white", bottom=True)
    b.quad((cx - 2.2, ty - 1.48, 7.8), (cx + 2.2, ty - 1.48, 7.8), (cx + 2.2, ty - 1.48, 8.75), (cx - 2.2, ty - 1.48, 8.75), "iron")
    for e in (-1, 1):
        b.quad((cx + e * 2.2, ty - 1.48, 7.8), (cx + e * 2.2, ty, 7.8), (cx + e * 2.2, ty, 8.75), (cx + e * 2.2, ty - 1.48, 8.75), "iron")
    # attic with round windows
    att = [(cx + g * .95, 12.3, .75, 1.15) for g in (-1, 0, 1)]
    wall_with(x0, x1, ty, 11.6, 14.0, att)
    for h in att:
        sash(h[0], ty, h[1], h[2], h[3], n=.4)
    for e in (-1, 1):
        for rad_, dy, st in ((.72, .10, "terracotta"), (.5, .13, "white"), (.42, .15, "black")):
            for i in range(14):
                a, c = 2 * math.pi * i / 14, 2 * math.pi * (i + 1) / 14
                o_ = Vector((cx + e * 3.3, ty - dy, 12.85))
                b.quad(o_, o_ + Vector((math.cos(a), 0, math.sin(a))) * rad_, o_ + Vector((math.cos(c), 0, math.sin(c))) * rad_, o_, st, 0, .2, facing=F)
        b.beam((cx + e * 3.3, ty - .17, 12.4), (cx + e * 3.3, ty - .17, 13.3), .06, .03, "white"); b.beam((cx + e * 3.3 - .45, ty - .17, 12.85), (cx + e * 3.3 + .45, ty - .17, 12.85), .06, .03, "white")
    for z, h_, d_ in ((7.35, .4, .3), (11.25, .4, .34), (13.95, .35, .4), (0.0, .5, .2)):
        moulding(x0 - .1, x1 + .1, ty, z, h_, d_)
    b.quad((x0 + 2.6, ty - .42, 11.65), (x1 - 2.6, ty - .42, 11.65), (x1 - 2.6, ty - .42, 12.2), (x0 + 2.6, ty - .42, 12.2), "terracotta", facing=F)
    for e in (x0 + .45, cx - 2.75, cx + 2.75, x1 - .45):                                # pilasters
        for z0_, z1_ in ((.5, 7.35), (7.75, 11.25), (11.65, 13.95)):
            b.box((e, ty - .08, z0_), (.6, .2, z1_ - z0_), "terracotta", sides="xXy")
    for xs_, fc in ((x0, -1), (x1, 1)):                                                # flanks and back
        b.wall((xs_, ty), (xs_, tb), 0, 14.3, "brick", (fc, 0, 0))
        for z, h_ in ((7.35, .4), (11.25, .4), (13.95, .35)):
            b.quad((xs_ + fc * .25, ty - .1, z), (xs_ + fc * .25, tb, z), (xs_ + fc * .25, tb, z + h_), (xs_ + fc * .25, ty - .1, z + h_), "terracotta", facing=(fc, 0, 0))
            b.quad((xs_ + fc * .25, ty - .1, z + h_), (xs_ + fc * .25, tb, z + h_), (xs_, tb, z + h_), (xs_, ty - .1, z + h_), "terracotta", facing=(0, 0, 1))
        for yy in (ty + 2.6, ty + 6.2):
            for z, h_ in ((FL + 1.1, 3.0), (8.6, 1.9), (12.2, 1.2)):
                b.quad((xs_ + fc * .03, yy - .7, z), (xs_ + fc * .03, yy + .7, z), (xs_ + fc * .03, yy + .7, z + h_), (xs_ + fc * .03, yy - .7, z + h_), "sash", 0, 1.6, facing=(fc, 0, 0))
    b.wall((x0, tb), (x1, tb), 0, 14.3, "brick", (0, 1, 0))
    b.quad((x0, ty, 14.3), (x1, ty, 14.3), (x1, tb, 14.3), (x0, tb, 14.3), "concrete", facing=(0, 0, 1))
    for xs_, ys_, w_, d_ in ((cx, ty + .15, TW, .3), (cx, tb - .15, TW, .3), (x0 + .15, (ty + tb) / 2, .3, tb - ty - .6), (x1 - .15, (ty + tb) / 2, .3, tb - ty - .6)):
        b.box((xs_, ys_, 14.3), (w_, d_, .95), "terracotta")                          # parapet
    for i in range(5):
        b.box((x0 + .3 + (TW - .6) * i / 4, ty + .15, 15.25), (.5, .5, .2), "terracotta")
    cy, hw = (ty + tb) / 2 - .4, 4.7                                                     # roof pavilion on the tower
    for ex in (-1, 0, 1):
        for ey in (-1, 1):
            b.tube((cx + ex * (hw - .3), cy + ey * (hw - .3), 14.3), (cx + ex * (hw - .3), cy + ey * (hw - .3), 17.5), .1, "white", n=6)
    def frustum(h0, z0_, h1, z1_, st):
        for i, (ax, ay) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            tx_, ty_ = -ay, ax
            A = [(cx + ax * h + tx_ * h * k, cy + ay * h + ty_ * h * k, z) for h, z, k in ((h0, z0_, -1), (h0, z0_, 1), (h1, z1_, 1), (h1, z1_, -1))]
            b.quad(*A, st, 0, 2 * h0, facing=(ax, ay, .5 if h1 < h0 else 0))
    b.quad((cx - 6, cy - 6, 17.2), (cx + 6, cy - 6, 17.2), (cx + 6, cy + 6, 17.2), (cx - 6, cy + 6, 17.2), "white", facing=(0, 0, -1))
    frustum(6.0, 17.2, 6.0, 17.45, "white"); frustum(6.0, 17.45, 3.1, 19.5, "roof_grey")
    frustum(3.1, 19.5, 2.75, 20.75, "white")
    for ax, ay in ((0, -1), (1, 0), (0, 1), (-1, 0)):                                     # pierced panels of the lantern
        h = 2.98
        b.quad((cx + ax * h + -ay * h * -.9, cy + ay * h + ax * h * -.9, 19.65), (cx + ax * h + -ay * h * .9, cy + ay * h + ax * h * .9, 19.65),
               (cx + ax * (h - .2) + -ay * h * .9, cy + ay * (h - .2) + ax * h * .9, 20.6), (cx + ax * (h - .2) + -ay * h * -.9, cy + ay * (h - .2) + ax * h * -.9, 20.6), "steel", facing=(ax, ay, 0))
        b.quad((cx + ax * (h + .06) + -ay * h * -.92, cy + ay * (h + .06) + ax * h * -.92, 19.6), (cx + ax * (h + .06) + -ay * h * .92, cy + ay * (h + .06) + ax * h * .92, 19.6),
               (cx + ax * (h - .14) + -ay * h * .92, cy + ay * (h - .14) + ax * h * .92, 20.65), (cx + ax * (h - .14) + -ay * h * -.92, cy + ay * (h - .14) + ax * h * -.92, 20.65), "iron", 0, 4)
    for ex in (-1, 1):
        for ey in (-1, 1):
            b.box((cx + ex * 2.93, cy + ey * 2.93, 19.5), (.28, .28, 1.24), "white")
    frustum(3.1, 20.75, 3.1, 20.9, "white"); frustum(3.1, 20.9, .55, 22.1, "roof_grey"); b.box((cx, cy, 22.0), (.9, .9, .35), "white")
    b.box((cx, cy, 22.35), (.12, .5, 1.0), "white"); b.tube((cx, cy, 22.3), (cx, cy, 23.9), .06, "white", n=5)      # finial, plain
    b.tube((cx, ty - .6, 11.6), (cx, ty - .6, 23.5), .07, "white", .04, 5)               # flag pole
    for fc in (1, -1):
        b.quad((cx, ty - .6, 22.1), (cx + 1.9, ty - .4, 22.0), (cx + 1.9, ty - .4, 23.1), (cx, ty - .6, 23.3), "green" if q < 0 else "gold", facing=(0, fc, 0))
# building behind
b.box((PX, FY + 15.5, 0), (2 * HALF - 9, 13, 13.6), "brick", "roof_grey", sides="xXY"); rect(PX - HALF + 4.5, PX + HALF - 4.5, FY + 22.05, 3, 13, "flats_red", (0, 1, 0))
b.quad((PX - HALF + 9, FY + 9, 14.2), (PX + HALF - 9, FY + 9, 14.2), (PX + HALF - 9, FY + 21, 15.6), (PX - HALF + 9, FY + 21, 15.6), "roof_grey", facing=(0, -.1, 1))
for x in (PX - 20, PX - 7, PX + 7, PX + 20):
    b.box((x, FY + 17, 13.6), (1.3, 2.4, 4.4), "brick")
# white annexe beside the Warner
ax0, ax1, ay = PX + HALF + .05, 37.4, FY - .4
b.wall((ax0, ay + 2.5), (ax1, ay + 2.5), 0, 6.6, "brick", F)
for i in range(4):
    x = ax0 + (ax1 - ax0) * (i + .5) / 4
    b.quad((x - .7, ay + 2.45, 3.0), (x + .7, ay + 2.45, 3.0), (x + .7, ay + 2.45, 5.9), (x - .7, ay + 2.45, 5.9), "sash", 0, 2, facing=F)
for i in range(5):
    x = ax0 + .25 + (ax1 - ax0 - .5) * i / 4
    b.tube((x, ay, 0), (x, ay, 6.6), .16, "white", n=8)
b.box(((ax0 + ax1) / 2, ay + 1.2, 2.4), (ax1 - ax0, 2.8, .3), "white", bottom=True)
b.quad((ax0, ay - .15, 2.7), (ax1, ay - .15, 2.7), (ax1, ay - .15, 3.7), (ax0, ay - .15, 3.7), "rail")
b.box(((ax0 + ax1) / 2, ay + 6.5, 6.6), (ax1 - ax0, 13.4, 1.3), "white", bottom=True)
b.box(((ax0 + ax1) / 2, ay + 6.5, 7.9), (ax1 - ax0, 13.3, 2.3), "glass_box"); b.box(((ax0 + ax1) / 2, ay + 6.5, 10.2), (ax1 - ax0 + .3, 13.8, .45), "white")
ex0, ex1, ey0, ey1, mxx = ax0 - .3, ax1 + .5, ay - .7, ay + 13.8, (ax0 + ax1) / 2
rd0, rd1 = Vector((mxx, ey0 + 4.6, 13.9)), Vector((mxx, ey1 - 4.6, 13.9))
b.quad((ex0, ey0, 10.6), (ex1, ey0, 10.6), rd0, rd0, "slate", facing=(0, -1, 1)); b.quad((ex0, ey1, 10.6), (ex1, ey1, 10.6), rd1, rd1, "slate", facing=(0, 1, 1))
b.quad((ex0, ey0, 10.6), (ex0, ey1, 10.6), rd1, rd0, "slate", facing=(-1, 0, 1)); b.quad((ex1, ey0, 10.6), (ex1, ey1, 10.6), rd1, rd0, "slate", facing=(1, 0, 1))
b.done(STADIUM)

# ---------------------------------------------------------------------------------------------------
# Fence, boards, rope, screens, floodlights, ground
# ---------------------------------------------------------------------------------------------------
b = Mesh("Fence_Boards_Rope")
ring_s = cuts(0, LEN - 0.01, 6, 5) + [LEN]
sweep(b, ring_s, [(0.35, 0.0), (0.35, 0.98)], "picket")
BOARD_IN, ROPE_IN = 2.2, 5.0
gapc = s_of(1.5, 80.2)
for a, e in zip(ring_s, ring_s[1:]):
    m = (a + e) / 2
    p = at(m, 0)
    if abs(p.x) < 14 and p.y < 0:                                                        # sightscreen gap at the Nursery End
        continue
    sweep(b, [a, e], [(-BOARD_IN, 0.02), (-BOARD_IN + .12, 0.88)], "led"); sweep(b, [a, e], [(-BOARD_IN + .12, .88), (-BOARD_IN + .7, 0.0)], "black")
rope = cuts(0, LEN - .01, 3.5, 4) + [LEN]
sweep(b, rope, [(-ROPE_IN - .16, .01), (-ROPE_IN, .2), (-ROPE_IN + .16, .01)], "canvas", v=(.3, .4))
b.done(STADIUM)
ROPE = [[round(at(s, -ROPE_IN).x, 2), round(at(s, -ROPE_IN).y, 2)] for s in rope[:-1]]

b = Mesh("Screens")
def bigscreen(s, r, z, w, h, aim):
    c = at(s, r, z); d = (Vector(aim) - c); d.z = 0; d.normalize(); t_ = Vector((-d.y, d.x, 0))
    q = [c + t_ * (w / 2) * k + Vector((0, 0, zz)) + d * .42 for k, zz in ((1, 0), (-1, 0), (-1, h), (1, h))]
    q = [q[1], q[0], q[3], q[2]] if (q[1] - q[0]).cross(q[3] - q[0]).dot(d) < 0 else q
    b.face(q, [(0, 0), (1, 0), (1, 1), (0, 1)], 3)
    b.box((c.x, c.y, z - .3), (w + .8, .8, h + .6), "black", "white", rot=math.atan2(t_.y, t_.x), bottom=True)
    for k in (-1, 1):
        p_ = c + t_ * (w * .32) * k - d * .7
        b.box((p_.x, p_.y, 0), (.6, .6, z + h * .7), "white", rot=math.atan2(t_.y, t_.x))
bigscreen(S["grand1"] + 1.2, 9.6, 7.6, 11.5, 6.4, (-10, 40, 0)); bigscreen(S["mound"] - 0.6, 10.4, 7.6, 11.5, 6.4, (10, 40, 0))
b.done(STADIUM)

b = Mesh("Floodlights")
for x, y in ((86.0, -58.0), (-80.5, -86.0), (-73.5, 97.5), (78.0, 92.0)):
    b.tube((x, y, 0), (x, y, 18), .85, "white", .72, 10); b.tube((x, y, 18), (x, y, 34), .62, "white", .5, 10); b.tube((x, y, 34), (x, y, 47), .42, "white", .3, 8)
    d = Vector((-x, -y, 0)).normalized(); t_ = Vector((-d.y, d.x, 0))
    for r_ in range(7):
        n_ = (8, 10, 11, 11, 11, 10, 8)[r_]
        z = 40.6 + r_ * 1.12
        w = n_ * .92
        def P_(u):
            return Vector((x, y, z)) + t_ * u + d * (1.1 - .035 * u * u * .6)
        for i in range(n_):
            u = -w / 2 + .46 + i * .92
            c = P_(u); dd = (d - Vector((0, 0, .45))).normalized(); up = t_.cross(dd).normalized(); up = up if up.z > 0 else -up
            a = [c - t_ * .33 - up * .26, c + t_ * .33 - up * .26, c + t_ * .33 + up * .26, c - t_ * .33 + up * .26]
            b.quad(*[p + dd * .16 for p in a], "lamp", 0, .3, facing=dd); b.quad(*[p - dd * .1 for p in a], "black", 0, .3, facing=-dd)
            b.quad(a[3] + dd * .16, a[2] + dd * .16, a[2] - dd * .1, a[3] - dd * .1, "black", 0, .3, facing=up)
        for i in range(4):
            b.beam(P_(-w / 2 + w * i / 4) - d * .25 - Vector((0, 0, .3)), P_(-w / 2 + w * (i + 1) / 4) - d * .25 - Vector((0, 0, .3)), .12, .12, "steel")
    for u in (-3.2, 0, 3.2):
        b.beam(Vector((x, y, 39.9)) + t_ * u + d * .7, Vector((x, y, 47.9)) + t_ * u + d * .7, .14, .14, "steel")
b.done(STADIUM)

b = Mesh("Ground")
G = META["ground_span"]
uvg = lambda p: ((p[0] + G / 2) / G, (p[1] + G / 2) / G)
gs = [LINE[i] for i in range(0, N, 12)]
c0 = (0.0, 0.0, 0.0)
for i in range(len(gs)):
    a, e = gs[i], gs[(i + 1) % len(gs)]
    a, e = (a[0] * 1.01, a[1] * 1.01, 0), (e[0] * 1.01, e[1] * 1.01, 0)
    b.face([c0, e, a], [uvg(c0), uvg(e), uvg(a)], 2)
b.done(STADIUM)
b = Mesh("Ground_Outside")
for x0, x1, y0, y1 in ((-95, 110, -120, 135),):
    b.quad((x0, y0, -.03), (x1, y0, -.03), (x1, y1, -.03), (x0, y1, -.03), "asphalt", 0, 32, facing=(0, 0, 1))
xs = [-700, -300, -95, 110, 300, 700]; ys = [-700, -300, -120, 135, 300, 700]
for i in range(5):
    for j in range(5):
        park = (i, j) in ((4, 0), (4, 1), (0, 4), (3, 0))
        if not park:
            b.quad((xs[i], ys[j], -.05), (xs[i + 1], ys[j], -.05), (xs[i + 1], ys[j + 1], -.05), (xs[i], ys[j + 1], -.05), "asphalt", 0, 60, facing=(0, 0, 1)); continue
        q = [(xs[i], ys[j], -.05), (xs[i + 1], ys[j], -.05), (xs[i + 1], ys[j + 1], -.05), (xs[i], ys[j + 1], -.05)]
        b.face(q, [(.02 + .1 * (k in (1, 2)), .02 + .1 * (k in (2, 3))) for k in range(4)], 2)
q = [(-26, -204, 0.0), (70, -204, 0.0), (70, -126, 0.0), (-26, -126, 0.0)]                 # Nursery Ground
b.face(q, [(.02, .02), (.46, .02), (.46, .38), (.02, .38)], 2)
for x0, x1, y0, y1 in ((-108, -96, -260, 260), (-96, 110, 140, 152), (-40, 84, -240, -228)):       # roads
    b.quad((x0, y0, -.02), (x1, y0, -.02), (x1, y1, -.02), (x0, y1, -.02), "asphalt", 0, 60, facing=(0, 0, 1))
b.done(AROUND)

# ---------------------------------------------------------------------------------------------------
# Buildings and trees
# ---------------------------------------------------------------------------------------------------
data = json.load(open(os.path.join(HERE, "stadium_surroundings.json")))
b = Mesh("Buildings")
special = {(-71, 162): ("flats_bw", 40.6), (-138, -115): ("flats_brown", 34.8), (-138, -61): ("flats_brown", 34.8), (-164, 13): ("flats_glass", 27.9), (-154, 68): ("flats_red", 24.0),
           (-139, 75): ("flats_brown", 11.6), (-73, 122): ("house", 9.6), (-64, -183): ("house", 9.6), (-141, 141): ("flats_red", 19.2), (-2, 219): ("flats_red", 22), (-81, -133): ("house", 9.6)}
boxes, GARDEN = [], []
for d in data["buildings"]:
    key = (d["x"], d["y"])
    if d["kind"] == "roof" or math.hypot(d["x"], d["y"]) < 85:
        continue
    if -30 < d["x"] < 100 and -128 < d["y"] < 113 and d["w"] * d["d"] < 900 and key not in special:
        if d["x"] < 92 and d["y"] > -122 and d["y"] < 112:
            continue
    lv = d["levels"] or (5 if d["kind"] in ("apartments", "hospital", "hotel") else 3 if d["kind"] in ("church", "yes", "industrial", "office") else 2)
    st, h = special.get(key, ("flats_red" if lv > 3 and (d["x"] * 7 + d["y"]) % 3 else "flats_brown" if lv > 3 else "house", lv * 3.1 + .6))
    th = math.radians(d["rot"])
    if lv <= 4:
        ca, sa = math.cos(th), math.sin(th); hx, hy = d["w"] / 2 + 3, d["d"] / 2 + 9
        b.face([(d["x"] + x * ca - y * sa, d["y"] + x * sa + y * ca, .01) for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))], [(.02, .02), (.08, .02), (.08, .08), (.02, .08)], 2)
        for q in (-1, 1):
            for x in np.arange(-hx + 5, hx, 13):
                x_, y_ = x + random.uniform(-3, 3), q * (hy - 2)
                GARDEN.append((d["x"] + x_ * ca - y_ * sa, d["y"] + x_ * sa + y_ * ca))
    b.box((d["x"], d["y"], 0), (d["w"], d["d"], h), st, "asphalt" if lv > 3 else "slate", rot=th)
    boxes.append((d["x"], d["y"], max(d["w"], d["d"]) / 2 + 2))
    if st == "house" and lv <= 3 and d["w"] > 5:                                          # pitched roof
        w, dd = (d["w"], d["d"]); ca, sa = math.cos(th), math.sin(th); rh = min(w, dd) * .3
        Q = lambda x, y, z: (d["x"] + x * ca - y * sa, d["y"] + x * sa + y * ca, h + z)
        if w >= dd:
            for s_ in (-1, 1):
                b.quad(Q(-w / 2 - .3, s_ * (dd / 2 + .3), 0), Q(w / 2 + .3, s_ * (dd / 2 + .3), 0), Q(w / 2 - rh, 0, rh), Q(-w / 2 + rh, 0, rh), "slate", facing=(0, 0, 1))
                b.quad(Q(s_ * (w / 2 + .3), -dd / 2 - .3, 0), Q(s_ * (w / 2 + .3), dd / 2 + .3, 0), Q(s_ * (w / 2 - rh), 0, rh), Q(s_ * (w / 2 - rh), 0, rh), "slate", facing=(0, 0, 1))
        else:
            for s_ in (-1, 1):
                b.quad(Q(s_ * (w / 2 + .3), -dd / 2 - .3, 0), Q(s_ * (w / 2 + .3), dd / 2 + .3, 0), Q(0, dd / 2 - rh, rh), Q(0, -dd / 2 + rh, rh), "slate", facing=(0, 0, 1))
                b.quad(Q(-w / 2 - .3, s_ * (dd / 2 + .3), 0), Q(w / 2 + .3, s_ * (dd / 2 + .3), 0), Q(0, s_ * (dd / 2 - rh), rh), Q(0, s_ * (dd / 2 - rh), rh), "slate", facing=(0, 0, 1))
for i in range(120):                                                                   # further away: plain blocks to the horizon
    a, r_ = random.uniform(0, 2 * math.pi), random.uniform(430, 690)
    lv = random.choice((3, 3, 4, 4, 5, 6, 8, 14 if i % 9 == 0 else 5))
    b.box((r_ * math.cos(a), r_ * math.sin(a), 0), (random.uniform(25, 60), random.uniform(12, 20), lv * 3.1), random.choice(("flats_red", "flats_red", "house", "flats_brown", "flats_glass")), "asphalt", rot=random.uniform(0, 3.1))
for _ in range(150):
    a, r_, hx, hy, th = random.uniform(0, 6.28), random.uniform(170, 430), random.uniform(10, 26), random.uniform(6, 16), random.choice((.15, 1.72)) + random.uniform(-.1, .1)
    x0, y0, ca, sa = r_ * math.cos(a), r_ * math.sin(a), math.cos(th), math.sin(th)
    if not (-60 < x0 < 104 and y0 < 0 or abs(x0 + 102) < 26):
        b.face([(x0 + x * ca - y * sa, y0 + x * sa + y * ca, .012) for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))], [(.02, .02), (.08, .02), (.08, .08), (.02, .08)], 2)
n_t = 9                                                                                # Nursery pavilion: white tent
for i in range(n_t * 6):
    x0, x1 = -21 + 80 * i / (n_t * 6), -21 + 80 * (i + 1) / (n_t * 6)
    pk = lambda x: 5.2 + 3.2 * abs(math.cos((x + 21) / 80 * n_t * math.pi)) ** 3
    for y0, y1, f0_, f1_ in ((-201, -213, 0, 1), (-225, -213, 0, 1)):
        b.quad((x0, y0, 4.2), (x1, y0, 4.2), (x1, y1, pk(x1)), (x0, y1, pk(x0)), "canvas", facing=(0, 0, 1), smooth=True)
b.quad((-21, -201.3, 0), (59, -201.3, 0), (59, -201.3, 4.2), (-21, -201.3, 4.2), "glass_box", facing=(0, 1, 0))
b.done(AROUND)

b = Mesh("Trees")
trees = [(x, y) for x, y in data["trees"]]
for x0, x1, y0, y1, n_ in ((94, 112, -52, 54, 22), (84, 104, 88, 122, 8), (-38, 82, -238, -226, 24), (-112, -98, -120, 110, 16), (-60, 80, 128, 142, 10), (46, 92, 112, 130, 6), (80, 110, -122, -72, 9),
                          (-70, -34, -128, -119, 4), (110, 230, -140, 120, 26), (-260, 260, 160, 300, 34), (-330, -110, -300, 60, 22), (60, 260, -330, -140, 26), (-90, 80, -330, -245, 26)):
    trees += [(random.uniform(x0, x1), random.uniform(y0, y1)) for _ in range(n_)]
trees += [g for g in GARDEN if random.random() < .55]
for _ in range(230):                                                                  # street trees and small greens
    a, r_ = random.uniform(0, 2 * math.pi), random.uniform(165, 430)
    trees.append((r_ * math.cos(a), r_ * math.sin(a)))
tn, crown_n = 0, []
for x, y in trees:
    if any(math.hypot(x - bx, y - by) < br for bx, by, br in boxes) or (abs(x) < 80 and abs(y) < 84) or (-30 < x < 72 and -208 < y < -122) or (-93 < x < 93 and -118 < y < 104):
        continue
    dist = math.hypot(x, y)
    if dist > 460:
        continue
    tn += 1
    h = random.uniform(11, 19) if dist < 300 else random.uniform(9, 14)
    if 90 < x < 113 and abs(y) < 60:
        h = random.uniform(15, 20)
    R_, zc = h * random.uniform(.30, .37), h * .64
    b.tube((x, y, 0), (x, y, h * .55), .38, "bark", .2, 5)
    m = 30 if dist < 170 else 12
    for i in range(m):                                                                 # leaf cards on an ellipsoid
        u, a = 1 - 1.75 * (i + .5) / m, i * 2.39996 + random.random() * .5
        q = math.sqrt(max(0, 1 - u * u))
        nr = Vector((q * math.cos(a), q * math.sin(a), u))
        rr_ = random.uniform(.55, .95)
        c = Vector((x, y, zc)) + Vector((nr.x * R_ * rr_, nr.y * R_ * rr_, nr.z * h * .34 * rr_))
        look = (nr + Vector((random.uniform(-.5, .5), random.uniform(-.5, .5), random.uniform(-.3, .5)))).normalized()
        t1 = look.cross(Vector((0, 0, 1))); t1 = t1.normalized() if t1.length > .05 else Vector((1, 0, 0)); t2 = t1.cross(look)
        ro = random.uniform(0, 6.28); e1, e2 = t1 * math.cos(ro) + t2 * math.sin(ro), t2 * math.cos(ro) - t1 * math.sin(ro)
        k_ = R_ * random.uniform(.50, .68) * (1.0 if m > 20 else 1.35)
        cc = CUT["leaf%d" % (i % 2)]
        b.face([c - e1 * k_ - e2 * k_, c + e1 * k_ - e2 * k_, c + e1 * k_ + e2 * k_, c - e1 * k_ + e2 * k_], [(cc["u0"], cc["v0"]), (cc["u1"], cc["v0"]), (cc["u1"], cc["v1"]), (cc["u0"], cc["v1"])], 1)
        crown_n.append((len(b.f) - 1, nr))
ob = b.done(AROUND, weld=False)
me = ob.data                                                                           # crown shading: normals from the crown centre
if len(me.polygons) == len(b.f):
    nn = [Vector(l.vector) for l in me.corner_normals] if hasattr(me, "corner_normals") else None
    nn = [n_ for n_ in (nn or [])]
    for fi, nr in crown_n:
        for li in me.polygons[fi].loop_indices:
            nn[li] = Vector((nr.x, nr.y, max(nr.z, -.2) + .45)).normalized()
    me.normals_split_custom_set(nn)
print("TREES", tn)

for name, loc in (("ORIENT_FORWARD_PlusY", (0, 100, 0)), ("ORIENT_UP_PlusZ", (0, 0, 100)), ("ORIENT_RIGHT_PlusX", (100, 0, 0))):
    e = bpy.data.objects.new(name, None); e.location = loc; STADIUM.objects.link(e)
pitch_v2.build_pitch(STADIUM)
for nm_, y_ in (("North", 10.06), ("South", -10.06)): pitch_v2.build_wicket(nm_, y_, STADIUM)
SEATS[:] = [q for q in SEATS if not (abs(q[0]) < 8.3 and -86 < q[1] < -76)]               # under the white sheeting
import stadium_bays; SEATS[:] = [list(q) for q in SEATS]
PIECES = stadium_bays.run(STRIP_NAMES, s_of, LEN, SEATS, {v: k for k, v in SEC.items()})
SEATS[:] = [q[:8] + [q[8] if len(q) > 8 else ""] for q in SEATS]
json.dump(dict(sections={v: k for k, v in SEC.items()}, columns=["x", "y", "z", "faceX", "faceY", "section", "row", "block", "bay"], seats=SEATS, aisles=AISLES, rope=ROPE),
          open(os.path.join(TEX, "seats.json"), "w"))
total = 0
for ob in bpy.data.objects:
    if ob.type == "MESH":
        n = sum(len(p.vertices) - 2 for p in ob.data.polygons); total += n
        print("TRIS %-22s %7d" % (ob.name, n))
print("TRIS TOTAL", total, "SEATS", len(SEATS))
stadium_bays.report(PIECES)
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
if OUT_FBX:
    bpy.ops.export_scene.fbx(filepath=OUT_FBX, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
                             object_types={"MESH", "EMPTY"}, mesh_smooth_type="FACE", bake_space_transform=True, path_mode="STRIP")
print("STADIUM OK")
