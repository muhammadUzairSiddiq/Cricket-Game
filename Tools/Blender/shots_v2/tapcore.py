import re
_l=open("pC.py").read().split("\n")
_i=[k for k,q in enumerate(_l) if q.startswith("for nm,p in")][0]
SL=.700
OUT_=os.getcwd().replace("\\","/")
_pre="\n".join(q for q in _l[:_i] if not q.startswith("SL="))
_pre=re.sub(r'OUTD=.*?poses\.json"\)\)','OUTD=OUT_; C={}',_pre)
exec(_pre,globals())
FIN=json.load(open("D:/Cricket-Game/Tools/Blender/stance_v9.json"))["final"]
FOOT0.update({k:tuple(v) for k,v in FIN["feet"].items()}); POLE0.update({k:tuple(v) for k,v in FIN["pole"].items()}); HEAD0=(9.,8.); GRIP_BETA=rad(FIN["beta"]); STANCE.update(FIN["body"]); BAT0=tuple(tuple(v) for v in FIN["bat"]); TURN=.3
X_=solve_stance()
def body_pose(B):                                  # B: dict of arrays, one value per frame
    n=len(B["py"]); T=np.arange(n)/30.; f={q:feet_motion(q,dict(steps=[],heel=[],pivot=[]),T) for q in SIDES}
    R,Q,bb,dr=body_motion(dict(body={},add={k:B[k]-STANCE[k] for k in STANCE}),T,f); rc=legs(R,Q,f)
    hy=B.get("hy",np.zeros(n))
    R["Head"]=body_rot(np.full(n,HEAD0[0]),np.full(n,HEAD0[1])+hy,np.zeros(n)); R["Neck"]=mixr(R["Spine2"],R["Head"],.45); Q["Head"]=Q["Neck"]+mv(R["Neck"],np.tile(NH["Head"]-NH["Neck"],(n,1)))
    return T,f,R,Q,bb,dr,rc
def arms(H,t,nn,R,Q,x0,ends=None,iters=40):
    n=len(H); Hb=ncb(H); Bq=qmat(np.array(quat_list([(tuple(a),tuple(b)) for a,b in zip(t,nn)]))); one=np.ones(n)
    return solve_arms(Hb,Bq,R["Spine2"],Q["Spine2"],capsules(R,Q),dict(H=one*200,dir=one*100,roll=one*60,reach=.94,turn=TURN,tuck=one*22),x0=x0,pole={q:POLE0[q[0]] for q in SIDES},iters=iters,**({} if ends is None else dict(ends=ends)))
SEEDS=((None,None),((.7,-.5,-.3),(-.35,.25,-.95)),((.8,-.3,.3),(-.75,.35,-.55)),((.8,.1,-.6),(-.6,-.2,-.8)),((.6,-.3,-.7),(-.9,.4,-.2)),((.6,-.3,-.7),(-.5,.8,-.4)))
def static(body,bat,seeds=SEEDS,x0=None):
    B={k:np.full(2,float(body[k])) for k in STANCE}; T,f,R,Q,bb,dr,rc=body_pose(B); H,t,nn=[np.tile(np.array(v,float),(2,1)) for v in bat]; best=None
    for L0,R0 in seeds:
        z=np.repeat((X_ if x0 is None else x0)[None],2,0)
        if x0 is None: z=z*np.r_[np.zeros(6),np.ones(z.shape[1]-6)]
        for i,g0 in ((6,L0),(13,R0)):
            if g0: z[:,i:i+3]=g0
        got=arms(H,t,nn,R,Q,z,iters=60)
        if best is None or got[1]["cost"]<best[1]["cost"]: best=got
    return best[0][0],best[1],float(dr),R,Q
def show(tag,o,dr): print("TAP",tag,"cost",round(o["cost"],1),{q[0]:(int(np.degrees(o[q]["sw"][0])),int(np.degrees(o[q]["tw"][0])),round(float(o[q]["reach"][0]),2)) for q in SIDES},"H",np.round(nbc(o["H"][0]),3),"t",np.round(nbc(o["t"][0]),2),"n",np.round(nbc(o["n"][0]),2),"drop",round(dr,3))
un=lambda v:np.array(v,float)/np.linalg.norm(v)
def batto(hand_xz,toe,face,y=None):                  # hands above the point, toe on the ground
    hx,hz=hand_xz; d=np.hypot(hx-toe[0],hz-toe[1]); h=np.sqrt(SL**2-d*d); H=np.array((hx,h+toe[2],hz)); t=un(np.array((toe[0],toe[2],toe[1]))-H); n=np.array(face,float); n=un(n-t*(n@t)); return H,t,n
