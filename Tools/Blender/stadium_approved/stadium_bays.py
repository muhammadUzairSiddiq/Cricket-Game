"""
Splits the finished stadium into the pieces the game loads (docs/design/PERFORMANCE.md, Stadium).
Stand -> bays of about 17 m along the front line -> Structure, Roof, Seats, Details, plus an empty "<Stand>_BayNN_Crowd".
Shading normals are copied from the whole mesh, so no seam shows between bays. Custom property "occluder" = 1 on large solid pieces.
"""
import bpy, math
import numpy as np
from mathutils import Matrix, Vector
BAY = 17.0
SHORT = {"Grand_Stand": "Grand", "Mound_Stand": "Mound", "Tavern_Stand": "Tavern", "Allen_Stand": "Allen", "Warner_Stand": "Warner", "Compton_Stand": "Compton", "Edrich_Stand": "Edrich"}
SEAT, ROOF = {"seat_back", "seat_pan"}, {"canvas", "roof_white", "roof_dark", "roof_grey", "timber", "slate"}


def kind(strip, z):
    if strip in SEAT: return "Seats"
    if strip in ("picket", "rail", "iron", "leaf0", "leaf1"): return "Details"
    if strip in ROOF and z > 6: return "Roof"
    return "Structure"


def split(ob, key, names, limit=6000):
    """key(center, face index) -> name of the piece."""
    me = ob.data; n = len(me.polygons); cen = np.empty(n * 3); me.polygons.foreach_get("center", cen); cen = cen.reshape(-1, 3)
    st = np.zeros(n, int); me.attributes["strip"].data.foreach_get("value", st) if "strip" in me.attributes else None
    co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    cn = np.empty(len(me.loops) * 3); me.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3); vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi)
    ls, lt, mi = np.empty(n, int), np.empty(n, int), np.empty(n, int); me.polygons.foreach_get("loop_start", ls); me.polygons.foreach_get("loop_total", lt); me.polygons.foreach_get("material_index", mi)
    G = {}
    for i in range(n): G.setdefault(key(cen[i], names[st[i]] if names else ""), []).append(i)
    out, col = [], ob.users_collection[0]
    for nm, F in sorted(G.items()):
        parts, cur, t = [], [], 0
        for f in F:
            if t + lt[f] - 2 > limit: parts.append(cur); cur, t = [], 0
            cur.append(f); t += lt[f] - 2
        parts.append(cur)
        for k, F_ in enumerate(parts):
            F_ = np.array(F_); L = np.concatenate([np.arange(ls[f], ls[f] + lt[f]) for f in F_]); vs, inv = np.unique(vi[L], return_inverse=True); c = co[vs]
            piv = np.array(((c[:, 0].min() + c[:, 0].max()) / 2, (c[:, 1].min() + c[:, 1].max()) / 2, c[:, 2].min()))
            m = bpy.data.meshes.new(nm); m.vertices.add(len(vs)); m.vertices.foreach_set("co", (c - piv).ravel()); m.loops.add(len(L)); m.loops.foreach_set("vertex_index", inv.astype(np.int32)); m.polygons.add(len(F_)); m.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(lt[F_])[:-1]].astype(np.int32))
            used = sorted(set(mi[F_])); [m.materials.append(me.materials[u]) for u in used]; m.polygons.foreach_set("material_index", np.array([used.index(q) for q in mi[F_]], np.int32)); m.update(calc_edges=True)
            m.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[L].ravel().astype("f")); m.polygons.foreach_set("use_smooth", np.ones(len(F_), bool)); m.normals_split_custom_set(cn[L].tolist())
            o = bpy.data.objects.new(nm + ("" if len(parts) == 1 else "_%s" % "abcdef"[k]), m); o.location = piv; col.objects.link(o); out.append(o)
            d = c.max(0) - c.min(0); o["occluder"] = int(nm.endswith(("Structure", "Roof")) and sorted(d)[1] > 5 and sorted(d)[2] > 8)
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); return out


def run(names, s_of, S0, seats, sections):
    """names: strip list; s_of(x, y): distance along the front line; seats: rows of seats.json."""
    P = []
    for full, sh in SHORT.items():
        ob = bpy.data.objects.get(full)
        if not ob: print("BAYS: no", full); continue
        n = len(ob.data.vertices); v = np.empty(n * 3); ob.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3); s = np.array([s_of(x, y) for x, y in v[::max(1, n // 400), :2]])
        h, _ = np.histogram(s, 100, (0, S0)); empty = [i for i in range(100) if h[i] == 0]; start = 0                     # start the count in the gap of this stand
        if h[0] and h[-1]:
            start = max(empty, key=lambda i: sum(h[(i + q) % 100] == 0 for q in range(-6, 7))) * S0 / 100
        s = (s - start) % S0; lo, hi = s.min(), s.max(); nb = max(1, round((hi - lo) / BAY)); w = (hi - lo) / nb + 1e-6
        bay = lambda x, y: int(np.clip(((s_of(x, y) - start) % S0 - lo) / w, 0, nb - 1)) + 1
        P += split(ob, lambda c, st: "%s_Bay%02d_%s" % (sh, bay(c[0], c[1]), kind(st, c[2])), names); cnt = {}
        for q in seats:
            if sections[q[5]].lower().startswith(sh.lower()): cnt.setdefault(bay(q[0], q[1]), []).append(q)
        for k, Q in cnt.items():
            e = bpy.data.objects.new("%s_Bay%02d_Crowd" % (sh, k), None); e.empty_display_size = 2; c = np.array([q[:3] for q in Q]); e.location = c.mean(0); e["seats"] = len(Q); P[-1].users_collection[0].objects.link(e)
            for q in Q: q.append("%s_%02d" % (sh, k))
    ang = lambda c, n: int((math.atan2(c[1], c[0]) / (2 * math.pi) % 1) * n)
    ob = bpy.data.objects.get
    P += split(ob("Pavilion"), lambda c, st: "Pavilion_Bay%02d_%s" % (int(np.clip((c[0] + 45) // 17, 0, 6)) + 1, kind(st, c[2]) if st not in ("canvas",) else "Seats"), names)
    P += split(ob("Media_Centre"), lambda c, st: "Media_" + ("Pod" if c[2] > 12.9 else "Base"), names)
    P += split(ob("Fence_Boards_Rope"), lambda c, st: "Edge_%02d_%s" % (int(s_of(c[0], c[1]) / S0 * 12), {"picket": "Fence", "canvas": "Rope"}.get(st, "Boards")), names)
    P += split(ob("Floodlights"), lambda c, st: "Floodlight_%s%s" % ("N" if c[1] > 0 else "S", "E" if c[0] > 0 else "W"), names)
    P += split(ob("Buildings"), lambda c, st: "Town_%s_%02d" % ("Near" if math.hypot(c[0], c[1]) < 240 else "Far", ang(c, 8)), names)
    P += split(ob("Trees"), lambda c, st: "Trees_%s_%02d" % ("Near" if math.hypot(c[0], c[1]) < 170 else "Far", ang(c, 12)), names)
    return P


def report(P):
    T = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Grass_")}
    big = max(T, key=T.get); m = {s.material.name for o in bpy.data.objects if o.type == "MESH" for s in o.material_slots if s.material}
    print("PIECES", len(T), "TRIS", sum(T.values()), "LARGEST", big, T[big], "MATERIALS", len(m), sorted(m), "OCCLUDERS", sum(o.get("occluder", 0) for o in P))
