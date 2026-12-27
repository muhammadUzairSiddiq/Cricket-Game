"""Player generator on the MPFB / MakeHuman base: --player ID picks an entry of players.json (default faris). All players are invented.
Run with BLENDER_USER_RESOURCES=D:/Tools/Blender/mpfb_profile
  blender --background --python build_hero.py -- --out DIR [--shots front,threequarter,...] [--px 1080] [--spp 96] [--bald]"""
import bpy, sys, math, importlib, os, json
import numpy as np
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d: A[A.index(k) + 1] if k in A else d
OUT = opt("--out", "D:/Cricket-Game/Previews/Models"); PX = int(opt("--px", "1080")); SPP = int(opt("--spp", "96"))
PID = opt("--player", "faris"); PL = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else "D:/Cricket-Game/Tools/Blender", "players.json"), encoding="utf8"))[PID]
assert PL.get("status") != "to design", PID + " has no face in players.json yet"
FILE = PL["name"].split()[0]; SK_, HR, BE, BR = PL.get("skin", {}), PL["hair"], {"len": 1., "dens": 1., "shade": 1., "line": 0., **PL.get("beard", {})}, {"width": 1., "lift": 0., "count": 5200, **PL.get("brow", {})}
P = "bl_ext.user_default.mpfb.services."
HS = importlib.import_module(P + "humanservice").HumanService
TS = importlib.import_module(P + "targetservice").TargetService
FS = importlib.import_module(P + "faceservice").FaceService
DATA = "D:/Tools/Blender/mpfb_profile/extensions/.user/user_default/mpfb/data/"
TG = "D:/Tools/Blender/mpfb_profile/extensions/user_default/mpfb/data/targets/"
for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- who he is
MACRO = dict(gender=1.0, age=.52, muscle=.68, weight=.44, proportions=.72, height=.50, cupsize=.5, firmness=.5,
             race=dict(asian=.22, caucasian=.60, african=.18))
# "both" sides are written once, as e-...
# MASTER is the head on which the groom and skin masks were drawn. Never change it: masks travel to other heads by vertex number.
MASTER = {
    "head/head-rectangular": .45, "head/head-triangular": .12, "head/head-diamond": .15, "head/head-fat-decr": .10, "head/head-scale-horiz-decr": .10,
    "chin/chin-width-incr": .30, "chin/chin-bones-incr": .65, "chin/chin-prominent-incr": .25, "chin/chin-jaw-drop-incr": .15,
    "cheek/e-cheek-bones-incr": .55, "cheek/e-cheek-volume-decr": .45, "cheek/e-cheek-inner-decr": .15,
    "forehead/forehead-temple-decr": .10,
    "nose/nose-hump-incr": .30, "nose/nose-scale-vert-incr": .15, "nose/nose-width1-decr": .15, "nose/nose-point-width-incr": .15, "nose/nose-flaring-incr": .15,
    "mouth/mouth-lowerlip-volume-decr": .35, "mouth/mouth-upperlip-volume-decr": .35, "mouth/mouth-lowerlip-height-decr": .40, "mouth/mouth-scale-vert-decr": .20, "mouth/mouth-cupidsbow-incr": .30,
    "eyebrows/eyebrows-trans-down": .30, "eyebrows/eyebrows-trans-forward": .25,
    "eyes/e-eye-corner2-up": .20, "eyes/e-eye-eyefold-down": .05, "eyes/e-eye-height2-incr": .10, "eyes/e-eye-scale-decr": .05,
    "ears/e-ear-scale-decr": .15, "ears/e-ear-wing-decr": .30, "neck/neck-scale-horiz-incr": .30, "neck/neck-scale-depth-incr": .15,
}
FACE = dict(MASTER)
FACE.update({"head/head-scale-vert-decr": .18, "head/head-oval": .27, "head/head-rectangular": .08, "head/head-triangular": 0, "head/head-invertedtriangular": .28, "head/head-fat-decr": .25,
    "chin/chin-width-incr": 0, "chin/chin-bones-incr": .40, "chin/chin-jaw-drop-incr": 0, "chin/chin-height-decr": .15, "cheek/e-cheek-volume-decr": .38, "cheek/e-cheek-bones-incr": .50, "cheek/e-cheek-inner-decr": .05,
    "forehead/forehead-temple-decr": .50, "forehead/forehead-trans-backward": .15, "eyes/e-eye-scale-decr": 0, "eyes/e-eye-scale-incr": .55, "eyes/e-eye-height2-incr": .02, "mouth/mouth-scale-horiz-decr": .25, "ears/e-ear-lobe-decr": .9})
if "face" in PL: FACE = PL["face"]
NK = Vector((0, 0, 0)); FLOOR = 0.; TALL = 0.
def body_height(b): g = b.vertex_groups["body"].index; z = [v.co.z for v in b.data.vertices if any(e.group == g for e in v.groups)]; return max(z) - min(z), min(z)
def solve_height(m):
    """The height slider that gives the player's real height."""
    m = dict(MACRO, **m); h = [.5, .7]; f = []
    for i in range(4):
        if i > 1: h.append(min(1., max(0., h[-1] + (PL["height"] - f[-1]) * (h[-1] - h[-2]) / (f[-1] - f[-2] or 1))))
        m["height"] = h[i]; b = HS.create_human(macro_detail_dict=m); TS.bake_targets(b); f.append(body_height(b)[0]); bpy.data.objects.remove(b)
    i = min(range(4), key=lambda i: abs(f[i] - PL["height"])); m["height"] = h[i]; print("INFO_ height slider %.3f gives %.3f m" % (h[i], f[i])); return m
def bare(face, macro=MACRO):
    b = HS.create_human(macro_detail_dict=macro)
    for k, v in face.items():
        d, n = k.split("/")
        for m in ([n.replace("e-", "l-", 1), n.replace("e-", "r-", 1)] if n.startswith("e-") else [n]):
            if v: TS.load_target(b, f"{TG}{d}/{m}.target.gz", weight=v, name=m)
    TS.bake_targets(b); return b
CO = lambda b: np.array([v.co for v in b.data.vertices])
def make_human():
    global MASTER_CO
    b = bare(MASTER); MASTER_CO = CO(b); bpy.data.objects.remove(b); b = bare(FACE, solve_height(PL["macro"]) if "macro" in PL else MACRO)
    for kind, f in (("Eyes", "eyes/high-poly/high-poly.mhclo"), ("Eyelashes", "eyelashes/mindfront_eyelashes_01/mindfront_eyelashes_01.mhclo"),
                    ("Teeth", "teeth/teeth_base/teeth_base.mhclo"), ("Tongue", "tongue/tongue01/tongue01.mhclo")):
        HS.add_mhclo_asset(DATA + f, b, asset_type=kind, subdiv_levels=0, set_up_rigging=False)
    FS.load_targets(b, load_microsoft_visemes=False, load_meta_visemes=False, load_arkit_faceunits=True)
    FS.interpolate_targets(b)
    for o in bpy.data.objects:
        if "teeth" in o.name:                                              # a wider arch, so no black gap at the corners
            kb = o.data.shape_keys.key_blocks; low = [i for i, (p, q) in enumerate(zip(kb[0].data, kb["jawOpen"].data)) if (p.co - q.co).length > .002]; print("INFO_ lower teeth vertices", len(low), "of", len(kb[0].data))
            ls = set(low); up_ = [i for i in range(len(kb[0].data)) if i not in ls]; z0 = float(np.quantile([kb[0].data[i].co.z for i in up_], .80))
            kb0 = [tuple(p.co) for p in kb[0].data]
            for k in kb:
                for i in up_:                                                # crowns: centre a little shorter, side teeth taller, fuller and further forward
                    c = k.data[i].co; ax = abs(kb0[i][0]); f = float(ss(.005, .019, np.array(ax))); c.z = z0 + (c.z - z0) * (1.15 + .22 * f) - .0007 * f; c.y -= .0012 * f; c.x *= .93 + .13 * f
                for i in low: k.data[i].co.z -= .0040; k.data[i].co.y += .0020      # the lower row sits lower and behind the upper one
                for p in k.data: p.co.x *= 1.14; p.co.y += .0012
            t = N("Teeth"); im = t.n("ShaderNodeTexImage", image=bpy.data.images.load(DATA + "teeth/teeth_base/teeth.png")); nz = t.n("ShaderNodeTexNoise", i={"Vector": t.n("ShaderNodeTexCoord").outputs["Object"], "Scale": 160.}).outputs[0]
            t.put(t.out.inputs[0], t.n("ShaderNodeBsdfPrincipled", i={"Base Color": t.mix(t.math("POWER", t.n("ShaderNodeAmbientOcclusion", samples=8, i={"Distance": .0022}).outputs["AO"], 1.1), (.20, .095, .065), t.mix(1., im.outputs[0], t.mix(nz, (.70, .62, .49), (.82, .75, .62)), "MULTIPLY")), "Roughness": .20, "Subsurface Weight": .12, "Subsurface Scale": .0008})); o.data.materials.clear(); o.data.materials.append(t.m)
    align(b); return b
def align(b):
    """Moves the player so that the eyes sit where the master's eyes sit; masks, folds, light and camera then fit every head."""
    global NK, FLOOR, TALL, PIVOT
    TALL, f = body_height(b); n = CO(b); M = MASTER_CO; m = len(M); near = lambda q, r_: np.linalg.norm(np.c_[np.abs(M[:, 0]), M[:, 1:]] - np.array(q), axis=1) < r_; D = (n - M)[near((.0288, -.127, 1.623), .022)].mean(0); D[0] = 0
    if "macro" not in PL: D *= 0
    FLOOR = f - D[2]; NK = Vector((n - M - D)[near((0, -.075, 1.437), .035)].mean(0)); NK.x = 0; PIVOT = PIVOT + NK * .3 * bool("macro" in PL)
    if "macro" not in PL: NK = Vector((0, 0, 0))
    print("INFO_ %s: %.3f m tall, moved %s, neck base off by %s mm" % (PL["name"], TALL, D.round(3), [round(v * 1000) for v in NK]))
    for o in bpy.data.objects:
        if o.type != "MESH" or not D.any(): continue
        for t in ([k.data for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else []) + [o.data.vertices]: a = np.empty(len(t) * 3); t.foreach_get("co", a); t.foreach_set("co", (a.reshape(-1, 3) - D).ravel())
        o.data.update()

# ---------------------------------------------------------------- node helpers
class N:
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.t = s.m.node_tree; s.t.nodes.clear()
        s.out = s.t.nodes.new("ShaderNodeOutputMaterial")
    def n(s, kind, **k):
        q = s.t.nodes.new(kind); ins = k.pop("i", {})
        for a, v in k.items(): setattr(q, a, v)
        for a, v in ins.items(): s.put(q.inputs[a], v)
        return q
    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sock)
        elif isinstance(v, bpy.types.Node): s.t.links.new(next(o for o in v.outputs if o.enabled), sock)
        else: sock.default_value = v
    def math(s, op, a, b=0., c=None, clamp=False):
        q = s.n("ShaderNodeMath", operation=op, use_clamp=clamp); s.put(q.inputs[0], a); s.put(q.inputs[1], b)
        if c is not None: s.put(q.inputs[2], c)
        return q.outputs[0]
    def mix(s, f, a, b, mode="MIX"):
        q = s.n("ShaderNodeMix", data_type="RGBA", blend_type=mode); s.put(q.inputs[0], f)
        c = lambda v: (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v
        s.put(q.inputs[6], c(a)); s.put(q.inputs[7], c(b)); return q.outputs[2]
    def ramp(s, v, *stops):
        q = s.n("ShaderNodeValToRGB"); e = q.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for k, (p, c) in zip(e, stops): k.position = p; k.color = (c, c, c, 1) if not isinstance(c, tuple) else (*c, 1)
        s.put(q.inputs[0], v); return q.outputs[0]
    def attr(s, name): return s.n("ShaderNodeAttribute", attribute_name=name)

def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def set_attr(me, name, arr, vec=False):
    a = me.attributes.get(name) or me.attributes.new(name, "FLOAT_VECTOR" if vec else "FLOAT", "POINT")
    a.data.foreach_set("vector" if vec else "value", np.asarray(arr, np.float32).ravel())

# ---------------------------------------------------------------- skin
SKIN_MAP = DATA + "skins/" + SK_.get("map", "middleage_asian_male/middleage_lightskinned_male_diffuse2.png"); TINT = tuple(SK_.get("tint", (.44, .405, .385))); LIP = tuple(SK_.get("lip", (.285, .130, .108)))
def skin_material():
    s = N("Skin"); rest = s.attr("rest").outputs["Vector"]; img = s.n("ShaderNodeTexImage", image=bpy.data.images.load(SKIN_MAP))
    c = s.n("ShaderNodeGamma", i={0: img.outputs[0], 1: 1.10}).outputs[0]
    c = s.mix(1., c, TINT, "MULTIPLY")
    noise = lambda sc, d=4, r=.55: s.n("ShaderNodeTexNoise", i={"Vector": rest, "Scale": sc, "Detail": d, "Roughness": r}).outputs[0]
    c = s.mix(s.math("MULTIPLY", s.ramp(noise(28), (.35, 0.), (.7, 1.)), .35), c, s.mix(1., c, (.80, .72, .68), "MULTIPLY"))     # uneven pigment
    c = s.mix(s.math("MULTIPLY", s.ramp(noise(420, 2), (.45, 0.), (.75, 1.)), .30), c, s.mix(1., c, (.72, .62, .58), "MULTIPLY"))  # fine mottling
    if SK_.get("freckles"):
        fr = s.n("ShaderNodeTexVoronoi", feature="F1", i={"Vector": rest, "Scale": 330., "Randomness": 1.}); spot = s.math("MULTIPLY", s.ramp(fr.outputs[0], (.16, 1.), (.34, 0.)), s.ramp(noise(110, 2), (.46, 0.), (.62, 1.)))
        c = s.mix(s.math("MULTIPLY", spot, SK_["freckles"]), c, s.mix(1., c, (.62, .44, .34), "MULTIPLY"))
    c = s.mix(s.math("MULTIPLY", s.attr("flush").outputs["Fac"], SK_.get("flush", .20)), c, s.mix(1., c, (1.04, .82, .80), "MULTIPLY"))
    c = s.mix(s.math("MULTIPLY", s.attr("shade").outputs["Fac"], .55), c, s.mix(1., c, (.58, .52, .55), "MULTIPLY"))
    c = s.mix(s.math("MULTIPLY", s.attr("lip").outputs["Fac"], .75), c, s.mix(s.math("MULTIPLY", noise(300, 3), .6), LIP, tuple(v * .74 for v in LIP)))
    c = s.mix(s.math("MULTIPLY", s.attr("stubble").outputs["Fac"], .62), c, tuple(PL.get("shadow", (.045, .030, .026))))
    c = s.mix(s.math("MULTIPLY", s.attr("inner").outputs["Fac"], .8), c, (.20, .045, .038))
    thin = s.attr("thin").outputs["Fac"]; c = s.mix(s.math("MULTIPLY", thin, .50), c, tuple(v * q for v, q in zip((.614, .383, .260), TINT)))
    pore = s.n("ShaderNodeTexVoronoi", feature="SMOOTH_F1", i={"Vector": rest, "Scale": 780., "Smoothness": .35}).outputs[0]
    pore = s.ramp(pore, (.0, 0.), (.45, 1.))
    pm = s.math("ADD", .35, s.math("MULTIPLY", s.attr("porous").outputs["Fac"], .9))
    b1 = s.n("ShaderNodeBump", i={"Strength": .8, "Distance": .00020, "Height": s.math("MULTIPLY", pore, pm)})
    b2 = s.n("ShaderNodeBump", i={"Strength": .5, "Distance": .00022, "Height": noise(1500, 3, .6), "Normal": b1.outputs[0]})
    b3 = s.n("ShaderNodeBump", i={"Strength": .5, "Distance": .0011, "Height": noise(170, 4, .6), "Normal": b2.outputs[0]})
    # creases that only show with an expression
    sp = s.n("ShaderNodeSeparateXYZ", i={0: rest}); ax = s.math("ABSOLUTE", sp.outputs[0]); z = sp.outputs[2]; wv = s.math("MULTIPLY", noise(45, 2), 4.)
    def val(n): q = s.n("ShaderNodeValue", name=n, label=n); q.outputs[0].default_value = 0.; return q.outputs[0]
    line = lambda ph, k: s.math("POWER", s.math("MULTIPLY_ADD", s.math("COSINE", ph), .5, .5), k); mul = lambda *a: a[0] if len(a) == 1 else s.math("MULTIPLY", a[0], mul(*a[1:]))
    fore = mul(line(s.math("ADD", s.math("MULTIPLY", z, 2 * math.pi / .0095), wv), 5.), s.attr("m_fore").outputs["Fac"], val("FORE"))
    gd = s.math("DIVIDE", s.math("SUBTRACT", ax, s.math("ADD", .0052, s.math("MULTIPLY", noise(90, 2), .0012))), .0013); glab = mul(s.math("EXPONENT", s.math("MULTIPLY", mul(gd, gd), -1.)), s.attr("m_glab").outputs["Fac"], val("GLAB"))
    crow = mul(line(s.math("ADD", s.math("MULTIPLY", s.math("ARCTAN2", s.math("SUBTRACT", z, 1.619), s.math("SUBTRACT", ax, .036)), 17.), s.math("MULTIPLY", wv, .4)), 4.), s.attr("m_crow").outputs["Fac"], val("CROW"))
    nz = s.math("SUBTRACT", ax, s.math("ADD", .0195, s.math("MULTIPLY", s.math("SUBTRACT", 1.588, z), .52))); nd = s.math("DIVIDE", nz, .0022); naso = mul(s.math("EXPONENT", s.math("MULTIPLY", mul(nd, nd), -1.)), s.attr("m_naso").outputs["Fac"], val("NASO"))
    fore = s.math("ADD", fore, s.math("MULTIPLY", naso, 1.3))
    crease = s.math("ADD", s.math("ADD", fore, s.math("MULTIPLY", glab, 1.5)), s.math("MULTIPLY", crow, .8)); c = s.mix(s.math("MULTIPLY", crease, .38, clamp=True), c, s.mix(1., c, (.50, .40, .38), "MULTIPLY"))
    b3 = s.n("ShaderNodeBump", i={"Strength": .9, "Distance": .0016, "Height": s.math("MULTIPLY", crease, -1.), "Normal": b3.outputs[0]})
    rough = s.math("ADD", s.math("SUBTRACT", .55, s.math("MULTIPLY", s.attr("oily").outputs["Fac"], .12)), s.math("MULTIPLY", s.math("SUBTRACT", noise(600, 3), .5), .25))
    p = s.n("ShaderNodeBsdfPrincipled", i={"Base Color": c, "Roughness": rough, "Normal": b3, "Subsurface Weight": 1., "Subsurface Scale": s.math("MULTIPLY", .0030, s.math("SUBTRACT", 1., s.math("MULTIPLY", thin, .72))),
            "Subsurface Radius": (.95, .42, .24), "Specular IOR Level": .36, "Coat Weight": s.math("ADD", s.math("MULTIPLY", s.attr("lip").outputs["Fac"], .22), s.math("MULTIPLY", s.attr("oily").outputs["Fac"], .10)), "Coat Roughness": .28})
    s.put(s.out.inputs[0], p); return s.m

def paint_skin(b):
    me = b.data; n = MASTER_CO.copy(); x, y, z = np.abs(n[:, 0]), n[:, 1], n[:, 2]
    blob = lambda cx, cy, cz, r: np.exp(-(((x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2) / r ** 2))
    set_attr(me, "rest", n, True)
    grp = lambda g: np.array([next((e.weight for e in v.groups if e.group == g), 0.) for v in me.vertices])
    L = grp(b.vertex_groups["lips"].index); E = grp(b.vertex_groups["ears"].index)
    set_attr(me, "lip", L); front = y < -.10
    set_attr(me, "flush", np.clip(blob(.042, -.125, 1.592, .020) * .8 + blob(0, -.17, 1.585, .014) * .45 + E * .8, 0, 1))
    set_attr(me, "thin", np.clip(blob(0, -.165, 1.588, .024) + blob(.030, -.135, 1.618, .017) * .8 + E, 0, 1))
    set_attr(me, "shade", np.clip(blob(.020, -.140, 1.613, .010) * .9 + blob(.032, -.135, 1.611, .012) * .7 + blob(.030, -.135, 1.632, .012) * .6, 0, 1) * front)
    set_attr(me, "oily", np.clip(blob(0, -.15, 1.665, .030) * .25 + blob(0, -.17, 1.60, .018) + blob(.036, -.13, 1.60, .012) * .7, 0, 1) * front)
    set_attr(me, "porous", np.clip(blob(0, -.17, 1.59, .022) + blob(.030, -.14, 1.59, .020), 0, 1) * front)
    set_attr(me, "m_fore", ss(1.650, 1.658, z) * (1 - ss(1.678, 1.690, z)) * (1 - ss(.028, .048, x)) * front); set_attr(me, "m_glab", ss(1.624, 1.632, z) * (1 - ss(1.640, 1.652, z)) * (x < .016) * front)
    set_attr(me, "m_naso", ss(1.550, 1.562, z) * (1 - ss(1.584, 1.592, z)) * (x > .012) * (x < .05) * (y < -.10))
    set_attr(me, "m_crow", np.exp(-(((x - .054) / .0085) ** 2 + ((z - 1.619) / .0095) ** 2)) * (y < -.06)); set_attr(me, "stubble", np.zeros(len(n)))
    return n

# ---------------------------------------------------------------- eyes: own eyeball, recessed iris and a clear cornea
def eye_materials():
    s = N("Eyeball"); q = s.attr("ang").outputs["Fac"]; pos = s.attr("eye").outputs["Vector"]                      # ang: 0 centre .. 1 iris edge ..
    sep = s.n("ShaderNodeSeparateXYZ", i={0: pos}); an = s.math("ARCTAN2", sep.outputs[0], sep.outputs[2])
    rad_v = s.n("ShaderNodeCombineXYZ", i={0: s.math("MULTIPLY", s.math("SINE", an), 3.), 1: s.math("MULTIPLY", s.math("COSINE", an), 3.), 2: s.math("MULTIPLY", q, .45)})
    fib = s.n("ShaderNodeTexNoise", i={"Vector": rad_v, "Scale": 6.5, "Detail": 5., "Roughness": .7}).outputs[0]
    iris = s.mix(s.ramp(fib, (.35, 0.), (.68, 1.)), *[tuple(v) for v in PL.get("eye", ((.022, .008, .003), (.11, .042, .013)))])
    iris = s.mix(s.ramp(q, (.30, 1.), (.55, 0.)), iris, s.mix(.5, iris, tuple(v * 1.15 for v in PL.get("eye", (0, (.113, .0435, .013)))[1])))
    iris = s.mix(s.ramp(q, (.78, 0.), (.98, 1.)), iris, (.010, .006, .005)); iris = s.mix(s.ramp(q, (.31, 1.), (.35, 0.)), iris, (.001, .001, .001))
    v = s.n("ShaderNodeTexNoise", i={"Vector": pos, "Scale": 9., "Detail": 6., "Roughness": .65, "Distortion": 1.6}).outputs[0]
    vein = s.math("MULTIPLY", s.ramp(s.math("ABSOLUTE", s.math("SUBTRACT", v, .5)), (.0, 1.), (.018, 0.)), s.ramp(s.math("DIVIDE", q, 4.), (.38, 0.), (.65, 1.)))
    white = s.mix(s.math("MULTIPLY", vein, .75), (.34, .292, .250), (.33, .085, .06)); white = s.mix(s.ramp(s.math("DIVIDE", q, 4.), (.42, 0.), (.75, .55)), white, (.52, .30, .25))
    c = s.mix(s.ramp(q, (.94, 0.), (1., .0)), iris, white); c = s.mix(s.math("GREATER_THAN", s.math("MULTIPLY", q, 1.), 1.0), iris, white)
    edge = s.math("SMOOTH_MIN", 1., 1.); soft = s.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP", i={"Value": q, "From Min": .93, "From Max": 1.10}).outputs[0]
    c = s.mix(soft, iris, white); c = s.mix(s.ramp(sep.outputs[2], (.12, 0.), (.42, .8)), c, s.mix(1., c, (.42, .36, .34), "MULTIPLY"))      # shade under the upper lid
    s.put(s.out.inputs[0], s.n("ShaderNodeBsdfPrincipled", i={"Base Color": c, "Roughness": .32, "Subsurface Weight": s.math("MULTIPLY", soft, .25), "Subsurface Scale": .002, "Specular IOR Level": s.math("MULTIPLY", soft, .3)}))
    k = N("Cornea"); g = k.n("ShaderNodeBsdfGlossy", i={"Roughness": .025}); t = k.n("ShaderNodeBsdfTransparent"); f = k.n("ShaderNodeFresnel", i={"IOR": 1.40})
    lp = k.n("ShaderNodeLightPath"); f2 = k.math("MULTIPLY", k.math("MULTIPLY", f, 1.9, clamp=True), k.math("SUBTRACT", 1., lp.outputs["Is Shadow Ray"]))
    k.put(k.out.inputs[0], k.n("ShaderNodeMixShader", i={0: f2, 1: t.outputs[0], 2: g.outputs[0]})); return s.m, k.m

IRIS = .0062
def make_eyes(b):
    src = next(o for o in bpy.data.objects if "high-poly" in o.name); src.hide_render = True
    n = np.array([v.co for v in src.data.vertices]); M = eye_materials(); eyes = []
    for sx in (1, -1):
        q = n[n[:, 0] * sx > 0]; A_ = np.c_[2 * q, np.ones(len(q))]
        ok = q[:, 1] > np.quantile(q[:, 1], .30); s = np.linalg.lstsq(A_[ok], (q[ok] ** 2).sum(1), rcond=None)[0]; c = s[:3]; r = float(np.median(np.linalg.norm(q[ok] - c, axis=1)))
        ir = IRIS; ai = math.asin(ir / r)
        def ball(name, prof, mat):
            seg = 64; V = []; F = []
            for (yy, rr) in prof:
                for j in range(seg): a = 2 * math.pi * j / seg; V.append((rr * math.sin(a), yy, rr * math.cos(a)))
            for i in range(len(prof) - 1):
                for j in range(seg): F.append((i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j))
            me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
            assert me.polygons[len(F) // 3].normal.dot(me.polygons[len(F) // 3].center) > 0, "eye normals point inwards"; me.materials.append(mat); me.polygons.foreach_set("use_smooth", [True] * len(F)); ob.location = c; ob["loc0"] = tuple(map(float, c)); ob["r"] = r; return ob, np.array(V)
        # iris is a shallow dish 0.9 mm behind the edge
        ed = r * math.cos(ai); prof = [(-(ed - .0009 + .0006 * (t) ** 2 + (.0003 if t > .97 else 0)), max(1e-5, ir * t)) for t in np.linspace(0, 1, 26)]
        prof += [(-r * math.cos(a), r * math.sin(a)) for a in np.linspace(ai * 1.02, math.pi - .01, 46)]
        ob, V = ball("Eye" + ("L" if sx > 0 else "R"), prof, M[0]); rr = np.hypot(V[:, 0], V[:, 2]); k = np.where(V[:, 1] < 0, rr / ir, 4.); set_attr(ob.data, "ang", k); set_attr(ob.data, "eye", V / r, True)
        cp = []                               # cornea: bulges 1.1 mm, then hugs the white 0.05 mm above it
        for a in np.r_[np.linspace(.001, ai * 1.25, 26), np.linspace(ai * 1.3, 2.2, 26)]: h = r + .00006 + .0011 * float(1 - ss(0, 1, np.array(a / (ai * 1.22)))); cp.append((-h * math.cos(a), h * math.sin(a)))
        co, _ = ball("Cornea" + ("L" if sx > 0 else "R"), cp, M[1]); eyes += [ob, co]; print("EYE", c.round(4), round(r * 1000, 2), "mm")
    return eyes
def wet_line(b, eyes):
    """Thin tear film where the lower lid meets the eyeball."""
    for o in [o for o in bpy.data.objects if o.name.startswith("Wet")]: bpy.data.objects.remove(o)
    ev = b.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); ev.to_mesh_clear()
    for e in eyes[::2]:
        q = V - np.array(e.location); R = e["r"]; d = np.linalg.norm(q, axis=1); q = q[(d < R + .0016) & (d > R - .0006) & (q[:, 1] < -R * .55)]; a = np.arctan2(q[:, 0], -q[:, 1]); h = q[:, 2] / R; P_ = []
        for c in np.radians(np.arange(-46, 47, 4)):
            m = np.abs(a - c) < math.radians(5); hh = np.sort(h[m]); g = np.diff(hh) if len(hh) > 3 else []
            if len(g) and g.max() > .12: P_.append((c, hh[int(np.argmax(g))]))                    # the biggest empty step is the eye opening; its lower end is the lid
        if len(P_) < 6: continue
        P_ = np.array(P_); hs = np.polyval(np.polyfit(P_[:, 0], P_[:, 1], 4), P_[:, 0]); cu = bpy.data.curves.new("Wet", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .00034; cu.bevel_resolution = 3; sp = cu.splines.new("POLY"); sp.points.add(len(P_) - 1)
        for pt, (c, _), z in zip(sp.points, P_, hs): k = math.sqrt(max(0, 1 - z * z)); pt.co = (*(np.array(e.location) + (R + .00018) * np.array((k * math.sin(c), -k * math.cos(c), z))), 1); pt.radius = .4 + .6 * math.cos(c * 1.5)
        cu.materials.append(bpy.data.materials["Cornea"]); bpy.context.scene.collection.objects.link(bpy.data.objects.new("Wet", cu))
def eye_opening(b, eyes):
    """What a viewer straight in front sees: for each eye the opening between the lids, by rays against the skin (metres, head space)."""
    from mathutils.bvhtree import BVHTree
    ev = b.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); near = (np.abs(V[:, 0]) < .065) & (V[:, 1] < -.08); st = .00025; res = []
    for e in eyes[::2]:
        c = np.array(e.location); k = near & (np.linalg.norm(V - c, axis=1) < .036); tr = BVHTree.FromPolygons(V.tolist(), [tuple(p.vertices) for p in me.polygons if k[p.vertices[0]]]); R = e["r"]; xs = np.arange(-.021, .0211, st); zs = np.arange(-.011, .0111, st); M = np.zeros((len(zs), len(xs)), bool)
        for i, z in enumerate(zs):
            for j, x in enumerate(xs):
                d2 = R * R - x * x - z * z
                if d2 <= 0: continue
                h = tr.ray_cast(Vector((c[0] + x, -.30, c[2] + z)), Vector((0, 1, 0))); M[i, j] = h[0] is None or h[0].y > c[1] - math.sqrt(d2)
        res.append((c, xs, zs, M))
    ev.to_mesh_clear(); return res
def centre_eyes(b, eyes):
    """Rest direction of each eye: the iris in the middle of its own opening, both eyes exact mirrors, looking far away."""
    t = []
    for (c, xs, zs, M), e in zip(eye_opening(b, eyes), eyes[::2]):
        co = xs[M.any(0)]; mid = (co.min() + co.max()) / 2; col = zs[M[:, np.abs(xs - mid) < .0015].any(1)]; t.append((mid * (1 if c[0] > 0 else -1), col.max(), col.min(), e["r"]))
    m, top, low, R = np.mean(t, 0); m -= .0002; cz = max(top + .0011 - IRIS, (top + low) / 2 - .0006); yaw, pit = math.asin(m / R), math.asin(cz / R); print("EYE rest direction: outwards %.1f deg, up %.1f deg; opening %.1f mm high" % (math.degrees(yaw), math.degrees(pit), (top - low) * 1000))
    for o in eyes: o["yaw0"] = yaw if o.location.x > 0 else -yaw; o["pit0"] = pit
def gaze(eyes, right=0., up=0.):
    for o in eyes: o.rotation_mode = "XYZ"; o.rotation_euler = (-(o["pit0"] + math.radians(up)), 0, o["yaw0"] + math.radians(right))
def eye_check(b, eyes, tag, looking=0.):
    """Both irises against their eye corners; white on the nose side and on the ear side, in millimetres."""
    out = []
    for (c, xs, zs, M), e in zip(eye_opening(b, eyes), eyes[::2]):
        if M.sum() < 40: print("EYE", tag, "closed"); return True
        f = e.matrix_basis.to_3x3() @ Vector((0, -e["r"], 0)); co = xs[M.any(0)]; s = 1 if c[0] > 0 else -1; inner, outer = (co.min(), co.max()) if s > 0 else (co.max(), co.min()); col = zs[M[:, np.abs(xs - f.x) < .0015].any(1)]
        out.append((abs(f.x - inner) * 1000, abs(outer - f.x) * 1000, f.z * 1000, (f.z + IRIS - col.max()) * 1000 if len(col) else 0, (col.min() - f.z + IRIS) * 1000 if len(col) else 0))
    l, r_ = out; off = [(q[1] - q[0]) / 2 for q in out]; ok = abs(looking) > .5 or (all(abs(v) < .7 for v in off)); ok &= abs(l[2] - r_[2]) < .25
    if abs(looking) <= .5: ok &= abs(off[0] - off[1]) < .5
    print("EYE %s L nose %.1f ear %.1f | R nose %.1f ear %.1f mm | iris height %.1f %.1f | lid over top %.1f %.1f, under %.1f %.1f | %s" % (tag, l[0], l[1], r_[0], r_[1], l[2], r_[2], l[3], r_[3], l[4], r_[4], "OK" if ok else "BAD")); return ok

# ---------------------------------------------------------------- studio
def simple(name, col, rough=.5, **k):
    s = N(name); s.put(s.out.inputs[0], s.n("ShaderNodeBsdfPrincipled", i={"Base Color": (*col, 1), "Roughness": rough, **k})); return s.m
def studio():
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = SPP; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .02
    sc.cycles.use_denoising = True; sc.cycles.transparent_max_bounces = 24; sc.cycles.max_bounces = 6
    sc.render.resolution_x = PX; sc.render.resolution_y = int(PX * 1.25); sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.55, .60, .68, 1); bg.inputs[1].default_value = .22
    def area(loc, size, power, col=(1, 1, 1), tgt=(0, -.08, 1.60)):
        l = bpy.data.lights.new("L", "AREA"); l.shape = "ELLIPSE"; l.size, l.size_y = size; l.energy = power; l.color = col
        o = bpy.data.objects.new("L", l); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o); return o
    area((-.66, -1.48, 2.12), (.85, .85), 50, (1, .95, .88)); fill = area((1.3, -1.1, 1.65), (1.3, 1.3), 17, (.88, .94, 1)); fill.visible_glossy = False      # one catchlight, the same in both eyes
    area((.9, .85, 2.1), (.35, 1.1), 9, (.95, .97, 1)); area((-1.0, .8, 1.9), (.3, 1.0), 2.5, (1, .96, .9))
    me = bpy.data.meshes.new("Back"); me.from_pydata([(-4, 1.8, -1), (4, 1.8, -1), (4, 1.8, 5), (-4, 1.8, 5)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new("Back", me); sc.collection.objects.link(o); me.materials.append(simple("Backdrop", (.115, .125, .135), .9))
    area((0, .9, .6), (1.5, .4), 14, tgt=(0, 1.8, 1.7))
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam")); cam.data.lens = 85; cam.data.sensor_width = 36; sc.collection.objects.link(cam); sc.camera = cam; return cam
def aim(cam, yaw, tgt=(0, -.070, 1.600), dist=1.00, h=.0):
    a = math.radians(yaw); loc = Vector(tgt) + Vector((math.sin(a) * dist, -math.cos(a) * dist, h)); cam.location = loc; cam.rotation_euler = (Vector(tgt) - loc).to_track_quat("-Z", "Y").to_euler()

# ---------------------------------------------------------------- hair, beard and brows: real strands that ride on the skin
CY = -.045
def az(p): return np.degrees(np.arctan2(np.abs(p[:, 0]), -(p[:, 1] - CY)))
def wob(p, f, seed=0): q = p * f + seed; return np.sin(q[:, 0] * 1.7 + np.sin(q[:, 1] * 2.3)) * .5 + np.sin(q[:, 1] * 1.9 + q[:, 2] * 2.7 + np.sin(q[:, 0] * 3.1)) * .5
HLINE = [1.6860, 1.6862, 1.6840, 1.6760, 1.6650, 1.6550, 1.6470, 1.6390, 1.6270, 1.6300, 1.6320, 1.6000, 1.5600, 1.5300, 1.5250] if HR["style"] == "tied" and not HR.get("temple") else [1.6860, 1.6862, 1.6830, 1.6740, 1.6610, 1.6490, 1.6370, 1.6180, 1.6040, 1.6260, 1.6320, 1.6000, 1.5600, 1.5300, 1.5250] if HR["style"] == "tied" else [1.6835, 1.6845, 1.6870, 1.6825, 1.669, 1.651, 1.630, 1.592, 1.590, 1.630, 1.632, 1.602, 1.566, 1.541, 1.536]
def hairline(a): return np.interp(a, [0, 16, 30, 40, 48, 54, 58, 62, 77, 81, 98, 112, 128, 150, 180], HLINE)
def edge(p): a = az(p); return (p[:, 2] - hairline(a)) / np.sqrt(1 + (a < 62) * ((hairline(a + 1.5) - hairline(a - 1.5)) / (3 * .00136)) ** 2)
def d_scalp(p):
    a = az(p); e = edge(p) + wob(p, 420) * .0014 + wob(p, 170, 5) * .0022 + wob(p, 1100, 2) * .0010
    return ss(-.0035, .0170, e) * (1 - .55 * (1 - ss(.0, .035, e)) * (a > 60))
def d_beard(p):
    if not BE["len"]: return np.zeros(len(p))
    a = az(p); x = np.abs(p[:, 0]); y, z = p[:, 1], p[:, 2]
    top = BE["line"] * ss(18, 34, a) + np.interp(a, [0, 8, 15, 20, 26, 36, 50, 60, 66, 82], [1.5715, 1.5720, 1.5710, 1.5670, 1.5620, 1.5620, 1.5710, 1.584, 1.604, 1.606])
    low = np.interp(a, [0, 40, 66, 84], [1.490, 1.498, 1.522, 1.548])
    d = ss(-.0040, .0110, top - z + wob(p, 500, 3) * .0014 + wob(p, 190, 9) * .0020 + .0030 * (a < 22)) * ss(-.004, .014, z - low) * (.80 + .20 * wob(p, 330, 6)) * (1 - ss(78, 84, a)) * (y < -.055)
    gap = np.exp(-((x - .0145) / .0060) ** 2 - ((z - 1.5375) / .0045) ** 2); d *= 1 - .12 * gap                      # bare patches beside the soul patch
    d *= 1 - .0 * np.exp(-(x / .0012) ** 2) * ((z > 1.560) & (z < 1.575))                                         # philtrum
    zone = BE.get("zone"); x_ = np.abs(p[:, 0])                                   # "goatee": round the mouth and chin; "moustache": the lip only
    if zone == "goatee": d = d * (1 - ss(.026, .036, x_ + .010 * ss(1.545, 1.500, z))) * ss(-.108, -.122, y)
    if zone == "moustache": d = d * ss(1.551, 1.557, z) * ss(.034, .025, x_)
    return d * (1 - .35 * ss(1.555, 1.59, z) * (a > 28)) * BE["dens"]
def d_brow(p):
    x = np.abs(p[:, 0]); mid = BR["lift"] * ss(.012, .036, x) + np.interp(x, [.009, .016, .026, .037, .046, .053], [1.6342, 1.6358, 1.6374, 1.6384, 1.6366, 1.6328]); w = BR["width"] * np.interp(x, [.008, .013, .030, .042, .054], [.0046, .0070, .0068, .0054, .0020])
    return ss(1.45, .25, np.abs(p[:, 2] - mid) / w) * ss(.0075, .0125, x) * (1 - ss(.048, .054, x)) * (p[:, 1] < -.10)

class Skin:
    """Evaluated skin mesh; the triangle order never changes, so the same strand roots are found in every expression."""
    def __init__(s, b):
        ev = b.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); nv = len(me.vertices); g = lambda n: me.attributes[n].data
        s.v = np.empty(nv * 3); me.vertices.foreach_get("co", s.v); s.v = s.v.reshape(-1, 3); s.r = np.empty(nv * 3); g("rest").foreach_get("vector", s.r); s.r = s.r.reshape(-1, 3)
        s.lip = np.empty(nv); g("lip").foreach_get("value", s.lip); s.inn = np.empty(nv); g("inner").foreach_get("value", s.inn); s.ear = np.empty(nv); g("ear").foreach_get("value", s.ear)
        s.isb = np.empty(nv); g("isbody").foreach_get("value", s.isb); me.calc_loop_triangles(); s.t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", s.t); s.t = s.t.reshape(-1, 3)
        c = s.r[s.t].mean(1); s.t = s.t[(c[:, 2] > 1.47) & (s.lip[s.t].max(1) < .55) & (s.ear[s.t].max(1) < .30) & (s.inn[s.t].max(1) < .35)]
        T_ = np.array([t.vertices[:] for t in me.loop_triangles]); fn = np.cross(s.r[T_[:, 1]] - s.r[T_[:, 0]], s.r[T_[:, 2]] - s.r[T_[:, 0]]); s.rn = np.stack([np.bincount(T_.ravel(), np.repeat(fn[:, i], 3), nv) for i in range(3)], 1)
        s.n = np.empty(nv * 3); me.vertices.foreach_get("normal", s.n); s.n = s.n.reshape(-1, 3); ev.to_mesh_clear()
    def scatter(s, dens, count, seed):
        R = np.random.default_rng(seed); q = s.r[s.t]; ar = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); w = ar * (dens(q.mean(1)) + .02 * (dens(q.reshape(-1, 3)).reshape(-1, 3).max(1) > 0)); k = R.choice(len(w), int(count * 1.6), p=w / w.sum())
        u = R.random((len(k), 2)); f = u.sum(1) > 1; u[f] = 1 - u[f]; bc = np.c_[1 - u.sum(1), u]; mixv = lambda A: (A[s.t[k]] * bc[:, :, None]).sum(1); rp = mixv(s.r); ok = R.random(len(k)) < dens(rp) / np.maximum(dens(q[k].mean(1)), .15); ok &= dens(rp) > .02
        ix = np.where(ok)[0][:count]; n = mixv(s.n)[ix]; P_ = mixv(s.v)[ix]
        # frame that turns with the skin, to carry the combing into every expression
        n = n / np.linalg.norm(n, axis=1)[:, None]; m0 = mixv(s.rn)[ix]; m0 /= np.linalg.norm(m0, axis=1)[:, None]
        v = np.cross(m0, n); cs = (m0 * n).sum(1); K = np.zeros((len(n), 3, 3)); K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -v[:, 2], v[:, 1], v[:, 2], -v[:, 0], -v[:, 1], v[:, 0]
        return P_, n, rp[ix], np.eye(3) + K + K @ K / (1 + np.maximum(cs, -.9))[:, None, None], R

unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
def strands(name, sk, dens, count, seed, comb, length, lift, mat, rad, pts=6, clump=0., cell=.004, frizz=.0, bend=.5):
    P0, nr, rp, M, R = sk.scatter(dens, count, seed); m = len(P0); d = comb(rp, R); n0 = np.einsum("nji,nj->ni", M, nr); d = unit(d - n0 * (d * n0).sum(1)[:, None] * .9)
    L = length(rp) * R.uniform(.60, 1.15, m); lf = lift(rp)[:, None]
    if clump:
        key = np.floor(rp / cell + wob(rp, 160)[:, None] * .5).astype(int); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); g = inv.max() + 1; cnt = np.bincount(inv, minlength=g)[:, None]; mean = lambda A: np.stack([np.bincount(inv, A[:, i], g) for i in range(3)], 1) / cnt
        jit = R.normal(0, .22, (g, 3)); jl = R.uniform(.78, 1.18, g); d = unit(d + jit[inv] * np.clip(L / .012, .15, 1)[:, None]); cen = mean(rp)[inv]; L = L * jl[inv]
    d = unit(d + R.normal(0, frizz, (m, 3))); start = unit(d * (1 - lf) + n0 * lf); end = unit(d * (1 - lf * bend) + n0 * lf * bend); T = np.linspace(0, 1, pts); pos = [np.zeros((m, 3))]
    wv = R.normal(0, frizz * .5, (pts, m, 3))
    for i in range(1, pts): pos.append(pos[-1] + unit(start * (1 - T[i]) + end * T[i] + wv[i]) * (L / (pts - 1))[:, None])
    pos = np.stack(pos, 1)
    if clump: pos += ((cen - rp)[:, None] * (clump * T ** 1.3)[None, :, None]) * np.clip(L / .012, 0, 1)[:, None, None]
    W_ = P0[:, None] + np.einsum("nij,npj->npi", M, pos) - nr[:, None] * .0003
    return curves(name, W_, rad, R, mat)
def curves(name, W_, rad, R, mat):
    m, pts = W_.shape[:2]; T = np.linspace(0, 1, pts); hc = bpy.data.hair_curves.new(name); hc.add_curves([pts] * m); hc.attributes["position"].data.foreach_set("vector", W_.astype(np.float32).ravel()); r = (hc.attributes.get("radius") or hc.attributes.new("radius", "FLOAT", "POINT"))
    r.data.foreach_set("value", (R.uniform(.75, 1.15, m)[:, None] * rad * (1 - .75 * T ** 3)).astype(np.float32).ravel()); hc.materials.append(mat); ob = bpy.data.objects.new(name, hc); bpy.context.scene.collection.objects.link(ob); print("HAIR", name, m); return ob

def grow(name, tr, P0, nr, rp, R, field, length, off, mat, rad, guides=1800, step=.006, pts=16, clump=.35, frizz=.0012, hug=.35, stop=None):
    """Long or combed hair: guide strands walk over the head and never through it; every hair follows its three nearest guides."""
    from mathutils.kdtree import KDTree
    m = len(P0); gi = R.choice(m, min(guides, m), replace=False); P = P0[gi].copy(); r0 = rp[gi]; d = nr[gi].copy(); vary = R.uniform(.30, 1., len(gi)); L = length(rp) * R.uniform(.82, 1.05, m); n = int(L.max() / step) + 2; path = [P.copy()]; done = np.zeros(len(P), bool)
    for i in range(1, n):
        d = unit(d * .55 + field(P, r0, i * step) * .55); Q = P + d * step; hit = [tr.find_nearest(Vector(q)) for q in Q]; lo = np.array([h[0] for h in hit]); no = np.array([h[1] for h in hit]); s = ((Q - lo) * no).sum(1); o = off(Q, r0, i * step) * (vary * .7 + .3) * min(1., i * step / .016)
        Q += no * np.where(s < o, o - s, (o - s) * (hug(Q) if callable(hug) else hug))[:, None]
        if stop is not None: Q[done] = P[done] + (np.array(stop) - P[done]) * .3; done |= np.linalg.norm(Q - np.array(stop), axis=1) < .016
        d = unit(Q - P); P = Q; path.append(P.copy())
    G = np.stack(path, 1); G = G - G[:, :1]; kd = KDTree(len(gi)); [kd.insert(q, i) for i, q in enumerate(r0)]; kd.balance(); near = [kd.find_n(q, 3) for q in rp]; I = np.array([[h[1] for h in q] for q in near]); W = 1 / (np.array([[h[2] for h in q] for q in near]) + .0006) ** 2
    mid = unit(G[:, n // 2]); W *= (np.einsum("nki,ni->nk", mid[I], mid[I[:, 0]]) > .75); W /= W.sum(1)[:, None]; T = np.linspace(0, 1, pts); f = T[None] * (L / step)[:, None]; f = np.minimum(f, n - 1.001); a = f.astype(int); fr = (f - a)[..., None]; pos = 0
    for k in range(3): g = G[I[:, k]]; ix = np.arange(m)[:, None]; pos = pos + W[:, k][:, None, None] * (g[ix, a] * (1 - fr) + g[ix, a + 1] * fr)
    pos = pos + ((P0[gi][I[:, 0]] - P0)[:, None] * (clump * T ** 1.2)[None, :, None]); ph = R.uniform(0, 6.28, (m, 1, 3)); am = R.normal(0, frizz, (m, 1, 3)); pos += am * (np.sin(T[None, :, None] * R.uniform(4, 11, (m, 1, 1)) + ph) - np.sin(ph)) + R.normal(0, frizz * .8, (m, 1, 3)) * T[None, :, None]
    return curves(name, P0[:, None] + pos - nr[:, None] * .0003, rad, R, mat)
def ring(tr, name, c, slope, rows, mat, smooth=6):
    """A band round the head, laid on by rays."""
    M_ = 200; V = []; tt = np.linspace(0, 2 * math.pi, M_, endpoint=False)
    for up, of in rows:
        o = Vector(c) + Vector((0, 0, up)); L_ = []
        for t in tt: d = Vector((math.sin(t), math.cos(t), -slope * math.cos(t))).normalized(); h = tr.ray_cast(o, d, .3); L_.append((h[0] - o).length + of if h[0] else np.nan)
        L_ = np.array(L_); L_ = np.where(np.isnan(L_), np.nanmedian(L_), L_); L_ = np.mean([np.roll(L_, k) for k in range(-smooth, smooth + 1)], 0); V += [o + Vector((math.sin(t), math.cos(t), -slope * math.cos(t))).normalized() * l for t, l in zip(tt, L_)]
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], [(i * M_ + j, i * M_ + (j + 1) % M_, (i + 1) * M_ + (j + 1) % M_, (i + 1) * M_ + j) for i in range(len(rows) - 1) for j in range(M_)]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def hair_material(name, melanin, rough=.32, red=.12):
    s = N(name); inf = s.n("ShaderNodeHairInfo"); s.put(s.out.inputs[0], s.n("ShaderNodeBsdfHairPrincipled", parametrization="MELANIN", i={"Melanin": melanin, "Melanin Redness": red, "Roughness": rough, "Radial Roughness": .45, "Random Color": .25, "Random Roughness": .2, "Random": inf.outputs["Random"]})); return s.m
def comb_scalp(p, R):
    a = az(p); t = ss(1.672, 1.706, p[:, 2])[:, None]; fr = (1 - ss(-.12, -.02, p[:, 1]))[:, None]; top = np.stack((np.full(len(p), .50), .55 + .3 * fr[:, 0], .10 + .45 * fr[:, 0]), 1); side = np.stack((np.zeros(len(p)), np.full(len(p), .42), np.full(len(p), -1.)), 1)
    return unit(top * t + side * (1 - t) + np.stack((wob(p, 60, 1), wob(p, 55, 4), wob(p, 50, 7)), 1) * .42)
def len_scalp(p): z = p[:, 2] + .010 * ss(60, 20, az(p)); h = np.interp(z, [1.54, 1.60, 1.645, 1.672, 1.690, 1.710, 1.73], [.0010, .0014, .0024, .0055, .0140, .0240, .0270]); h = h * (1 - .45 * ss(.036, .066, np.abs(p[:, 0]))); h = h * (1 - .5 * ss(-.03, .035, p[:, 1])); return h * (.35 + .65 * ss(0, .012, edge(p)))
def comb_beard(p, R):
    x = np.abs(p[:, 0]); s = np.sign(p[:, 0]); mo = ((p[:, 2] > 1.556) & (x < .036)).astype(float); down = np.stack((-.12 * s * ss(.03, .06, x), -.25 - .15 * ss(.03, 0, x), np.full(len(p), -1.)), 1); mst = np.stack((s * np.clip(x * 42 - .05, 0, 1.2), np.full(len(p), -.1), np.full(len(p), -.85)), 1); return unit(down * (1 - mo[:, None]) + mst * mo[:, None])
def len_beard(p): x = np.abs(p[:, 0]); z = p[:, 2]; mo = (z > 1.556) & (x < .036); return np.where(mo, np.where(x < .025, np.clip((z - 1.5572) * 1.05 + .0014, .0016, .0056), .0056), np.interp(z, [1.49, 1.505, 1.53, 1.56, 1.60], [.0030, .0070, .0062, .0046, .0024]) * (1 - .35 * ss(25, 55, az(p)))) * (.5 + .5 * d_beard(p))
def comb_brow(p, R): x = np.abs(p[:, 0]); s = np.sign(p[:, 0]); t = ss(.010, .024, x); up = .42 * (1 - t) + .10 * t - .75 * ss(.034, .050, x) - 90 * (p[:, 2] - np.interp(x, [.009, .016, .026, .037, .046, .053], [1.6342, 1.6358, 1.6374, 1.6384, 1.6366, 1.6328])); return unit(np.stack((s * (.35 + .65 * t), np.full(len(p), .1), up), 1))
HAIR = []
def groom(b, density=1.):
    for o in HAIR: bpy.data.hair_curves.remove(o.data)
    HAIR.clear(); bpy.context.view_layer.update(); sk = Skin(b); mt = lambda n, *a: bpy.data.materials.get(n) or hair_material(n, *a); H_, B_, E_ = mt("HairM", HR.get("melanin", .9985), .30, HR.get("red", .12)), mt("BeardM", BE.get("melanin", .9998), .30, BE.get("red", .12)), mt("BrowM", BR.get("melanin", .997), .36, BE.get("red", HR.get("red", .12))); k = lambda p, v: np.full(len(p), v)
    E_n = lambda dens, count, seed: (lambda q: (q[0], q[1], q[2], q[4]))(sk.scatter(dens, int(count * density), seed)); st = HR["style"]; X = lambda x, y, z: unit(np.stack(np.broadcast_arrays(x, y, z), 1).astype(float)); fine = .000042 if st in ("fade", "crop") else .000040
    for o in [o for o in bpy.data.objects if o.name.startswith("Xtra")]: bpy.data.objects.remove(o)
    if st not in ("fade", "crop"):
        from mathutils.bvhtree import BVHTree
        B = b.data; V = np.empty(len(B.vertices) * 3); B.vertices.foreach_get("co", V); V = V.reshape(-1, 3); F_ = np.array([p.vertices[:] for p in B.polygons]); q = sk.r[F_].mean(1); keep = (q[:, 2] > 1.30) & (np.abs(q[:, 0]) < .25) & (sk.ear[F_].max(1) < .30) & (sk.isb[F_].min(1) > .5); keep &= (q[:, 2] < 1.51) | (np.arange(len(F_)) % 1 == 0); tr = BVHTree.FromPolygons(V.tolist(), F_[keep].tolist())
    if st == "fade": HAIR.append(strands("Hair", sk, d_scalp, int(85000 * density), 1, comb_scalp, lambda p: len_scalp(p) * HR.get("len", 1.), lambda p: np.interp(p[:, 2], [1.62, 1.69, 1.715], [.28, .42, .46]), H_, .000042, 7, .55, .0060, .15, .30))
    if st == "crop": HAIR.append(strands("Hair", sk, d_scalp, int(95000 * density), 1, lambda p, R: unit(comb_scalp(p, R) * np.array((.6, -.55, .8)) + np.array((0, -.1, .1))), lambda p: np.interp(p[:, 2] + .008 * ss(60, 20, az(p)), [1.54, 1.60, 1.645, 1.68, 1.71], [.0030, .0050, .0085, .0125, .0170]) * (.4 + .6 * ss(0, .010, edge(p))), lambda p: np.interp(p[:, 2], [1.62, 1.69, 1.715], [.26, .42, .50]), H_, .000044, 7, .45, .0050, .22, .35))
    if st == "side_part":
        xp = .030; top = lambda p: ss(1.655, 1.678, p[:, 2] + .010 * ss(60, 25, az(p))); Pt = E_n(lambda p: d_scalp(p) * top(p) * (1 - .8 * np.exp(-((p[:, 0] - xp - .0012 * np.sin(p[:, 1] * 160)) / .0011) ** 2) * (p[:, 1] < .0)), 62000, 1)
        def fld(P_, r0, l): over = r0[:, 0] < xp; fr = 1 - ss(-.13, -.06, r0[:, 1]); return X(np.where(over, -1. + .15 * fr, .55), np.where(over, .30 + .55 * fr, .55), np.where(over, .30 * fr * (l < .025) - .15, -.8))
        HAIR.append(grow("Hair", tr, *Pt, fld, lambda r: .030 + .034 * ss(xp + .012, xp - .02, r[:, 0]) * (1 - .4 * ss(0, .06, r[:, 1])), lambda Q, r0, l: .006 + .012 * ss(1.67, 1.71, Q[:, 2]) + .005 * (1 - ss(-.14, -.09, r0[:, 1])) * (r0[:, 0] < xp), H_, fine, clump=.55, frizz=.0010))
        HAIR.append(strands("Side", sk, lambda p: d_scalp(p) * (1 - .8 * top(p)), int(52000 * density), 8, lambda p, R: unit(np.stack((np.zeros(len(p)), np.full(len(p), .75), np.full(len(p), -.8)), 1) + np.stack((wob(p, 60, 1), wob(p, 55, 4), wob(p, 50, 7)), 1) * .25), lambda p: np.interp(p[:, 2], [1.54, 1.60, 1.64, 1.68], [.0040, .0070, .0110, .0150]) * (.4 + .6 * ss(0, .010, edge(p))), lambda p: k(p, .20), H_, fine, 7, .4, .005, .14, .15))
    if st == "long_back":
        c0, sl = np.array((0, -.030, 1.671)), .17; onband = lambda Q: np.exp(-((Q[:, 2] - (c0[2] - sl * (Q[:, 1] - c0[1]))) / .016) ** 4) * bool(HR.get("band"))
        def fld(P_, r0, l): t = ss(.015, .075, P_[:, 1]); sx = np.sign(P_[:, 0]) * ss(.02, .06, np.abs(P_[:, 0])); return X(.04 * sx * (1 - t) + .20 * t * sx * ss(1.655, 1.600, P_[:, 2]) * (np.abs(P_[:, 0]) < .095), .95 * (1 - t) + .10 * t, .10 * (1 - t) * (P_[:, 2] > 1.68) - .25 * (1 - t) * (P_[:, 2] < 1.66) - t)
        HAIR.append(grow("Hair", tr, *E_n(d_scalp, 90000, 1), fld, lambda r: np.interp(r[:, 2], [1.54, 1.60, 1.66, 1.72], [.150, .215, .285, .340]) - .3 * np.minimum(r[:, 1], .03), lambda Q, r0, l: (.011 + .007 * ss(1.68, 1.72, Q[:, 2]) + .014 * ss(1.60, 1.53, Q[:, 2]) * ss(.01, .05, Q[:, 1]) - .006 * ss(.03, .0, Q[:, 1]) * ss(1.66, 1.63, Q[:, 2])) * (1 - .75 * onband(Q)) * (1 - .80 * ss(1.665, 1.645, r0[:, 2]) * ss(.030, .005, r0[:, 1])), H_, fine, 2600, clump=.80, frizz=.0011, hug=lambda Q: np.interp(Q[:, 2], [1.52, 1.64], [.05, .42]), pts=22))
        if HR.get("band"): cl = bpy.data.materials.get("Band") or simple("Band", tuple(HR["band"]), .85, **{"Specular IOR Level": .25}); ring(tr, "Xtra_band", c0, sl, ((-.0125, .0035), (-.0120, .0068), (-.006, .0078), (.006, .0078), (.0120, .0068), (.0125, .0035)), cl)
    if st == "tied":
        h = tr.ray_cast(Vector((0, .3, 1.655)), Vector((0, -1, 0))); T0 = np.array(h[0]) + np.array((0, .011, 0))
        HAIR.append(grow("Hair", tr, *E_n(d_scalp, 85000, 1), lambda P_, r0, l: unit(unit(T0 - P_) + np.stack((np.zeros(len(P_)), np.full(len(P_), .15), .30 * (r0[:, 2] > 1.68) * (l < .02)), 1)), lambda r: np.linalg.norm(r - T0, axis=1) * 1.30 + .02, lambda Q, r0, l: .0035 + .0045 * ss(1.66, 1.71, Q[:, 2]), H_, fine, 2200, clump=.45, frizz=.0008, hug=.6, stop=T0))
        R = np.random.default_rng(4); m = int(26000 * density); q = R.normal(0, .0052, (m, 3)) * (1, .35, 1); HAIR.append(grow("Tail", tr, T0 + q, np.tile((0, 1., .1), (m, 1)), T0 + q, R, lambda P_, r0, l: X(r0[:, 0] * 10, .9 * (l < .03) + .10, .15 - 1.3 * min(1, l / .05)), lambda r: k(r, .235), lambda Q, r0, l: k(Q, .014 * min(1, l / .02)), H_, fine, 500, clump=.5, frizz=.0030, hug=.0))
        bpy.ops.mesh.primitive_torus_add(location=T0 + np.array((0, .003, 0)), rotation=(math.pi / 2, 0, 0), major_radius=.0098, minor_radius=.0032); o = bpy.context.object; o.name = "Xtra_tie"; o.data.materials.append(bpy.data.materials.get("Tie") or simple("Tie", (.01, .06, .03), .7)); bpy.ops.object.shade_smooth()
    if BE["len"] > .5: HAIR.append(strands("Philtrum", sk, lambda p: ss(.0100, .0070, np.abs(p[:, 0])) * ss(1.5585, 1.5605, p[:, 2]) * (1 - ss(1.5700, 1.5725, p[:, 2])) * (p[:, 1] < -.140), int(1500 * density), 9, lambda p, R: unit(np.stack((p[:, 0] * 25, np.full(len(p), -.1), np.full(len(p), -1.)), 1)), lambda p: np.clip((p[:, 2] - 1.5572) * .9 + .0016, .0018, .0052), lambda p: k(p, .22), B_, .000050, 5, .1, .003, .14, .5))
    if st == "fade": HAIR.append(strands("Fade", sk, lambda p: d_scalp(p) * ss(44, 56, az(p)) * (1 - ss(1.668, 1.685, p[:, 2])), int(42000 * density), 8, comb_scalp, lambda p: np.interp(p[:, 2], [1.54, 1.60, 1.645, 1.68], [.0016, .0026, .0040, .0060]), lambda p: k(p, .22), H_, .000044, 4, .0, .004, .16, .3))
    HAIR.append(strands("BabyHair", sk, lambda p: np.exp(-((p[:, 2] - hairline(az(p)) + wob(p, 170, 5) * .0022 - .0035) / .0038) ** 2) * (az(p) < 60) * .9, int(1500 * density), 5, comb_scalp, lambda p: k(p, .0060), lambda p: k(p, .62 if st == "fade" else .25), H_, .000022, 6, .0, .004, .45, .5))
    if BE["len"]:
        bl = BE["len"]; thin_ = .000052 if bl > .5 else .000036
        HAIR.append(strands("Beard", sk, d_beard, int(34000 * density * BE["dens"]), 2, comb_beard, lambda p: len_beard(p) * bl, lambda p: k(p, .40), B_, thin_, 6, .20 * (bl > .5), .0030, .24, .4))
        HAIR.append(strands("Moustache", sk, lambda p: d_beard(p) * (1 - .92 * ss(.016, .037, np.abs(p[:, 0]))) * ss(1.548, 1.560, p[:, 2]), int(5000 * density * BE["dens"] * (.35 if bl < .5 else 1)), 6, comb_beard, lambda p: np.where(np.abs(p[:, 0]) < .025, np.clip((p[:, 2] - 1.5572) * 1.05 + .0014, .0016, .0060), .0060) * min(1, bl * 1.3), lambda p: k(p, .24), B_, thin_, 6, .15 * (bl > .5), .0030, .14, .5))
    HAIR.append(strands("Brows", sk, d_brow, BR["count"], 3, comb_brow, lambda p: np.interp(np.abs(p[:, 0]), [.009, .02, .053], [.0050, .0082, .0062]) * (.35 + .65 * BR["width"]), lambda p: k(p, .15), E_, .000037, 5, .0, .0025, .09, .8))

def shirt(b):
    import bmesh
    n = np.array([v.co for v in b.data.vertices]); bm = bmesh.new(); bm.from_mesh(b.data); bd = b.vertex_groups["body"].index; dl = bm.verts.layers.deform.active; [bm.verts.layers.shape.remove(l) for l in list(bm.verts.layers.shape.values())]
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if bd not in v[dl] or v.co.z < .95 or v.co.z > 1.56 or abs(v.co.x) > .60], context="VERTS")
    for co, no in ((tuple(Vector((0, -.075, 1.437)) + NK), Vector((0, -.50, 1)).normalized()),): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_outer=True, dist=1e-5)
    for _ in range(3): bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update(); rim = []
    for v in bm.verts: v.co += v.normal * (.0095 if not (v.is_boundary and v.co.z > 1.36) else .0035)
    rim = [v.co.copy() for v in bm.verts if v.is_boundary and v.co.z > 1.36 and abs(v.co.x) < .13]
    me = bpy.data.meshes.new("Shirt"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("Shirt", me); bpy.context.scene.collection.objects.link(o); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o.modifiers.new("S", "SUBSURF").render_levels = 2
    s = N("Cloth"); tc = s.n("ShaderNodeTexCoord").outputs["Object"]; w = s.n("ShaderNodeTexWave", i={"Vector": tc, "Scale": 260., "Distortion": 1.5, "Detail": 2.}).outputs[0]; f = s.n("ShaderNodeTexNoise", i={"Vector": tc, "Scale": 9., "Detail": 3.}).outputs[0]
    b1 = s.n("ShaderNodeBump", i={"Strength": .10, "Distance": .0002, "Height": s.n("ShaderNodeTexNoise", i={"Vector": tc, "Scale": 900., "Detail": 2.}).outputs[0]}); b2 = s.n("ShaderNodeBump", i={"Strength": .6, "Distance": .012, "Height": f, "Normal": b1.outputs[0]})
    s.put(s.out.inputs[0], s.n("ShaderNodeBsdfPrincipled", i={"Base Color": (.008, .085, .040, 1), "Roughness": .72, "Sheen Weight": .25, "Normal": b2})); me.materials.append(s.m)
    from mathutils.bvhtree import BVHTree
    bdg = [any(e.group == bd for e in v.groups) for v in b.data.vertices]; tr = BVHTree.FromPolygons(n.tolist(), [tuple(p.vertices) for p in b.data.polygons if bdg[p.vertices[0]]])
    M_ = 240; V = []; rows = ((-.010, .0120), (-.004, .0115), (.002, .0090), (.009, .0062), (.0150, .0050), (.0175, .0044), (.0180, .0028), (.0140, .0020))
    for up, off in rows:                                                   # rays from the neck axis inside the same slanted plane that cuts the shirt
        L_ = []
        for t in np.linspace(0, 2 * math.pi, M_, endpoint=False):
            d = Vector((math.sin(t), math.cos(t), .5 * math.cos(t))).normalized(); h = tr.ray_cast((Vector((0, -.03, 1.4595 + up)) + NK), d, .4); L_.append((h[0] - (Vector((0, -.03, 1.4595 + up)) + NK)).length + off)
        L_ = np.array(L_); L_ = np.mean([np.roll(L_, k) for k in range(-4, 5)], 0)
        for t, l in zip(np.linspace(0, 2 * math.pi, M_, endpoint=False), L_): V.append((Vector((0, -.03, 1.4595 + up)) + NK) + Vector((math.sin(t), math.cos(t), .5 * math.cos(t))).normalized() * l)
    m2 = bpy.data.meshes.new("Collar"); m2.from_pydata(V, [], [(i * M_ + j, i * M_ + (j + 1) % M_, (i + 1) * M_ + (j + 1) % M_, (i + 1) * M_ + j) for i in range(len(rows) - 1) for j in range(M_)]); m2.polygons.foreach_set("use_smooth", [True] * len(m2.polygons))
    set_attr(m2, "arc", np.tile(np.linspace(0, 1, M_, endpoint=False), len(rows))); k = N("Rib"); w = k.math("SINE", k.math("MULTIPLY", k.attr("arc").outputs["Fac"], 2 * math.pi * 150)); bp = k.n("ShaderNodeBump", i={"Strength": .7, "Distance": .0007, "Height": w})
    k.put(k.out.inputs[0], k.n("ShaderNodeBsdfPrincipled", i={"Base Color": (.007, .060, .030, 1), "Roughness": .8, "Sheen Weight": .2, "Normal": bp})); m2.materials.append(k.m); co2 = bpy.data.objects.new("Collar", m2); bpy.context.scene.collection.objects.link(co2); co2.modifiers.new("S", "SUBSURF").render_levels = 1
    return o

# ---------------------------------------------------------------- expressions (same names on every future head)
def both(**k): return {q: v for a, v in k.items() for q in ((a + "Left", a + "Right") if a + "Left" in KEYS else (a,))}
KEYS = {"browDownLeft", "browOuterUpLeft", "cheekSquintLeft", "eyeBlinkLeft", "eyeSquintLeft", "eyeWideLeft", "mouthDimpleLeft", "mouthFrownLeft", "mouthLowerDownLeft", "mouthPressLeft", "mouthSmileLeft", "mouthStretchLeft", "mouthUpperUpLeft", "noseSneerLeft", "eyeLookDownLeft", "eyeLookUpLeft"}
EXPR = {
    "neutral": both(mouthPress=.22, mouthRollLower=.18, mouthRollUpper=.15, browDown=.18, eyeSquint=.10),
    "blink_L": dict(eyeBlinkLeft=1.), "blink_R": dict(eyeBlinkRight=1.),
    "focus": both(browDown=.95, eyeSquint=.42, mouthPress=.20, mouthRollLower=.12, mouthRollUpper=.10, jawForward=.14),
    "effort": both(browDown=1.15, eyeSquint=.60, cheekSquint=.45, noseSneer=.62, mouthStretch=.75, mouthUpperUp=.62, mouthLowerDown=.75, mouthSmile=.15, jawForward=.15),
    "joy": both(mouthSmile=1.02, jawOpen=.52, mouthUpperUp=.56, mouthLowerDown=.22, mouthStretch=.12, mouthDimple=.15, cheekSquint=.52, eyeSquint=.36, browOuterUp=.22, browInnerUp=.06, noseSneer=.12),
    "roar": both(jawOpen=.74, mouthSmile=.32, mouthStretch=.70, mouthUpperUp=1.0, mouthLowerDown=.50, noseSneer=.95, browDown=1.30, eyeSquint=.45, cheekSquint=.50),
    "frustration": both(eyeBlink=.78, browDown=1.40, browInnerUp=.10, mouthStretch=.55, mouthUpperUp=.50, mouthLowerDown=.55, mouthLeft=.15, mouthFrown=.25, noseSneer=.55, cheekSquint=.45, eyeSquint=.35),
    "disappointment": both(browInnerUp=.95, browDown=.20, mouthPress=.50, mouthFrown=.30, mouthRollLower=.16, mouthRollUpper=.08, eyeBlink=.20),
    "surprise": both(browInnerUp=.85, browOuterUp=.90, eyeWide=.35, jawOpen=.40, mouthFunnel=.10, mouthUpperUp=.38),
    "smile": both(mouthSmile=.92, jawOpen=.19, mouthUpperUp=.54, mouthLowerDown=.20, mouthStretch=.10, mouthDimple=.15, cheekSquint=.60, eyeSquint=.42, browOuterUp=.18, browInnerUp=.05),
    "angry": both(browDown=1.45, noseSneer=.62, mouthPress=.55, mouthRollLower=.15, mouthRollUpper=.12, mouthFrown=.26, mouthUpperUp=.10, jawForward=.25, eyeSquint=.55, cheekSquint=.20),
    "excited": both(mouthSmile=.92, jawOpen=.34, mouthUpperUp=.52, mouthLowerDown=.10, browOuterUp=.85, browInnerUp=.50, cheekSquint=.30, eyeWide=.12),
    "appeal": both(jawOpen=.70, browInnerUp=.25, browOuterUp=.40, browDown=.55, mouthUpperUp=.95, mouthLowerDown=.25, mouthStretch=.50, mouthSmile=.25, noseSneer=.40, eyeSquint=.15),
    "confident": dict(mouthSmileLeft=.62, mouthSmileRight=.22, mouthDimpleLeft=.40, mouthDimpleRight=.10, cheekSquintLeft=.35, cheekSquintRight=.12, eyeSquintLeft=.35, eyeSquintRight=.30, browOuterUpLeft=.48, browDownRight=.35, browDownLeft=.10, mouthPressLeft=.15, mouthPressRight=.15),
    "nervous": both(browInnerUp=.95, browDown=.45, mouthPress=.20, mouthStretch=.70, mouthRollLower=.55, mouthFrown=.15, eyeSquint=.12),
    "tired": both(browInnerUp=.35, jawOpen=.15, mouthFunnel=.18, cheekPuff=.20, mouthFrown=.12, eyeSquint=.15),
    "pain": both(eyeBlink=.62, eyeSquint=.90, cheekSquint=.75, browDown=1.10, browInnerUp=.60, noseSneer=.85, mouthStretch=.95, mouthUpperUp=.70, mouthLowerDown=.55, jawOpen=.10),
    "blink": both(eyeBlink=1.),
    "talk_aa": both(jawOpen=.36, mouthUpperUp=.12), "talk_ee": both(mouthStretch=.45, mouthSmile=.22, jawOpen=.10, mouthUpperUp=.25, mouthLowerDown=.30), "talk_oo": dict(mouthPucker=.75, mouthFunnel=.40, jawOpen=.12),
    "talk_mm": both(mouthPress=.35, mouthRollLower=.30, mouthRollUpper=.30), "talk_fv": both(mouthRollLower=.60, mouthUpperUp=.35, jawOpen=.05),
    "look_left": both(mouthPress=.2), "look_right": both(mouthPress=.2), "look_up": both(eyeLookUp=.8, mouthPress=.2), "look_down": both(eyeLookDown=.8, mouthPress=.2),
    "jaw_open": dict(jawOpen=.7),
}
# whole-head part of an expression: chin up, turn, tilt (degrees) and neck tension 0..1
POSE = dict(angry=(-5, 0, 0, .55), excited=(3, 0, 2, .10), appeal=(10, 0, 0, .80), confident=(4, 5, -5, 0), nervous=(-2, 0, 0, .35), tired=(-6, 0, 6, 0), pain=(-5, 9, 8, .70), focus=(-5, 0, 0, .25), effort=(-2, 0, 3, .8), joy=(5, 0, -5, .20), roar=(6, 0, 3, 1.), frustration=(-7, -9, 4, .3), disappointment=(-8, 0, 3, 0), surprise=(2, 0, 0, .2), smile=(2, 0, -3, 0))
PIVOT = Vector((0, -.015, 1.530))
def head_rot(ps): return head_matrix(ps)
def head_matrix(ps):
    p, y, r_, _ = ps; return Matrix.Translation(PIVOT) @ Matrix.Rotation(math.radians(y), 4, "Z") @ Matrix.Rotation(math.radians(r_), 4, "Y") @ Matrix.Rotation(math.radians(-p), 4, "X") @ Matrix.Translation(-PIVOT)
head_w = lambda p: ss(1.450, 1.532, p[:, 2] - .30 * (p[:, 1] + .04))
def pose_head(face, eyes, ps):
    """Turns head, eyes, teeth, lashes and hair together; the neck follows softly and the shoulders stay."""
    M = np.array(head_matrix(ps)); ten = ps[3]; tf = lambda p: p @ M[:3, :3].T + M[:3, 3]
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.data.shape_keys or o.name == "Human": continue
        kb = o.data.shape_keys.key_blocks; m = len(o.data.vertices); g = lambda k: (lambda a: (k.data.foreach_get("co", a), a.reshape(-1, 3))[1])(np.empty(m * 3)); B0 = g(kb[0]); mx = B0.copy()
        for k in kb[1:]:
            if k.value and k.name != "Pose": mx += k.value * (g(k) - B0)
        k = kb.get("Pose") or o.shape_key_add(name="Pose", from_mix=False); k.data.foreach_set("co", (B0 + tf(mx) - mx).ravel()); k.value = 1.
    me = face.data; m = len(me.vertices); q = np.empty(m * 3); me.vertices.foreach_get("co", q); q = q.reshape(-1, 3); nr = np.empty(m * 3); me.vertices.foreach_get("normal", nr); r0 = np.empty(m * 3); me.attributes["rest"].data.foreach_get("vector", r0); r0 = r0.reshape(-1, 3)
    w = head_w(r0)[:, None]; A0, B1 = np.array((.058, .002, 1.545)), np.array((.013, -.082, 1.450)); r3 = np.c_[np.abs(r0[:, 0]), r0[:, 1:]]; t = np.clip(((r3 - A0) @ (B1 - A0)) / ((B1 - A0) @ (B1 - A0)), 0, 1); d = np.linalg.norm(r3 - A0 - t[:, None] * (B1 - A0), axis=1)
    q = q + nr.reshape(-1, 3) * (ten * np.sin(np.pi * t) ** .5 * (.0065 * np.exp(-(d / .0080) ** 2) - .0030 * np.exp(-((d - .018) / .009) ** 2)))[:, None]; q = q * (1 - w) + tf(q) * w; me.vertices.foreach_set("co", q.ravel()); me.update()
    for h in HAIR:
        a = h.data.attributes["position"].data; p = np.empty(len(a) * 3, np.float32); a.foreach_get("vector", p); p = p.reshape(-1, 3); w = np.where(p[:, 2:] > 1.51, 1, head_w(p)[:, None]); a.foreach_set("vector", (p * (1 - w) + tf(p) * w).astype(np.float32).ravel()); h.data.update_tag()
    bpy.context.view_layer.update(); H = Matrix(M.tolist())
    for o in eyes + [o for o in bpy.data.objects if o.name.startswith(("Wet", "Xtra"))]: o.matrix_basis = H @ o.matrix_basis
GAZE = dict(disappointment=(0, -11), nervous=(8, -2), tired=(0, -5), pain=(0, -4), look_left=(22, 0), look_right=(-22, 0), look_up=(0, 16), look_down=(0, -18))     # added to "looks at the viewer"
LID = dict(neutral=2.0, smile=2.1, joy=2.0, focus=2.6, angry=3.0, excited=1.0, confident=2.4, effort=2.6, roar=2.4, disappointment=None, nervous=1.6, appeal=1.2, frustration=None, surprise=-.4, tired=4.2, pain=None)   # mm of iris under the upper lid
def state(name, side=1.05):
    k = {q: v * (side if q.endswith("Left") and name not in ("neutral", "focus") else 1.) for q, v in EXPR[name].items()}
    return dict(keys=k, pose=np.array(POSE.get(name, (0, 0, 0, 0)), float), gaze=np.array(GAZE.get(name, (0, 0)), float), lid=LID.get(name))
def muscles(k):
    """Folds and bulges follow from the muscles that act, so any mix of expressions folds correctly. Returns left, right."""
    out = []
    for e in ("Left", "Right"):
        g = lambda q: k.get(q + e, k.get(q, 0.)); c = lambda v, m=1.: min(max(v, 0.), m)
        sm, sn, uu, bd, bi, bo, es, cs = [g(q) for q in ("mouthSmile", "noseSneer", "mouthUpperUp", "browDown", "browInnerUp", "browOuterUp", "eyeSquint", "cheekSquint")]
        out.append(dict(cheek=c(.75 * sm + .25 * cs, 1.2), fold=c(.80 * sm + .45 * sn + .20 * uu, 1.2), bag=c(.5 * es + .6 * cs), glab=c(bd * .9 - .55), nosew=c(1.2 * sn - .15), fore=c(.42 * bi + .32 * bo - .08), corner=c(.8 * sm + .3 * g("mouthDimple")), crow=c(.55 * cs + .30 * es + .20 * sm - .10)))
    return out
FACE_OB = None
def sculpt(b, k):
    """A dense copy of the face on which the skin really folds."""
    global FACE_OB
    if FACE_OB: m = FACE_OB.data; bpy.data.objects.remove(FACE_OB); bpy.data.meshes.remove(m)
    bpy.context.view_layer.update(); ev = b.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh().copy(); ev.to_mesh_clear(); nv = len(me.vertices)
    V = np.empty(nv * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); nr = np.empty(nv * 3); me.vertices.foreach_get("normal", nr); nr = nr.reshape(-1, 3); p = np.empty(nv * 3); me.attributes["rest"].data.foreach_get("vector", p); p = p.reshape(-1, 3)
    inn = np.empty(nv); me.attributes["inner"].data.foreach_get("value", inn); w = np.where((p[:, 2] > 1.50) & (p[:, 1] < -.04), 1 - np.clip(inn * 2, 0, 1), 0); x, z = np.abs(p[:, 0]), p[:, 2]; G = lambda v, c, r_: np.exp(-((v - c) / r_) ** 2)
    L, R_ = muscles(k); q = lambda n: L[n] + (R_[n] - L[n]) * ss(.004, -.004, p[:, 0]); D = np.zeros(nv); U = np.zeros((nv, 3)); wob_ = wob(p, 210, 11) * .5
    G3 = np.exp(-((x - .043) ** 2 + (p[:, 1] + .118) ** 2 + (z - 1.590) ** 2) / .0155 ** 2); D += q("cheek") * G3 * .0026; U[:, 2] += q("cheek") * G3 * .0022
    nz = x - (.0195 + .52 * (1.588 - z)) - .0010 * wob_; Mf = ss(1.549, 1.560, z) * (1 - ss(1.583, 1.591, z)) * (x > .010) * (x < .055) * (p[:, 1] < -.09); D += q("fold") * Mf * (-.0017 * G(nz, 0, .0020) + .0021 * G(nz, .0065, .0055))
    lid = ss(.013, .019, x) * (1 - ss(.040, .047, x)) * (p[:, 1] < -.10); low = 1.6125 - 7. * (x - .030) ** 2 * -1; D += q("bag") * lid * (.0011 * G(z, low - .0005, .0022) - .0008 * G(z, low - .0052, .0013))
    g_ = q("glab"); D += g_ * (p[:, 1] < -.12) * (-.0015 * G(x, .0053 + .0007 * wob_, .0012) * G(z, 1.637, .0085) + .0017 * G(x, .0125, .0055) * G(z, 1.638, .0060)); U[:, 0] -= np.sign(p[:, 0]) * g_ * .0022 * G(x, .016, .010) * G(z, 1.638, .010); U[:, 2] -= g_ * .0010 * G(x, .010, .010) * G(z, 1.640, .010)
    D -= q("nosew") * .0008 * np.clip(np.cos(2 * np.pi * (z + x * .35) / .0052 + wob_), 0, 1) ** 2 * G(x, .004, .0070) * G(z, 1.624, .0070) * (p[:, 1] < -.13)
    D -= q("fore") * .0009 * np.clip(np.cos(2 * np.pi * z / .0092 + 2.2 * wob_ + 25 * x), 0, 1) ** 3 * ss(1.650, 1.656, z) * (1 - ss(1.674, 1.684, z)) * (1 - ss(.026, .046, x)) * (p[:, 1] < -.10)
    D += q("corner") * (p[:, 1] < -.10) * (-.0019 * G(x, .0335, .0035) * G(z, 1.5520, .0045) + .0010 * G(x, .0415, .0050) * G(z, 1.5510, .0080))
    fan = np.arctan2(z - 1.619, x - .036); D -= q("crow") * .0005 * np.clip(np.cos(fan * 15 + 1.5 * wob_), 0, 1) ** 3 * G(x, .055, .0075) * G(z, 1.619, .0090) * (p[:, 1] < -.06)
    V = V + ((nr * D[:, None]) + U) * w[:, None]; FACE_OB = bpy.data.objects.new("Face", me)
    if me.shape_keys: FACE_OB.shape_key_clear()
    me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.update(); bpy.context.scene.collection.objects.link(FACE_OB); b.hide_render = True
    for n, v in dict(FORE="fore", GLAB="glab", CROW="crow", NASO="fold").items(): b.data.materials[0].node_tree.nodes[n].outputs[0].default_value = .45 * (L[v] + R_[v]) / 2 + .02
    return FACE_OB
def set_keys(k):
    for o in bpy.data.objects:
        if o.type == "MESH" and o.data.shape_keys:
            for q in o.data.shape_keys.key_blocks[1:]: q.slider_max = 2.; q.slider_min = -1.; q.value = k.get(q.name, 0.)
def lid_top(b, eyes):
    out = []
    for (c, xs, zs, M), e in zip(eye_opening(b, eyes), eyes[::2]): f = e.matrix_basis.to_3x3() @ Vector((0, -e["r"], 0)); col = zs[M[:, np.abs(xs - f.x) < .0015].any(1)]; out.append((f.z + IRIS - (col.max() if len(col) else -.011)) * 1000)
    return out
def view_dir(st, yaw, follow=1.):
    """Eye angles, in head space, that look at the viewer whatever the head does."""
    if yaw > 30: return np.zeros(2)
    a = math.radians(yaw * follow); d = head_rot(st["pose"]).to_3x3().inverted() @ Vector((math.sin(a), -math.cos(a), 0)); return np.degrees([math.atan2(d.x, -d.y), math.atan2(d.z, math.hypot(d.x, d.y))])
def apply_state(b, eyes, st, yaw=0., tag="", fit=True, follow=1.):
    for o in eyes: o.location = o["loc0"]
    k = dict(st["keys"]); set_keys(k); g = view_dir(st, yaw, follow) + st["gaze"]
    if eyes: gaze(eyes, *g); bpy.context.view_layer.update()
    if eyes and st["lid"] is not None and fit:                                  # the upper lid is set against the iris, for each eye
        h = {"Left": 0., "Right": 0.}; base = {e: k.get("eyeBlink" + e, 0.) for e in h}
        for _ in range(3):
            for e, t in zip(("Left", "Right"), lid_top(b, eyes)): h[e] = max(-.35, min(.7, h[e] + (st["lid"] - t) * .085)); k["eyeBlink" + e] = base[e] + h[e]
            set_keys(k); bpy.context.view_layer.update()
        st["lidfix"] = h
    f = sculpt(b, k); bpy.context.view_layer.update()
    if tag and eyes: eye_check(f, eyes, tag, g[0])
    return f
def express(b, eyes, name): return apply_state(b, eyes, state(name))

def build():
    b = make_human(); n = paint_skin(b); me = b.data; me.materials.clear(); me.materials.append(skin_material()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    from mathutils.bvhtree import BVHTree
    bdg = b.vertex_groups["body"].index; isb = np.array([any(e.group == bdg for e in v.groups) for v in me.vertices]); tr = BVHTree.FromPolygons(n.tolist(), [tuple(p.vertices) for p in me.polygons if isb[p.vertices[0]]])
    set_attr(me, "isbody", isb); inn = np.zeros(len(n))                                                 # inside the mouth or nostrils: something is in front of it
    for i in np.where(isb & (np.abs(n[:, 0]) < .034) & (n[:, 2] > 1.525) & (n[:, 2] < 1.585) & (n[:, 1] < -.05))[0]: inn[i] = tr.ray_cast(Vector(n[i]) + Vector((n[i][0] * .03, -.0012, 0)), Vector((n[i][0] * 8, -1, 0)).normalized(), .05)[0] is not None
    set_attr(me, "inner", inn)
    set_attr(me, "ear", [next((e.weight for e in v.groups if e.group == b.vertex_groups["ears"].index), 0.) for v in me.vertices]); a = az(n)
    set_attr(me, "stubble", np.maximum(d_scalp(n) * np.interp(n[:, 2], [1.54, 1.60, 1.68], [.30, .45, .90]), d_beard(n) * .90 * BE["shade"])); set_attr(me, "stubble", np.maximum([a.value for a in me.attributes["stubble"].data], np.maximum(d_brow(n) * .30, .62 * BE["shade"] * bool(BE["len"]) * ss(.020, .010, np.abs(n[:, 0])) * ss(1.558, 1.564, n[:, 2]) * (1 - ss(1.570, 1.574, n[:, 2])) * (n[:, 1] < -.14))))
    m = b.modifiers.new("S", "SUBSURF"); m.levels = m.render_levels = 2; eyes = make_eyes(b); set_keys(state("neutral")["keys"]); bpy.context.view_layer.update(); centre_eyes(b, eyes); shirt(b)
    for o in bpy.data.objects:
        if "tongue" in o.name: o.data.materials.clear(); o.data.materials.append(simple("Tongue", (.30, .085, .070), .32, **{"Subsurface Weight": .25, "Subsurface Scale": .004})); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        if "eyelashes" in o.name: o.data.materials.clear(); o.data.materials.append(simple("Lash", (.006, .004, .003), .5))
    return b, eyes
def mix_check(b):
    """Every pair of expressions at half and half: no skin triangle may turn inside out more than in the two alone."""
    kb = b.data.shape_keys.key_blocks; m = len(b.data.vertices); g = lambda k: (lambda a: (k.data.foreach_get("co", a), a.reshape(-1, 3))[1])(np.empty(m * 3)); B0 = g(kb[0]); bd = b.vertex_groups["body"].index
    F = np.array([p.vertices[:3] for p in b.data.polygons if all(B0[i, 2] > 1.48 for i in p.vertices) and any(e.group == bd for e in b.data.vertices[p.vertices[0]].groups)]); inn = np.empty(m); b.data.attributes["inner"].data.foreach_get("value", inn); F = F[inn[F].max(1) == 0]
    nrm = lambda V: np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n0 = nrm(B0); D = {n: sum((v * (g(kb[k]) - B0) for k, v in e.items()), np.zeros_like(B0)) for n, e in EXPR.items()}; flip = lambda d: int(((nrm(B0 + d) * n0).sum(1) < 0).sum())
    one = {n: flip(d) for n, d in D.items()}; L = list(D); bad = [(p, q, f) for i, p in enumerate(L) for q in L[i + 1:] for f in [flip((D[p] + D[q]) / 2)] if f > max(one[p], one[q]) + 2]; print("INFO_ turned triangles alone:", {k: v for k, v in one.items() if v}, "| pairs", len(L) * (len(L) - 1) // 2, "worse than alone:", bad[:8])
SIXTEEN = "neutral smile joy excited confident focus effort angry roar appeal frustration disappointment surprise nervous tired pain".split()
def store(b, eyes):
    """Bakes the 16 expressions, lids fitted, into named shape keys on skin, teeth, tongue and lashes. Fine folds stay in sculpt() and later in the normal map."""
    info = {}
    for n in SIXTEEN:
        st = state(n); apply_state(b, eyes, st); k = dict(st["keys"])
        for e, v in st.get("lidfix", {}).items(): k["eyeBlink" + e] = k.get("eyeBlink" + e, 0.) + v
        info[n] = dict(head_up_turn_tilt_neck=st["pose"].tolist(), gaze_right_up=st["gaze"].tolist(), arkit={q: round(float(v), 4) for q, v in k.items()})
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.data.shape_keys or o == FACE_OB: continue
        kb = o.data.shape_keys.key_blocks; g = lambda q: (lambda a: (q.data.foreach_get("co", a), a)[1])(np.empty(len(o.data.vertices) * 3)); B0 = g(kb[0]); D = {q.name: g(q) - B0 for q in kb[1:]}
        for n in SIXTEEN:
            v = B0 + sum((w * D[q] for q, w in info[n]["arkit"].items() if q in D), np.zeros_like(B0)); q = o.shape_key_add(name=n, from_mix=False); q.data.foreach_set("co", v.astype(np.float32)); q.value = 0.
    b["expressions"] = json.dumps(info); b["player"] = PID; set_keys({}); b.hide_render = False; print("INFO_ stored", len(info), "expressions")
SHOTS = dict(front=("neutral", 0), threequarter=("neutral", 38), profile=("neutral", 90), smile=("smile", 10), joy=("joy", 10), focus=("focus", 8), angry=("angry", 8), roar=("roar", 16), disappointed=("disappointment", 14))
if __name__ == "__main__" and "--lib" not in A:
    b, eyes = build(); cam = studio()
    if "--mix" in A: mix_check(b)
    if "--save" in A:
        t = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons); print("INFO_", {o.name: t(o) for o in bpy.data.objects if o.type == "MESH"}); print("INFO_ height", round(max(v.co.z for v in b.data.vertices if any(e.group == b.vertex_groups["body"].index for e in v.groups)), 3))
        store(b, eyes); m = FACE_OB.data; bpy.data.objects.remove(FACE_OB); bpy.data.meshes.remove(m)
        bpy.ops.wm.save_as_mainfile(filepath=opt("--save", ""), compress=True); sys.exit(0)
    if "--bust" in A:                                                           # one cut-out for the team line-up, same scale for everybody
        bpy.data.objects["Back"].hide_render = True; bpy.context.scene.render.film_transparent = True; bpy.context.scene.render.image_settings.color_mode = "RGBA"
    def frame(st, yaw, tag="", fit=True, follow=1.):
        f = apply_state(b, eyes, st, yaw, tag, fit, follow)
        if "--bald" not in A: groom(f)
        wet_line(f, eyes); pose_head(f, eyes, st["pose"]); aim(cam, yaw)
        if "--bust" in A: aim(cam, yaw, (0, -.05, 1.46), 2.6); json.dump(dict(name=PL["name"], floor=FLOOR, tall=TALL, target=PL["height"]), open(f"{OUT}/{FILE}_bust.json", "w"))
    if "--clip" in A:                                                           # neutral - smile - joy - neutral, 3 s; mouth leads, eyes and head follow
        D_ = opt("--clip", ""); os.makedirs(D_, exist_ok=True); FPS = 24; T_ = [(0, "neutral"), (.30, "neutral"), (.95, "smile"), (1.35, "smile"), (1.80, "joy"), (2.25, "joy"), (2.95, "neutral"), (3.1, "neutral")]; a0, a1 = map(int, opt("--frames", "0,72").split(",")); st0 = {}
        for q in ("neutral", "smile", "joy"): st0[q] = state(q); apply_state(b, eyes, st0[q], 6.); [st0[q]["keys"].__setitem__("eyeBlink" + e, st0[q]["keys"].get("eyeBlink" + e, 0.) + v) for e, v in st0[q]["lidfix"].items()]
        def at(t, get):
            for (u, p), (v, q) in zip(T_, T_[1:]):
                if t <= v: w = float(ss(u, v, np.array(max(t, u)))); return get(st0[p]) * (1 - w) + get(st0[q]) * w
            return get(st0["neutral"])
        names = {q for x_ in st0.values() for q in x_["keys"]}
        for fr in range(a0, a1, int(opt("--every", "1"))):
            t = fr / FPS; lag = lambda q: (.05 if q.startswith(("eye", "cheek", "brow")) else 0) + (.03 if q.endswith("Right") else 0); ks = {q: at(t - lag(q), lambda s_: s_["keys"].get(q, 0.)) for q in names}
            for bt in (.50, 2.62): v = max(0., 1 - abs(t - bt) / .085); ks["eyeBlinkLeft"] = max(ks.get("eyeBlinkLeft", 0), v); ks["eyeBlinkRight"] = max(ks.get("eyeBlinkRight", 0), v)
            frame(dict(keys=ks, pose=at(t - .08, lambda s_: s_["pose"]), gaze=np.zeros(2), lid=None), 6., fit=False); bpy.context.scene.render.filepath = f"{D_}/{fr:03d}.png"; bpy.ops.render.render(write_still=True)
        sys.exit(0)
    for s in opt("--shots", ",".join(SHOTS)).split(","):
        e, yaw = SHOTS.get(s, (s, 8)); yaw = float(opt("--yaw", yaw)); frame(state(e), yaw, s, follow=.4 if e == "disappointment" else 1.)
        if "--label" in A:
            t = bpy.data.objects.get("Label")
            if not t: t = bpy.data.objects.new("Label", bpy.data.curves.new("Label", "FONT")); bpy.context.scene.collection.objects.link(t); t.data.align_x = "CENTER"; t.data.size = .0125; m_ = N("Ink"); m_.put(m_.out.inputs[0], m_.n("ShaderNodeEmission", i={0: (1, 1, 1, 1), 1: 2.})); t.data.materials.append(m_.m); t.parent = cam; t.location = (0, -.0765, -.4)
            t.data.body = s.replace("_", " ").upper()
        bpy.context.scene.render.filepath = f"{OUT}/{FILE}_{s}.png"; bpy.ops.render.render(write_still=True)
