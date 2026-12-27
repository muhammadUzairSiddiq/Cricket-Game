"""
What a frame costs. blender --background stadium_phone.blend --python stadium_tris.py
For every camera of render_stadium_v2.py: pieces whose bounding box touches the view, with the LOD their distance gives, their triangles and
draw calls (one per material of a piece). No occlusion culling is assumed. Grass patches are printed by render_stadium_v2.py.
"""
import bpy, ast, json, math, os, re
import numpy as np
from mathutils import Vector
H = os.path.dirname(os.path.abspath(__file__)); R = {q["name"]: q for q in json.load(open(os.path.join(H, "out/stadium/pieces.json")))}
src = open(os.path.join(H, "render_stadium_v2.py"), encoding="utf8").read(); i = src.index("SHOTS = {"); SHOTS = ast.literal_eval(re.sub(r"\s+#.*", "", src[i + 8:src.index("\n}", i) + 2]))
M = {}
for o in bpy.data.objects:
    b = o.name.split("_LOD")[0]
    if o.type != "MESH" or b not in R or o.name.endswith("_LOD1") or b.startswith("Grass_Patch"): continue
    M[b] = (np.array([o.matrix_world @ Vector(c) for c in o.bound_box]), o.matrix_world.translation.copy())
for n, (p, t, fov, W, Hh) in SHOTS.items():
    q = np.array((Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_matrix()); a = math.tan(math.radians(fov) / 2); b = a * Hh / W; T = {}
    for k, (v, c) in M.items():
        l = (v - np.array(p)) @ q; z = -l[:, 2]
        if np.stack([l[:, 0] > z * a, -l[:, 0] > z * a, l[:, 1] > z * b, -l[:, 1] > z * b, z < .1], 1).all(0).any(): continue
        r = R[k]; g = "crowd" if k.endswith("Cards") else "ground" if k.startswith(("Ground", "Pitch", "Wicket", "Grass")) else "stadium"; e = T.setdefault(g, [0, 0, 0])
        e[0] += 1; e[1] += len(r["materials"]); e[2] += r["lod1"] if r["lod1"] and (c - Vector(p)).length > r["lod1_from_m"] else r["lod0"]
    print("VIEW %-14s" % n, "  ".join("%s: %d pieces, %d draws, %d tris" % (g, *e) for g, e in sorted(T.items())))
