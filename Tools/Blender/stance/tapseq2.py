import os,sys,json; exec(open("tapcore.py").read())
TOEH=.011; FP=30; NF=102; D=json.load(open("tapbest.json")); GRIP_BETA=rad(75.)
xs,oS,dr,_,_=static(FIN["body"],FIN["bat"]); bd=dict(FIN["body"],px=D["px"],py=D["py"],plean=D["plean"],clean=D["clean"],pyaw=D["yaw"],cyaw=D["yaw"]+D["cd"])
Hd,td,nd=batto((D["hx"],D["hz"]),(D["tx"],D["tz"],TOEH),(np.cos(rad(D["fa"])),-.1,np.sin(rad(D["fa"])))); xd,oD,dr,_,_=static(bd,(Hd,td,nd),((None,None),),x0=xs); show("tap",oD,dr)
T=np.arange(NF)/FP; E=lambda t0,t1:mj((T-t0)/(t1-t0)); go=lambda d,u=0:E(.20+d,1.10+d)-E(1.72+u,2.78+u)
hip,knee,back,yaw,hand=go(0,.05),go(.02,.03),go(.05,.02),go(.03,.03),go(.10,0)      # hips start, the back goes with them, the arms hang after
bump=lambda c,w:np.exp(-.5*((T-c)/w)**2); lift=np.sin(np.pi*np.clip((T-1.24)/.36,0,1))**2; calm=1-hip; br=np.sin(2*np.pi*T/T[-1])
rock=np.sin(np.pi*np.clip((T-1.95)/1.35,0,1))**2; W=dict(px=hip,py=knee,plean=hip,pyaw=yaw,cyaw=yaw,clean=back,pz=hip,pside=hip,cside=back); B={k:FIN["body"][k]+(bd[k]-FIN["body"][k])*W[k] for k in STANCE}
B["clean"]=B["clean"]+.8*br*calm-2.4*lift+.8*bump(1.24,.06)+.8*bump(1.62,.06); B["plean"]=B["plean"]-1.3*lift; B["py"]=B["py"]+.002*br*calm+.007*lift; B["pz"]=B["pz"]+.008*np.sin(2*np.pi*T/T[-1])*(1-.5*hip)   # the second tap comes from the whole body, not from the hands
B["pz"]=B["pz"]-.012*rock; B["clean"]=B["clean"]-1.2*bump(2.86,.17); B["plean"]=B["plean"]-.5*bump(2.80,.17); B["hy"]=0*T; H0,t0,n0=[np.array(v,float) for v in FIN["bat"]]
M=lambda t,n:Matrix((Vector(np.cross(-t,n)),Vector(-t),Vector(n))).transposed(); q0,q1=M(t0,n0).to_quaternion(),M(td,nd).to_quaternion(); H=[];TT=[];NN=[]
for i in range(NF):
    q=q0.slerp(q1,float(hand[i])).to_matrix(); t=-np.array(q.col[1]); n=np.array(q.col[2]); h=H0+(Hd-H0)*hand[i]+np.array((.015,0,0))*np.sin(np.pi*hand[i])
    a=rad(9.)*lift[i]; ax=un(np.cross(t,(0,0,-1.))); c,s_=np.cos(a),np.sin(a); rv=lambda v:v*c+np.cross(ax,v)*s_+ax*(ax@v)*(1-c); t,n=rv(t),rv(n); h=h+np.array((.004,.026,-.004))*lift[i]
    toe=h+t*SL; h[1]+=max(0,TOEH-toe[1]); H.append(h);TT.append(t);NN.append(n)
H,TT,NN=map(np.array,(H,TT,NN)); low=(H+TT*SL)[:,1]; print("TAP toe height cm",np.round(low[::6]*100,1),"min",round(low.min()*100,2))
T_,f,R,Q,bb,dr,rc=body_pose(B); x,o=arms(H,TT,NN,R,Q,xs+(xd-xs)*hand[:,None],ends=xs,iters=22); print("TAP drop",round(float(dr),4),"cost/frame",round(o["cost"]/NF,1),"wrist max",{q[0]:int(np.degrees(o[q]["sw"].max())) for q in SIDES},"upper twist max",{q[0]:int(np.degrees(np.abs(o[q]["ut"]).max())) for q in SIDES},"reach",{q[0]:round(float(o[q]["reach"].max()),3) for q in SIDES})
g=lambda k:nbc(Q[k]); i=36; print("TAP moved cm stance->tap",{k:np.round((g(k)[i]-g(k)[0])*100).tolist() for k in ("Hips","Spine2","Head","LeftLeg","RightLeg")})
for nm_,P in [(q[0]+" elbow",o[q]["el"]) for q in SIDES]+[("hips",Q["Hips"]),("head",Q["Head"]),("L knee",Q["LeftLeg"]),("R knee",Q["RightLeg"])]: a=np.linalg.norm(np.diff(P,2,axis=0),axis=1)*FP*FP; print("TAP",nm_,"max acceleration m/s2",round(a.max(),1),"frame",int(a.argmax()))
for q in SIDES: print("TAP",q,"tw",np.degrees(o[q]["tw"][::4]).astype(int).tolist(),"ut",np.degrees(o[q]["ut"][::4]).astype(int).tolist(),"sw",np.degrees(o[q]["sw"][::4]).astype(int).tolist())
dress(R,Q,o); act=bake(dict(name="Tap",T=T,R=R,Q=Q,o=o,x=x,feet=f,ic=-1,info={},b=bb,drop=dr,reach=rc,caps=None,sh={},loop=True)); bpy.ops.wm.save_as_mainfile(filepath=OUT_+"/tap.blend",compress=False); np.savez("tap.npz",H=np.array(o["H"]),t=np.array(o["t"]),n=np.array(o["n"]))
