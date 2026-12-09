"""
High-detail cricket ground (original design, Victorian pavilion + modern stands) for the Unity game.

Run (headless):
  blender --background --factory-startup --python build_stadium_hd.py -- <output.fbx> [<output.blend>]

Blender axes: X = across the pitch, Y = along the pitch (+Y = Pavilion End), Z = up.
Origin = middle of the pitch at ground level. Units: metres. UVs are 1 unit = 1 metre unless noted,
so Unity materials tile by the real size of each texture.

What is modelled
- Stepped two-tier terraces with every seat in 3D, aisles, spectator cards (alpha atlas, 8 x 4 cells),
  balcony fronts, soffits, handrails and section end walls
- Cantilever roofs with ribbed sheet tops, steel rafters, back columns and fascia
- A tensile fabric canopy stand: fabric peaks lifted by masts with tie cables
- Victorian pavilion: pilasters, arched and pedimented windows with surrounds and glazing bars, string
  courses, dentil cornice, balustraded parapet and balconies, slate mansard with dormers, chimneys,
  corner towers with quoins, clock faces, ogee roofs and gilt finials, members' terraces
- Aluminium media-centre pod with a glass band, on two concrete cores
- Sightscreens, boundary rope, LED boards, path, scoreboard, floodlights, trees and a skyline
"""
import bpy
import bmesh
import math
import random
import sys
from mathutils import Vector, Matrix, noise

random.seed(11)

argv = sys.argv
argv = argv[argv.index("--") + 1:] if "--" in argv else []
OUT_FBX = argv[0] if argv else "stadium_hd.fbx"
OUT_BLEND = argv[1] if len(argv) > 1 else None

BX, BY = 63.0, 68.0           # boundary ellipse semi-axes
STAND_OFFSET = 9.0            # boundary -> front wall of the stands
UP = Vector((0, 0, 1))
FIELD_EYE = Vector((0, 0, 4.0))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

MAT_NAMES = [
    "Concrete", "ConcreteDark", "Seat", "People", "RoofSheet", "RoofUnder", "Cladding", "Fascia", "Canvas",
    "Steel", "Brick", "Stone", "Slate", "Lead", "Glass", "Frame", "IronGreen", "Gilt", "Clock", "Railing",
    "MediaShell", "Sightscreen", "AdBoard", "Rope", "Screen", "LightPanel", "Foliage", "Bark", "CityA", "CityB",
    "Flag", "Path",
]
MATS = {}
for name in MAT_NAMES:
    MATS[name] = bpy.data.materials.new(name)


def box_uv(pts):
    """Project onto the dominant plane of the face normal, 1 UV = 1 m."""
    a, b, c = pts[0], pts[1], pts[2]
    n = (b - a).cross(c - a)
    if n.length < 1e-9 and len(pts) > 3:
        n = (c - a).cross(pts[3] - a)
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

    def face(self, pts, mat, uvs=None, toward=None, direction=None, smooth=False):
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
        f.smooth = smooth
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv].uv = uv
        return f

    def box(self, center, size, mat, top_mat=None, bottom=False, rot_z=0.0, skip=()):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        c, s = math.cos(rot_z), math.sin(rot_z)

        def P(x, y, z):
            return (cx + x * c - y * s, cy + x * s + y * c, cz + z)

        v = [P(-sx, -sy, -sz), P(sx, -sy, -sz), P(sx, sy, -sz), P(-sx, sy, -sz),
             P(-sx, -sy, sz), P(sx, -sy, sz), P(sx, sy, sz), P(-sx, sy, sz)]
        if "-y" not in skip:
            self.face([v[0], v[1], v[5], v[4]], mat)
        if "+x" not in skip:
            self.face([v[1], v[2], v[6], v[5]], mat)
        if "+y" not in skip:
            self.face([v[2], v[3], v[7], v[6]], mat)
        if "-x" not in skip:
            self.face([v[3], v[0], v[4], v[7]], mat)
        if "+z" not in skip:
            self.face([v[4], v[5], v[6], v[7]], top_mat or mat)
        if bottom:
            self.face([v[3], v[2], v[1], v[0]], mat)

    def beam(self, p0, p1, w, h, mat):
        """Square tube from p0 to p1 (no end caps)."""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-6:
            return
        d.normalize()
        side = d.cross(UP)
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize()
        up2 = side.cross(d).normalized()
        o = [side * (w / 2) + up2 * (h / 2), -side * (w / 2) + up2 * (h / 2),
             -side * (w / 2) - up2 * (h / 2), side * (w / 2) - up2 * (h / 2)]
        for i in range(4):
            a, b = o[i], o[(i + 1) % 4]
            self.face([p0 + a, p1 + a, p1 + b, p0 + b], mat)

    def tube(self, p0, p1, r, mat, sides=8):
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        side = d.cross(UP)
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize()
        up2 = side.cross(d).normalized()
        ring = [side * (math.cos(2 * math.pi * k / sides) * r) + up2 * (math.sin(2 * math.pi * k / sides) * r) for k in range(sides)]
        for k in range(sides):
            a, b = ring[k], ring[(k + 1) % sides]
            self.face([p0 + a, p0 + b, p1 + b, p1 + a], mat, smooth=True)

    def blob(self, centre, radius, mat, subdiv=2, rough=0.25, seed=0):
        """Noisy icosphere (tree crowns, finials)."""
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=subdiv, radius=radius,
                                         matrix=Matrix.Translation(Vector(centre)), calc_uvs=False)
        verts = res["verts"]
        c = Vector(centre)
        for v in verts:
            d = v.co - c
            n = noise.noise(d * (1.6 / max(radius, 0.01)) + Vector((seed * 3.1, seed * 1.7, seed * 0.3)))
            v.co = c + d * (1.0 + rough * n)
        faces = set()
        for v in verts:
            faces.update(v.link_faces)
        mi = self.mat_index(mat)
        for f in faces:
            f.material_index = mi
            f.smooth = True
            for loop in f.loops:
                p = loop.vert.co
                loop[self.uv].uv = (p.x + p.z * 0.5, p.y + p.z * 0.5)

    def done(self, merge=True):
        if merge:
            bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=0.0005)
        self.bm.normal_update()
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(MATS[m])
        ob = bpy.data.objects.new(self.name, me)
        scene.collection.objects.link(ob)
        print("BUILT", self.name, len(me.polygons), "faces")
        return ob


def ellipse(t, ox=0.0):
    """Point and outward normal on the boundary ellipse grown by ox metres."""
    x, y = BX * math.cos(t), BY * math.sin(t)
    nx, ny = math.cos(t) / BX, math.sin(t) / BY
    l = math.hypot(nx, ny)
    nx, ny = nx / l, ny / l
    return Vector((x + nx * ox, y + ny * ox, 0.0)), Vector((nx, ny, 0.0))


def rad(deg):
    return math.radians(deg)


def curve(off, t0, t1, step):
    """Samples along the offset ellipse: list of (point, outward normal, tangent, arc)."""
    n = 4000
    pts = []
    arc = 0.0
    prev = None
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        p, nn = ellipse(t, off)
        if prev is not None:
            arc += (p - prev).length
        pts.append((t, p, nn, arc))
        prev = p
    total = arc
    out = []
    k = 0
    s = 0.0
    while s <= total:
        while k < len(pts) - 2 and pts[k + 1][3] < s:
            k += 1
        ta, pa, na, aa = pts[k]
        tb, pb, nb, ab = pts[k + 1]
        f = 0.0 if ab - aa < 1e-9 else (s - aa) / (ab - aa)
        p = pa.lerp(pb, f)
        nrm = na.lerp(nb, f).normalized()
        tan = (pb - pa).normalized()
        out.append((p, nrm, tan, s))
        s += step
    return out, total


# ---------------------------------------------------------------------------------------------------
# Seats and spectators
# ---------------------------------------------------------------------------------------------------
seats = Builder("Seats")
people = Builder("Spectators")
ATLAS_C, ATLAS_R = 8, 4
SEAT_PITCH = 0.52


def seat(p, f, s, z):
    """One stadium seat. p = floor point (seat centre), f = toward field, s = along the row."""
    base = Vector((p.x, p.y, z))
    hw = 0.22
    # seat pan
    a = base + s * -hw + f * 0.20 + UP * 0.44
    b = base + s * hw + f * 0.20 + UP * 0.44
    c = base + s * hw - f * 0.18 + UP * 0.44
    d = base + s * -hw - f * 0.18 + UP * 0.44
    seats.face([a, b, c, d], "Seat", direction=UP)
    seats.face([a - UP * 0.07, b - UP * 0.07, b, a], "Seat", direction=f)
    # backrest (slightly reclined)
    e = base + s * -hw - f * 0.19 + UP * 0.46
    g = base + s * hw - f * 0.19 + UP * 0.46
    h_ = base + s * hw - f * 0.27 + UP * 0.86
    i_ = base + s * -hw - f * 0.27 + UP * 0.86
    seats.face([e, g, h_, i_], "Seat", direction=f + UP * 0.2)
    seats.face([i_, h_, h_ - f * 0.05, i_ - f * 0.05], "Seat", direction=UP)
    # pedestal
    seats.face([base + s * -0.05 - f * 0.05, base + s * 0.05 - f * 0.05, base + s * 0.05 - f * 0.05 + UP * 0.40,
                base + s * -0.05 - f * 0.05 + UP * 0.40], "Steel", direction=f)


def spectator(p, f, s, z):
    jit = (random.random() - 0.5) * 0.08
    hs = random.uniform(0.92, 1.08)
    w, h = 0.56, 1.0 * hs
    base = Vector((p.x, p.y, z)) + s * jit - f * 0.10 + UP * 0.28
    cell = random.randrange(ATLAS_C * ATLAS_R)
    cu, cv = cell % ATLAS_C, cell // ATLAS_C
    u0, u1 = cu / ATLAS_C, (cu + 1) / ATLAS_C
    v0, v1 = cv / ATLAS_R, (cv + 1) / ATLAS_R
    # slight random yaw so the crowd does not read as one flat sheet
    yaw = (random.random() - 0.5) * 0.35
    sy = (s * math.cos(yaw) + f * math.sin(yaw)).normalized()
    a = base - sy * (w / 2)
    b = base + sy * (w / 2)
    people.face([a, b, b + UP * h, a + UP * h], "People", [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], direction=f)


def seat_row(samples, rr, z, occ, block=14, aisle=1.3):
    """Seats along one row; samples = curve() output at this row's offset."""
    i = 0
    for k, (p, n, tan, arc) in enumerate(samples):
        if arc < 0.6 or arc > samples[-1][3] - 0.6:
            continue
        pos_in_block = int(arc / (SEAT_PITCH * block + aisle) * 1000) % 1000
        local = arc % (SEAT_PITCH * block + aisle)
        if local > SEAT_PITCH * block:
            continue  # aisle
        f = -n
        seat(p, f, tan, z)
        if random.random() < occ:
            spectator(p, f, tan, z)


# ---------------------------------------------------------------------------------------------------
# Terraces (ring sections)
# ---------------------------------------------------------------------------------------------------
struct = Builder("StandStructure")
roofs = Builder("Roofs")

# tier definition: (front r of first row, first tread z, rows, tread depth, riser)
LOWER = (1.6, 0.30, 16, 0.80, 0.38)
UPPER = (15.0, 10.0, 14, 0.82, 0.52)
SINGLE = (1.6, 0.30, 12, 0.80, 0.38)


def tier_rows(tier):
    r0, z0, rows, d, h = tier
    return [(r0 + k * d, r0 + (k + 1) * d, z0 + k * h) for k in range(rows)]


def ring_strip(t0, t1, r_a, z_a, r_b, z_b, mat, step=2.0, toward=FIELD_EYE, direction=None):
    """Quad strip around the ring between profile points (r_a, z_a) and (r_b, z_b)."""
    est = (t1 - t0) * (BX + BY) * 0.5 + 1.0
    n = max(2, int(est / step))
    for i in range(n):
        ta, tb = t0 + (t1 - t0) * i / n, t0 + (t1 - t0) * (i + 1) / n
        pa, na = ellipse(ta, STAND_OFFSET)
        pb, nb = ellipse(tb, STAND_OFFSET)
        q = [pa + na * r_a + UP * z_a, pb + nb * r_a + UP * z_a, pb + nb * r_b + UP * z_b, pa + na * r_b + UP * z_b]
        if direction is not None:
            struct.face(q, mat, direction=direction)
        else:
            struct.face(q, mat, toward=toward)


def end_wall(t, profile_rz, mat="Concrete"):
    """Vertical wall at angle t closing a section, made of vertical strips under a stepped profile."""
    p, n = ellipse(t, STAND_OFFSET)
    tang = Vector((-n.y, n.x, 0))
    for (ra, za), (rb, zb) in zip(profile_rz[:-1], profile_rz[1:]):
        if rb - ra < 1e-4:
            continue
        top = max(za, zb)
        struct.face([p + n * ra, p + n * rb, p + n * rb + UP * zb, p + n * ra + UP * za], mat, direction=tang)


def terrace_section(t0, t1, two_tier=True, roof="cantilever", roof_h=24.5, occ_low=0.82, occ_up=0.72):
    lower = SINGLE if not two_tier else LOWER
    lrows = tier_rows(lower)
    # front wall + walkway
    ring_strip(t0, t1, 0.0, 0.0, 0.0, 1.15, "Fascia")
    ring_strip(t0, t1, 0.0, 1.15, 0.25, 1.15, "Concrete", direction=UP)
    ring_strip(t0, t1, 0.25, 1.15, 0.25, 0.30, "Concrete")
    ring_strip(t0, t1, 0.25, 0.30, lower[0], 0.30, "Concrete", direction=UP)
    profile = [(0.0, 1.15), (0.25, 1.15), (0.25, 0.30), (lower[0], 0.30)]
    for ra, rb, z in lrows:
        ring_strip(t0, t1, ra, z, ra, z + lower[4], "ConcreteDark")
        ring_strip(t0, t1, ra, z + lower[4], rb, z + lower[4], "Concrete", direction=UP)
        profile += [(ra, z + lower[4]), (rb, z + lower[4])]
    back_r = lrows[-1][1]
    back_z = lrows[-1][2] + lower[4]
    for ra, rb, z in lrows:
        samples, _ = curve(STAND_OFFSET + (ra + rb) * 0.5 + 0.02, t0, t1, SEAT_PITCH)
        seat_row(samples, ra, z + lower[4], occ_low)
    # handrail on the front wall
    rail_s, _ = curve(STAND_OFFSET + 0.12, t0, t1, 3.0)
    for (p0, n0, _, _), (p1, n1, _, _) in zip(rail_s[:-1], rail_s[1:]):
        struct.beam(p0 + UP * 2.05, p1 + UP * 2.05, 0.06, 0.06, "Railing")
        struct.beam(p0 + UP * 1.15, p0 + UP * 2.05, 0.05, 0.05, "Railing")

    if two_tier:
        # lower concourse back wall, soffit and upper tier
        ring_strip(t0, t1, back_r, back_z, back_r, 9.2, "ConcreteDark")
        urows = tier_rows(UPPER)
        bal_r = UPPER[0] - 0.4
        ring_strip(t0, t1, bal_r, 8.6, bal_r, 11.1, "Fascia")                    # balcony front
        ring_strip(t0, t1, bal_r, 11.1, UPPER[0], 11.1, "Concrete", direction=UP)
        ring_strip(t0, t1, bal_r, 8.6, back_r, 8.6, "ConcreteDark", direction=-UP)
        up_back_r = urows[-1][1]
        up_back_z = urows[-1][2] + UPPER[4]
        ring_strip(t0, t1, bal_r, 8.6, up_back_r, up_back_z - 1.0, "ConcreteDark", direction=-UP)  # raked soffit
        uprof = [(bal_r, 11.1), (UPPER[0], 11.1), (UPPER[0], UPPER[1])]
        ring_strip(t0, t1, UPPER[0], 11.1, UPPER[0], UPPER[1], "ConcreteDark")
        for ra, rb, z in urows:
            ring_strip(t0, t1, ra, z, ra, z + UPPER[4], "ConcreteDark")
            ring_strip(t0, t1, ra, z + UPPER[4], rb, z + UPPER[4], "Concrete", direction=UP)
            uprof += [(ra, z + UPPER[4]), (rb, z + UPPER[4])]
        for ra, rb, z in urows:
            samples, _ = curve(STAND_OFFSET + (ra + rb) * 0.5 + 0.02, t0, t1, SEAT_PITCH)
            seat_row(samples, ra, z + UPPER[4], occ_up)
        rail_u, _ = curve(STAND_OFFSET + bal_r + 0.1, t0, t1, 3.0)
        for (p0, _, _, _), (p1, _, _, _) in zip(rail_u[:-1], rail_u[1:]):
            struct.beam(p0 + UP * 11.95, p1 + UP * 11.95, 0.06, 0.06, "Railing")
            struct.beam(p0 + UP * 11.1, p0 + UP * 11.95, 0.05, 0.05, "Railing")
        top_r, top_z = up_back_r, up_back_z
        for t in (t0, t1):
            end_wall(t, profile + [(back_r, 9.2), (bal_r + 0.001, 9.2)])
            end_wall(t, [(bal_r, 8.6)] + uprof + [(up_back_r + 0.001, up_back_z)])
    else:
        top_r, top_z = back_r, back_z
        for t in (t0, t1):
            end_wall(t, profile)

    if roof == "none":
        ring_strip(t0, t1, top_r, top_z, top_r, top_z + 7.5, "Cladding")
        ring_strip(t0, t1, top_r, top_z + 7.5, top_r + 0.4, top_z + 7.5, "Concrete", direction=UP)
        return
    rb = top_r + 0.6
    rf = 5.0 if two_tier else 2.5
    hb = roof_h
    hf = roof_h - 1.6
    # back cladding up to the roof
    ring_strip(t0, t1, top_r, top_z, rb, top_z, "Concrete", direction=UP)
    ring_strip(t0, t1, rb, top_z, rb, hb if roof == "cantilever" else hb - 0.8, "Cladding")
    if roof == "cantilever":
        cantilever_roof(t0, t1, rf, rb, hf, hb)
    else:
        tent_roof(t0, t1, rf, rb, hf, hb)


def cantilever_roof(t0, t1, rf, rb, hf, hb):
    est = (t1 - t0) * (BX + BY) * 0.5
    n = max(2, int(est / 2.0))
    for i in range(n):
        ta, tb = t0 + (t1 - t0) * i / n, t0 + (t1 - t0) * (i + 1) / n
        pa, na = ellipse(ta, STAND_OFFSET)
        pb, nb = ellipse(tb, STAND_OFFSET)
        A0, B0 = pa + na * rb + UP * hb, pb + nb * rb + UP * hb
        A1, B1 = pa + na * rf + UP * hf, pb + nb * rf + UP * hf
        roofs.face([A0, B0, B1, A1], "RoofSheet", direction=UP)
        roofs.face([A0 - UP * 0.35, B0 - UP * 0.35, B1 - UP * 0.35, A1 - UP * 0.35], "RoofUnder", direction=-UP)
        roofs.face([A1 + UP * 0.15, B1 + UP * 0.15, B1 - UP * 1.15, A1 - UP * 1.15], "Fascia", toward=FIELD_EYE)
        roofs.face([A1 - UP * 1.15, B1 - UP * 1.15, B1 - UP * 1.15 + (nb * 0.5), A1 - UP * 1.15 + (na * 0.5)], "Fascia", direction=-UP)
    # rafters (tapered web + bottom flange) every ~7.5 m, back columns every ~15 m
    steps = max(1, int(est / 7.5))
    for i in range(steps + 1):
        t = t0 + (t1 - t0) * i / steps
        p, nn = ellipse(t, STAND_OFFSET)
        top_b, top_f = p + nn * rb + UP * (hb - 0.36), p + nn * (rf + 0.4) + UP * (hf - 0.36)
        bot_b, bot_f = p + nn * rb + UP * (hb - 2.8), p + nn * (rf + 0.4) + UP * (hf - 0.7)
        roofs.face([top_b, top_f, bot_f, bot_b], "Steel", direction=Vector((-nn.y, nn.x, 0)))
        roofs.beam(bot_b, bot_f, 0.35, 0.08, "Steel")
        # diagonal tie down to the stand back
        if i % 2 == 0:
            roofs.tube(p + nn * (rb + 0.35) + UP * 0.0, p + nn * (rb + 0.35) + UP * hb, 0.32, "Steel")
            roofs.beam(p + nn * (rb + 0.3) + UP * (hb - 6.0), bot_b.lerp(bot_f, 0.35), 0.18, 0.18, "Steel")


def tent_roof(t0, t1, rf, rb, hf, hb):
    est = (t1 - t0) * (BX + BY) * 0.5
    masts = []
    nm = max(1, int(est / 15.0))
    r_m = (rf + rb) * 0.55
    for i in range(nm):
        t = t0 + (t1 - t0) * (i + 0.5) / nm
        p, nn = ellipse(t, STAND_OFFSET + r_m)
        masts.append((t, p))
    A = 5.2
    R = 8.2

    def height(pt, r):
        base = hf + (hb - hf) * (r - rf) / (rb - rf) - 0.8
        best = 0.0
        for _, mp in masts:
            d = math.hypot(pt.x - mp.x, pt.y - mp.y)
            best = max(best, max(0.0, 1.0 - d / R) ** 1.7)
        # scalloped front edge between the peaks
        scallop = 0.9 * (1.0 - best) * max(0.0, 1.0 - (r - rf) / 4.0)
        return base + A * best - scallop

    nu = max(4, int(est / 0.9))
    nv = int((rb - rf) / 0.9)
    grid = []
    for i in range(nu + 1):
        t = t0 + (t1 - t0) * i / nu
        row = []
        for j in range(nv + 1):
            r = rf + (rb - rf) * j / nv
            p, nn = ellipse(t, STAND_OFFSET + r)
            row.append(Vector((p.x, p.y, height(p, r))))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            q = [grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]]
            roofs.face(q, "Canvas", direction=UP, smooth=True)
    # masts, cables and the peak rings
    for t, mp in masts:
        r_peak = height(mp, r_m)
        foot = Vector((mp.x, mp.y, 10.0))
        top = Vector((mp.x, mp.y, r_peak + 6.5))
        roofs.tube(foot, top, 0.28, "Steel", sides=10)
        roofs.blob((mp.x, mp.y, r_peak + 0.15), 0.55, "Steel", subdiv=1, rough=0.0)
        for ang in range(0, 360, 60):
            a = math.radians(ang)
            q = Vector((mp.x + math.cos(a) * 6.0, mp.y + math.sin(a) * 6.0, 0))
            q.z = height(q, r_m) + 0.05
            roofs.beam(top, q, 0.05, 0.05, "Steel")
    # front edge cable
    for i in range(nu):
        roofs.beam(grid[i][0], grid[i + 1][0], 0.07, 0.07, "Steel")


# Ground layout (t in degrees; 90 = Pavilion End +Y, 270 = Nursery End -Y)
terrace_section(rad(-48), rad(48), two_tier=True, roof="cantilever", roof_h=25.5)      # Grand Stand
terrace_section(rad(132), rad(228), two_tier=True, roof="tent", roof_h=21.5)          # Canopy stand
terrace_section(rad(48), rad(71), two_tier=False, roof="cantilever", roof_h=11.0)
terrace_section(rad(109), rad(132), two_tier=False, roof="cantilever", roof_h=11.0)
terrace_section(rad(228), rad(256), two_tier=True, roof="cantilever", roof_h=22.5)
terrace_section(rad(284), rad(312), two_tier=True, roof="cantilever", roof_h=22.5)
terrace_section(rad(256), rad(284), two_tier=False, roof="none", occ_low=0.7)

# ---------------------------------------------------------------------------------------------------
# Pavilion (+Y)
# ---------------------------------------------------------------------------------------------------
pav = Builder("Pavilion")
FY = BY + STAND_OFFSET + 11.0      # facade line
W, D = 48.0, 24.0
GF, FF, SF, TOP = 5.6, 11.6, 16.4, 17.4
TX = W / 2 + 4.5                   # tower centres


def arch_points(cx, z_spring, half_w, segs=10):
    return [(cx + math.cos(math.pi * k / segs) * half_w, z_spring + math.sin(math.pi * k / segs) * half_w) for k in range(segs + 1)]


def window(b, cx, y, z_sill, w, h, arched=True, pediment=False, glass_y_off=0.03):
    """Window on a wall facing -Y at plane y: glass, stone surround, sill, keystone, glazing bars."""
    hw = w / 2
    gy = y - glass_y_off
    if arched:
        spring = z_sill + h - hw
        pts = [(cx + hw, z_sill), (cx + hw, spring)] + arch_points(cx, spring, hw)[1:-1] + [(cx - hw, spring), (cx - hw, z_sill)]
        b.face([(x, gy, z) for x, z in pts], "Glass", direction=(0, -1, 0))
        # surround: jambs + arch ring
        sw, sy = 0.22, y - 0.12
        b.box((cx - hw - sw / 2, sy + 0.04, (z_sill + spring) / 2), (sw, 0.2, spring - z_sill), "Stone")
        b.box((cx + hw + sw / 2, sy + 0.04, (z_sill + spring) / 2), (sw, 0.2, spring - z_sill), "Stone")
        inner = arch_points(cx, spring, hw)
        outer = arch_points(cx, spring, hw + sw)
        for k in range(len(inner) - 1):
            q = [(inner[k][0], sy, inner[k][1]), (outer[k][0], sy, outer[k][1]), (outer[k + 1][0], sy, outer[k + 1][1]),
                 (inner[k + 1][0], sy, inner[k + 1][1])]
            b.face(q, "Stone", direction=(0, -1, 0))
            b.face([q[1], q[2], (q[2][0], y, q[2][2]), (q[1][0], y, q[1][2])], "Stone",
                   direction=(outer[k][0] - cx, 0, outer[k][1] - spring))
        b.box((cx, sy - 0.03, spring + hw + 0.12), (0.34, 0.26, 0.5), "Stone")       # keystone
        top_bar = spring
    else:
        b.face([(cx - hw, gy, z_sill), (cx + hw, gy, z_sill), (cx + hw, gy, z_sill + h), (cx - hw, gy, z_sill + h)], "Glass",
               direction=(0, -1, 0))
        sw = 0.2
        b.box((cx - hw - sw / 2, y - 0.08, z_sill + h / 2), (sw, 0.16, h), "Stone")
        b.box((cx + hw + sw / 2, y - 0.08, z_sill + h / 2), (sw, 0.16, h), "Stone")
        b.box((cx, y - 0.1, z_sill + h + 0.12), (w + 0.6, 0.2, 0.24), "Stone")
        top_bar = z_sill + h
        if pediment:
            pz = z_sill + h + 0.24
            pts = [(cx - hw - 0.4, y - 0.2, pz), (cx + hw + 0.4, y - 0.2, pz), (cx, y - 0.2, pz + 0.75)]
            b.face(pts, "Stone", direction=(0, -1, 0))
            b.beam((cx - hw - 0.45, y - 0.15, pz), (cx, y - 0.15, pz + 0.78), 0.12, 0.18, "Stone")
            b.beam((cx, y - 0.15, pz + 0.78), (cx + hw + 0.45, y - 0.15, pz), 0.12, 0.18, "Stone")
    # sill
    b.box((cx, y - 0.15, z_sill - 0.08), (w + 0.5, 0.3, 0.16), "Stone")
    # glazing bars
    b.box((cx, gy - 0.02, (z_sill + top_bar) / 2), (0.06, 0.04, top_bar - z_sill), "Frame")
    for frac in (0.36, 0.7):
        b.box((cx, gy - 0.02, z_sill + (top_bar - z_sill) * frac), (w, 0.04, 0.06), "Frame")


def balustrade(b, x0, x1, y, z, h=0.95, spacing=0.3, mat="Stone"):
    b.box(((x0 + x1) / 2, y, z + 0.08), (x1 - x0, 0.36, 0.16), mat)
    b.box(((x0 + x1) / 2, y, z + h - 0.07), (x1 - x0 + 0.1, 0.42, 0.14), mat)
    n = int((x1 - x0) / spacing)
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / max(1, n)
        bx = Builder.box
        # baluster: belly + neck
        b.box((x, y, z + 0.16 + 0.22), (0.15, 0.15, 0.44), mat, skip=("+y",))
        b.box((x, y, z + 0.16 + 0.44 + (h - 0.6 - 0.16) / 2), (0.09, 0.09, h - 0.44 - 0.16 - 0.14), mat, skip=("+y",))


def straight_terrace(b, x0, x1, y_front, z0, rows, d, h, occ=0.85, facing=Vector((0, -1, 0))):
    """Members' tiers in front of the pavilion: rows run along X, stepping back toward +Y."""
    f = facing
    s = Vector((1, 0, 0))
    for k in range(rows):
        ya, yb = y_front + k * d, y_front + (k + 1) * d
        z = z0 + (k + 1) * h
        b.face([(x0, ya, z - h), (x1, ya, z - h), (x1, ya, z), (x0, ya, z)], "ConcreteDark", direction=f)
        b.face([(x0, ya, z), (x1, ya, z), (x1, yb, z), (x0, yb, z)], "Concrete", direction=UP)
        x = x0 + 0.6
        idx = 0
        while x < x1 - 0.4:
            if idx % 16 == 15:
                x += 1.2
                idx += 1
                continue
            p = Vector((x, (ya + yb) / 2 + 0.02, 0))
            seat(p, f, s, z)
            if random.random() < occ:
                spectator(p, f, s, z)
            x += SEAT_PITCH
            idx += 1
    for x in (x0, x1):
        for k in range(rows):
            ya, yb = y_front + k * d, y_front + (k + 1) * d
            z = z0 + (k + 1) * h
            b.face([(x, ya, 0), (x, yb, 0), (x, yb, z), (x, ya, z)], "Concrete", direction=(1 if x > 0 else -1, 0, 0))


# main block
pav.box((0, FY + D / 2, TOP / 2), (W, D, TOP), "Brick", skip=("+z",))
# bays and pilasters
bays = 12
bay_w = W / bays
for i in range(bays + 1):
    x = -W / 2 + i * bay_w
    pav.box((x, FY - 0.18, 0.4), (1.0, 0.56, 0.8), "Stone")                   # plinth
    pav.box((x, FY - 0.15, (0.8 + SF) / 2), (0.72, 0.3, SF - 0.8), "Stone")   # shaft
    pav.box((x, FY - 0.22, SF - 0.3), (0.98, 0.5, 0.6), "Stone")              # capital
for i in range(bays):
    cx = -W / 2 + (i + 0.5) * bay_w
    # ground floor arcade (dark openings behind the members' terrace)
    window(pav, cx, FY, 0.2, 2.4, 4.6, arched=True)
    # long room: tall arched windows
    window(pav, cx, FY, GF + 0.9, 2.0, 4.3, arched=True)
    # second floor: pedimented windows
    window(pav, cx, FY, FF + 0.9, 1.5, 2.5, arched=False, pediment=(i % 2 == 0))
# string courses and cornice with dentils
for z in (GF, FF):
    pav.box((0, FY - 0.2, z), (W + 0.6, 0.5, 0.4), "Stone")
pav.box((0, FY - 0.15, SF + 0.18), (W + 0.6, 0.4, 0.36), "Stone")
pav.box((0, FY - 0.3, SF + 0.48), (W + 0.9, 0.7, 0.26), "Stone")
pav.box((0, FY - 0.45, SF + 0.8), (W + 1.2, 1.0, 0.38), "Stone")
x = -W / 2 + 0.2
while x < W / 2:
    pav.box((x, FY - 0.42, SF + 0.27), (0.16, 0.26, 0.2), "Stone")
    x += 0.36
# parapet balustrade with pedestals over the pilasters
balustrade(pav, -W / 2, W / 2, FY - 0.25, TOP)
for i in range(bays + 1):
    x = -W / 2 + i * bay_w
    pav.box((x, FY - 0.25, TOP + 0.55), (0.6, 0.6, 1.1), "Stone")
    pav.blob((x, FY - 0.25, TOP + 1.35), 0.24, "Stone", subdiv=2, rough=0.0)
# first-floor and second-floor balconies with members
for z, depth, rows in ((GF, 3.4, 2), (FF, 2.6, 1)):
    pav.box((0, FY - depth / 2, z - 0.12), (W - 0.6, depth, 0.3), "Stone", bottom=True)
    straight_terrace(pav, -W / 2 + 1.2, W / 2 - 1.2, FY - depth + 0.6, z, rows, 1.0, 0.32, occ=0.8)
    pav.box((0, FY - depth + 0.05, z + 0.5), (W - 0.6, 0.12, 1.0), "IronGreen")
    pav.box((0, FY - depth + 0.05, z + 1.05), (W - 0.4, 0.2, 0.1), "Stone")
    for i in range(int((W - 1) / 0.25)):
        xx = -W / 2 + 0.5 + i * 0.25
        pav.box((xx, FY - depth + 0.05, z + 0.55), (0.04, 0.04, 1.0), "IronGreen")
# slate mansard roof with dormers
mz0, mz1 = TOP + 1.0, TOP + 5.2
yf0, yf1 = FY + 0.9, FY + 3.6
yb0, yb1 = FY + D - 0.9, FY + D - 3.6
pav.face([(-W / 2, yf0, mz0), (W / 2, yf0, mz0), (W / 2, yf1, mz1), (-W / 2, yf1, mz1)], "Slate", direction=(0, -1, 0.6))
pav.face([(-W / 2, yf1, mz1), (W / 2, yf1, mz1), (W / 2, yb1, mz1), (-W / 2, yb1, mz1)], "Lead", direction=UP)
pav.face([(-W / 2, yb1, mz1), (W / 2, yb1, mz1), (W / 2, yb0, mz0), (-W / 2, yb0, mz0)], "Slate", direction=(0, 1, 0.6))
pav.face([(-W / 2, FY, TOP), (W / 2, FY, TOP), (W / 2, yf0, mz0), (-W / 2, yf0, mz0)], "Lead", direction=UP)
pav.face([(-W / 2, yb0, mz0), (W / 2, yb0, mz0), (W / 2, FY + D, TOP), (-W / 2, FY + D, TOP)], "Lead", direction=UP)
for i in range(bays):
    if i in (0, bays - 1):
        continue
    cx = -W / 2 + (i + 0.5) * bay_w
    dy = FY + 1.6
    pav.box((cx, dy + 0.9, mz0 + 1.35), (1.9, 1.8, 2.7), "Stone", skip=("+y",))
    window(pav, cx, dy, mz0 + 0.45, 1.1, 1.7, arched=False, pediment=False)
    pts = [(cx - 1.15, dy - 0.05, mz0 + 2.7), (cx + 1.15, dy - 0.05, mz0 + 2.7), (cx, dy - 0.05, mz0 + 3.5)]
    pav.face(pts, "Stone", direction=(0, -1, 0))
    pav.face([(cx - 1.15, dy - 0.05, mz0 + 2.7), (cx, dy - 0.05, mz0 + 3.5), (cx, dy + 2.2, mz0 + 3.5), (cx - 1.15, dy + 2.2, mz0 + 2.7)],
             "Slate", direction=(-1, 0, 1))
    pav.face([(cx, dy - 0.05, mz0 + 3.5), (cx + 1.15, dy - 0.05, mz0 + 2.7), (cx + 1.15, dy + 2.2, mz0 + 2.7), (cx, dy + 2.2, mz0 + 3.5)],
             "Slate", direction=(1, 0, 1))
for cx in (-15.0, -5.0, 5.0, 15.0):
    cy = FY + D / 2
    pav.box((cx, cy, mz1 + 2.0), (1.4, 3.0, 4.0), "Brick")
    pav.box((cx, cy, mz1 + 4.15), (1.7, 3.3, 0.3), "Stone")
    for k in range(3):
        pav.tube((cx, cy - 1.0 + k * 1.0, mz1 + 4.3), (cx, cy - 1.0 + k * 1.0, mz1 + 4.9), 0.18, "ConcreteDark")
# flag pole
pav.tube((0, FY + D / 2, mz1), (0, FY + D / 2, mz1 + 12.0), 0.1, "Frame")
pav.face([(0.1, FY + D / 2, mz1 + 10.0), (2.7, FY + D / 2, mz1 + 10.0), (2.7, FY + D / 2, mz1 + 11.7), (0.1, FY + D / 2, mz1 + 11.7)],
         "Flag", direction=(0, -1, 0))

# corner towers
TS, TH = 9.0, 26.0
for sx in (-1, 1):
    tx, ty = sx * TX, FY + 3.0
    fy = ty - TS / 2
    pav.box((tx, ty, TH / 2), (TS, TS, TH), "Brick", skip=("+z",))
    # quoins
    for cxq in (tx - TS / 2, tx + TS / 2):
        for k in range(int(TH / 0.6)):
            z = 0.3 + k * 0.6
            long_ = k % 2 == 0
            pav.box((cxq + (0.25 if cxq < tx else -0.25) * (1 if long_ else 0), fy - 0.04, z),
                    (0.9 if long_ else 0.45, 0.12, 0.5), "Stone")
    for z in (GF, FF, 17.6, 22.4):
        pav.box((tx, ty, z), (TS + 0.5, TS + 0.5, 0.42), "Stone")
    pav.box((tx, ty, TH + 0.2), (TS + 0.9, TS + 0.9, 0.4), "Stone")
    pav.box((tx, ty, TH + 0.6), (TS + 1.3, TS + 1.3, 0.4), "Stone")
    # windows on the field face and the outer face
    for zs in (GF + 0.9, FF + 0.9):
        window(pav, tx, fy, zs, 1.7, 3.6, arched=True)
    window(pav, tx, fy, 18.3, 1.3, 2.6, arched=True)
    # clock
    cz = 24.3
    seg = 32
    for k in range(seg):
        a0, a1 = 2 * math.pi * k / seg, 2 * math.pi * (k + 1) / seg
        pav.face([(tx, fy - 0.06, cz), (tx + math.cos(a0) * 1.3, fy - 0.06, cz + math.sin(a0) * 1.3),
                  (tx + math.cos(a1) * 1.3, fy - 0.06, cz + math.sin(a1) * 1.3)], "Clock", direction=(0, -1, 0))
        pav.face([(tx + math.cos(a0) * 1.3, fy - 0.08, cz + math.sin(a0) * 1.3), (tx + math.cos(a0) * 1.55, fy - 0.08, cz + math.sin(a0) * 1.55),
                  (tx + math.cos(a1) * 1.55, fy - 0.08, cz + math.sin(a1) * 1.55), (tx + math.cos(a1) * 1.3, fy - 0.08, cz + math.sin(a1) * 1.3)],
                 "Gilt", direction=(0, -1, 0))
    pav.beam((tx, fy - 0.1, cz), (tx + 0.6, fy - 0.1, cz + 0.7), 0.06, 0.03, "ConcreteDark")
    pav.beam((tx, fy - 0.1, cz), (tx - 0.2, fy - 0.1, cz + 1.05), 0.05, 0.03, "ConcreteDark")
    # ogee lead roof with a gilt finial
    base = TH + 0.8
    hw0 = TS / 2 + 0.4
    prof = []
    for k in range(9):
        u = k / 8
        hw = hw0 * ((1 - u) ** 1.35) * (1.0 + 0.18 * math.sin(math.pi * u))
        prof.append((max(hw, 0.05), base + 9.0 * u))
    for k in range(len(prof) - 1):
        (h0, z0), (h1, z1) = prof[k], prof[k + 1]
        c0 = [Vector((tx - h0, ty - h0, z0)), Vector((tx + h0, ty - h0, z0)), Vector((tx + h0, ty + h0, z0)), Vector((tx - h0, ty + h0, z0))]
        c1 = [Vector((tx - h1, ty - h1, z1)), Vector((tx + h1, ty - h1, z1)), Vector((tx + h1, ty + h1, z1)), Vector((tx - h1, ty + h1, z1))]
        for j in range(4):
            q = [c0[j], c0[(j + 1) % 4], c1[(j + 1) % 4], c1[j]]
            mid = (c0[j] + c0[(j + 1) % 4]) / 2
            pav.face(q, "Lead", direction=(mid - Vector((tx, ty, z0))) + UP * 0.8)
    pav.blob((tx, ty, base + 9.3), 0.45, "Gilt", subdiv=2, rough=0.0)
    pav.tube((tx, ty, base + 9.6), (tx, ty, base + 12.0), 0.06, "Gilt")
    # members' terrace wing in front of each tower
# members' terraces in front of the pavilion
straight_terrace(pav, -W / 2 - 8.0, W / 2 + 8.0, FY - 9.2, 0.25, 9, 0.9, 0.42, occ=0.88)
pav.box((0, FY - 9.35, 0.55), (W + 16.4, 0.3, 1.1), "Fascia")
pav.box((0, FY - 9.35, 1.6), (W + 16.4, 0.08, 0.9), "IronGreen")
pav.done()

# ---------------------------------------------------------------------------------------------------
# Media centre (-Y): lofted aluminium pod
# ---------------------------------------------------------------------------------------------------
media = Builder("MediaCentre")
MY = -(BY + STAND_OFFSET + 14.0)
CZ = 24.0
LX, AY, BZ = 19.0, 8.0, 5.0
NX, NT = 56, 48
PEXP = 2.8
rings = []
for i in range(NX + 1):
    x = -LX + 2 * LX * i / NX
    w = (1.0 - abs(x / LX) ** 2.6) ** (1 / 2.6)
    w = max(w, 0.03)
    ring = []
    for k in range(NT):
        th = 2 * math.pi * k / NT
        c, s = math.cos(th), math.sin(th)
        y = MY + AY * w * math.copysign(abs(c) ** (2 / PEXP), c)
        z = CZ + BZ * w * math.copysign(abs(s) ** (2 / PEXP), s)
        # the glazed face leans out toward the field
        if c > 0:
            y += 0.9 * w * (z - CZ) / BZ * c
        ring.append(Vector((x, y, z)))
    rings.append(ring)
for i in range(NX):
    arc = 0.0
    for k in range(NT):
        a, b = rings[i][k], rings[i + 1][k]
        c, d = rings[i + 1][(k + 1) % NT], rings[i][(k + 1) % NT]
        th = 2 * math.pi * (k + 0.5) / NT
        is_glass = math.cos(th) > 0.55 and -0.45 < math.sin(th) < 0.62 and abs(a.x) < LX * 0.86
        seg = (d - a).length
        uvs = [(a.x / 2.4, arc / 2.4), (b.x / 2.4, arc / 2.4), (c.x / 2.4, (arc + seg) / 2.4), (d.x / 2.4, (arc + seg) / 2.4)]
        media.face([a, b, c, d], "Glass" if is_glass else "MediaShell", uvs,
                   direction=((a + c) / 2 - Vector((a.x, MY, CZ))), smooth=True)
        arc += seg
for ring, sgn in ((rings[0], -1), (rings[-1], 1)):
    media.face(ring, "MediaShell", direction=(sgn, 0, 0), smooth=True)
for sx in (-1, 1):
    media.box((sx * 12.5, MY - 1.0, (CZ - BZ * 0.8) / 2), (5.0, 5.5, CZ - BZ * 0.8), "Concrete")
    media.box((sx * 12.5, MY - 1.0, CZ - BZ * 0.8 + 0.2), (5.6, 6.1, 0.4), "ConcreteDark")
media.done()

# ---------------------------------------------------------------------------------------------------
# Sightscreens, rope, boards, path, scoreboard, floodlights
# ---------------------------------------------------------------------------------------------------
fx = Builder("Furniture")
for sgn in (-1, 1):
    y = sgn * (BY + 3.6)
    fx.box((0, y, 4.9), (28.0, 0.3, 8.6), "Sightscreen")
    fx.box((0, y + sgn * 0.25, 9.25), (28.4, 0.5, 0.3), "Fascia")
    for x in range(-13, 14, 2):
        fx.box((x, y + sgn * 0.3, 4.6), (0.14, 0.3, 9.2), "Steel")
    for x in range(-12, 13, 6):
        fx.beam((x, y + sgn * 0.3, 8.5), (x, y + sgn * 3.0, 0.0), 0.16, 0.16, "Steel")
    fx.box((0, y, 0.3), (28.4, 0.6, 0.6), "ConcreteDark")

N = 480
for i in range(N):
    t0, t1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
    a, na = ellipse(t0, 0.0)
    b_, nb = ellipse(t1, 0.0)
    fx.tube(a + UP * 0.045, b_ + UP * 0.045, 0.045, "Rope", sides=6)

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
            c0, c1 = pp + pn * 0.32 + Vector((0, 0, 0.92)), p + n * 0.32 + Vector((0, 0, 0.92))
            fx.face([a0, a1, c1, c0], "AdBoard", [(arc / 8.0, 0), ((arc + seg) / 8.0, 0), ((arc + seg) / 8.0, 1), (arc / 8.0, 1)],
                    toward=FIELD_EYE)
            fx.face([c0, c1, c1 + n * 0.25, c0 + pn * 0.25], "ConcreteDark", direction=UP)
            fx.face([a0 + pn * 0.6, a1 + n * 0.6, c1 + n * 0.25, c0 + pn * 0.25], "ConcreteDark", direction=n)
        arc += seg
    prev = (p, n)

prev = None
for i in range(N + 1):
    t = 2 * math.pi * i / N
    p0, _ = ellipse(t, 4.4)
    p1, _ = ellipse(t, STAND_OFFSET)
    if prev is not None:
        q0, q1 = prev
        fx.face([q0 + UP * 0.015, p0 + UP * 0.015, p1 + UP * 0.015, q1 + UP * 0.015], "Path", direction=UP)
    prev = (p0, p1)

sb, sbn = ellipse(0.0, STAND_OFFSET + 31.0)
fx.box((sb.x + 0.7, sb.y, 33.0), (0.8, 25.0, 12.0), "Steel")
fx.face([(sb.x, sb.y - 12, 27.5), (sb.x, sb.y + 12, 27.5), (sb.x, sb.y + 12, 38.5), (sb.x, sb.y - 12, 38.5)], "Screen",
        [(0, 0), (1, 0), (1, 1), (0, 1)], toward=FIELD_EYE)
fx.tube((sb.x + 0.7, sb.y - 8, 0), (sb.x + 0.7, sb.y - 8, 27.5), 0.5, "Steel")
fx.tube((sb.x + 0.7, sb.y + 8, 0), (sb.x + 0.7, sb.y + 8, 27.5), 0.5, "Steel")

for deg in (35, 145, 215, 325, 80, 280):
    p, n = ellipse(rad(deg), STAND_OFFSET + 34.0)
    fx.tube((p.x, p.y, 0), (p.x, p.y, 50.0), 0.45, "Steel", sides=10)
    fx.tube((p.x, p.y, 50.0), (p.x, p.y, 51.0), 0.3, "Steel", sides=10)
    head = p - n * 1.0
    yaw = math.atan2(n.y, n.x) + math.pi / 2
    fx.box((head.x, head.y, 51.5), (7.0, 0.5, 4.2), "Steel", rot_z=yaw)
    side = Vector((math.cos(yaw), math.sin(yaw), 0))
    for r in range(3):
        for c in range(6):
            q = head - n * 0.35 + side * (-2.9 + c * 1.16) + UP * (50.1 + r * 1.35)
            fx.box((q.x, q.y, q.z), (0.95, 0.3, 1.1), "LightPanel", rot_z=yaw)
fx.done()

# ---------------------------------------------------------------------------------------------------
# Trees and skyline
# ---------------------------------------------------------------------------------------------------
env = Builder("Surroundings")
for i in range(70):
    t = random.uniform(0, 2 * math.pi)
    p, n = ellipse(t, STAND_OFFSET + random.uniform(36.0, 75.0))
    h = random.uniform(14.0, 22.0)
    env.tube((p.x, p.y, 0), (p.x, p.y, h * 0.62), 0.45, "Bark", sides=7)
    for k in range(5):
        c = Vector((p.x + random.uniform(-2.5, 2.5), p.y + random.uniform(-2.5, 2.5), h * random.uniform(0.6, 0.85)))
        env.blob(c, random.uniform(3.0, 4.6), "Foliage", subdiv=2, rough=0.35, seed=i * 7 + k)
for i in range(60):
    t = random.uniform(0, 2 * math.pi)
    d = random.uniform(240.0, 430.0)
    x, y = math.cos(t) * d, math.sin(t) * d
    w, dd, h = random.uniform(15, 40), random.uniform(15, 40), random.uniform(15, 75)
    env.box((x, y, h / 2), (w, dd, h), random.choice(["CityA", "CityB"]), top_mat="ConcreteDark", rot_z=random.uniform(0, 3.14))
env.done()

seats.done(merge=False)
people.done(merge=False)
struct.done()
roofs.done()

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
