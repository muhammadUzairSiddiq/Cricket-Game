"""
Phone version of the stadium for Unity: LODs, FBX files, textures, materials.json, light.json, crowd and grass data.
blender --background stadium_v2.blend --python export_stadium_phone.py        writes out/stadium (never Assets)
Unity axes in the FBX: metres, Y up, pitch along Z (+Z = Pavilion End), +X as in Blender, origin = middle of the pitch.
A piece with LODs is an empty (the pivot) with children <name>_LOD0, <name>_LOD1.
"""
import bpy, json, math, os, shutil, sys
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); TEX = os.path.join(HERE, "stadium_tex"); OUT = os.path.join(HERE, "out", "stadium"); os.makedirs(os.path.join(OUT, "Textures"), exist_ok=True)
import pitch_v2, stadium_light as sl
r = np.random.default_rng(4); sc = bpy.context.scene; tris = lambda o: sum(len(p.vertices) - 2 for p in o.data.polygons)
LODDIST = dict(Wicket=12, Trees=120, Town=150, Grass_PitchEdge=14)                     # metres where LOD1 starts; everything else 95


def lod1(o):
    """Same mesh without the parts that are under a pixel or two at the switch distance."""
    n = o.name; me = o.data.copy(); me.name = n + "_LOD1"
    if n.startswith("Wicket"):
        q = bpy.data.objects.new("t", me); sc.collection.objects.link(q); m = q.modifiers.new("d", "DECIMATE"); m.ratio = .38; dg = bpy.context.evaluated_depsgraph_get(); out = bpy.data.meshes.new_from_object(q.evaluated_get(dg)); bpy.data.objects.remove(q); out.name = n + "_LOD1"; return out
    import bmesh
    b = bmesh.new(); b.from_mesh(me); b.verts.ensure_lookup_table(); seen, kill = set(), []
    for f0 in b.faces:
        if f0 in seen: continue
        st, isl = [f0], []; seen.add(f0)
        while st:
            f = st.pop(); isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen: seen.add(g); st.append(g)
        vs = {v for f in isl for v in f.verts}; c = np.array([v.co[:] for v in vs]); d = np.linalg.norm(c.max(0) - c.min(0))
        if n.startswith("Trees") and me.materials[isl[0].material_index].name == "SG_Cutout":
            if r.random() < .45: kill += isl
            else:
                m = Vector(c.mean(0))
                for v in vs: v.co = m + (v.co - m) * 1.3
        elif not n.startswith("Trees") and d < (.6 if "Seats" in n else 1.1): kill += isl
    bmesh.ops.delete(b, geom=kill, context="FACES"); b.to_mesh(me); b.free(); return me


def thin(o):                                                                           # pitch edge: every second blade, a little wider
    me = o.data; n = len(me.polygons); co = np.empty(n * 9); me.vertices.foreach_get("co", co); co = co.reshape(n, 3, 3)[::2].copy(); m = (co[:, 0] + co[:, 1]) / 2; co[:, 0], co[:, 1] = m + (co[:, 0] - m) * 1.6, m + (co[:, 1] - m) * 1.6
    c = np.empty(n * 12); me.color_attributes["Tint"].data.foreach_get("color", c); return blade_mesh(o.name + "_LOD1", co, c.reshape(n, 3, 4)[::2], me.materials[0])


def blade_mesh(name, co, col, mat):
    n = len(co); me = bpy.data.meshes.new(name); me.from_pydata(co.reshape(-1, 3).tolist(), [], np.arange(3 * n).reshape(n, 3).tolist()); me.materials.append(mat); a = me.color_attributes.new("Tint", "BYTE_COLOR", "POINT"); a.data.foreach_set("color", col.ravel())
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.tile((0, 0, 1, 0, .5, 1), n).astype("f")); me.normals_split_custom_set_from_vertices([(0, 0, 1)] * (3 * n)); return me


# --- grass and pitch edge -----------------------------------------------------------------------------------------
pitch_v2.patches(sc.collection); edge = pitch_v2.fringe((0, 0, 0), "Normal", sc.collection)
for o in [o for o in bpy.data.objects if o.name.startswith("Grass_Patch_") and o.name.endswith("_High")]: bpy.data.objects.remove(o)          # 9,000 blades a metre: only for stills
n = len(edge.data.polygons); co = np.empty(n * 9); edge.data.vertices.foreach_get("co", co); co = co.reshape(n, 3, 3); c = np.empty(n * 12); edge.data.color_attributes["Tint"].data.foreach_get("color", c); c = c.reshape(n, 3, 4); mat = edge.data.materials[0]; bpy.data.objects.remove(edge)
for nm, k in (("North", co[:, 0, 1] >= 0), ("South", co[:, 0, 1] < 0)):
    p = Vector((0, 6 if nm == "North" else -6, 0)); o = bpy.data.objects.new("Grass_PitchEdge_" + nm, blade_mesh("Grass_PitchEdge_" + nm, co[k] - np.array(p), c[k], mat)); o.location = p; sc.collection.objects.link(o)
for o in bpy.data.objects:                                                               # blades have no UVs of their own; a simple one is harmless and keeps importers quiet
    if o.name.startswith("Grass_Patch_") and not o.data.uv_layers: o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.tile((0, 0, 1, 0, .5, 1), len(o.data.polygons)).astype("f"))

# --- crowd: one still-standing card per person, one mesh per bay ------------------------------------------------------
import crowd_preview as cp
cr = cp.Crowd(); cr.at(66); fl = cr.flat.data; N = len(fl.polygons); V = np.empty(N * 12); fl.vertices.foreach_get("co", V); V = V.reshape(N, 4, 3); UV = np.empty(N * 8); fl.uv_layers[0].data.foreach_get("uv", UV); UV = UV.reshape(N, 4, 2)
T = np.empty(N * 16); fl.color_attributes["Tint"].data.foreach_get("color", T); T = T.reshape(N, 4, 4); fr = cp.frames(66)[cr.idx]; cell = cp.person[cr.idx] * 10 + fr; phs = cp.ph[cr.idx]; matc = fl.materials[0]; G = {}
for i, s in enumerate(cr.idx):
    q = cp.D["seats"][s]; b = q[8] or "Pavilion_%02d" % (int(np.clip((q[0] + 45) // 17, 0, 6)) + 1); G.setdefault(b, []).append(i)
for b, I in G.items():
    I = np.array(I); v = V[I].reshape(-1, 3); p = np.r_[(v[:, :2].min(0) + v[:, :2].max(0)) / 2, v[:, 2].min()]; st, no = b.rsplit("_", 1); nm = "%s_Bay%s_CrowdCards" % (st, no); me = bpy.data.meshes.new(nm)
    me.from_pydata((v - p).tolist(), [], np.arange(len(v)).reshape(-1, 4).tolist()); me.materials.append(matc); me.uv_layers.new(name="UVMap").data.foreach_set("uv", UV[I].ravel()); me.uv_layers.new(name="CellPhase").data.foreach_set("uv", np.repeat(np.c_[cell[I], phs[I]], 4, 0).ravel())
    me.color_attributes.new("Tint", "BYTE_COLOR", "CORNER").data.foreach_set("color", np.clip(T[I] * .8, 0, 1).ravel()); o = bpy.data.objects.new(nm, me); o.location = p; sc.collection.objects.link(o)
bpy.data.objects.remove(cr.flat)

# --- LODs --------------------------------------------------------------------------------------------------------------
P = [o for o in bpy.data.objects if o.type == "MESH"]; ROW = []
for o in P:                                                                              # unused material slots would each cost a draw call
    me = o.data; n = len(me.polygons); mi = np.empty(n, np.int32); me.polygons.foreach_get("material_index", mi); ms = list(me.materials); u_ = sorted(set(mi.tolist()))
    if len(u_) < len(ms): me.materials.clear(); [me.materials.append(ms[k]) for k in u_]; me.polygons.foreach_set("material_index", np.searchsorted(u_, mi).astype(np.int32)); me.update()
for o in P:
    n0 = tris(o); me = None
    if o.name.startswith("Grass_PitchEdge"): me = thin(o)
    elif not o.name.startswith(("Grass", "Pitch", "Ground", "Field")) and not o.name.endswith("CrowdCards") and n0 > 60: me = lod1(o)
    n1 = sum(len(p.vertices) - 2 for p in me.polygons) if me else n0; use = me is not None and 0 < n1 < n0 * .85; nm = o.name
    row = dict(name=nm, lod0=n0, lod1=n1 if use else None, lod1_from_m=next((d for k, d in LODDIST.items() if nm.startswith(k)), 95) if use else None, materials=[m.name for m in o.data.materials], occluder=int(o.get("occluder", 0)), collider=o.get("collider"))
    if use:
        e = bpy.data.objects.new("tmp", None); sc.collection.objects.link(e); e.matrix_world = o.matrix_world.copy(); o.name = nm + "_LOD0"; e.name = nm; q = bpy.data.objects.new(nm + "_LOD1", me); sc.collection.objects.link(q)
        for k in (o, q): k.parent = e; k.matrix_parent_inverse.identity(); k.matrix_basis.identity()
    ROW.append(row)

FILES = dict(Stadium_Stands=("Grand", "Mound", "Tavern", "Allen", "Warner", "Compton", "Edrich"), Stadium_Pavilion=("Pavilion",), Stadium_MediaCentre=("Media",), Stadium_Boundary=("Edge",), Stadium_Floodlights=("Floodlight",), Stadium_Surroundings=("Town", "Trees"),
             Pitch=("Pitch",), Wickets=("Wicket",), Grass=("Grass",)); DONE = set()
def root(o): return o.parent.name if o.parent else o.name
def header(p):
    """The numbers are already in Unity's order; declare the usual axis signs, or Unity may turn the model by 180 degrees."""
    b = bytearray(open(p, "rb").read())
    for k in (b"FrontAxisSign", b"CoordAxisSign"):
        i = b.index(b"S" + (len(k)).to_bytes(4, "little") + k); j = b.index(b"I", b.index(b"Integer", i) + 7); assert b[j + 1:j + 5] in (b"\xff" * 4, b"\1\0\0\0"); b[j + 1:j + 5] = b"\1\0\0\0"
    open(p, "wb").write(b)


def write(f, obs):
    for o in obs: DONE.add(root(o))
    if os.environ.get("ONLY", f) != f: return                                            # ONLY=Wickets writes just that FBX
    for o in bpy.data.objects: o.hide_viewport = False; o.hide_set(False); o.select_set(o in obs)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f + ".fbx"), use_selection=True, apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="Z", axis_up="Y", bake_space_transform=True, object_types={"MESH", "EMPTY"}, mesh_smooth_type="OFF", use_mesh_modifiers=False, colors_type="LINEAR", path_mode="STRIP", bake_anim=False)
    header(os.path.join(OUT, f + ".fbx"))
    for o in obs: DONE.add(root(o))
allo = [o for o in bpy.data.objects if o.name.split("_")[0] != "ORIENT" and o.type in ("MESH", "EMPTY") and not o.name.endswith("_Crowd")]
write("Crowd", [o for o in allo if o.name.endswith("_CrowdCards")])
for f, pre in FILES.items(): write(f, [o for o in allo if root(o).startswith(pre) and not o.name.endswith("_CrowdCards")])
rest = [o for o in allo if root(o) not in DONE]; print("REST", sorted({root(o) for o in rest})); write("Stadium_Field", rest)
file_of = {}
for q in ROW: q["file"] = "Crowd" if q["name"].endswith("CrowdCards") else next((f for f, p in FILES.items() if q["name"].startswith(p)), "Stadium_Field")
json.dump(ROW, open(os.path.join(OUT, "pieces.json"), "w"), indent=0)

# --- textures ------------------------------------------------------------------------------------------------------------
for f in sorted(os.listdir(TEX)):
    if f.endswith(".png"): shutil.copy(os.path.join(TEX, f), os.path.join(OUT, "Textures", f))
for f in ("seats.json", "walkers.json"): shutil.copy(os.path.join(TEX, f), os.path.join(OUT, f))
shutil.copy(sl.SKY, os.path.join(OUT, "Textures", "sky_day.hdr"))
g = np.linspace(-1, 1, 128); d = np.clip(1 - np.hypot(*np.meshgrid(g, g)), 0, 1); im = bpy.data.images.new("sg_glow", 128, 128, alpha=False); im.pixels.foreach_set(np.repeat((d ** 2.6)[:, :, None], 4, 2).astype("f").ravel()); im.filepath_raw = os.path.join(OUT, "Textures", "sg_glow.png"); im.file_format = "PNG"; im.save()

# --- light as numbers, Unity axes ---------------------------------------------------------------------------------------
u = lambda v: [round(float(q), 4) for q in (v[0], v[2], v[1])]
az, el = sl.AZ, sl.EL; d = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))); im = bpy.data.images.load(sl.SKY); W, H = im.size; px = np.empty(W * H * 4, "f"); im.pixels.foreach_get(px); px = px.reshape(H, W, 4)[:, :, :3]; x = int(px.sum(2).argmax()) % W
sky = np.minimum(px, 4); lat = (np.arange(H) + .5) / H * math.pi - math.pi / 2; up = lat > 0; w = np.cos(lat) * np.sin(np.abs(lat)); amb = (sky[up].mean(1) * w[up, None]).sum(0) / w[up].sum()
tw = []; hs = math.radians(60); gain = math.tan(hs) / (math.tan(hs) - hs)
for i, (tx, ty) in enumerate(sl.TOWERS):
    v = Vector((-tx, -ty, 0)).normalized(); c = Vector((tx, ty, 44.2)) + v * 2.2; aim = Vector((tx * .12, ty * .12, 0)); D2 = (c - aim).length_squared
    tw.append(dict(position=u(c), aim=u(aim), color_linear=[.90, .955, 1.0], blender_watts=62000, blender_area_m=[9, 7], spread_deg=120, directional_equivalent_intensity=round(gain * 62000 / math.pi / D2 / math.pi, 3)))
json.dump(dict(note="Colours linear. Unity intensity = Blender irradiance / pi (URP lights are not divided by pi). Positions in Unity axes, metres.",
    tone_mapping="Blender AgX, Medium High Contrast. URP has no AgX: start with Neutral and compare with Previews/Stadium/approved.",
    day=dict(exposure_ev=sl.EXPOSURE[False], sun=dict(light_direction=u(-d), to_sun=u(d), euler_deg=[round(math.degrees(el), 1), round(math.degrees(math.atan2(-d.x, -d.y)), 1), 0], color_linear=[1.0, .945, .86], intensity=round(5 / math.pi, 3), angular_diameter_deg=.53),
        sky=dict(texture="sky_day.hdr", clamp_radiance_to=4, strength=1.0, brightest_column_u=round((x + .5) / W, 4), rule="turn the panorama about Y until this column lies in the direction to_sun"), ambient_up_linear=[round(float(q), 3) for q in amb], fog="none"),
    night=dict(exposure_ev=sl.EXPOSURE[True], towers=tw, sky_gradient=[dict(sin_elevation=0, color=[.050, .040, .040]), dict(sin_elevation=.07, color=[.022, .024, .036]), dict(sin_elevation=.25, color=[.006, .009, .022]), dict(sin_elevation=.75, color=[.0022, .0040, .0125])], fog="none",
        roof_lamps=dict(rule="one warm point light per crowd bay, 2 m in front and 3 m above its middle, baked into the night lightmap only", used_in_approved_pictures=False),
        glow_cards=[dict(texture="sg_glow.png", at="each tower position", size_m=60, color=[.62, .78, 1.0], strength=.38, power=3.4), dict(texture="sg_glow.png", at="each tower position", size_m=18, color=[.95, .98, 1.0], strength=2.2, power=2.6)], glow_rule="additive, facing the camera, hidden when the camera is behind the lamps"),
    ), open(os.path.join(OUT, "light.json"), "w"), indent=1)

lin = lambda *q: list(q); M = {}
M["SG_Trim"] = dict(surface="opaque", base_map="sg_trim_color.png", color=lin(1, 1, 1), tiling=[1, 1], mask_map="sg_trim_mask.png", mask_channels="R metallic, A smoothness", emission=dict(day=0, night_map="sg_trim_emit.png", night_strength=6.0))
M["SG_Cutout"] = dict(surface="cutout", cutoff=.4, double_sided=True, base_map="sg_cutout.png", color=lin(1, 1, 1), tiling=[1, 1], metallic=0, smoothness=.3, translucency=.5, emission=dict(day_strength_of_base_map=.10, night=0))
M["SG_Ground"] = dict(surface="opaque", base_map="sg_ground.png", color=lin(1, 1, 1), tiling=[1, 1], metallic=0, smoothness=.05, specular=.12, detail_map="sg_grass_detail.png", detail_rule="color = base * (detail(worldXZ*0.45) * 3.6) * (detail(worldXZ*1.63) * 4.4)", bands_rule="multiply by 1 + 0.15 * clamp(3.2*cos((x + (noise(worldXZ*0.35)-0.5)*1.1) * pi/5.6), -1, 1) * viewDir.z, viewDir = surface to camera", emission=0)
M["SG_Pitch"] = dict(surface="opaque", base_map="sg_pitch_<look>.png", looks=["standard", "green", "dusty", "flat"], approved_look="standard", color=lin(1, 1, 1), tiling=[1, 1], normal_map="sg_pitch_<look>_n.png", normal_channels="R x, G y (OpenGL, green up), B smoothness; rebuild z", metallic=0, detail_map="sg_pitch_detail.png", detail_rule="mix 0.8 multiply: detail(worldXZ*2.3) * 2.0", emission=0)
M["SG_Screen"] = dict(surface="opaque", base_map="sg_screen.png", color=lin(1, 1, 1), tiling=[1, 1], metallic=0, smoothness=.4, emission=dict(map="sg_screen.png", day_strength=1.2, night_strength=2.2))
M["SG_Wicket"] = dict(surface="opaque", base_map="sg_wicket.png", color=lin(1, 1, 1), tiling=[1, 1], metallic=0, mask_map="sg_wicket_m.png", mask_channels="R LED mask, G smoothness", coat=.25, emission=0,
    lit=dict(default=0, per_object_property="_Lit", rule="k = mask.R * _Lit; base *= lerp(1, base_color, saturate(2.4*k)); emission = lerp(emission_color, core_color, mask.R^9) * emission_strength * k", base_color=lin(.55, .012, .006), emission_color=lin(1.0, .012, .006), core_color=lin(1.0, .05, .02), emission_strength=1.6, flash="first 0.25 s after the break, then steady"))
M["SG_GrassBlades"] = dict(surface="opaque", double_sided=True, base_map="sg_ground.png", uv_rule="uv = worldXZ / 200 + 0.5", color=lin(1, 1, 1), smoothness=.45, specular=.25, translucency=.35, vertex_color="linear rgb * 2.5 multiplies the map; alpha 0 = chalk (0.80, 0.79, 0.74)", bands_rule="same as SG_Ground", emission=0, normals="use up (0,1,0)")
M["SG_Crowd"] = dict(surface="cutout", cutoff=.4, base_map="sg_crowd.png", color=lin(1, 1, 1), tiling=[1, 1], metallic=0, smoothness=0, translucency=.45, vertex_color="linear rgb * 1.25 multiplies the map", uv2="x = atlas cell of the exported pose, y = phase 0-1 of this person",
    animation="16 cells across, 24 rows from the top, person*10 + frame; frames 0-1 sit, 2-3 clap, 4 rise, 5-6 cheer, 7-8 wave, 9 stand and clap. New uv = uv + (cell_new - cell) offset. Rules: frames() in Tools/Blender/crowd_preview.py", emission=0)
json.dump(M, open(os.path.join(OUT, "materials.json"), "w"), indent=1)
json.dump(dict(patch_size_m=1, instanced=True, shapes="A-D, chosen at random, turned by 0/90/180/270 degrees", skip="patches whose middle lies on the pitch: |x| < 1.4 and |z| < 11.5", rings_m=dict(Low="none", Normal=dict(Normal=11.5, Far=17), High=dict(Mid=6.5, Normal=13, Far=22)), fade="height scale from 1 at 55 % of the last ring to 0.15 at its end"), open(os.path.join(OUT, "grass.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "stadium_phone.blend"), copy=True, check_existing=False)
print("PHONE", len(ROW), "pieces", sum(q["lod0"] for q in ROW), "tris; with LOD1", sum(1 for q in ROW if q["lod1"]), "LOD1 tris of those", sum(q["lod1"] or 0 for q in ROW), "from", sum(q["lod0"] for q in ROW if q["lod1"])); print("PHONE OK")
