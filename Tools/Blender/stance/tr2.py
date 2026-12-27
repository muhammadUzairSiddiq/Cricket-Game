import os,sys,json,re
A_=sys.argv[sys.argv.index("--")+1:]; src=open("pC.py").read().split("\n")
exec(open("tapcore.py").read()); Z=np.load("tap.npz")
with bpy.data.libraries.load(OUT_+"/tap.blend") as (a,b): b.actions=["Tap"]
act=b.actions[0]; arm.animation_data_create(); arm.animation_data.action=act; arm.animation_data.action_slot=act.slots[0]; scene.frame_set(0)
i0=[k for k,q in enumerate(src) if q.strip().startswith("old=set(bpy.data.objects)")][0]; i1=[k for k,q in enumerate(src) if q.strip().startswith("for k,(a,t,l) in V.items()")][0]
code="\n".join(q[4:] for q in src[i0:i1]); o=dict(H=Z["H"],t=Z["t"],n=Z["n"]); exec(code,globals())
base={o_:MF.inverted()@o_.matrix_world for o_ in nb if o_.parent is None}
N=len(Z["H"]); bones_=[b.name for b in A2.data.bones if b.name in pm]; restA={n:(A2.matrix_world@A2.data.bones[n].matrix_local).to_3x3().normalized() for n in bones_}
par={n:(A2.data.bones[n].parent.name if A2.data.bones[n].parent else None) for n in bones_}
r.resolution_x,r.resolution_y=640,860; scene.eevee.taa_render_samples=8; r.image_settings.file_format="JPEG"; r.image_settings.quality=93
CAMS=dict(keeper=((.45,1.6,-5.2),(.16,.72,0),100),kn=((-.55,1.75,-4.2),(.18,.86,0),67),refc=((-1.9,1.0,-4.6),(.14,.86,0),76),side=((3.9,1.35,2.9),(.12,.86,-.1),74))
def pose(i):
    scene.frame_set(i); p={b.name:arm.matrix_world@b.matrix for b in arm.pose.bones}
    for pb in [A2.pose.bones[b.name] for b in A2.data.bones]:
        n=pb.name
        if n not in p: continue
        W=p[n].to_3x3().normalized()@rm[n].to_3x3().normalized().inverted()@restA[n]; cur=A2.matrix_world@pb.matrix; loc=p[n].translation if n=="Hips" else cur.translation
        pb.matrix=A2.matrix_world.inverted()@(Matrix.Translation(loc)@W.to_4x4()@Matrix.Diagonal((*cur.to_scale(),1))); bpy.context.view_layer.update()
    H_=Vector(Z["H"][i]); t_=Vector(Z["t"][i]); n_=Vector(Z["n"][i]); Y=-t_; X=Y.cross(n_); MB=Matrix((X,Y,n_)).transposed().to_4x4(); MB.translation=H_
    rel=nm3(p["RightHand"]).inverted()@MB; Rw=A2.matrix_world@A2.pose.bones["RightHand"].matrix; MF=Matrix.Translation(Rw.translation)@(Rw.to_3x3().normalized()@fix.inverted()).to_4x4()@rel
    for o_,m in base.items(): o_.matrix_world=MF@m
    bpy.context.view_layer.update(); lo=min((o_.matrix_world@v.co).z for o_ in nb if o_.type=="MESH" and "LOD0" in o_.name for v in o_.data.vertices); return lo
fr=[int(q) for q in A_[1].split(",")] if "," in A_[1] else range(int(A_[1]),N,int(A_[2])); lows=[]
for i in fr:
    lows.append(round(pose(i)*100,1))
    if A_[0]=="scan": continue
    for k in A_[0].split("+"):
        a,t,l=CAMS[k]; cam.data.lens=l; look(cam,a,t); r.filepath=f"{OUT_}/tapf/{k}_{i:03d}.jpg"; bpy.ops.render.render(write_still=True)
print("TAP bat lowest point cm",dict(zip(fr,lows)))
