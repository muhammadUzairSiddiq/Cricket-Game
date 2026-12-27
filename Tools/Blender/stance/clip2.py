exec(open("tr2.py").read().split("fr=[int(q)")[0])
KD="D:/Cricket-Game/Tools/Blender/out/kit/"
def wear(names,blend):
    with bpy.data.libraries.load(blend) as (a,b): b.objects=[n for n in a.objects if n in names]
    for q in b.objects:
        scene.collection.objects.link(q); q.parent=A2; q.matrix_parent_inverse=Matrix(); q.matrix_basis=Matrix(); m=q.modifiers.new("A","ARMATURE"); m.object=A2
        for old in new:
            if old.type=="MESH" and old.name.split("_")[-1].split(".")[0]==q.name.split("_")[1].split(".")[0]: old.hide_render=True; print("LOOK hides",old.name)
    bpy.context.view_layer.update()
import glob
for f_ in ("faris_gear.blend",)+(("faris_cloth.blend",) if os.path.exists(KD+"faris_cloth.blend") else ()): wear({"HD_Gloves","HD_Pads","HD_Jersey","HD_Trousers"},KD+f_)
sun=[o_ for o_ in bpy.data.objects if o_.type=="LIGHT"]; print("LOOK lights",[(q.name,q.data.type,q.data.energy) for q in sun])
scene.view_settings.exposure=.35; scene.view_settings.look="AgX - Medium High Contrast"
for q in sun: q.data.energy*=1.25
f0=bpy.data.lights.new("fill","AREA"); f0.energy=60; f0.size=3; fo=bpy.data.objects.new("fill",f0); scene.collection.objects.link(fo); fo.location=cb((3.2,2.2,2.5)); fo.rotation_euler=(Vector(cb((.1,.9,0)))-fo.location).to_track_quat("-Z","Y").to_euler()
CAMS.update(gl=((1.5,1.5,1.7),(.24,.95,-.15),185),gb=((1.0,1.5,-1.9),(.24,.95,-.15),170),pf=((1.9,.75,1.6),(.10,.40,0),110),pb=((-.3,.8,-2.6),(.05,.42,0),100),ch=((1.9,1.55,1.4),(.05,1.25,0),115),bk=((-1.3,1.6,-2.0),(.0,1.2,0),105),full=((3.3,1.6,3.9),(.06,.94,-.05),100),fkeep=((.45,1.6,-5.2),(.10,.92,0),98))
r.resolution_x,r.resolution_y=int(A_[3]) if len(A_)>3 else 700,int(A_[4]) if len(A_)>4 else 800; scene.eevee.taa_render_samples=24
scene.eevee.taa_render_samples=10; lows={}
for i in range(int(A_[1]),N,int(A_[2])):
    lows[i]=round(pose(i)*100,1)
    for k in A_[0].split("+"): a,t,l=CAMS[k]; cam.data.lens=l; look(cam,a,t); r.filepath=f"{OUT_}/tapg/{k}_{i:03d}.jpg"; bpy.ops.render.render(write_still=True)
print("TAP bat lowest cm",min(lows.values()),"at tap",{i:v for i,v in lows.items() if v<1.5})
