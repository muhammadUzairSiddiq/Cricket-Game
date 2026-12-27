"""
Crowd sprites: invented people from the CC0 MakeHuman base, posed and rendered with alpha.

BLENDER_USER_RESOURCES=<own copy of the MPFB profile>
blender --background --python crowd_people.py -- <out folder> <first person> <last person> [cell height px]
Writes p00_f0.png ... one image per person and frame. crowd_atlas.py packs them.
Nobody here is a real person: every body and face comes from random slider values.
"""
import bpy, sys, os, math, random, importlib
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index("--") + 1:]
OUT, FIRST, LAST = A[0], int(A[1]), int(A[2])
PXH = int(A[3]) if len(A) > 3 and A[3].isdigit() else 256
SVC = "bl_ext.user_default.mpfb.services."
HS = importlib.import_module(SVC + "humanservice").HumanService
TS = importlib.import_module(SVC + "targetservice").TargetService
DATA = os.path.join(os.environ["BLENDER_USER_RESOURCES"], "extensions/.user/user_default/mpfb/data/").replace("\\", "/")

# gender, age (0.19 child, 0.5 adult, 1 old), weight, race (african, asian, caucasian), clothes, hair, hat, garment tint, name for notes
M, F_ = 1.0, 0.0
C, E_, H = "male_casualsuit0%d", "male_elegantsuit01", "female_casualsuit0%d"
STRAW, WHITE, NAVY, RED, GREEN = (.80, .66, .42), (.86, .86, .84), (.05, .07, .16), (.55, .06, .06), (.05, .22, .10)
PEOPLE = [
    (M, .55, .55, (0, 0, 1), C % 1, "short01", None, None), (M, .72, .70, (0, 0, 1), E_, "short02", ("fedora01", STRAW), None),
    (F_, .50, .45, (0, 0, 1), H % 1, "long01", None, None), (M, .45, .50, (0, .25, .75), C % 2, "short03", None, (.55, .70, .90)),
    (F_, .55, .55, (0, .3, .7), H % 1, "long01", None, (.95, .82, .35)), (M, .50, .60, (1, 0, 0), C % 3, "afro01", None, None),
    (M, .85, .60, (0, 0, 1), C % 4, "short04", ("fedora_cocked", WHITE), WHITE), (F_, .45, .45, (1, 0, 0), H % 1, "afro01", None, (.85, .30, .15)),
    (M, .50, .50, (0, .4, .6), C % 5, "short01", None, None), (F_, .72, .62, (0, 0, 1), H % 1, "long01", ("fedora01", (.88, .80, .70)), (.86, .80, .72)),
    (M, .40, .45, (0, 0, 1), C % 6, "short02", None, RED), (F_, .48, .40, (0, 1, 0), H % 1, "short02", None, (.90, .92, .95)),
    (M, .21, .50, (0, 0, 1), C % 1, "short03", None, (.95, .60, .20)), (F_, .20, .45, (0, .3, .7), H % 2, "long01", None, (.90, .45, .60)),
    (M, .62, .75, (0, .35, .65), C % 2, "short04", None, WHITE), (M, .52, .55, (0, 1, 0), C % 3, "short01", None, (.70, .80, .95)),
    (F_, .60, .60, (.6, 0, .4), H % 1, "afro01", None, (.60, .75, .55)), (M, .80, .55, (.5, 0, .5), E_, "short02", None, (.75, .72, .66)),
    (M, .48, .65, (0, 0, 1), C % 4, "short01", ("fedora01", NAVY), (.45, .55, .80)), (F_, .40, .50, (0, 0, 1), H % 2, "long01", None, (.95, .95, .92)),
    (M, .23, .45, (1, 0, 0), C % 5, "afro01", None, (.90, .85, .30)), (M, .68, .62, (0, 0, 1), C % 6, "short03", ("fedora_cocked", STRAW), (.88, .90, .95)),
    (F_, .82, .55, (0, .2, .8), H % 1, "short02", None, (.35, .16, .30)), (M, .55, .58, (0, 0, 1), "male_worksuit01", "short04", None, (.95, .85, .10)),
]
FRAMES = ["idle0", "idle1", "clapA", "clapB", "rise", "cheerA", "cheerB", "waveA", "waveB", "standclap"]


def clean():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures):
        for x in list(coll):
            if x.users == 0 or coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
                coll.remove(x)


def shrink(px=512):
    """Crowd pixels are small: keep textures small in memory."""
    for im in bpy.data.images:
        if im.size[0] > px and im.type == "IMAGE":
            im.scale(px, max(1, px * im.size[1] // im.size[0]))


def upper_mask(ob, H):
    """Point attribute Up: 1 on garment pieces above the waist (shirt, jacket), 0 on trousers."""
    me = ob.data; par = list(range(len(me.vertices)))
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for e in me.edges:
        a, b = f(e.vertices[0]), f(e.vertices[1])
        if a != b: par[a] = b
    z = {}
    for v in me.vertices: z.setdefault(f(v.index), []).append((ob.matrix_world @ v.co).z)
    up = {k: float(sum(q) / len(q) > H * .60) for k, q in z.items()}
    at = me.attributes.new("Up", "FLOAT", "POINT")
    at.data.foreach_set("value", [up[f(i)] for i in range(len(me.vertices))])


def tint(ob, col, k=0.85, part=None):
    for s in ob.material_slots:
        nt = s.material.node_tree
        for n in nt.nodes:
            for i in n.inputs:
                if i.name in ("Base Color", "diffuseColor", "Diffuse Color", "Color") and i.is_linked and n.type in ("BSDF_PRINCIPLED", "GROUP"):
                    src = i.links[0].from_socket
                    bw, mx = nt.nodes.new("ShaderNodeRGBToBW"), nt.nodes.new("ShaderNodeMix")
                    gm = nt.nodes.new("ShaderNodeMapRange"); gm.inputs[1].default_value, gm.inputs[2].default_value = 0.0, 0.35
                    gm.inputs[3].default_value, gm.inputs[4].default_value = 0.35, 1.0
                    mu = nt.nodes.new("ShaderNodeVectorMath"); mu.operation = "SCALE"; mu.inputs[0].default_value = col
                    mx.data_type = "RGBA"; mx.inputs[0].default_value = k
                    nt.links.new(src, bw.inputs[0]); nt.links.new(bw.outputs[0], gm.inputs[0]); nt.links.new(gm.outputs[0], mu.inputs["Scale"])
                    nt.links.new(src, mx.inputs[6]); nt.links.new(mu.outputs[0], mx.inputs[7])
                    if part is not None:                                             # only the shirt (1) or only the trousers (0)
                        q, z = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMapRange"); q.attribute_name = "Up"
                        z.inputs[3].default_value, z.inputs[4].default_value = (0, k) if part else (k, 0)
                        nt.links.new(q.outputs["Fac"], z.inputs[0]); nt.links.new(z.outputs[0], mx.inputs[0])
                    nt.links.new(mx.outputs[2], i)
                    return


PEOPLE_G = [1.0]


def make(i):
    PEOPLE_G[0] = PEOPLE[i][0]
    g, age, wt, (af, asi, cau), cl, hair, hat, col = PEOPLE[i]
    random.seed(100 + i)
    t = af + asi + cau
    b = HS.create_human(macro_detail_dict=dict(gender=g, age=age, muscle=random.uniform(.35, .6), weight=wt, proportions=random.uniform(.4, .7), height=random.uniform(.4, .65),
                        cupsize=.5, firmness=.5, race=dict(asian=asi / t, caucasian=cau / t, african=af / t)))
    b.name = "Body"
    TS.bake_targets(b)
    HS.add_builtin_rig(b, "game_engine")
    rig = b.parent
    race = "african" if af > .5 else "asian" if asi > .5 else "caucasian"
    ag = "old" if age > .7 else "middleage" if age > .52 else "young"
    sx = "male" if g > .5 else "female"
    folder = DATA + "skins/%s_%s_%s/" % (ag, race, sx)
    mats = [f for f in os.listdir(folder) if f.endswith(".mhmat")]
    HS.set_character_skin(folder + mats[0], b, skin_type="GAMEENGINE")
    add = lambda kind, sub, name: HS.add_mhclo_asset(DATA + "%s/%s/%s.mhclo" % (sub, name, name), b, asset_type=kind, subdiv_levels=0, material_type="GAMEENGINE")
    add("Eyes", "eyes", "low-poly")
    d = add("Clothes", "clothes", cl)
    casual = "casual" in cl
    if casual:
        upper_mask(d, max((b.matrix_world @ v.co).z for v in b.data.vertices))
        low = (None, (.55, .46, .32), (.10, .11, .14), None, (.16, .19, .30), (.42, .42, .40))[i % 6]
        if low: tint(d, low, .9, 0)
    if col:
        tint(d, col, .85, 1 if casual else None)
    add("Clothes", "clothes", random.choice(["shoes01", "shoes02", "shoes04"]))
    h = add("Hair", "hair", hair)
    if g > .5 or age < .3:
        tint(h, random.choice([(.05, .03, .02), (.10, .06, .03), (.22, .14, .07)]) if age < .66 else (.55, .54, .52), .9)
    if hat:
        e = add("Clothes", "clothes", hat[0]); tint(e, hat[1], .95)
    shrink()
    return b, rig


def aim(rig, bone, d, roll=None):
    """Turn a bone so that it points along d (armature space)."""
    pb = rig.pose.bones[bone]
    bpy.context.view_layer.update()
    y = (pb.matrix.to_3x3() @ Vector((0, 1, 0))).normalized()
    q = y.rotation_difference(Vector(d).normalized())
    m = Matrix.Translation(pb.head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
    pb.matrix = m
    bpy.context.view_layer.update()


def pose(rig, name, rng, style=0):
    """Person faces -Y. Returns the pelvis height so the feet stay on the ground."""
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    j = lambda s=.06: rng.uniform(-s, s)
    sit = name in ("idle0", "idle1", "clapA", "clapB", "waveA", "waveB")
    lean = {"idle0": -.16, "idle1": .05, "rise": -.55, "cheerA": .05, "cheerB": .12}.get(name, -.06)
    for sp in ("spine_01", "spine_02", "spine_03"):
        aim(rig, sp, (j(.05), lean + j(.03), 1))
    aim(rig, "neck_01", (j(.1), lean - .10, 1)); aim(rig, "head", (j(.16), -.06 if "cheer" not in name else .15, 1))
    for s, k in (("l", 1), ("r", -1)):                                              # l is +X
        if sit:
            aim(rig, "thigh_" + s, (k * ((.18 if PEOPLE_G[0] > .5 else .06) + j(.07)), -1, -.05)); aim(rig, "calf_" + s, (k * j(.12), .10 + j(.2), -1)); aim(rig, "foot_" + s, (k * .15, -1, -.35))
        elif name == "rise":
            aim(rig, "thigh_" + s, (k * .15, -.75, -1)); aim(rig, "calf_" + s, (0, .35, -1))
        else:
            aim(rig, "thigh_" + s, (k * .10, -.03, -1)); aim(rig, "calf_" + s, (k * .03, .05, -1))
        up, lo = {
            "idle0": ((k * .30, -.45, -1), (-k * .35, -1, -.12)), "idle1": ((k * .45, -.25, -1), (-k * .75, -.9, .05)),
            "clapA": ((k * .45, -.55, -.85), (k * -.10, -.9, .75)), "clapB": ((k * .30, -.65, -.85), (-k * .62, -.8, .72)),
            "rise": ((k * .5, -.5, -.9), (k * .1, -.8, -.4)), "cheerA": ((k * .75, -.25, .62), (k * .12, -.15, 1)), "cheerB": ((k * .95, -.25, .30), (-k * .05, -.25, 1)),
            "waveA": ((k * .45, -.2, .9) if k > 0 else (k * .4, -.4, -1), (k * .45, -.1, 1) if k > 0 else (-k * .4, -1, -.1)),
            "waveB": ((k * .35, -.2, .9) if k > 0 else (k * .4, -.4, -1), (-k * .40, -.1, 1) if k > 0 else (-k * .4, -1, -.1)),
            "standclap": ((k * .40, -.55, -.80), (-k * .60, -.8, .78)),
            "stand": ((k * .20, -.05, -1), (k * .06, -.25, -1)),
        }[name]
        if name in ("idle0", "idle1") and style:                                     # hands on knees, arms folded, hand at the chin
            up, lo = {1: ((k * .22, -.55, -1), (k * .06, -1, -.50)), 2: ((k * .36, -.38, -1), (-k * 1, -.55 - .12 * k, .16 + .05 * k)),
                      3: ((k * .14, -.80, -.75), (-k * .28, -.30, 1)) if k > 0 else ((k * .30, -.45, -1), (-k * .55, -1, -.05))}[style]
        J = lambda v: Vector(v) + Vector((j(), j(), j()))
        aim(rig, "clavicle_" + s, (k, .1, -.10 if "cheer" not in name else .30)); aim(rig, "upperarm_" + s, J(up)); aim(rig, "lowerarm_" + s, J(lo))
        aim(rig, "hand_" + s, Vector(lo) + Vector((0, -.05, .05)))


def main():
    sc = bpy.context.scene
    clean()
    os.makedirs(OUT, exist_ok=True)
    r = sc.render
    r.engine, r.film_transparent, r.resolution_x, r.resolution_y, r.resolution_percentage = "CYCLES", True, PXH // 2, PXH, 100
    r.image_settings.color_mode = "RGBA"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = "CPU", 40, False, 3, 12
    sc.cycles.pixel_filter_type, sc.cycles.filter_width = "BLACKMAN_HARRIS", 1.3
    r.use_persistent_data = True
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.80, .88, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .75
    for i in range(FIRST, LAST + 1):
        clean()
        sun = bpy.data.objects.new("S", bpy.data.lights.new("S", "SUN")); sun.data.energy = 2.1; sun.data.angle = .25
        sun.rotation_euler = Vector((.35, -.75, 1.0)).to_track_quat("Z", "Y").to_euler(); sc.collection.objects.link(sun)
        cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); sc.collection.objects.link(cam); sc.camera = cam
        cam.data.type, cam.data.ortho_scale = "ORTHO", 2.3                                # cell = 1.15 m x 2.3 m
        body, rig = make(i)
        rng = random.Random(i)
        dg = bpy.context.evaluated_depsgraph_get
        for f, name in enumerate(FRAMES):
            pose(rig, name, rng, ((i + (name == "idle1") * (1 + i % 3)) % 4))
            sit = name in ("idle0", "idle1", "clapA", "clapB", "waveA", "waveB")
            pel = rig.matrix_world @ rig.pose.bones["pelvis"].head
            fl = min((rig.matrix_world @ rig.pose.bones["foot_" + s].head).z for s in "lr")
            # cell bottom = seat surface - 0.45 m (the floor); a seated pelvis sits 0.10 m above the seat
            z0 = pel.z - .10 - .45 if sit else fl - .09
            cam.location = Vector((pel.x, pel.y - 6, z0 + 1.15 + .35)); cam.rotation_euler = (math.radians(86.6), 0, 0)
            r.filepath = os.path.join(OUT, "p%02d_f%d.png" % (i, f))
            bpy.ops.render.render(write_still=True)
        print("PERSON", i, "ok", flush=True)


if __name__ == "__main__":
    main()
