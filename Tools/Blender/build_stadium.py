"""
Builds a Lord's-inspired cricket ground (original geometry, no third-party assets) and exports it to FBX.

Run (headless):
  blender --background --factory-startup --python build_stadium.py -- <output.fbx> [<output.blend>]

Coordinate system (Blender): X = across the pitch, Y = along the pitch (+Y = striker's / Pavilion end),
Z = up, origin = middle of the pitch at ground level. Units: metres.

Layout
- Outfield boundary: ellipse 63 m (across) x 68 m (along)
- Pavilion End (+Y): Victorian red-brick pavilion with terracotta bands, two corner towers with
  pyramid roofs, three tiers of members' balconies, flanked by low stands
- Nursery End (-Y): white media-centre pod raised on concrete legs above a low stand
- Sides: a long cantilever-roof grand stand (+X) and a mound stand with white tented canopies (-X)
- White sightscreens at both ends, LED advertising boards, boundary rope, slim floodlight masts,
  a scoreboard screen, plane trees and a distant skyline
Every material is a named slot; Unity assigns its own URP materials by name.
Faces are oriented toward the field (what the cameras see). UVs are in metres unless set explicitly.
"""
import bpy
import bmesh
import math
import random
import sys
from mathutils import Vector

random.seed(7)

argv = sys.argv
argv = argv[argv.index("--") + 1:] if "--" in argv else []
OUT_FBX = argv[0] if argv else "stadium.fbx"
OUT_BLEND = argv[1] if len(argv) > 1 else None

BX, BY = 63.0, 68.0           # boundary ellipse semi-axes
STAND_OFFSET = 9.0            # boundary -> front wall of the stands
FIELD_EYE = Vector((0.0, 0.0, 6.0))
UP = Vector((0, 0, 1))

# ---------------------------------------------------------------------------------------------------
# Scene / materials
# ---------------------------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

PALETTE = {
    "Concrete": (0.62, 0.61, 0.58), "ConcreteDark": (0.36, 0.36, 0.35), "Crowd": (0.7, 0.6, 0.5),
    "RoofWhite": (0.92, 0.93, 0.94), "RoofUnder": (0.55, 0.57, 0.6),
    "Canvas": (0.97, 0.97, 0.96), "Steel": (0.8, 0.82, 0.85), "Brick": (0.55, 0.22, 0.15),
    "Terracotta": (0.85, 0.72, 0.55), "Lead": (0.30, 0.34, 0.36), "Glass": (0.10, 0.14, 0.18),
    "Railing": (0.95, 0.95, 0.95), "MediaShell": (0.93, 0.94, 0.95), "Sightscreen": (0.97, 0.97, 0.97),
    "AdBoard": (0.1, 0.2, 0.5), "Rope": (0.1, 0.12, 0.35), "Screen": (0.05, 0.05, 0.06),
    "LightPanel": (1.0, 1.0, 0.95), "Foliage": (0.18, 0.32, 0.12), "Bark": (0.30, 0.25, 0.20),
    "CityA": (0.62, 0.60, 0.56), "CityB": (0.45, 0.50, 0.55), "Flag": (0.75, 0.1, 0.1), "Clock": (0.95, 0.9, 0.75),
    "Path": (0.55, 0.52, 0.47),
}
MATS = {}
for name, col in PALETTE.items():
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*col, 1.0)
    MATS[name] = m


def new_object(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob


def box_uv(pts):
    """Project onto the dominant plane of the face normal, 1 UV = 1 m."""
    a, b, c = pts[0], pts[1], pts[2]
    n = (b - a).cross(c - a)
    ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
    out = []
    for p in pts:
        if az >= ax and az >= ay:
            out.append((p.x, p.y))
        elif ax >= ay:
            out.append((p.y, p.z))
        else:
            out.append((p.x, p.z))
    return out


class Builder:
    """Accumulates faces with per-face material and UVs into one bmesh."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []

    def mat_index(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def face(self, pts, mat, uvs=None, toward=None, direction=None):
        pts = [Vector(p) for p in pts]
        if toward is not None or direction is not None:
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            if n.length < 1e-9 and len(pts) > 3:
                n = (pts[2] - pts[0]).cross(pts[3] - pts[0])
            centre = sum(pts, Vector()) / len(pts)
            want = Vector(direction) if direction is not None else (Vector(toward) - centre)
            if n.dot(want) < 0:
                pts = list(reversed(pts))
                if uvs is not None:
                    uvs = list(reversed(uvs))
        if uvs is None:
            uvs = box_uv(pts)
        verts = [self.bm.verts.new(p) for p in pts]
        try:
            f = self.bm.faces.new(verts)
        except ValueError:
            return None
        f.material_index = self.mat_index(mat)
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv].uv = uv
        return f

    def box(self, center, size, mat, top_mat=None, bottom=False, rot_z=0.0):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        c, s = math.cos(rot_z), math.sin(rot_z)

        def P(x, y, z):
            return (cx + x * c - y * s, cy + x * s + y * c, cz + z)

        v = [P(-sx, -sy, -sz), P(sx, -sy, -sz), P(sx, sy, -sz), P(-sx, sy, -sz),
             P(-sx, -sy, sz), P(sx, -sy, sz), P(sx, sy, sz), P(-sx, sy, sz)]
        self.face([v[0], v[1], v[5], v[4]], mat)
        self.face([v[1], v[2], v[6], v[5]], mat)
        self.face([v[2], v[3], v[7], v[6]], mat)
        self.face([v[3], v[0], v[4], v[7]], mat)
        self.face([v[4], v[5], v[6], v[7]], top_mat or mat)
        if bottom:
            self.face([v[3], v[2], v[1], v[0]], mat)

    def done(self):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=0.0005)
        self.bm.normal_update()
        return new_object(self.name, self.bm, self.mats)


def ellipse(t, ox=0.0):
    """Point and outward normal on the boundary ellipse grown by ox metres."""
    x, y = BX * math.cos(t), BY * math.sin(t)
    nx, ny = math.cos(t) / BX, math.sin(t) / BY
    l = math.hypot(nx, ny)
    nx, ny = nx / l, ny / l
    return Vector((x + nx * ox, y + ny * ox, 0.0)), Vector((nx, ny, 0.0))


def rad(deg):
    return math.radians(deg)


# ---------------------------------------------------------------------------------------------------
# Stands: a ring of profiles around the ground. t = 90 deg -> +Y (Pavilion End), 270 -> -Y (Nursery End)
# ---------------------------------------------------------------------------------------------------
# Profile points (r outward from the front wall, z height) with the material of the segment ENDING there.
LOWER = [((0.0, 0.0), None), ((0.0, 1.4), "Concrete"), ((1.2, 1.4), "Concrete"), ((14.0, 7.2), "Crowd"),
         ((15.8, 7.2), "ConcreteDark")]
UPPER = [((15.8, 10.2), "Concrete"), ((16.6, 10.2), "Concrete"), ((28.0, 17.8), "Crowd"), ((28.6, 19.0), "Concrete"),
         ((28.6, 0.0), "Concrete")]
LOW_BACK = [((15.8, 8.4), "Concrete"), ((16.4, 8.4), "Concrete"), ((16.4, 0.0), "Concrete")]


def stand_section(b, t0, t1, roof="cantilever", upper=True, seg_len=2.5, roof_h=24.0):
    approx = int(max(2, (t1 - t0) * (BX + BY) * 0.5 / seg_len))
    prof = LOWER + (UPPER if upper else LOW_BACK)
    rb = 29.5 if upper else 17.0     # roof back edge (r)
    rf = 9.0 if upper else 3.0       # roof front edge (r)
    arc = 0.0
    prev = None
    for i in range(approx + 1):
        t = t0 + (t1 - t0) * i / approx
        base, n = ellipse(t, STAND_OFFSET)
        if prev is not None:
            arc_prev = arc
            arc += (base - prev[0]).length
            pb, pn = prev
            slope = 0.0
            for k in range(1, len(prof)):
                (r0, z0), _ = prof[k - 1]
                (r1, z1), mat = prof[k]
                if mat is None:
                    continue
                seglen = math.hypot(r1 - r0, z1 - z0)
                a0 = pb + pn * r0 + Vector((0, 0, z0))
                a1 = pb + pn * r1 + Vector((0, 0, z1))
                b0 = base + n * r0 + Vector((0, 0, z0))
                b1 = base + n * r1 + Vector((0, 0, z1))
                if mat == "Crowd":
                    # rows run along the ring: u = arc metres, v = metres up the slope
                    uvs = [(arc_prev, slope), (arc, slope), (arc, slope + seglen), (arc_prev, slope + seglen)]
                    b.face([a0, b0, b1, a1], mat, uvs, toward=FIELD_EYE)
                    slope += seglen
                else:
                    b.face([a0, b0, b1, a1], mat, toward=FIELD_EYE)
            # side walls at the ends of a section are skipped (sections butt into each other)
            if roof in ("cantilever", "tent"):
                hb, hf = roof_h, roof_h - 2.0
                if roof == "tent":
                    ph = lambda s: 3.4 * abs(math.sin(math.pi * s / 14.0))
                    hp0, hp1 = hf + ph(arc_prev), hf + ph(arc)
                else:
                    hp0 = hp1 = hf
                r0p = pb + pn * rb + Vector((0, 0, hb))
                r1p = base + n * rb + Vector((0, 0, hb))
                f0 = pb + pn * rf + Vector((0, 0, hp0))
                f1 = base + n * rf + Vector((0, 0, hp1))
                b.face([r0p, f0, f1, r1p], "Canvas" if roof == "tent" else "RoofWhite", direction=UP)
                b.face([r0p - Vector((0, 0, 0.15)), f0 - Vector((0, 0, 0.15)), f1 - Vector((0, 0, 0.15)), r1p - Vector((0, 0, 0.15))],
                       "RoofUnder", direction=-UP)
                b.face([f0, f0 - Vector((0, 0, 0.8)), f1 - Vector((0, 0, 0.8)), f1], "Steel", toward=FIELD_EYE)
        prev = (base, n)
    if roof in ("cantilever", "tent"):
        steps = max(1, int((t1 - t0) * (BX + BY) * 0.5 / 18.0))
        for i in range(steps + 1):
            t = t0 + (t1 - t0) * i / steps
            base, n = ellipse(t, STAND_OFFSET)
            c = base + n * (rb - 0.4)
            b.box((c.x, c.y, roof_h / 2), (0.6, 0.6, roof_h), "Steel")
            if roof == "tent":
                m = base + n * ((rb + rf) / 2)
                b.box((m.x, m.y, roof_h + 2.5), (0.25, 0.25, 6.5), "Steel")


stands = Builder("Stands")
stand_section(stands, rad(-48), rad(48), roof="cantilever", roof_h=24.0)        # Grand Stand (+X)
stand_section(stands, rad(132), rad(228), roof="tent", roof_h=22.0)             # Mound / Tavern (-X)
stand_section(stands, rad(48), rad(71), roof="cantilever", upper=False, roof_h=13.0)
stand_section(stands, rad(109), rad(132), roof="cantilever", upper=False, roof_h=13.0)
stand_section(stands, rad(228), rad(256), roof="cantilever", roof_h=22.0)
stand_section(stands, rad(284), rad(312), roof="cantilever", roof_h=22.0)
stand_section(stands, rad(256), rad(284), roof="none", upper=False)
stands.done()

# ---------------------------------------------------------------------------------------------------
# Pavilion (+Y)
# ---------------------------------------------------------------------------------------------------
pav = Builder("Pavilion")
FRONT = BY + STAND_OFFSET + 2.0     # front of the terraces
FACADE = FRONT + 10.0               # brick facade line
W, D, H = 72.0, 22.0, 17.0
pav.box((0, FACADE + D / 2, H / 2), (W, D, H), "Brick", top_mat="Lead")
for z in (5.6, 11.2, H - 0.4):
    pav.box((0, FACADE - 0.2, z), (W + 0.4, 0.6, 0.55), "Terracotta")
# Tall arched windows on the two upper floors
for floor_z in (8.2, 13.8):
    for i in range(-14, 15):
        x = i * 2.4
        if abs(x) > W / 2 - 10:
            continue
        pav.box((x, FACADE - 0.1, floor_z), (1.2, 0.3, 2.6), "Glass")
        pav.box((x, FACADE - 0.22, floor_z + 1.5), (1.6, 0.35, 0.4), "Terracotta")
# Three tiers of members' seating in front of the facade
decks = ((0.0, 10.0, 6), (5.6, 6.0, 4), (11.2, 3.6, 3))
for z0, depth, steps in decks:
    y_front = FACADE - depth
    for s in range(steps):
        top = z0 + 0.5 * (s + 1)
        y0 = y_front + depth * s / steps
        y1 = y_front + depth * (s + 1) / steps
        pav.box((0, (y0 + y1) / 2, (z0 + top) / 2 if z0 > 0 else top / 2), (W - 20, y1 - y0, top - z0 if z0 > 0 else top),
                "Concrete", top_mat="Crowd")
    pav.box((0, y_front - 0.3, z0 + 0.12), (W - 18, 0.6, 0.24), "Concrete")
    pav.box((0, y_front - 0.55, z0 + 0.7), (W - 18, 0.06, 1.0), "Railing")
    if z0 > 0:
        pav.box((0, y_front + depth / 2, z0 - 0.15), (W - 18, depth, 0.3), "Concrete")
# Corner towers with pyramid roofs
for sx in (-1, 1):
    tx, ty = sx * (W / 2 - 4.5), FACADE + 4.0
    pav.box((tx, ty, 12.5), (9.0, 9.0, 25.0), "Brick")
    for z in (6.0, 12.0, 18.0, 24.7):
        pav.box((tx, ty, z), (9.5, 9.5, 0.5), "Terracotta")
    for z in (9.0, 15.0, 21.0):
        pav.box((tx, ty - 4.55, z), (1.6, 0.2, 2.8), "Glass")
        pav.box((tx - sx * 4.55, ty, z), (0.2, 1.6, 2.8), "Glass")
    apex = Vector((tx, ty, 32.5))
    corners = [Vector((tx - 4.8, ty - 4.8, 25.0)), Vector((tx + 4.8, ty - 4.8, 25.0)),
               Vector((tx + 4.8, ty + 4.8, 25.0)), Vector((tx - 4.8, ty + 4.8, 25.0))]
    for i in range(4):
        c0, c1 = corners[i], corners[(i + 1) % 4]
        mid = (c0 + c1) / 2
        pav.face([c0, c1, apex], "Lead", direction=(mid - Vector((tx, ty, 25.0))) + UP * 2)
    pav.box((tx, ty, 33.8), (0.15, 0.15, 2.6), "Steel")
# Clock and flag
pav.box((0, FACADE - 0.3, 15.0), (2.4, 0.3, 2.4), "Clock")
pav.box((0, FACADE + 12, H + 7), (0.18, 0.18, 12.0), "Steel")
pav.box((1.3, FACADE + 12, H + 11.6), (2.4, 0.05, 1.5), "Flag")
# Pitched lead roof
r0, r1 = FACADE, FACADE + D
pav.face([(-W / 2, r0, H), (W / 2, r0, H), (W / 2, (r0 + r1) / 2, H + 5), (-W / 2, (r0 + r1) / 2, H + 5)], "Lead", direction=(0, -1, 1))
pav.face([(-W / 2, (r0 + r1) / 2, H + 5), (W / 2, (r0 + r1) / 2, H + 5), (W / 2, r1, H), (-W / 2, r1, H)], "Lead", direction=(0, 1, 1))
pav.done()

# ---------------------------------------------------------------------------------------------------
# Media centre (-Y): a raised semi-monocoque pod
# ---------------------------------------------------------------------------------------------------
MY = -(BY + STAND_OFFSET + 13.0)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=24, radius=1.0, location=(0, MY, 21.0))
pod = bpy.context.active_object
pod.name = "MediaCentre"
pod.scale = (24.0, 9.0, 6.5)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
pod.data.materials.append(MATS["MediaShell"])
pod.data.materials.append(MATS["Glass"])
for poly in pod.data.polygons:
    c = poly.center
    if poly.normal.y > 0.3 and abs(c.z) < 2.0:
        poly.material_index = 1
for poly in pod.data.polygons:
    poly.use_smooth = True
legs = Builder("MediaCentreLegs")
for sx in (-1, 1):
    legs.box((sx * 13.0, MY - 1.0, 8.0), (4.5, 6.0, 16.0), "Concrete")
legs.box((0, MY - 3.0, 14.7), (30.0, 4.0, 0.6), "Concrete")
legs.done()

# ---------------------------------------------------------------------------------------------------
# Sightscreens, boundary rope, advertising boards, path
# ---------------------------------------------------------------------------------------------------
fx = Builder("Furniture")
for sgn in (-1, 1):
    y = sgn * (BY + 3.6)
    fx.box((0, y, 4.6), (28.0, 0.5, 9.2), "Sightscreen")
    for x in range(-12, 13, 4):
        fx.box((x, y + sgn * 0.6, 4.6), (0.25, 0.25, 9.2), "Steel")

N = 360
for i in range(N):
    t0, t1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
    a, na = ellipse(t0, 0.0)
    b_, nb = ellipse(t1, 0.0)
    h = 0.07
    fx.face([a - na * 0.04, b_ - nb * 0.04, b_ - nb * 0.04 + Vector((0, 0, h)), a - na * 0.04 + Vector((0, 0, h))], "Rope", toward=FIELD_EYE)
    fx.face([a - na * 0.04 + Vector((0, 0, h)), b_ - nb * 0.04 + Vector((0, 0, h)), b_ + nb * 0.04 + Vector((0, 0, h)),
             a + na * 0.04 + Vector((0, 0, h))], "Rope", direction=UP)

arc = 0.0
prev = None
for i in range(N + 1):
    t = 2 * math.pi * i / N
    p, n = ellipse(t, 3.5)
    if prev is not None:
        pp, pn = prev
        seg = (p - pp).length
        if not (abs((p.x + pp.x) / 2) < 16.0):
            a0, a1 = pp + Vector((0, 0, 0.02)), p + Vector((0, 0, 0.02))
            c0, c1 = pp + pn * 0.35 + Vector((0, 0, 0.95)), p + n * 0.35 + Vector((0, 0, 0.95))
            fx.face([a0, a1, c1, c0], "AdBoard", [(arc / 8.0, 0), ((arc + seg) / 8.0, 0), ((arc + seg) / 8.0, 1), (arc / 8.0, 1)],
                    toward=FIELD_EYE)
            fx.face([c0, c1, a1 + n * 0.6, a0 + pn * 0.6], "ConcreteDark", direction=UP)
        arc += seg
    prev = (p, n)

prev = None
for i in range(N + 1):
    t = 2 * math.pi * i / N
    p0, _ = ellipse(t, 4.4)
    p1, _ = ellipse(t, STAND_OFFSET)
    if prev is not None:
        q0, q1 = prev
        fx.face([q0 + Vector((0, 0, 0.015)), p0 + Vector((0, 0, 0.015)), p1 + Vector((0, 0, 0.015)), q1 + Vector((0, 0, 0.015))],
                "Path", direction=UP)
    prev = (p0, p1)

# Scoreboard screen above the grand stand roof
sb, sbn = ellipse(0.0, STAND_OFFSET + 27.0)
fx.box((sb.x + 0.7, sb.y, 31.0), (0.8, 23.0, 11.0), "Steel")
fx.face([(sb.x, sb.y - 11, 26.0), (sb.x, sb.y + 11, 26.0), (sb.x, sb.y + 11, 36.0), (sb.x, sb.y - 11, 36.0)], "Screen",
        [(0, 0), (1, 0), (1, 1), (0, 1)], toward=FIELD_EYE)
fx.box((sb.x + 0.7, sb.y, 13.0), (1.2, 1.2, 26.0), "Steel")

# Slim floodlight masts
for deg in (35, 145, 215, 325, 80, 280):
    p, n = ellipse(rad(deg), STAND_OFFSET + 31.5)
    fx.box((p.x, p.y, 24.0), (0.9, 0.9, 48.0), "Steel")
    head = p - n * 1.2
    fx.box((head.x, head.y, 48.8), (6.0, 0.8, 3.4), "LightPanel", rot_z=math.atan2(n.y, n.x) + math.pi / 2)
fx.done()

# ---------------------------------------------------------------------------------------------------
# Trees and a distant skyline
# ---------------------------------------------------------------------------------------------------
env = Builder("Surroundings")
for i in range(80):
    t = random.uniform(0, 2 * math.pi)
    p, n = ellipse(t, STAND_OFFSET + random.uniform(34.0, 70.0))
    h = random.uniform(12.0, 21.0)
    env.box((p.x, p.y, h * 0.3), (0.8, 0.8, h * 0.6), "Bark")
    r = random.uniform(4.0, 7.5)
    cz = h * 0.72
    centre = Vector((p.x, p.y, cz))
    top, bot = Vector((p.x, p.y, cz + r * 0.9)), Vector((p.x, p.y, cz - r * 0.7))
    ring = [Vector((p.x + math.cos(a) * r * random.uniform(0.85, 1.1), p.y + math.sin(a) * r * random.uniform(0.85, 1.1),
                    cz + random.uniform(-0.8, 0.8))) for a in [k * math.pi / 5 for k in range(10)]]
    for k in range(10):
        f0 = [ring[k], ring[(k + 1) % 10], top]
        f1 = [ring[(k + 1) % 10], ring[k], bot]
        env.face(f0, "Foliage", direction=(sum((Vector(q) for q in f0), Vector()) / 3) - centre)
        env.face(f1, "Foliage", direction=(sum((Vector(q) for q in f1), Vector()) / 3) - centre)
for i in range(60):
    t = random.uniform(0, 2 * math.pi)
    d = random.uniform(240.0, 430.0)
    x, y = math.cos(t) * d, math.sin(t) * d
    w, dd, h = random.uniform(15, 40), random.uniform(15, 40), random.uniform(15, 75)
    env.box((x, y, h / 2), (w, dd, h), random.choice(["CityA", "CityB"]), top_mat="ConcreteDark", rot_z=random.uniform(0, 3.14))
env.done()

# ---------------------------------------------------------------------------------------------------
# Orientation markers (the Unity installer aligns the model with these)
# ---------------------------------------------------------------------------------------------------
for name, loc in (("ORIENT_FORWARD_PlusY", (0, 100, 0)), ("ORIENT_UP_PlusZ", (0, 0, 100)), ("ORIENT_RIGHT_PlusX", (100, 0, 0))):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    scene.collection.objects.link(e)

if OUT_BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)

bpy.ops.export_scene.fbx(filepath=OUT_FBX, use_selection=False, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL',
                         axis_forward='-Z', axis_up='Y', object_types={'MESH', 'EMPTY'}, use_mesh_modifiers=True,
                         mesh_smooth_type='FACE', bake_space_transform=True, path_mode='STRIP')
print("STADIUM_EXPORTED", OUT_FBX)
