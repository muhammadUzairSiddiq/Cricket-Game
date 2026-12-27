import os,sys,json; exec(open("tapcore.py").read())
A_=sys.argv[sys.argv.index("--")+1:]; MODE=A_[0]; FP=30; NF=102
D=json.loads([l for l in open("tu1.txt") if "{\"px" in l][0][4:])
xs,oS,dr,_,_=static(FIN["body"],FIN["bat"]); bd=dict(FIN["body"],**{k:D[k] for k in ("px","py","plean","clean","cyaw")})
Hd,td,nd=batto((D["hx"],D["hz"]),(D["tx"],D["tz"],.0072),(np.cos(rad(D["fa"])),-.1,np.sin(rad(D["fa"])))); xd,oD,dr,_,_=static(bd,(Hd,td,nd),((None,None),),x0=xs); show("tap",oD,dr)
if MODE!="solve0":
    T=np.arange(NF)/FP; E=lambda t0,t1:mj((T-t0)/(t1-t0))
    wb=E(.30,1.12)-E(1.72,2.72)                      # waist leads by a moment
    wh=E(.36,1.16)-E(1.76,2.78)                      # hands and bat follow
    lift=np.sin(np.pi*np.clip((T-1.22)/.36,0,1))**2  # second tap: only the toe rises
    br=np.sin(2*np.pi*T/T[-1]*1)*.5
    B={k:FIN["body"][k]+(bd[k]-FIN["body"][k])*wb for k in STANCE}; B["clean"]=B["clean"]+.7*br*(1-wb)-1.2*lift; B["py"]=B["py"]+.002*br*(1-wb)
    B["hy"]=-0*wb
    H0,t0,n0=[np.array(v,float) for v in FIN["bat"]]
    M=lambda t,n:Matrix((Vector(np.cross(-t,n)),Vector(-t),Vector(n))).transposed()
    q0,q1=M(t0,n0).to_quaternion(),M(td,nd).to_quaternion(); H=[];TT=[];NN=[]
    for i in range(NF):
        q=q0.slerp(q1,float(wh[i])).to_matrix(); t=-np.array(q.col[1]); n=np.array(q.col[2]); h=H0+(Hd-H0)*wh[i]; h=h+np.array((.012,.0,-.0))*np.sin(np.pi*wh[i])*(1 if i<45 else 1)
        a=rad(13.)*lift[i]; ax=un(np.cross(t,(0,0,-1.))); c,s_=np.cos(a),np.sin(a); rv=lambda v:v*c+np.cross(ax,v)*s_+ax*(ax@v)*(1-c); t,n=rv(t),rv(n); h=h+np.array((0,.012,-.006))*lift[i]
        toe=h+t*SL; H.append(h);TT.append(t);NN.append(n)
    H,TT,NN=map(np.array,(H,TT,NN)); low=(H+TT*SL)[:,1]; print("TAP toe axis height cm every 6th",np.round(low[::6]*100,1),"min",round(low.min()*100,2))
    T_,f,R,Q,bb,dr,rc=body_pose(B); x0=xs+(xd-xs)*wh[:,None]
    x,o=arms(H,TT,NN,R,Q,x0,ends=xs,iters=25); print("TAP seq cost per frame",round(o["cost"]/NF,1),"wrist max",{q[0]:int(np.degrees(o[q]["sw"].max())) for q in SIDES},"reach",{q[0]:round(float(o[q]["reach"].max()),3) for q in SIDES})
    for q in SIDES:
        for nm_,v in (("elbow",o[q]["el"]),): a=np.linalg.norm(np.diff(v,2,axis=0),axis=1)*FP*FP; print("TAP",q,nm_,"max acceleration m/s2",round(a.max(),1),"at",int(a.argmax()))
    dress(R,Q,o)
    act=bake(dict(name="Tap",T=T,R=R,Q=Q,o=o,x=x,feet=f,ic=-1,info={},b=bb,drop=dr,reach=rc,caps=None,sh={},loop=True)); bpy.ops.wm.save_as_mainfile(filepath=OUT_+"/tap.blend",compress=False); np.savez("tap.npz",H=np.array(o["H"]),t=np.array(o["t"]),n=np.array(o["n"]))
