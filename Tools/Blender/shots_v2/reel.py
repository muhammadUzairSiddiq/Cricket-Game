import bpy,sys,os
a=sys.argv[sys.argv.index("--")+1:]; out=a[0]; bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; r=s.render; r.resolution_x,r.resolution_y,r.fps=1080,700,30; r.resolution_percentage=100; s.view_settings.view_transform="Standard"; S=s.sequence_editor_create().strips; pos=1; D=os.getcwd().replace("\\","/")
real=list(range(20,152,2)); slow=list(range(46,88))
for nm in a[1:]:
    seq=real+[f for f in slow for _ in (0,)]; n=len(seq)
    for j,k in enumerate(("keeper","front")):
        f=[f"{k}_{q:03d}.jpg" for q in seq]; st=S.new_image(nm+k,f"{D}/shots/{nm}/{f[0]}",1+j,pos,fit_method="ORIGINAL"); [st.elements.append(x) for x in f[1:]]; st.frame_final_duration=n; st.transform.offset_x=(j-.5)*540; st.transform.offset_y=-30; st.blend_type="ALPHA_OVER"
    for t0,l,extra in ((0,len(real),""),(len(real),len(slow),"  (slow)")):
        t=S.new_effect("t"+nm+extra,"TEXT",4,pos+t0,length=l); t.text=nm.replace("_"," ").upper()+extra; t.font_size=34; t.location=(.5,.957); t.anchor_x="CENTER"; t.anchor_y="CENTER"; t.color=(1,1,1,1)
    pos+=n
s.frame_start,s.frame_end=1,pos-1; im=r.image_settings
if hasattr(im,"media_type"): im.media_type="VIDEO"
im.file_format="FFMPEG"; ff=r.ffmpeg; ff.format="MPEG4"; ff.codec="H264"; ff.constant_rate_factor="HIGH"; r.filepath=out; bpy.ops.render.render(animation=True); print("REEL",pos-1)
