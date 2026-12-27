"""
3D spectators: layer B (near rows, about 550 triangles) and layer C (walkers, about 2,200 triangles).

BLENDER_USER_RESOURCES=<own copy of the MPFB profile>
blender --background --python crowd_3d.py -- <out folder> <first> <last>
Per person: crowd3d_NN.blend with C_NN and B_NN (same skeleton, same 512 texture) and the actions
Walk (24 frames, loop), WalkCarry, StandUp (18), SitDown (18), SitIdle (48, loop), Clap (12, loop), Cheer (20, loop).
Uses the people and poses of crowd_people.py, so the 3D people match the flat ones.
"""
import bpy, math, os, random, sys
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crowd_people as cp
OUT, FIRST, LAST = cp.OUT, cp.FIRST, cp.LAST
TRI_C, TRI_B, TEXPX = (900, 260, 1040), (330, 50, 220), 512          # head, both hands, body
FPS = 24
sc = bpy.context.scene


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def join_flat(body):
    """One mesh of everything visible, modifiers other than the armature applied, vertex groups kept."""
    rig = body.parent
    parts = [o for o in rig.children_recursive if o.type == "MESH"]
    res = []
    for o in parts:
        for m in list(o.modifiers):
            if m.type == "ARMATURE":
                o.modifiers.remove(m)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        n = bpy.data.objects.new("part", me); sc.collection.objects.link(n)
        n.matrix_world = o.matrix_world
        for g in o.vertex_groups:
            n.vertex_groups.new(name=g.name)
        res.append(n)
    for o in parts:
        o.hide_render = True; o.hide_set(True)
    bpy.ops.object.select_all(action="DESELECT")
    for n in res:
        uv = n.data.uv_layers.active or (n.data.uv_layers[0] if n.data.uv_layers else None)
        if uv: uv.name = "Src"
        n.select_set(True)
    bpy.context.view_layer.objects.active = res[0]
    bpy.ops.object.join()
    hi = bpy.context.view_layer.objects.active; hi.name = "Hi"
    return hi, rig


def hidden_faces(hi):
    """Head faces nobody can see: mouth cavity, eye sockets, scalp under hair or a hat. Rays leave each face in five directions."""
    from mathutils.bvhtree import BVHTree
    me = hi.data; tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    top = max(v.co.z for v in me.vertices); res = set()
    for p in me.polygons:
        if p.center.z < top - .36: continue
        n = p.normal; t = n.orthogonal().normalized(); u = n.cross(t)
        if all(tree.ray_cast(p.center + d.normalized() * .0012, d.normalized(), .25)[0] is not None for d in (n, n + t * .8, n - t * .8, n + u * .8, n - u * .8)):
            res.add(p.index)
    return res


def lighter(hi, name, split):
    """Head, hands and the rest are reduced separately, so the few triangles go where people look: the face."""
    gi = {g.index: g.name for g in hi.vertex_groups}
    def zone(v):
        w = {}
        for g in v.groups:
            n = gi[g.group]; k = 0 if n.startswith(("head", "neck")) else 1 if n.startswith(("hand", "thumb", "index", "middle", "ring", "pinky")) else 2
            if k == 2 and not n.startswith(("spine", "clavicle", "upperarm", "lowerarm", "thigh", "calf", "foot", "ball", "pelvis", "Root", "root")): continue
            w[k] = w.get(k, 0) + g.weight
        return max(w, key=w.get) if w else 2
    zones = [zone(v) for v in hi.data.vertices]
    gone = hidden_faces(hi)
    parts = []
    for k, n in enumerate(split):
        o = hi.copy(); o.data = hi.data.copy(); o.name = name + "_%d" % k; sc.collection.objects.link(o)
        import bmesh
        bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
        dead = [f for f in bm.faces if min(zones[v.index] for v in f.verts) != k or f.index in gone]
        bmesh.ops.delete(bm, geom=dead, context="FACES"); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005); bm.to_mesh(o.data); bm.free()
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        for _ in range(4):
            t = tris(o.data)
            if t <= n * 1.03: break
            m = o.modifiers.new("d", "DECIMATE"); m.ratio = n / t; m.use_collapse_triangulate = True; m.use_symmetry = False
            bpy.ops.object.modifier_apply(modifier="d")
        parts.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[2]; bpy.ops.object.join()
    lo = bpy.context.view_layer.objects.active; lo.name = name
    return lo


def bake(hi, lo, png):
    me = lo.data
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    bpy.ops.object.select_all(action="DESELECT"); lo.select_set(True); bpy.context.view_layer.objects.active = lo
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=.006, area_weight=.3)
    bpy.ops.object.mode_set(mode="OBJECT")
    im = bpy.data.images.new(os.path.basename(png), TEXPX, TEXPX); im.filepath_raw = png; im.file_format = "PNG"
    mt = bpy.data.materials.new(lo.name); mt.use_nodes = True
    t = mt.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im; mt.node_tree.nodes.active = t
    me.materials.clear(); me.materials.append(mt)
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    hi.select_set(True)
    sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.device = "CPU"
    b = sc.render.bake; b.use_selected_to_active, b.cage_extrusion, b.max_ray_distance, b.margin = True, .035, .09, 6
    b.use_pass_direct = b.use_pass_indirect = False; b.use_pass_color = True
    bpy.ops.object.bake(type="DIFFUSE")
    im.save()
    bs = next(n for n in mt.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); bs.inputs["Roughness"].default_value = .8
    mt.node_tree.links.new(t.outputs[0], bs.inputs["Base Color"])
    for p in me.polygons: p.use_smooth = True
    return im


def skin(o, rig):
    keep = {b.name for b in rig.data.bones}
    for g in list(o.vertex_groups):
        if g.name not in keep: o.vertex_groups.remove(g)
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=2 if o.name.startswith("B_") else 4)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    mw = o.matrix_world.copy(); o.parent = rig; o.matrix_world = mw
    m = o.modifiers.new("Armature", "ARMATURE"); m.object = rig


def key(rig, f, height=None):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.keyframe_insert("rotation_quaternion", frame=f)
        if pb.name in ("pelvis", "Root", "root"): pb.keyframe_insert("location", frame=f)


def ground(rig, z_floor=0.0):
    """Lift or lower the pelvis so that the lower foot stands on the floor."""
    bpy.context.view_layer.update()
    z = min((rig.pose.bones["ball_" + s].tail if "ball_" + s in rig.pose.bones else rig.pose.bones["foot_" + s].tail).z for s in "lr")
    pb = rig.pose.bones["pelvis"]
    pb.matrix = Matrix.Translation((0, 0, z_floor + rig["floor"] - z)) @ pb.matrix
    bpy.context.view_layer.update()


def reset(rig):
    for pb in rig.pose.bones: pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()


def walk(rig, u, carry=False):
    """u = 0..1 over two steps. The person walks towards -Y; stride 1.35 m a cycle."""
    reset(rig)
    a = 2 * math.pi * u
    for sp in ("spine_01", "spine_02", "spine_03"):
        cp.aim(rig, sp, (.02 * math.sin(a), -.05, 1))
    cp.aim(rig, "neck_01", (0, -.16, 1)); cp.aim(rig, "head", (0, -.08, 1))
    for s, k, ph in (("l", 1, 0), ("r", -1, math.pi)):
        q = a + ph
        th = .02 + .42 * math.sin(q)                               # thigh forward is towards -Y
        kn = .10 + .95 * max(0, math.cos(q)) ** 1.5 * (1 if math.cos(q) > 0 else 0) + .10 * max(0, -math.cos(q))
        d = lambda ang: (k * .035, -math.sin(ang), -math.cos(ang))
        cp.aim(rig, "thigh_" + s, d(th + .10)); cp.aim(rig, "calf_" + s, d(th + .10 - kn))
        pitch = -.18 + .35 * max(0, math.sin(q)) - .75 * max(0, -math.sin(q - .3)) * max(0, math.cos(q) * .5 + .5)
        cp.aim(rig, "foot_" + s, (k * .10, -1, -.45 + pitch * .8))
        sw = -.38 * math.sin(q)
        cp.aim(rig, "clavicle_" + s, (k, .1, -.10))
        if carry:
            cp.aim(rig, "upperarm_" + s, (k * .22, -.18, -1)); cp.aim(rig, "lowerarm_" + s, (-k * .12, -1, .16)); cp.aim(rig, "hand_" + s, (0, -1, .1))
        else:
            cp.aim(rig, "upperarm_" + s, (k * .20, -math.sin(sw), -math.cos(sw))); cp.aim(rig, "lowerarm_" + s, (k * .06, -math.sin(sw + .38), -math.cos(sw + .38)))
            cp.aim(rig, "hand_" + s, (k * .02, -math.sin(sw + .45), -1))
    ground(rig)


def action(rig, name):
    rig.animation_data_create()
    ac = bpy.data.actions.new(name); ac.use_fake_user = True
    rig.animation_data.action = ac
    return ac


def actions(rig, i):
    for nm, c in (("Walk", False), ("WalkCarry", True)):
        action(rig, nm)
        for f in range(0, 25, 3):
            walk(rig, f / 24, c); key(rig, f)
    rng = lambda: random.Random(i)
    def take(nm, seq, seated0=True):
        action(rig, nm)
        for f, p in seq:
            reset(rig); cp.pose(rig, p, rng()); ground(rig); key(rig, f)
    take("StandUp", ((0, "idle0"), (8, "rise"), (18, "stand"))); take("SitDown", ((0, "stand"), (10, "rise"), (18, "idle0")))
    take("SitIdle", ((0, "idle0"), (22, "idle1"), (48, "idle0"))); take("Clap", ((0, "clapA"), (6, "clapB"), (12, "clapA"))); take("Cheer", ((0, "cheerA"), (10, "cheerB"), (20, "cheerA")))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for i in range(FIRST, LAST + 1):
        cp.clean()
        for a in list(bpy.data.actions): bpy.data.actions.remove(a)
        body, rig = cp.make(i)
        bpy.context.view_layer.update()
        hi, rig = join_flat(body)
        c, b = lighter(hi, "C_%02d" % i, TRI_C), lighter(hi, "B_%02d" % i, TRI_B)
        for o in (c, b): bake(hi, o, os.path.join(OUT, "%s.png" % o.name).replace("\\", "/"))
        for o in (c, b): skin(o, rig)
        bpy.data.objects.remove(hi)
        for o in [o for o in rig.children_recursive if o.type == "MESH" and o not in (c, b)]: bpy.data.objects.remove(o)
        rig.name = "Rig_%02d" % i
        reset(rig)
        rig["floor"] = min((rig.pose.bones["ball_" + s].tail if "ball_" + s in rig.pose.bones else rig.pose.bones["foot_" + s].tail).z for s in "lr")
        actions(rig, i)
        rig.animation_data.action = bpy.data.actions["Walk"]
        for x in list(bpy.data.meshes) + list(bpy.data.materials) + list(bpy.data.images):
            if x.users == 0: (bpy.data.meshes if isinstance(x, bpy.types.Mesh) else bpy.data.materials if isinstance(x, bpy.types.Material) else bpy.data.images).remove(x)
        b.location.x = 0
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "crowd3d_%02d.blend" % i))
        print("P3D", i, "C", tris(c.data), "B", tris(b.data), "bones", len(rig.data.bones), flush=True)
