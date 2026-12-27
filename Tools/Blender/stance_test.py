import os,sys,json
SL=.700  # lower glove starts where the grip starts at the blade end; .778 (top end) was rejected
SRCF="D:/Cricket-Game/Tools/Blender/build_batting.py"; HR=os.path.dirname(SRCF); sys.path.insert(0,HR)
OUTD=os.path.dirname(os.path.abspath(__file__)).replace("\\","/"); C=json.load(open(OUTD+"/poses.json")); s=open(SRCF,encoding="utf8").read()
cut=lambda a,b: s[s.index(a):s.index(b)]
base=s[:s.index("STANCE_X = solve_stance()")].replace("H[:, 2] -= toe_low(H, B); BAT0 =","BAT0 =").replace("reach=.925, turn=.85)","reach=.94, turn=TURN)")
G_=globals(); __file__=SRCF; TURN=.3; CUTS=[cut("def look(cam","def strip("),cut("def world():","def video("),s[s.index("TOPO = "):].split("\ndef ")[0],cut("def bake(c):","if \"--sweep\"")]; POSES=C; BATFIX=None; BATTEX='D:/Cricket-Game/Assets/MODELS/Gear/bat_club.png'; base=base.replace('HAND_GAP = 0.0490','HAND_GAP = 0.0455'); exec(compile(base,SRCF,"exec"),G_)
for q_ in CUTS: exec(compile(q_,SRCF,"exec"),G_)
print("LEG",{q:round(float(NH[q][2]),3) for q in ("Hips","LeftUpLeg","LeftLeg","LeftFoot","Neck","Head")})
BATFIX=Matrix(((1,0,0,0),(0,0,1,-SL),(0,-1,0,.015),(0,0,0,1))); b_=world(); b_.hide_render=True; workbench(560,760); r=scene.render; cam=camera()
V=dict(user=((3.3,1.6,3.9),(.10,.90,-.05),84),keeper=((.55,1.7,-5.2),(.12,.90,0),84),side=((5.4,1.2,0),(.1,.86,0),72),front=((.4,1.3,5.4),(.1,.86,0),72))
for nm,p in [q for q in POSES.items() if q[0]==sys.argv[-1]]:
    STANCE.update(p["body"]); FOOT0.update({k:tuple(v) for k,v in p["feet"].items()}); BAT0=tuple(tuple(v) for v in p["bat"]); TURN=p.get("turn",.3); POLE0.update({k:tuple(v) for k,v in p.get("pole",{}).items()}); HEAD0=tuple(p.get("head",(9.,8.)))
    GRIP_BETA=rad(p.get("beta",12)); print("==",nm); x=solve_stance(); T=np.zeros(2)
    f={q:feet_motion(q,dict(steps=[],heel=[],pivot=[]),T) for q in SIDES}; R,Q,bb,dr=body_motion(dict(body={},add={}),T,f); rc=legs(R,Q,f)
    R["Head"]=body_rot(np.full(2,HEAD0[0]),np.full(2,HEAD0[1]),np.zeros(2)); R["Neck"]=mixr(R["Spine2"],R["Head"],.45); Q["Head"]=Q["Neck"]+mv(R["Neck"],np.tile(NH["Head"]-NH["Neck"],(2,1)))
    H=np.repeat(ncb(np.array([BAT0[0]])),2,0); B=np.repeat(qmat(np.array(quat_list([BAT0[1:]]))),2,0); one=np.ones(2)
    best=None
    for L0,R0 in ((None,None),((.7,-.5,-.3),(-.35,.25,-.95)),((.8,-.3,.3),(-.75,.35,-.55)),((.8,.1,-.6),(-.6,-.2,-.8)),((.6,-.3,-.7),(-.9,.4,-.2)),((.6,-.3,-.7),(-.5,.8,-.4))):
        z=np.repeat(x[None],2,0)*np.r_[np.zeros(6),np.ones(len(x)-6)]
        for i,g0 in ((6,L0),(13,R0)):
            if g0: z[:,i:i+3]=g0
        got=solve_arms(H,B,R["Spine2"],Q["Spine2"],capsules(R,Q),dict(H=one*200,dir=one*100,roll=one*60,reach=.94,turn=TURN,tuck=one*p.get("tuck",22)),x0=z,pole={q:POLE0[q[0]] for q in SIDES},iters=60)
        if best is None or got[1]["cost"]<best[1]["cost"]: best=got
    x2,o=best; print("ARMS cost",round(o["cost"],1),{q[0]:dict(el=(mv(mT(R["Spine2"]),o[q]["el"]-Q["Spine2"])[0]*100).round().tolist(),wrist=int(np.degrees(o[q]["sw"][0])),fore=int(np.degrees(o[q]["tw"][0])),up=int(np.degrees(o[q]["us"][0])),uptw=int(np.degrees(o[q]["ut"][0])),reach=round(float(o[q]["reach"][0]),2)) for q in SIDES},"bat",np.round(nbc(o["H"][0]),2),np.round(nbc(o["t"][0]),2),np.round(nbc(o["n"][0]),2)); dress(R,Q,o)
    kn=[np.degrees(np.arccos(np.clip((lambda a,c:(a@c)/np.linalg.norm(a)/np.linalg.norm(c))(Q[q+"Leg"][0]-Q[q+"UpLeg"][0],Q[q+"Foot"][0]-Q[q+"Leg"][0]),-1,1))) for q in SIDES]
    print("knee bend",np.round(kn),"drop",round(float(dr),3),"head x,z",np.round(nbc(Q["Head"][0]),2),"hip",np.round(nbc(Q["Hips"][0]),2))
    act=bake(dict(name="P_"+nm,T=T,R=R,Q=Q,o=o,x=x2,feet=f,ic=-1,info={},b=bb,drop=dr,reach=rc,caps=None,sh={},loop=False)); arm.animation_data.action=act; arm.animation_data.action_slot=act.slots[0]; scene.frame_set(0)
    old=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath="D:/Cricket-Game/Assets/MODELS/Players/faris/faris.fbx"); new=[o_ for o_ in bpy.data.objects if o_ not in old]; A2=[o_ for o_ in new if o_.type=="ARMATURE"][0]
    print("NEW",[(o_.name,o_.type,len(o_.data.polygons) if o_.type=="MESH" else "",[m.name for m in o_.data.materials] if o_.type=="MESH" else "") for o_ in new]); miss=[b.name for b in arm.data.bones if b.name not in A2.data.bones]; print("MISS",miss)
    print("REST",[(n,round((arm.data.bones[n].head_local-(A2.matrix_world@A2.data.bones[n].head_local)).length,3)) for n in ("Hips","LeftArm","LeftHand","LeftFoot","Head") if n in A2.data.bones], A2.matrix_world.to_scale())
    for o_ in old:
        if o_.type=="MESH" and (o_.parent==arm or any(m.type=="ARMATURE" for m in o_.modifiers)) : o_.hide_render=True; print("HID",o_.name)
    dep=bpy.context.evaluated_depsgraph_get()
    A2.scale=[v/.9593 for v in A2.scale]; bpy.context.view_layer.update()
    pm={b.name:arm.matrix_world@b.matrix for b in arm.pose.bones}; rm={b.name:arm.matrix_world@b.matrix_local for b in arm.data.bones}; A2.animation_data_clear()
    for pb in A2.pose.bones: pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    for pb in [A2.pose.bones[b.name] for b in A2.data.bones]:
        if pb.name not in pm: continue
        W=pm[pb.name].to_3x3().normalized()@rm[pb.name].to_3x3().normalized().inverted()@(A2.matrix_world@A2.data.bones[pb.name].matrix_local).to_3x3().normalized()
        cur=A2.matrix_world@pb.matrix; loc=pm[pb.name].translation if pb.name=="Hips" else cur.translation
        M=Matrix.Translation(loc)@W.to_4x4()@Matrix.Diagonal((*cur.to_scale(),1)); pb.matrix=A2.matrix_world.inverted()@M; bpy.context.view_layer.update()
    TD="D:/Cricket-Game/Assets/MODELS/Players/faris/"
    for o_ in new:
        if "_LOD1" in o_.name: o_.hide_render=True
        if o_.type!="MESH" or o_.hide_render: continue
        for m in o_.data.materials:
            base_=m.name.split(".")[0]; f_=[q for q in os.listdir(TD) if q.lower()==("faris_"+base_+".png").lower() or q.lower()==(base_+".png").lower()]
            m.use_nodes=True; bs=[q for q in m.node_tree.nodes if q.type=="BSDF_PRINCIPLED"]; print("MAT",o_.name,m.name,f_)
            if f_ and bs:
                t_=m.node_tree.nodes.new("ShaderNodeTexImage"); t_.image=bpy.data.images.load(TD+f_[0]); m.node_tree.links.new(t_.outputs[0],bs[0].inputs["Base Color"]); bs[0].inputs["Roughness"].default_value=.75; m.node_tree.nodes.active=t_
    r.engine="BLENDER_EEVEE"; scene.eevee.taa_render_samples=16; r.resolution_x,r.resolution_y=800,1080; scene.view_settings.exposure=-.3; scene.view_settings.view_transform='AgX'
    q0=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath="D:/Cricket-Game/Assets/MODELS/Gear/Bat.fbx"); nb=[o_ for o_ in bpy.data.objects if o_ not in q0]; bpy.context.view_layer.update()
    for o_ in nb: print("BATOBJ",o_.name,o_.type,[tuple(round(v,3) for v in (o_.matrix_world@Vector(c))) for c in (o_.bound_box[0],o_.bound_box[6])] if o_.type=="MESH" else "",[m.name for m in o_.data.materials] if o_.type=="MESH" else "")
    bo=[o_ for o_ in bpy.data.objects if o_.name=="Bat" and o_.type=="MESH"][0]; print("OLDBAT",[round(v,3) for v in bo.dimensions],bo.vertex_groups.keys(),bo.parent)
    H_=Vector(o["H"][0]); t_=Vector(o["t"][0]); n_=Vector(o["n"][0]); Y=-t_; X=Y.cross(n_); MB=Matrix((X,Y,n_)).transposed().to_4x4(); MB.translation=H_
    nm3=lambda M:Matrix.Translation(M.translation)@M.to_3x3().normalized().to_4x4()
    rel=nm3(pm["RightHand"]).inverted()@MB; Rw=(A2.matrix_world@A2.pose.bones["RightHand"].matrix); fix=rm["RightHand"].to_3x3().normalized().inverted()@(A2.matrix_world@A2.data.bones["RightHand"].matrix_local).to_3x3().normalized()
    base_h=Matrix.Translation(Rw.translation)@(Rw.to_3x3().normalized()@fix.inverted()).to_4x4(); MF=base_h@rel
    for o_ in nb:
        if o_.parent is None: o_.matrix_world=MF@BATFIX@o_.matrix_world
    for o_ in nb: o_.hide_render="LOD1" in o_.name or "LOD2" in o_.name
    bt=[o_ for o_ in nb if o_.type=="MESH"][0]; vs=[v.co for v in bt.data.vertices]; mw=bt.matrix_local
    m=bt.data.materials[0]; m.use_nodes=True; f_=BATTEX; bs=[q for q in m.node_tree.nodes if q.type=="BSDF_PRINCIPLED"][0]; t2=m.node_tree.nodes.new("ShaderNodeTexImage"); t2.image=bpy.data.images.load(f_); m.node_tree.links.new(t2.outputs[0],bs.inputs["Base Color"]); bs.inputs["Roughness"].default_value=.6
    V["bat"]=((2.6,1.5,1.2),(.2,1.05,-.45),90)
    V["grip"]=((2.2,1.3,1.6),(.27,.90,-.10),130)
    V=dict(ref=((.15,1.75,6.6),(.06,.90,0),124),keeper=((.45,1.6,-5.2),(.14,.93,0),88),kz=((.75,1.5,-2.6),(.22,.93,-.25),105),front=((1.3,1.5,2.6),(.24,.93,-.2),150)); r.resolution_x,r.resolution_y=640,860
    for k,(a,t,l) in V.items():
        cam.data.lens=l; look(cam,a,t); r.image_settings.file_format="JPEG"; r.filepath=f"{OUTD}/p_{nm}_{k}.jpg"; bpy.ops.render.render(write_still=True)
print("DONE")
