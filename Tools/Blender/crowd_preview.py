"""
Fills the stadium with its crowd at a moment t (used by render_stadium_v2.py when CROWD is set).

Layer A: every seat, a flat person from stadium_tex/sg_crowd.png; only the texture coordinates change with t.
Layer B: seats of rows 0-3 inside a circle around a point get 550-triangle people.
Layer C: the walkers and stewards of stadium_tex/walkers.json, 2,200 triangles.
The rules in frames() and walker() are the ones to port to the game (shader and a small walker script).
"""
import bpy, glob, json, math, os, random
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "stadium_tex")
OCC, EXC = float(os.environ.get("CROWD_FULL", ".95")), float(os.environ.get("CROWD_EXCITED", ".35"))
FR = 10
CHILD = (12, 13, 20)
D = json.load(open(os.path.join(TEX, "seats.json"))); W = json.load(open(os.path.join(TEX, "walkers.json")))
SECN = {int(k): v for k, v in D["sections"].items()}
S = np.array([q[:8] for q in D["seats"]], float); N = len(S)
rng = np.random.default_rng(3)
person = rng.integers(0, 23, N); ph = rng.random(N); flip = rng.random(N) < .5
pav = np.isin(S[:, 5], [k for k, v in SECN.items() if v.startswith("pav")])
person[pav] = rng.choice((0, 1, 3, 6, 9, 14, 17, 21, 22, 4), pav.sum())
box = np.isin(S[:, 5], [k for k, v in SECN.items() if v.endswith("box")])
full = rng.random(N) < np.where(box, .7, OCC)
for w in W["walkers"]: full[w["seat"]] = False


def frames(t):
    """Atlas frame of every seat at time t. Moods last six seconds and start at a different moment for everybody."""
    k = np.floor(t / 6 + ph * 6).astype(int)
    r = np.modf(np.abs(np.sin((np.arange(N) * 12.9898 + k * 78.233)) * 43758.5453))[0]
    c, u, v = .5 * EXC, .78 * EXC, .90 * EXC
    f = (np.floor(t / (3 + 2 * ph) + ph * 7) % 2).astype(int)
    f = np.where(r < v, 7 + (np.floor(t * 2.2 + ph * 2) % 2).astype(int), f)
    f = np.where(r < u, 5 + (np.floor(t * 2.6 + ph * 2) % 2).astype(int), f)
    f = np.where((r < u) & (ph < .3), 9, f)
    return np.where(r < c, 2 + (np.floor(t * 5 + ph * 2) % 2).astype(int), f)


def sprite_material():
    m = bpy.data.materials.new("SG_Crowd"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); A = lambda t: nt.nodes.new("ShaderNode" + t); L = nt.links.new
    out, mix, tr, add, df, tl, tx, tn, mu = A("OutputMaterial"), A("MixShader"), A("BsdfTransparent"), A("MixShader"), A("BsdfDiffuse"), A("BsdfTranslucent"), A("TexImage"), A("VertexColor"), A("Mix")
    tx.image = bpy.data.images.load(os.path.join(TEX, "sg_crowd.png")); tx.extension = "CLIP"
    tn.layer_name = "Tint"; mu.data_type, mu.blend_type = "RGBA", "MULTIPLY"; mu.inputs[0].default_value = 1; add.inputs[0].default_value = .45
    L(tx.outputs[0], mu.inputs[6]); L(tn.outputs[0], mu.inputs[7]); L(mu.outputs[2], df.inputs[0]); L(mu.outputs[2], tl.inputs[0])
    L(df.outputs[0], add.inputs[1]); L(tl.outputs[0], add.inputs[2]); L(tx.outputs[1], mix.inputs[0]); L(tr.outputs[0], mix.inputs[1]); L(add.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs[0])
    return m


class Crowd:
    def __init__(self, folder3d=None, near=None, radius=0):
        self.col = bpy.data.collections.new("Crowd"); bpy.context.scene.collection.children.link(self.col)
        self.rigs, self.cache, self.live = {}, {}, []
        for p in sorted(glob.glob(os.path.join(folder3d, "crowd3d_*.blend"))) if folder3d else []:
            i = int(p[-8:-6])
            with bpy.data.libraries.load(p) as (src, dst):
                dst.objects = [o for o in src.objects if o[:4] in ("Rig_", "C_%02d" % i, "B_%02d" % i)]; dst.actions = src.actions
            acts = {a.name.split(".")[0]: a for a in dst.actions}
            ob = {o.name.split(".")[0][:1]: o for o in dst.objects}
            hold = bpy.data.collections.get("Hold") or bpy.data.collections.new("Hold")
            if hold.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(hold)
            for o in dst.objects: hold.objects.link(o); o.hide_render = True
            self.rigs[i] = (ob["R"], ob["C"], ob["B"], acts)
        self.near = []
        shown = full.copy()
        if self.rigs and near is not None:
            d = np.hypot(S[:, 0] - near[0], S[:, 1] - near[1])
            self.near = list(np.where(full & (d < radius) & (S[:, 6] < 4) & (S[:, 2] < 3))[0]); shown[self.near] = False
        self.idx = np.where(shown)[0]
        s = S[self.idx]; n = len(s); g = np.random.default_rng(4)
        k = g.uniform(.94, 1.04, n); fw = .06 + g.uniform(-.05, .05, n); j = g.uniform(-.05, .05, n); z = s[:, 2] - .45 + g.uniform(-.03, .02, n)
        sx, sy = -s[:, 4], s[:, 3]
        cx, cy = s[:, 0] + sx * j + s[:, 3] * fw, s[:, 1] + sy * j + s[:, 4] * fw
        hw, h = .575 * k, 2.3 * k
        V = np.stack([np.stack([cx + a * sx * hw, cy + a * sy * hw, z + b * h], 1) for a, b in ((-1, 0), (1, 0), (1, 1), (-1, 1))], 1).reshape(-1, 3)
        me = bpy.data.meshes.new("CrowdFlat"); me.vertices.add(4 * n); me.vertices.foreach_set("co", V.ravel()); me.loops.add(4 * n); me.loops.foreach_set("vertex_index", np.arange(4 * n))
        me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(n) * 4); me.update(calc_edges=True)
        me.uv_layers.new(name="UVMap")
        b_ = g.uniform(.80, 1.12, n)[:, None] * np.c_[g.uniform(.93, 1.05, n), np.ones(n), g.uniform(.93, 1.07, n)]
        me.color_attributes.new("Tint", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.repeat(np.c_[b_, np.ones(n)], 4, 0).ravel())
        me.materials.append(sprite_material())
        self.flat = bpy.data.objects.new("CrowdFlat", me); self.col.objects.link(self.flat)
        tm = bpy.data.meshes.new("Tray"); v, f = [], []
        def bx(x, y, z, a, b, c):
            q = len(v); v.extend((x + i * a, y + j_ * b, z + k_ * c) for k_ in (0, 1) for i, j_ in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
            f.extend(tuple(q + e for e in r) for r in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)))
        bx(0, -.06, .02, .17, .11, .035); bx(-.08, -.06, .05, .037, .037, .12); bx(.08, -.06, .05, .037, .037, .12)
        tm.from_pydata(v, [], f); mt = bpy.data.materials.new("Tray"); mt.use_nodes = True; mt.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.75, .66, .5, 1); tm.materials.append(mt); self.tray = tm

    def mesh(self, i, kind, act, fr):
        i = i if i in self.rigs else sorted(self.rigs)[i % len(self.rigs)]
        key = (i, kind, act, int(fr))
        if key not in self.cache:
            rig, c, b, acts = self.rigs[i]; o = c if kind == "C" else b
            rig.animation_data_create(); rig.animation_data.action = acts[act]; rig.animation_data.action_slot = acts[act].slots[0]
            bpy.context.scene.frame_set(int(fr)); dg = bpy.context.evaluated_depsgraph_get()
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg); me.transform(o.matrix_world)
            h = (rig.matrix_world @ rig.pose.bones["hand_l"].tail + rig.matrix_world @ rig.pose.bones["hand_r"].tail) / 2
            p = rig.matrix_world @ rig.pose.bones["pelvis"].head
            me.transform(Matrix.Translation((-p.x, -p.y, 0)))
            self.cache[key] = (me, h - Vector((p.x, p.y, 0)))
        return self.cache[key]

    def put(self, i, kind, act, fr, pos, face, tray=False):
        me, hand = self.mesh(i, kind, act, fr)
        o = bpy.data.objects.new("P", me); self.col.objects.link(o); self.live.append(o)
        o.matrix_world = Matrix.Translation(pos) @ Matrix.Rotation(math.atan2(face[1], face[0]) + math.pi / 2, 4, "Z")
        if tray:
            q = bpy.data.objects.new("T", self.tray); self.col.objects.link(q); self.live.append(q); q.matrix_world = o.matrix_world @ Matrix.Translation(hand)

    def walker(self, w, t):
        t %= W["loop_seconds"]; P = [Vector(p) for p in w["path"]]; s = S[w["seat"]]; f = (s[3], s[4]); i = w["person"]
        seg = [((b - a).length, W["speed_flat"] * .7 if k == 0 else W["speed_stairs"] if k == 1 else W["speed_flat"]) for k, (a, b) in enumerate(zip(P, P[1:]))]
        dur = sum(l / v for l, v in seg)
        def go(u, back):
            u = dur - u if back else u; dist = 0
            for (l, v), a, b in zip(seg, P, P[1:]):
                if u <= l / v:
                    q = u * v / max(l, .01); d = (a - b) if back else (b - a); dist += u * v
                    self.put(i, "C", "WalkCarry" if back and w["carry"] else "Walk", int((-dist if back else dist) / (.8 if v < 1 else 1.3) * 8 % 8) * 3, a.lerp(b, q), d, back and w["carry"]); return
                u -= l / v; dist += l
        a, b = w["leave"], w["back"]
        if a <= t < a + .75: self.put(i, "C", "StandUp", (t - a) * 24, P[0], f)
        elif a + .75 <= t < a + .75 + dur: go(t - a - .75, False)
        elif a + .75 + dur <= t < b: pass
        elif b <= t < b + dur: go(t - b, True)
        elif b + dur <= t < b + dur + .75: self.put(i, "C", "SitDown", (t - b - dur) * 24, P[0], f)
        else: self.put(i, "C", "SitIdle", int((t * 8 + i * 5) % 16) * 3, P[0], f)

    def at(self, t):
        for o in self.live: bpy.data.objects.remove(o)
        self.live = []
        f = frames(t); c = person * FR + f
        u0, v1 = (c % 16) / 16, 1 - (c // 16) / 16
        a, b = np.where(flip, u0 + 1 / 16, u0), np.where(flip, u0, u0 + 1 / 16)
        uv = np.stack([a, v1 - 1 / 16, b, v1 - 1 / 16, b, v1, a, v1], 1)[self.idx]
        self.flat.data.uv_layers[0].data.foreach_set("uv", uv.ravel().astype("f")); self.flat.data.update()
        if self.rigs:
            for k in self.near:
                x, y, z, fx, fy = S[k][:5]; q = f[k]
                act, fr = ("SitIdle", int((t * 8 + ph[k] * 16) % 16) * 3) if q in (0, 1, 7, 8) else ("Clap", int((t * 30 + ph[k] * 12) % 12) // 3 * 3) if q in (2, 3) else ("Cheer", int((t * 24 + ph[k] * 20) % 20) // 4 * 4)
                self.put(int(person[k]), "B", act, fr, (x, y, z - .42), (fx, fy))
            for w in W["walkers"]: self.walker(w, t)
            for s in W["stewards"]: self.put(s["person"], "C", "StandUp", 18, s["pos"], s["face"])
        return dict(flat=len(self.idx), near=len(self.near), full=len(self.live))
