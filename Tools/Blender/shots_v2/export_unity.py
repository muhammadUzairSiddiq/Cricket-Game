"""Shots, tap and backlift for Unity: blender -b --python export_unity.py  (SL=.700)
-> Assets/MODELS/Batsman/Shots.fbx (motion only) and Shots.json (contact times and the bat for every frame, in character space: +x off, +y up, +z bowler)"""
import sys,os,json,re; exec(open("tapcore.py").read())
SW=.475; OUTU="D:/Cricket-Game/Assets/MODELS/Batsman/"; NAMES="Defence_Front Drive_Cover Drive_Straight Drive_On Drive_Square Flick Glance_Leg Loft_Straight Loft_Cover Loft_MidWicket Helicopter Sweep Slog_Sweep Sweep_Reverse Scoop Defence_Back Punch_Back Cut_Square Upper_Cut Cut_Late Pull Hook Leave StepOut_Drive".split()
clips=[]                                                                     # name, action, first frame, last frame, H, t, n, contact
def load(f,a):
    with bpy.data.libraries.load(OUT_+"/"+f) as (x,y): y.actions=[a]
    return y.actions[0]
tap=load("tap.blend","Tap"); z=np.load("tap.npz"); m=len(z["H"]); q=np.linspace(0,m-1,2*(m-1)+1); L=lambda v:np.stack([np.interp(q,np.arange(m),v[:,k]) for k in range(3)],1)
for fc in [fc for la in tap.layers for st in la.strips for cb_ in st.channelbags for fc in cb_.fcurves]:
    co=np.zeros(len(fc.keyframe_points)*2,np.float32); fc.keyframe_points.foreach_get("co",co); co[::2]*=2; fc.keyframe_points.foreach_set("co",co); fc.update()
clips.append(dict(name="Idle_Stance",act=tap,a=0,b=2*(m-1),H=L(z["H"]),t=L(z["t"]),n=L(z["n"]),ic=-1,touch=1))
S={}
for nm in NAMES:
    act=load(f"shots/{nm}.blend","S"); act.name="S_"+nm; z=np.load(f"shots/{nm}.npz"); S[nm]=(act,z); clips.append(dict(name=nm,act=act,a=0,b=len(z["H"])-1,H=z["H"],t=z["t"],n=z["n"],ic=int(z["ic"]),touch=float(z["touch"])))
for nm,src_,a,b in (("Trigger","Drive_Straight",12,33),("Press_Front","Drive_Straight",33,50),("Press_Back","Punch_Back",24,50)):
    act,z=S[src_]; clips.append(dict(name=nm,act=act,a=a,b=b,H=z["H"][a:b+1],t=z["t"][a:b+1],n=z["n"][a:b+1],ic=-1,touch=1))
nb3=lambda v:np.round(np.array([nbc(np.array(q)) for q in v]),4)
js=[]
for c in clips:
    H,t,n=nb3(c["H"]),nb3(c["t"]),nb3(c["n"]); t=t/np.linalg.norm(t,axis=1)[:,None]; e=dict(name=c["name"],fps=60,endFrame=c["b"]-c["a"],contactFrame=c["ic"],touch=c["touch"],contactTime=0.,sweetSpot=dict(x=0,y=0,z=0),bat=np.round(np.concatenate((H,t,n),1),4).ravel().tolist())
    if c["ic"]>0: s_=H[c["ic"]]+t[c["ic"]]*SW+n[c["ic"]]*.015; e.update(contactTime=round(c["ic"]/60,4),sweetSpot=dict(zip("xyz",[round(float(v),4) for v in s_])))
    js.append(e); print("X",c["name"],e["endFrame"],e["contactFrame"],e["sweetSpot"])
for o_ in list(bpy.data.objects):
    if o_.type=="MESH" and o_.parent!=arm and not any(md.type=="ARMATURE" for md in o_.modifiers): bpy.data.objects.remove(o_)
for o_ in [o_ for o_ in bpy.data.objects if o_.type=="EMPTY" or (o_.type=="MESH" and o_.name.split(".")[0] not in ("BodyS","TeethS","OufitTopS","OufitBottomS","FootWearS"))]: bpy.data.objects.remove(o_)      # the body stays, for looking at the file in Unity
for o_ in bpy.data.objects:
    if o_.type=="MESH" and o_.data.shape_keys: o_.shape_key_clear()
scene.render.fps=60; arm.animation_data_create(); ad=arm.animation_data; ad.action=None; scene.frame_start,scene.frame_end=0,max(c["b"]-c["a"] for c in clips)
for tr in list(ad.nla_tracks): ad.nla_tracks.remove(tr)
for c in clips:
    tr=ad.nla_tracks.new(); tr.name=c["name"]; st=tr.strips.new(c["name"],0,c["act"]); st.name=c["name"]; st.action_slot=c["act"].slots[0]; st.action_frame_start,st.action_frame_end=c["a"],c["b"]; st.frame_start=0; st.frame_end=c["b"]-c["a"]; st.extrapolation="NOTHING"
from io_scene_fbx import export_fbx_bin
inner=export_fbx_bin.fbx_animations
def then_tpose(data):
    res=inner(data)
    for t in ad.nla_tracks: t.mute=True
    for p in arm.pose.bones: p.matrix_basis=BIND_NODE_POSE[p.name]
    bpy.context.view_layer.update(); return res
export_fbx_bin.fbx_animations=then_tpose
tmp=OUT_+"/Shots.fbx"
bpy.ops.export_scene.fbx(filepath=tmp,object_types={"ARMATURE","MESH","EMPTY"},use_mesh_modifiers=False,add_leaf_bones=False,primary_bone_axis="Y",secondary_bone_axis="X",axis_forward="-Z",axis_up="Y",bake_anim=True,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=True,bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=.02,path_mode="STRIP")
json.dump(dict(clips=js),open(OUT_+"/Shots.json","w"),separators=(",",":")); print("X MB",os.path.getsize(tmp)/1e6)
# read back: hands of the file against the solved hands
rh={}
for c in clips:
    for t in ad.nla_tracks: t.mute=True
    ad.action=c["act"]; ad.action_slot=c["act"].slots[0]
    for f in (0,(c["b"]-c["a"])//2,c["b"]-c["a"]): scene.frame_set(c["a"]+f); rh[c["name"],f]=np.array((arm.matrix_world@arm.pose.bones["RightHand"].matrix).translation)
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.render.fps=60; bpy.ops.import_scene.fbx(filepath=tmp); a2=[x for x in bpy.data.objects if x.type=="ARMATURE"][0]; w=0
got={x.name.split("|")[-1].split(".")[0]:x for x in bpy.data.actions}
for (nm,f),p in rh.items():
    a2.animation_data.action=got[nm]; a2.animation_data.action_slot=got[nm].slots[0]; bpy.context.scene.frame_set(int(round(got[nm].frame_range[0]))+f); g=np.array((a2.matrix_world@a2.pose.bones["RightHand"].matrix).translation); d_=float(np.linalg.norm(g-p)); w=max(w,d_)
    if d_>.005: print("X bad",nm,f,tuple(got[nm].frame_range),round(d_,3),np.round(g,2),np.round(p,2))
print("X read back worst hand mm %.1f"%(w*1000),"clips",len(got)); print("X objs",[(o.name,o.type) for o in bpy.data.objects])
if w<.005:
    import shutil; shutil.copy(tmp,OUTU+"Shots.fbx"); shutil.copy(OUT_+"/Shots.json",OUTU+"Shots.json"); print("X INSTALLED")
