import sys,os,json,re; A_=sys.argv[sys.argv.index("--")+1:]; exec(open("tapcore.py").read())
def sd(p1,q1,p2,q2):
    a=np.linspace(0,1,9)[:,None]; P=p1+(q1-p1)*a; d=q2-p2; t=np.clip(((P-p2)@d)/(d@d),0,1)[:,None]; return np.linalg.norm(P-(p2+d*t),axis=1).min()
SGN=-1
arm.animation_data_create()
for nm in A_:
    with bpy.data.libraries.load(OUT_+f"/shots/{nm}.blend") as (a,b): b.actions=["S"]
    act=b.actions[0]; arm.animation_data.action=act; arm.animation_data.action_slot=act.slots[0]; r_={}
    for i in range(0,int(act.frame_range[1])+1,3):
        scene.frame_set(i); g=lambda n:np.array(arm.matrix_world@arm.pose.bones[n].head)
        L,R=g("LeftArm"),g("RightArm"); u_=g("Neck")-g("Hips"); f_=np.cross(R-L,u_); f_=f_/np.linalg.norm(f_); f_=f_*(-1 if SGN<0 else 1)
        for s in ("Left","Right"):
            sh_=L if s=="Left" else R; m=(L+R)/2
            for q_,v in (("el",float((g(s+"ForeArm")-m)@f_)),("ha",float((g(s+"Hand")-m)@f_))):
                kk=s[0]+q_
                if v<r_.get(kk,(9,0))[0]*(.01 if kk in r_ else 1): r_[kk]=(round(v*100,1),i)
        continue
        up=g("Neck"); lo=g("Hips"); up=up-(up-lo)*.10
        for s in ("Left","Right"):
            e,w=g(s+"ForeArm"),g(s+"Hand"); d=sd(e,w,lo,up); d2=np.linalg.norm(np.cross(e-lo,(up-lo)/np.linalg.norm(up-lo))); k=s[0]
            for kk,v in ((k+"fore",d),(k+"elbow",d2)):
                if v<r_.get(kk,(9,0))[0]: r_[kk]=(round(float(v)*100,1),i)
    print("ARM",nm,r_,flush=True)
