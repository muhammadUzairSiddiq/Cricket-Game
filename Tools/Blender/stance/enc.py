import bpy,sys,glob
a=sys.argv[sys.argv.index("--")+1:]; d,out,w,h,fps,loops=a[0],a[1],int(a[2]),int(a[3]),int(a[4]),int(a[5]); ks=a[6].split("+")
bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; r=s.render; r.resolution_x,r.resolution_y,r.fps=w*len(ks),h,fps; r.resolution_percentage=100; s.view_settings.view_transform="Standard"
se=s.sequence_editor_create(); S=se.strips; n=0
for j,k in enumerate(ks):
    f=sorted(glob.glob(f"{d}/{k}_*.jpg")); n=len(f)
    for q in range(loops):
        st=S.new_image(f"{k}{q}",f[0],1+j*2+q%2,1+q*n,fit_method="ORIGINAL"); [st.elements.append(x.replace("\\","/").split("/")[-1]) for x in f[1:]]; st.frame_final_duration=n; st.transform.offset_x=(j-(len(ks)-1)/2)*w; st.blend_type="ALPHA_OVER"
s.frame_start,s.frame_end=1,n*loops; im=r.image_settings
if hasattr(im,"media_type"): im.media_type="VIDEO"
im.file_format="FFMPEG"; ff=r.ffmpeg; ff.format="MPEG4"; ff.codec="H264"; ff.constant_rate_factor="HIGH"; r.filepath=out; bpy.ops.render.render(animation=True); print("ENC",n*loops)
