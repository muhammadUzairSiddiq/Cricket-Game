"""
Preview stills of the stadium (Cycles, CPU).
blender --background stadium_v2.blend --python render_stadium_v2.py -- <out dir> <shot,shot|all> [samples] [scale]
"""
import bpy, math, os, sys
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
OUT, NAMES = a[0], a[1].split(",")
SPP, SCALE = int(a[2]) if len(a) > 2 else 24, float(a[3]) if len(a) > 3 else 1.0
SHOTS = {   # name: camera, target, vertical fov or None, horizontal fov, width, height
    "aerial": ((-118, 205, 122), (6, -14, 0), 46, 1920, 1200),
    "aerial_nursery": ((8, -250, 88), (0, 6, 0), 40, 1920, 1080),
    "pavilion": ((26, 18, 9), (-2, 92, 9.2), 58, 1920, 1080),
    "media": ((0, 84, 15.5), (0, -80, 10.0), 78, 1920, 1200),
    "media_close": ((0, 5, 4.5), (2, -89, 13.5), 56, 1920, 1080),
    "batter": ((0, 16.8, 3.1), (0, -60, 3.6), 32, 1080, 1920),
    "batter_pav": ((0, -16.8, 3.1), (0, 60, 3.9), 32, 1080, 1920),
    "grand": ((-40, -20, 8), (66, 4, 14), 70, 1920, 1080),
    "mound": ((40, 10, 7), (-66, -28, 10), 62, 1920, 1080),
    "tavern": ((45, -10, 8), (-60, 66, 9), 60, 1920, 1080),
    "warner": ((5, 20, 5), (66, 82, 9), 60, 1920, 1080),
    "compton_close": ((30, -40, 6), (52, -86, 14), 60, 1920, 1080),
    "pitch_close": ((.95, -7.15, .52), (-.12, -10.1, .10), 46, 1920, 1080),
    "grass_close": ((3.3, -7.3, .30), (1.0, -10.6, .02), 44, 1920, 1080),
    "crowd_near": ((56.5, -7.5, 3.3), (74, -4.6, 3.7), 42, 1920, 1080),
    "crowd": ((24, 14, 6.5), (78, 32, 8.8), 27, 1920, 1080),
}
sc = bpy.context.scene
w = bpy.data.worlds.new("Sky") if not sc.world else sc.world
sc.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
NIGHT = os.environ.get("NIGHT") == "1"
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import stadium_light
stadium_light.setup(sc, NIGHT)
cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 2000
r = sc.render
r.engine = "CYCLES"
c = sc.cycles
c.device, c.samples, c.use_denoising, c.max_bounces, c.diffuse_bounces, c.glossy_bounces = "CPU", SPP, True, 6, 2, 2
c.transparent_max_bounces, c.use_adaptive_sampling, c.adaptive_threshold = 24, True, 0.03
r.threads_mode, r.threads = "FIXED", 16
r.use_persistent_data = True
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = stadium_light.EXPOSURE[NIGHT]
T0, FRAMES, FPS = float(os.environ.get("T", "66")), int(os.environ.get("FRAMES", "1")), 12
crowd = None
if os.environ.get("CROWD"):                                             # CROWD=<folder of crowd3d_*.blend>, or 1 for the flat layer only
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import crowd_preview
    cf = os.environ["CROWD"]
    nr = SHOTS[NAMES[0]][1] if NAMES[0] in ("crowd", "crowd_near") else None
    crowd = crowd_preview.Crowd(cf if os.path.isdir(cf) else None, nr, 16)
for n in (SHOTS if NAMES == ["all"] else NAMES):
    p, t, fov, W, H = SHOTS[n]
    stadium_light.face_cards(Vector(p))
    if n.startswith(("batter", "pitch", "grass")) and os.environ.get("GRASS", "Normal") != "Low":
        import pitch_v2; pitch_v2.place(p, t, os.environ.get("GRASS", "Normal"), fov, vfov=2 * math.degrees(math.atan(math.tan(math.radians(fov) / 2) * H / W)))
    cam.location = p
    cam.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    cam.data.sensor_fit = "HORIZONTAL"; cam.data.angle = math.radians(fov)
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, int(100 * SCALE)
    for f in range(FRAMES):
        if crowd: print("CROWD", crowd.at(T0 + f / FPS))
        r.filepath = os.path.join(OUT, n + (".png" if FRAMES == 1 else "_%03d.png" % f))
        bpy.ops.render.render(write_still=True)
    print("SHOT", n)
