"""New shirt and trousers (batters: gloves, pads and helmet colours too) on a player's own game body, slimmed for the phone, with far meshes; then a picture of him.
blender -b --python kit_install.py -- <id> <picture folder> [keep]    keep: write out/players/<id>.fbx and textures. Without it only the picture is made."""
import bpy,os,sys,shutil,math,json,numpy as np; from mathutils import Matrix,Vector
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import kit_designs as KD
a=sys.argv[sys.argv.index("--")+1:]; W,PIC=a[0],a[1]; KEEP="keep" in a; TB=HERE.replace("\\","/")+"/out/"; K=TB+"kit/"; P=TB+"players/"; own=KD.OWN[W]; BODY=own["body"] or W; N=BODY.title(); BAT=os.path.exists(K+W+"_gear.blend")
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.open_mainfile(filepath=P+BODY+".blend"); O=bpy.data.objects; sc=bpy.context.scene; arm=O["Armature"]
tris=lambda o:sum(len(p.vertices)-2 for p in o.data.polygons)
total=lambda f:sum(tris(o) for o in O if o.type=="MESH" and ("LOD1" in o.name)==f); before=total(False),total(True)
for n in ("Jersey","Trousers")+(("Gloves","Pads") if BAT else ()):
    for q in (N+"_"+n,N+"_"+n+"_LOD1"): bpy.data.objects.remove(O[q])
def active(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active=o
def slim(o,n):
    if tris(o)<=n: return
    m=o.modifiers.new("D","DECIMATE"); m.ratio=min(1,n/tris(o)); m.use_collapse_triangulate=True; active(o); bpy.ops.object.modifier_apply(modifier="D")
def limit(o): active(o); bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL",limit=4); bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL",lock_active=False)
SETS=[(W+"_cloth.blend",dict(HD_Jersey=(5300,1700),HD_Trousers=(2280 if BAT else 4300,1100)))]+([(W+"_gear.blend",dict(HD_Gloves=(4400,1500),HD_Pads=(3600,1300)))] if BAT else [])
for f,l in SETS:
    with bpy.data.libraries.load(K+f) as (a_,b): b.objects=list(l)
    for o in b.objects:
        nm=N+"_"+o.name.split("_")[1].split(".")[0]; sc.collection.objects.link(o); near,far=l[o.name.split(".")[0]]; o.modifiers.clear(); o.parent=None; o.matrix_world=Matrix(); slim(o,near)
        o.name=nm; q=o.copy(); q.data=o.data.copy(); sc.collection.objects.link(q); q.name=nm+"_LOD1"; slim(q,far)
        for x in (o,q): limit(x); x.parent=arm; x.matrix_parent_inverse=Matrix(); x.modifiers.new("Armature","ARMATURE").object=arm; x.data.polygons.foreach_set("use_smooth",[True]*len(x.data.polygons))
bpy.context.view_layer.update(); KU=np.linalg.norm(np.array(arm.data.bones["LeftForeArm"].head_local)-np.array(arm.data.bones["LeftArm"].head_local))*np.linalg.norm(np.array(arm.matrix_world)[:3,0])/arm.scale[0]
for q in ("_Skin","_Skin_LOD1"):                                                # the arm inside the sleeve gets a little thinner, so it never comes through the cloth
    o=O[N+q]; M=np.array(arm.matrix_world.inverted()@o.matrix_world); V=np.array([v.co for v in o.data.vertices])@M[:3,:3].T+M[:3,3]
    for sd in ("Left","Right"):
        h,e=[np.array(arm.data.bones[sd+b].head_local) for b in ("Arm","ForeArm")]; R=np.array(arm.matrix_world.to_3x3())/arm.scale[0]; h,e=R@h,R@e; h,e=[np.linalg.solve(np.array(arm.matrix_world)[:3,:3],x*arm.scale[0]) for x in (h,e)]; d=(e-h)/np.linalg.norm(e-h); un=.222/KU*np.linalg.norm(e-h)
        t=(V-h)@d/un; r=V-h-np.outer((V-h)@d,d); near=np.linalg.norm(r,axis=1)<.55*un; k=np.clip((1.06-t)/.16,0,1); k=k*k*(3-2*k)*np.clip((t+.12)/.17,0,1)*near; V-=r*(.27*k)[:,None]
    Mi=np.linalg.inv(M); o.data.vertices.foreach_set("co",(V@Mi[:3,:3].T+Mi[:3,3]).astype(np.float32).ravel()); o.data.update()
if W in ("ayla","tessa"):                                                       # the ponytail lies on the shirt, not in it, and moves with the back where it touches
    from mathutils.bvhtree import BVHTree; J=O[N+"_Jersey"]; Mj=np.array(J.matrix_world); jv=np.array([v.co for v in J.data.vertices])@Mj[:3,:3].T+Mj[:3,3]; tree=BVHTree.FromPolygons(jv.tolist(),[tuple(p.vertices) for p in J.data.polygons]); Mw=np.array(arm.matrix_world); nk=(Mw@np.append(np.array(arm.data.bones["Neck"].head_local),1))[:3]
    for q in ("_Hair","_Hair_LOD1"):
        o=O[N+q]; M=np.array(o.matrix_world); V=np.array([v.co for v in o.data.vertices])@M[:3,:3].T+M[:3,3]; gi={g.name:g.index for g in o.vertex_groups}; n_=0
        for i in np.where((V[:,2]<nk[2]+.115)&(V[:,1]>nk[1]))[0]:
            h=tree.ray_cast(Vector((V[i,0],V[i,1]+.25,V[i,2])),Vector((0,-1,0)),.40)      # from behind onto the back of the shirt
            if h[0] is None: continue
            y=h[0].y+.004+.010*((i*.618)%1)
            if V[i,1]<y:
                V[i,1]=y; n_+=1
                for g in o.vertex_groups: g.remove([int(i)])
                k=float(np.clip((nk[2]+.115-V[i,2])/.07,0,1)); k=.35+.65*k; o.vertex_groups["Spine2"].add([int(i)],k,"REPLACE"); o.vertex_groups["Neck"].add([int(i)],1-k,"REPLACE") if k<.999 else None
        Mi=np.linalg.inv(M); o.data.vertices.foreach_set("co",(V@Mi[:3,:3].T+Mi[:3,3]).astype(np.float32).ravel()); o.data.update(); print("KI hair laid on the shirt",o.name,n_)
print("KI",W,"triangles",before,"->",(total(False),total(True)))
TEX={"Jersey":K+W+"_Shirt","Trousers":K+W+"_Trouser","Gloves":K+W+"_Gear","Pads":K+W+"_Gear"}
def load(p,data=False): im=bpy.data.images.load(p); im.colorspace_settings.name="Non-Color" if data else "sRGB"; return im
if BAT:                                                                         # his helmet in his own colours: same picture as before, green, dark and gold replaced
    im=load(P+BODY+"/"+BODY+"_Helmet.png"); w,h=im.size; c=np.empty(w*h*4,np.float32); im.pixels.foreach_get(c); c=c.reshape(-1,4); r=np.clip(c[:,:3],0,1); r=np.where(r<.04045,r/12.92,((r+.055)/1.055)**2.4)
    kit=json.load(open(HERE+"/team_kits.json",encoding="utf8")); t=kit["teams"][kit["shirts"][W]["team"]]; old=[np.array(t[k],float) for k in ("main","dark","trim")]; new=[KD.lin(own[k]) for k in ("m","d","t")]; sat=r.max(1)-r.min(1); mx=np.maximum(r.max(1),1e-6); u=r/np.linalg.norm(r,axis=1,keepdims=True).clip(1e-6)
    d=np.stack([u@(o/np.linalg.norm(o)) for o in old],1); lum=r@np.array((.3,.6,.1)); ol=[o@np.array((.3,.6,.1)) for o in old]; pick=np.where(d[:,2]>np.maximum(d[:,0],d[:,1]),2,np.where(lum<ol[1]*1.6,1,0)); grey=(sat/mx<.12)&~((lum>.35)&(W=="rohail")); out=r.copy()
    for i in (0,1,2): m=(pick==i)&~grey; out[m]=new[i]*np.clip(lum[m]/max(ol[i],1e-6),.45,1.35)[:,None]
    out=np.clip(out,0,1); out=np.where(out<.0031308,out*12.92,1.055*out**(1/2.4)-.055); c[:,:3]=out; hm=bpy.data.images.new("helm",w,h); hm.pixels.foreach_set(c.ravel()); hm.filepath_raw=K+W+"_Helmet.png"; hm.file_format="PNG"; hm.save(); TEX["Helmet"]=K+W+"_Helmet"; print("KI helmet share main/dark/trim",[round(float(((pick==i)&~grey).mean()),2) for i in (0,1,2)])
if KEEP:
    tmp=K+"_tmp_"+W+".fbx"; ex=[o for o in O if o.type in("ARMATURE","MESH","EMPTY")]
    bpy.ops.export_scene.fbx(filepath=tmp,object_types={"ARMATURE","MESH","EMPTY"},use_mesh_modifiers=False,add_leaf_bones=False,primary_bone_axis="Y",secondary_bone_axis="X",axis_forward="-Z",axis_up="Y",bake_anim=False,path_mode="RELATIVE",use_tspace=False)
    bare=[o.name for o in O if o.type=="MESH" and any(not v.groups for v in o.data.vertices)]; mx=max(sum(g.weight>.001 for g in v.groups) for n in ("_Jersey","_Trousers") for v in O[N+n].data.vertices); have=set(open(tmp,"rb").read().split(b"\0")) and all((o.name.encode() in open(tmp,"rb").read()) for o in O if o.type=="MESH")
    ok=not bare and mx<=4 and have; print("KI check","PASS" if ok else "FAIL",bare,mx,have)
    if not ok: sys.exit(1)
    if not os.path.exists(P+"_%s_oldkit.fbx"%W): shutil.copy(P+W+".fbx",P+"_%s_oldkit.fbx"%W); shutil.copytree(P+W,P+"_%s_oldkit"%W,dirs_exist_ok=True)
    shutil.move(tmp,P+W+".fbx")
    for a_,b in (("Shirt","Jersey"),("Trouser","Trousers"),("Gear","Gear"),("Helmet","Helmet")):
        for e in (".png","_normal.png"):
            if os.path.exists(K+W+"_"+a_+e): shutil.copy(K+W+"_"+a_+e,P+W+"/"+W+"_"+b+e)
    print("KI INSTALLED",W); sys.stdout.flush(); os._exit(0)
# ---------------------------------------------------------------- the picture: arms down, front and back
PLAIN=dict(Socks=(.62,.63,.62),Lace=(.8,.81,.8),Teeth=(.62,.56,.46),Tongue=(.3,.08,.07),Lash=(.012,.009,.007),Band=tuple(KD.lin(own["d"])),Grille=(.16,.17,.18))
for o in list(O):
    if o.type in("LIGHT","CAMERA") or "LOD1" in o.name: bpy.data.objects.remove(o); continue
    if o.type!="MESH": continue
    part=o.name.split("_")[1]; part="Eye" if part.startswith("LowEye") else part; base=TEX.get(part,P+BODY+"/"+BODY+"_"+part); m=bpy.data.materials.new(part); m.use_nodes=True; nt=m.node_tree; b=nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value=.55 if part=="Skin" else .75
    if os.path.exists(base+".png"):
        t=nt.nodes.new("ShaderNodeTexImage"); t.image=load(base+".png"); nt.links.new(t.outputs[0],b.inputs["Base Color"])
        if part in("Hair","Beard"): nt.links.new(t.outputs[1],b.inputs["Alpha"])
    else: b.inputs["Base Color"].default_value=(*PLAIN.get(part,(.5,.5,.5)),1)
    if os.path.exists(base+"_normal.png"): t=nt.nodes.new("ShaderNodeTexImage"); t.image=load(base+"_normal.png",True); q=nt.nodes.new("ShaderNodeNormalMap"); q.inputs[0].default_value=1; nt.links.new(t.outputs[0],q.inputs["Color"]); nt.links.new(q.outputs[0],b.inputs["Normal"])
    o.data.materials.clear(); o.data.materials.append(m); o.hide_render=o.hide_viewport=False
arm.animation_data_clear(); PB=arm.pose.bones
for s,sg in (("Left",1),("Right",-1)):
    b=PB[s+"Arm"]; M=arm.matrix_world.to_3x3().normalized(); h=(arm.matrix_world@b.tail-arm.matrix_world@b.head).normalized(); goal=Vector((.40*sg,-.02,-1)).normalized(); q=h.rotation_difference(goal); L=(M@b.matrix.to_3x3().normalized()); b.matrix=Matrix.Translation(b.head)@((M.inverted()@q.to_matrix()@L).to_4x4()); bpy.context.view_layer.update()
    b=PB[s+"ForeArm"]; h=(b.tail-b.head).normalized(); h=(M@h).normalized(); q=h.rotation_difference(Vector((.22*sg,-.30,-1)).normalized()); L=(M@b.matrix.to_3x3().normalized()); b.matrix=Matrix.Translation(b.head)@((M.inverted()@q.to_matrix()@L).to_4x4()); bpy.context.view_layer.update()
kz=arm.scale[0]; w=sc.world or bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground"); bg.inputs[0].default_value=(.72,.80,.92,1); bg.inputs[1].default_value=.55
sun=bpy.data.objects.new("s",bpy.data.lights.new("s","SUN")); sun.data.energy=3.2; sun.data.angle=.03; sun.data.color=(1,.95,.87); sc.collection.objects.link(sun); cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=85
sc.render.engine="BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"; sc.eevee.taa_render_samples=24; sc.render.resolution_x,sc.render.resolution_y=520,900; sc.render.resolution_percentage=100; sc.view_settings.view_transform="Standard"; sc.render.image_settings.file_format="JPEG"; sc.render.film_transparent=False
os.makedirs(PIC,exist_ok=True)
for v,az in (("f",-18),("b",162)):
    r=math.radians(az); d=Vector((math.sin(r),-math.cos(r),.06)); c0=Vector((0,0,1.17*kz)); cam.location=c0+d*4.6; cam.rotation_euler=(c0-cam.location).to_track_quat("-Z","Y").to_euler(); l=Vector((math.sin(r+.7),-math.cos(r+.7),1.0)); sun.rotation_euler=l.to_track_quat("Z","Y").to_euler(); sc.render.filepath=f"{PIC}/{W}_{v}.jpg"; bpy.ops.render.render(write_still=True)
print("KI PIC",W)
