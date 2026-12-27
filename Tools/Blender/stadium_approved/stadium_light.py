"""
Day and night light for the stadium previews (render_stadium_v2.py, wicket_scene.py).
Day: CC0 sky photo (Poly Haven, kloofendal_48d_partly_cloudy_puresky) with its sun clipped, plus one sun lamp in the same direction.
Night: dark blue sky with city glow, four tower lights, and the emission map stadium_tex/sg_trim_emit.png. Same meshes and atlases.
"""
import bpy, math, os
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
SKY = "D:/Tools/Blender/stadium_downloads/polyhaven/sky_day.hdr"
TOWERS = ((86.0, -58.0), (-80.5, -86.0), (-73.5, 97.5), (78.0, 92.0))
EXPOSURE = {False: 0.45, True: 0.0}
AZ, EL = math.radians(float(os.environ.get("SUN_AZ", "-118"))), math.radians(46)
CARDS = []


def lamp(sc, name, kind, loc, aim, energy, col, **kw):
    l = bpy.data.lights.new(name, kind); l.energy, l.color = energy, col
    for k, v in kw.items(): setattr(l, k, v)
    o = bpy.data.objects.new(name, l); o.location = loc
    o.rotation_euler = (Vector(loc) - Vector(aim)).to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(o); return o


def glow_material(name, col, strength, power=3.0):
    """Soft round card, added to the picture (transparent + emission), the same as an additive phone sprite."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); A = lambda t: nt.nodes.new("ShaderNode" + t); L = nt.links.new
    tc, ln, inv, pw, mu, em, tr, ad, ou = A("TexCoord"), A("VectorMath"), A("Math"), A("Math"), A("Math"), A("Emission"), A("BsdfTransparent"), A("AddShader"), A("OutputMaterial")
    ln.operation = "LENGTH"; inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1; inv.use_clamp = True; pw.operation = "POWER"; pw.inputs[1].default_value = power
    mu.operation = "MULTIPLY"; mu.inputs[1].default_value = strength; em.inputs[0].default_value = (*col, 1)
    L(tc.outputs["Object"], ln.inputs[0]); L(ln.outputs["Value"], inv.inputs[1]); L(inv.outputs[0], pw.inputs[0]); L(pw.outputs[0], mu.inputs[0]); L(mu.outputs[0], em.inputs[1])
    L(em.outputs[0], ad.inputs[0]); L(tr.outputs[0], ad.inputs[1]); L(ad.outputs[0], ou.inputs[0]); return m


def card(sc, name, loc, size, mat):
    me = bpy.data.meshes.new(name); me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)]); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); o.location = loc; o.scale = (size,) * 3; sc.collection.objects.link(o)
    for a in ("visible_diffuse", "visible_glossy", "visible_shadow", "visible_transmission"): setattr(o, a, False)
    CARDS.append(o); return o


def face_cards(p):
    for o in CARDS:
        if o.name.startswith("Night"): v = Vector((-o.location.x, -o.location.y, 0)).normalized(); o.hide_render = (p - o.location).normalized().dot(v) < .1      # lamps shine to the field only
        o.rotation_euler = (p - o.location).to_track_quat("Z", "Y").to_euler()


def setup(sc, night):
    w = sc.world or bpy.data.worlds.new("Sky"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear(); A = lambda t: nt.nodes.new("ShaderNode" + t); L = nt.links.new
    out, bg, tc = A("OutputWorld"), A("Background"), A("TexCoord"); L(bg.outputs[0], out.inputs[0])
    d = Vector((math.sin(AZ) * math.cos(EL), math.cos(AZ) * math.cos(EL), math.sin(EL)))
    if not night:
        im = bpy.data.images.load(SKY); W, H = im.size
        px = np.empty(W * H * 4, "f"); im.pixels.foreach_get(px); lum = px.reshape(H, W, 4)[:, :, :3].sum(2)
        y, x = divmod(int(lum.argmax()), W); th = ((x + .5) / W - .5) * 2 * math.pi
        have, want = math.atan2(math.sin(th), -math.cos(th)), math.atan2(d.y, d.x)
        mp, env, cl, hz = A("Mapping"), A("TexEnvironment"), A("VectorMath"), A("Mix")
        env.image = im; mp.inputs["Rotation"].default_value = (0, 0, have - want); cl.operation = "MINIMUM"; cl.inputs[1].default_value = (4, 4, 4)
        L(tc.outputs["Generated"], mp.inputs[0]); L(mp.outputs[0], env.inputs[0]); L(env.outputs[0], cl.inputs[0]); L(cl.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.0
        lamp(sc, "PreviewSun", "SUN", d * 100, (0, 0, 0), 5.0, (1.0, .945, .86), angle=.0093)
        print("SKY sun elevation in photo", round(((y + .5) / H - .5) * 180, 1)); return
    sx, ra = A("SeparateXYZ"), A("ValToRGB"); L(tc.outputs["Generated"], sx.inputs[0]); L(sx.outputs[2], ra.inputs[0]); L(ra.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.0
    e = ra.color_ramp.elements
    e[0].position, e[0].color = 0.0, (.050, .040, .040, 1); e[1].position, e[1].color = .75, (.0022, .0040, .0125, 1)
    for p, c in ((.07, (.022, .024, .036, 1)), (.25, (.006, .009, .022, 1))): q = e.new(p); q.color = c
    halo, core = glow_material("SG_GlowLamp", (.62, .78, 1.0), .38, 3.4), glow_material("SG_GlowCore", (.95, .98, 1.0), 2.2, 2.6)
    for i, (x, y) in enumerate(TOWERS):
        v = Vector((-x, -y, 0)).normalized(); c = Vector((x, y, 44.2)) + v * 2.2
        lamp(sc, "Tower%d" % i, "AREA", c, (x * .12, y * .12, 0), 62000, (.90, .955, 1.0), shape="RECTANGLE", size=9, size_y=7, spread=math.radians(120))
        card(sc, "NightHalo%d" % i, c + v * 1.5, 30, halo); card(sc, "NightCore%d" % i, c + v * 1.2, 9, core)
    m = bpy.data.materials.get("SG_Trim")
    if m:
        n = m.node_tree; b = next(q for q in n.nodes if q.type == "BSDF_PRINCIPLED"); t = n.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(HERE, "stadium_tex", "sg_trim_emit.png")); n.links.new(t.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 6.0
        s = bpy.data.materials["SG_Screen"].node_tree; next(q for q in s.nodes if q.type == "BSDF_PRINCIPLED").inputs["Emission Strength"].default_value = 2.2
        c = bpy.data.materials["SG_Cutout"].node_tree; next(q for q in c.nodes if q.type == "BSDF_PRINCIPLED").inputs["Emission Strength"].default_value = 0
