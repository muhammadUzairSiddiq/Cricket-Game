"""
Wicket stills and the break clip, inside stadium_v2.blend.
blender --background stadium_v2.blend --python wicket_scene.py -- <out dir> <off|lit|clip> [samples] [scale]
Emission ("lit") is 0 until the ball touches; the break is a hand-written throw, only for the preview: the game uses its own physics.
"""
import bpy, math, os, sys
from mathutils import Euler, Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import crowd_preview, pitch_v2, stadium_light as sl
a = sys.argv[sys.argv.index("--") + 1:]; OUT, MODE = a[0], a[1]; SPP = int(a[2]) if len(a) > 2 else 48; SC = float(a[3]) if len(a) > 3 else 1
sc = bpy.context.scene; night = MODE != "off"; sl.setup(sc, night); crowd = crowd_preview.Crowd(None, None, 16); crowd.at(66)
Y0 = -10.06; T = pitch_v2.TOP; P = {n: bpy.data.objects["Wicket_South_" + n] for n in ("Stump_L", "Stump_M", "Stump_R", "Bail_L", "Bail_R")}
REST = {k: o.matrix_world.copy() if o.matrix_world != Matrix() else Matrix.Translation(o.location) @ o.rotation_euler.to_matrix().to_4x4() for k, o in P.items()}
COM = {k: Vector((0, 0, .30)) if "Stump" in k else Vector() for k in P}
# velocity m/s and spin rad/s about x, y, z after the hit; the ball comes along -y
FLY = {"Stump_M": ((.25, -3.6, 1.5), (7.5, .5, .4)), "Stump_L": ((-.35, -1.25, .35), (3.2, -1.6, .3)), "Stump_R": ((.0, 0, 0), (.0, 0, 0)), "Bail_L": ((-.9, -1.5, 2.7), (9, 7, 13)), "Bail_R": ((.75, -1.0, 3.1), (-11, 5, -9))}
LEAN = {"Stump_R": (.16, .10)}


def pose(t):
    """t = seconds after the ball touched the middle stump."""
    for k, o in P.items():
        o["lit"] = 0.0 if t < 0 else 1.0 if t > .25 else (1.0 if int(t * 24) % 2 == 0 else .55); o.update_tag()
        if t <= 0: o.matrix_world = REST[k]; continue
        c = REST[k] @ COM[k]; R0 = REST[k].to_3x3().to_4x4(); v, w = FLY[k]
        if k in LEAN:
            e = 1 - math.exp(-t * 9); o.matrix_world = Matrix.Translation((c.x, c.y, T)) @ Euler((LEAN[k][0] * e, LEAN[k][1] * e, 0)).to_matrix().to_4x4() @ R0; continue
        low = T + (.019 if "Stump" in k else .009); z, vz, tt, x, y, damp, spin = c.z, v[2], 0, c.x, c.y, 1.0, 0.0
        while tt < t:
            h = min(.004, t - tt); tt += h; z += vz * h; vz -= 9.81 * h; x += v[0] * damp * h; y += v[1] * damp * h; spin += damp * h
            half = .30 * abs(math.cos(w[0] * spin)) if "Stump" in k else 0
            if z - half < low and vz < 0:
                vz = -vz * .32 if vz < -.6 else 0; damp *= .72 if vz else .93; z = low + half
        E_ = Euler((-w[0] * spin, w[1] * spin, w[2] * spin))
        if "Stump" in k and damp < .25: E_ = Euler((-math.pi / 2 * round(w[0] * spin / (math.pi / 2) if round(w[0] * spin / (math.pi / 2)) % 2 else math.floor(w[0] * spin / math.pi) * 2 + 1), 0, w[2] * spin)); z = low
        o.matrix_world = Matrix.Translation((x, y, z)) @ E_.to_matrix().to_4x4() @ R0 @ Matrix.Translation(-COM[k])


def ball():
    m, nt, b, A, L = pitch_v2.new_mat("SG_Ball"); tc, sp, w1, w2, ab, mx, lt = A("TexCoord"), A("SeparateXYZ"), A("Math"), A("Math"), A("Math"), A("Mix"), A("Math")
    L(tc.outputs["Object"], sp.inputs[0]); ab.operation = "ABSOLUTE"; L(sp.outputs[0], ab.inputs[0]); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = .0035; L(ab.outputs[0], lt.inputs[0])
    mx.data_type = "RGBA"; mx.inputs[6].default_value = (.80, .79, .74, 1); mx.inputs[7].default_value = (.05, .16, .09, 1); L(lt.outputs[0], mx.inputs[0]); L(mx.outputs[2], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .35
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.036); o = bpy.context.object; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o


B = ball()
def ball_at(t):
    if t < 0: B.location = (.02 - t * .4, Y0 + .055 - t * 30 * .92, .46 - t * 1.2); B.location.z = max(B.location.z, .05)
    else: B.location = (.02 + t * 2.0, Y0 + .055 - t * 5.0, max(.05, .46 + t * 1.4 - 4.9 * t * t)) if t < .9 else (1.8, Y0 - 4.4, .05)
    B.rotation_euler = (t * 40, .3, .2)


glow = sl.glow_material("SG_GlowWicket", (1.0, .05, .02), .34, 2.6); G = [sl.card(sc, "WicketGlow%d" % i, (0, 0, -5), s, glow) for i, s in enumerate((.42, .42, .42, .16, .16))]
def glows(t, cam):
    for g, (k, o) in zip(G, P.items()):
        g.location = o.matrix_world @ Vector((0, 0, .36 if "Stump" in k else 0)); g.location += (cam - g.location).normalized() * .05; g.hide_render = t < 0
        q = (cam - g.location).to_track_quat("Z", "Y").to_matrix().to_4x4(); g.matrix_world = Matrix.Translation(g.location) @ q @ Matrix.Diagonal((.30, .56, 1, 1) if "Stump" in k and t < .12 else (.45, .45, 1, 1) if "Stump" in k else (.15, .15, 1, 1))


VIEW = {"off": ((.52, -8.62, .62), (.0, Y0, .385), 38, 1080, 1350), "lit": ((.85, -8.05, .50), (.0, Y0 - .1, .50), 40, 1080, 1350), "clip": ((1.25, -7.6, .75), (-.02, Y0 - .15, .46), 44, 1280, 720)}
cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam")); sc.collection.objects.link(cam); sc.camera = cam
p, t_, fov, W, H = VIEW[MODE]; cam.location = p; cam.rotation_euler = (Vector(t_) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); cam.data.sensor_fit = "VERTICAL" if H > W else "HORIZONTAL"; cam.data.angle = math.radians(fov); cam.data.clip_start, cam.data.clip_end = .02, 2000
cam.data.dof.use_dof = True; cam.data.dof.focus_distance = (Vector((0, Y0, .4)) - Vector(p)).length; cam.data.dof.aperture_fstop = 4.5 if MODE != "clip" else 7
pitch_v2.place(p, t_, "High" if MODE != "clip" else "Normal", 60, vfov=60); sl.face_cards(Vector(p))
r = sc.render; r.engine = "CYCLES"; c = sc.cycles; c.device, c.samples, c.use_denoising, c.max_bounces, c.transparent_max_bounces, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", SPP, True, 5, 24, True, .03
r.use_persistent_data = True; r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, int(100 * SC); sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = sl.EXPOSURE[night]
def shot(t, f): pose(t); ball_at(t); glows(t, Vector(p)); bpy.context.view_layer.update(); r.filepath = os.path.join(OUT, f); bpy.ops.render.render(write_still=True)
print("WICKET TRIS", sum(len(q.vertices) - 2 for o in P.values() for q in o.data.polygons))
if MODE == "off": B.hide_render = True; shot(-1, "wicket_off.png")
elif MODE == "lit": shot(.085, "wicket_lit.png")
else:
    for f in range(int(os.environ.get("F0", "0")), int(os.environ.get("F1", "72"))): shot((f - 17) / 24 * .55, "wk_%03d.png" % f)
print("WICKET SCENE OK", MODE)
