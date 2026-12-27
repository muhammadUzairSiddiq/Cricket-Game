import os,sys,json,re
A_=sys.argv[sys.argv.index("--")+1:]; src=open("pC.py").read().split("\n")
NAME=A_[0]; exec(open("tapcore.py").read()); Z=np.load(f"shots/{NAME}.npz")
with bpy.data.libraries.load(OUT_+f"/shots/{NAME}.blend") as (a,b): b.actions=["S"]
act=b.actions[0]; arm.animation_data_create(); arm.animation_data.action=act; arm.animation_data.action_slot=act.slots[0]; scene.frame_set(0)
i0=[k for k,q in enumerate(src) if q.strip().startswith("old=set(bpy.data.objects)")][0]; i1=[k for k,q in enumerate(src) if q.strip().startswith("for k,(a,t,l) in V.items()")][0]
code="\n".join(q[4:] for q in src[i0:i1]); o=dict(H=Z["H"],t=Z["t"],n=Z["n"]); exec(code,globals())
base={o_:MF.inverted()@o_.matrix_world for o_ in nb if o_.parent is None}
N=len(Z["H"]); bones_=[b.name for b in A2.data.bones if b.name in pm]; restA={n:(A2.matrix_world@A2.data.bones[n].matrix_local).to_3x3().normalized() for n in bones_}
par={n:(A2.data.bones[n].parent.name if A2.data.bones[n].parent else None) for n in bones_}
r.resolution_x,r.resolution_y=640,860; scene.eevee.taa_render_samples=8; r.image_settings.file_format="JPEG"; r.image_settings.quality=93
CAMS=dict(keeper=((.45,1.6,-5.2),(.16,.72,0),100),kn=((-.55,1.75,-4.2),(.18,.86,0),67),refc=((-1.9,1.0,-4.6),(.14,.86,0),76),side=((3.9,1.35,2.9),(.12,.86,-.1),74))
AR={b.name:b.matrix_local.copy() for b in A2.data.bones}; AW=A2.matrix_world.copy(); AWi=AW.inverted(); AWr=AW.to_3x3().normalized().inverted(); OFF={n:(AR[par0].inverted()@AR[n] if (par0:=(A2.data.bones[n].parent.name if A2.data.bones[n].parent else None)) else AR[n]) for n in AR}; PN={b.name:(b.parent.name if b.parent else None) for b in A2.data.bones}; RMi={n:rm[n].to_3x3().normalized().inverted() for n in rm}
def pose(i):
    scene.frame_set(i); p={b.name:arm.matrix_world@b.matrix for b in arm.pose.bones}; M={}
    for b in A2.data.bones:
        n=b.name; base_=M[PN[n]]@OFF[n] if PN[n] else OFF[n].copy()
        if n in p:
            W=AWr@(p[n].to_3x3().normalized()@RMi[n]@restA[n]); m=W.to_4x4(); m.translation=(AWi@p[n].translation) if n=="Hips" else base_.translation; M[n]=m
        else: M[n]=base_
        A2.pose.bones[n].matrix_basis=base_.inverted()@M[n]
    bpy.context.view_layer.update()
    H_=Vector(Z["H"][i]); t_=Vector(Z["t"][i]); n_=Vector(Z["n"][i]); Y=-t_; X=Y.cross(n_); MB=Matrix((X,Y,n_)).transposed().to_4x4(); MB.translation=H_
    rel=nm3(p["RightHand"]).inverted()@MB; Rw=A2.matrix_world@A2.pose.bones["RightHand"].matrix; MF=Matrix.Translation(Rw.translation)@(Rw.to_3x3().normalized()@fix.inverted()).to_4x4()@rel
    for o_,m in base.items(): o_.matrix_world=MF@m
    BALL.location=Vector(Z['ball'][i]); bpy.context.view_layer.update(); lo=min((o_.matrix_world@v.co).z for o_ in nb if o_.type=="MESH" and "LOD0" in o_.name for v in o_.data.vertices); return lo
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
BALL=[o_ for o_ in bpy.data.objects if o_.name.lower().startswith("ball") and o_.type=="MESH"]
if BALL: BALL=BALL[0]
else: bpy.ops.mesh.primitive_uv_sphere_add(radius=.036,segments=24,ring_count=16); BALL=bpy.context.object; bpy.ops.object.shade_smooth()
BALL.hide_render=False; mb=bpy.data.materials.new("ballm"); mb.use_nodes=True; mb.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.35,.012,.012,1); mb.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.35; BALL.data.materials.clear(); BALL.data.materials.append(mb)
CAMS=dict(keeper=((.75,1.7,-6.0),(.22,1.08,.35),82),front=((4.6,1.45,4.2),(.20,1.12,.35),80),off=((6.4,1.3,.6),(.15,.92,.35),74))
for im_ in list(bpy.data.images):
    if im_.size[0]>1024: k_=1024/im_.size[0]; im_.scale(1024,max(1,int(im_.size[1]*k_)))
bpy.context.preferences.edit.use_global_undo=False
for a_,v_ in (("shadow_pool_size","64"),("gi_irradiance_pool_size","16"),("use_raytracing",False),("shadow_ray_count",1),("shadow_resolution_scale",.5)):
    try: setattr(scene.eevee,a_,v_)
    except Exception as e_: print("SHOT opt",a_,e_)
try: scene.world.probe_resolution="256"
except Exception as e_: print("SHOT opt",e_)
print("SHOT images",len(bpy.data.images),sum(q.size[0]*q.size[1]*4 for q in bpy.data.images)//2**20,"MB",flush=True)
r.resolution_x,r.resolution_y=540,640; scene.eevee.taa_render_samples=8; r.image_settings.quality=92; import time; os.makedirs(f"shots/{NAME}",exist_ok=True); t0=time.time(); lo_={}
if NAME=="StepOut_Drive": CAMS["front"]=((5.2,1.5,5.9),(.12,1.08,.80),84) # SO_
F=[int(q) for q in A_[2].split(",")] if "," in A_[2] else list(range(0,N,int(A_[2])))
for i in F:
    lo_[i]=round(pose(i)*100,1)
    for k in A_[1].split("+"): a,t,l=CAMS[k]; cam.data.lens=l; look(cam,a,t); r.filepath=f"{OUT_}/shots/{NAME}/{k}_{i:03d}.jpg"; bpy.ops.render.render(write_still=True)
b_=min(lo_,key=lo_.get); print("SHOT",NAME,"rendered",len(F),"frames %.0f s"%(time.time()-t0),"bat lowest cm",lo_[b_],"@",b_)
