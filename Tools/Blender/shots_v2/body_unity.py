"""Faris' new kit on his game body, slimmed for the phone, with far meshes. blender -b --python body_unity.py -> Tools/Blender/out/players/faris.fbx and faris/*.png"""
import bpy,os,shutil,numpy as np; from mathutils import Matrix
TB="D:/Cricket-Game/Tools/Blender/out/"; K=TB+"kit/"; P=TB+"players/"
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.open_mainfile(filepath=P+"faris.blend"); O=bpy.data.objects; sc=bpy.context.scene; arm=O["Armature"]
tris=lambda o:sum(len(p.vertices)-2 for p in o.data.polygons)
print("X before",{o.name:tris(o) for o in O if o.type=="MESH" and "LOD1" not in o.name},sum(tris(o) for o in O if o.type=="MESH" and "LOD1" not in o.name),[round(v,4) for v in arm.scale])
for n in ("Gloves","Pads","Jersey","Trousers"):
    for q in ("Faris_"+n,"Faris_"+n+"_LOD1"): bpy.data.objects.remove(O[q])
def active(o): bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active=o
def slim(o,n):
    m=o.modifiers.new("D","DECIMATE"); m.ratio=min(1,n/tris(o)); m.use_collapse_triangulate=True; m.delimit={"UV"} if False else m.delimit; active(o); bpy.ops.object.modifier_apply(modifier="D")
def limit(o): active(o); bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL",limit=4); bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL",lock_active=False)
for f,l in (("faris_gear.blend",dict(HD_Gloves=(4400,1500),HD_Pads=(3600,1300))),("faris_cloth.blend",dict(HD_Jersey=(4600,1700),HD_Trousers=(2280,1100)))):
    with bpy.data.libraries.load(K+f) as (a,b): b.objects=list(l)
    for o in b.objects:
        nm="Faris_"+o.name.split("_")[1].split(".")[0]; sc.collection.objects.link(o); near,far=l[o.name.split(".")[0]]; o.modifiers.clear(); o.parent=None; o.matrix_world=Matrix(); n0=tris(o)
        if n0>near: slim(o,near)
        o.name=nm; q=o.copy(); q.data=o.data.copy(); sc.collection.objects.link(q); q.name=nm+"_LOD1"; slim(q,far)
        for x in (o,q): limit(x); x.parent=arm; x.matrix_parent_inverse=Matrix(); x.modifiers.new("Armature","ARMATURE").object=arm; x.data.polygons.foreach_set("use_smooth",[True]*len(x.data.polygons)); print("X",x.name,n0,"->",tris(x),"uv",len(x.data.uv_layers),"mats",len(x.data.materials))
bpy.context.view_layer.update(); print("X total",sum(tris(o) for o in O if o.type=="MESH" and "LOD1" not in o.name),"far",sum(tris(o) for o in O if o.type=="MESH" and "LOD1" in o.name))
bpy.ops.wm.save_as_mainfile(filepath=TB+"kit/faris_game.blend",compress=True); tmp=TB+"kit/_tmp.fbx"
bpy.ops.export_scene.fbx(filepath=tmp,object_types={"ARMATURE","MESH","EMPTY"},use_mesh_modifiers=False,add_leaf_bones=False,primary_bone_axis="Y",secondary_bone_axis="X",axis_forward="-Z",axis_up="Y",bake_anim=False,path_mode="RELATIVE",use_tspace=False)
names={o.name for o in O if o.type=="MESH"}; heads={b.name:np.array(arm.matrix_world@b.head_local) for b in arm.data.bones}
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=tmp); a2=[o for o in bpy.data.objects if o.type=="ARMATURE"][0]; ms=[o for o in bpy.data.objects if o.type=="MESH"]
err=max(np.linalg.norm(np.array(a2.matrix_world@a2.data.bones[b].head_local)-h) for b,h in heads.items()); bare=sum(1 for o in ms for v in o.data.vertices if not v.groups); mx=max(len([g for g in v.groups if g.weight>.001]) for o in ms for v in o.data.vertices)
ok={o.name for o in ms}==names and err<.001 and bare==0 and mx<=4; print("X check","PASS" if ok else "FAIL",err,bare,mx,names^{o.name for o in ms})
if ok:
    if not os.path.exists(P+"faris_oldkit.fbx"): shutil.copy(P+"faris.fbx",P+"_faris_oldkit.fbx"); shutil.copytree(P+"faris",P+"_faris_oldkit",dirs_exist_ok=True)
    shutil.copy(tmp,P+"faris.fbx")
    for a,b in (("Shirt","Jersey"),("Trouser","Trousers"),("Gear","Gear")):
        for e in (".png","_normal.png"): shutil.copy(K+"faris_"+a+e,P+"faris/faris_"+b+e)
    print("X INSTALLED",sorted(os.listdir(P+"faris")))
