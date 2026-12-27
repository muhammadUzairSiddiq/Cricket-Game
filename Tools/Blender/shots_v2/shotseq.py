"""one whole shot as one movement: approved stance, bat up and stride, stroke, hold, back to the stance.   blender -b --python shotseq.py -- Drive_Cover
-> shots/<name>.blend (action), shots/<name>.npz (bat and ball)"""
import os,sys,json,time; T0=time.time(); exec(open("tapcore.py").read())
TAG=os.environ.get("TAG",""); NAME=sys.argv[sys.argv.index("--")+1]; FPS=60; GRIP_BETA=rad(75.); D5=.05
BAT_SWEET=.475; BAT_TOE-=D5; BATPTS=BATPTS-D5*(BATPTS>0)
xs,oS,_,_,_=static(FIN["body"],FIN["bat"]); STANCE_X=xs
# the shot data, written for the old waiting pose, now timed and joined from the approved stance
src=open(os.path.dirname(SRCF)+"/bat_shots.py",encoding="utf8").read(); src=src.replace("    P = PRESS[fam][\"body\"]; c =","    rel += .22 if rel - fin > .15 else .10; end += .52\n    P = PRESS[fam][\"body\"]; c =",1)
fL,fR=FOOT0["L"],FOOT0["R"]; src=src.replace("HOME_L, HOME_R = (.0, .215, 74), (.0, -.205, 92)","HOME_L, HOME_R = %r, %r"%(fL,fR)); src=src.replace("def shot(name, fam, C, F, bat, ball, fin=.38","ARGS_ = {}\ndef shot(*a, **k): ARGS_.setdefault(a[0], dict(a=a, k=k)); shot0(*a, **k)\ndef shot0(name, fam, C, F, bat, ball, fin=.38",1).replace("# ---- step out:",open("shot_extra.py",encoding="utf8").read()+"\n# ---- step out:",1); EX=""; BSx={}; exec(compile(src+EX,"bat_shots","exec"),BSx); J=BSx["J"]; sh=dict(BSx["SHOTS"][NAME]); fam=sh["fam"]; P=BSx["PRESS"].get(fam)
low=lambda k:(k[0],tuple(np.array(k[1],float)+un(k[2])*D5),k[2],k[3])               # same blade in the same place, hands 5 cm nearer to it
b0=FIN["bat"]; S0=-1.10; GO=-.86
up=[("",(.27,.99,-.17),(.27,.12,-.95),(.76,-.60,.14))]
bat=up+[("top",)+low(("",)+P["bat"])[1:]]+[low(k) for k in sh["bat"]] if P else up+[low(k) for k in sh["bat"][1:-2]+BSx["STEP_BAT"]]
W0=dict(px=(-.72,-.24),py=(-.78,-.20),pz=(-.70,-.16),pyaw=(-.74,-.26),plean=(-.76,-.22),pside=(-.66,-.18),cyaw=(-.80,-.26),clean=(-.76,-.22),cside=(-.66,-.18))
body={k:([(*W0[k],P["body"][k])] if P else [])+list(sh["body"][k]) for k in KEYS_} if (KEYS_:=BSx["KEYS"]) else 0
def foot(s,o,home,rest):
    b=o["start"] if P else None; pr=[]; hl=[]
    if not P: st_=list(o["steps"]); q_=st_[-1]; st_[-1]=(q_[0],q_[1],*rest,q_[5]); return dict(start=(*rest,0),steps=st_,heel=list(o["heel"]),pivot=list(o["pivot"]))
    if s=="L":
        if fam=="F": pr=[(-.60,-.17,b[0],b[1],b[2],.085)]; hl=[(-.70,-.52,16),(-.46,-.20,-9),(-.17,-.08,0)]
        else: pr=[(-.50,-.24,b[0],b[1],b[2],.045)]; hl=[(-.60,-.46,18),(-.40,-.24,b[3])]
    else:
        if fam=="F": pr=[(-.84,-.62,b[0],b[1],b[2],.022)]; hl=[(-.42,-.20,b[3])]
        else: pr=[(-.72,-.36,b[0],b[1],b[2],.060)]; hl=[(-.80,-.66,16),(-.56,-.38,0)]
    return dict(start=(*rest,0),steps=pr+list(o["steps"]),heel=hl+list(o["heel"]),pivot=list(o["pivot"]))
sh.update(start=S0,v0=dict(STANCE),body=body,bat=bat,bat0=tuple(tuple(v) for v in b0),L=foot("L",sh["L"],None,fL),R=foot("R",sh["R"],None,fR)); sh["T"]=dict(sh["T"],go=GO,top=J if P else sh["T"]["top"])
BAT0=tuple(tuple(v) for v in b0); STATE["X"]=dict(x=xs,bat=BAT0); sh["fam"]="X"; SHOTS[NAME]=sh
# solver: same reach and hand roll as the stance
_sa=solve_arms
def _call(H,B,C,S2,caps,w,**k): return _sa(H,B,C,S2,caps,dict(dict(turn=TURN,reach=.965),**w),**k)
PATH=[None]
def best_path(H,B,C,S2,caps,w,pole,ends):
    """every few frames all ways to hold the bat there, then for each arm the most natural chain through them"""
    global GRIP_BETA
    n=len(H); ix=sorted(set(range(0,n,6))|set(range(58,84,2))); ix+= [n-1] if ix[-1]!=n-1 else []; gb=GRIP_BETA; D_=np.array([(.8,-.1,-.55),(.6,-.6,-.4),(-.3,.25,-.95),(-.8,.1,-.5),(.0,-.7,-.7),(.7,.5,-.4),(.5,.2,.8),(-.6,-.5,.3)]); X=[]
    for i in ix:
        q=[i,i]; cp=[(a[q],b[q],r_,kd) for a,b,r_,kd in caps]; ww={a:(np.asarray(v)[q] if np.ndim(v) else v) for a,v in w.items()}; pl={a:np.broadcast_to(np.asarray(v,float),(n,3))[q] for a,v in pole.items()}; GRIP_BETA=gb[q]; row=[]
        for k_ in range(8):
            z=ends[q].copy(); z[:,:6]=0; z[:,6:9]=D_[k_]; z[:,13:16]=D_[(k_*3+3)%8]*np.array((-1,1,1))
            try: x,o=_call(H[q],B[q],C[q],S2[q],cp,ww,x0=z,pole=pl,iters=16)
            except np.linalg.LinAlgError: continue
            row.append((x[0],{sd:dict(p=sum(max(0,abs(np.degrees(o[sd][a][0]))-l)**2 for a,l in (("sw",50),("tw",70),("ut",60),("us",100)))/40,el=o[sd]["el"][0],hg=o[sd]["hg"][0],tw=o[sd]["tw"][0]) for sd in SIDES}))
        X.append(row)
    GRIP_BETA=gb; out=np.zeros((len(ix),NV)); rep={}
    for sd,sl in (("Left",slice(6,13)),("Right",slice(13,18))):
        cost=[np.array([r_[1][sd]["p"] for r_ in row]) for row in X]; cost[0]=cost[0]+[60*np.linalg.norm(r_[0][sl]-ends[0][sl]) for r_ in X[0]]; cost[-1]=cost[-1]+[60*np.linalg.norm(r_[0][sl]-ends[-1][sl]) for r_ in X[-1]]; acc=cost[0]; bk=[]
        tr=lambda a,b:((np.linalg.norm(a["el"]-b["el"])/.09)**2+(np.linalg.norm(a["hg"]-b["hg"])/.5)**2*2+(2*abs(np.sin((a["tw"]-b["tw"])/2))/.6)**2*2)
        for t in range(1,len(X)): m=np.array([[acc[a]+tr(X[t-1][a][1][sd],X[t][b][1][sd]) for a in range(len(X[t-1]))] for b in range(len(X[t]))]); bk.append(m.argmin(1)); acc=m.min(1)+cost[t]
        c_=int(acc.argmin()); ch=[c_]
        for b in bk[::-1]: c_=int(b[c_]); ch.append(c_)
        ch=ch[::-1]; out[:,sl]=[X[t][ch[t]][0][sl] for t in range(len(X))]; rep[sd]=[(ix[t],round(X[t][ch[t]][1][sd]["p"]),int(np.degrees(X[t][ch[t]][1][sd]["tw"]))) for t in range(len(X)) if X[t][ch[t]][1][sd]["p"]>8]
    print("SHOT chain trouble",rep,"%.0f s"%(time.time()-T0),flush=True); return np.stack([np.interp(np.arange(n),ix,out[:,v]) for v in range(NV)],1)
def solve_arms(H,B,C,S2,caps,w,x0=None,ends=None,iters=40,pole=None):
    if os.environ.get("DP") and PATH[0] is None: import hashlib; kk="shots/path_%s_%s.npy"%(NAME,hashlib.md5(np.round(np.concatenate((H.ravel(),B.ravel(),C.ravel(),GRIP_BETA)),4).tobytes()).hexdigest()[:8]); PATH[0]=np.load(kk) if os.path.exists(kk) else best_path(H,B,C,S2,caps,w,pole,ends); np.save(kk,PATH[0]); x0=PATH[0]
    return _call(H,B,C,S2,caps,w,x0=x0,ends=ends,iters=iters,pole=pole)
_s=open(SRCF,encoding="utf8").read(); a_=_s.index("def solve(name):"); code=_s[a_:_s.index("THUMB = {",a_)]
code=code.replace('((None, None), ((.7, -.5, -.3), (-.35, .25, -.95)), ((.8, -.3, .3), (-.35, .25, -.95)), ((.8, .1, -.6), (-.6, -.2, -.8)))','SEEDX').replace("iters=40","iters=%s"%os.environ.get("IT","14")).replace("iters=30","iters=12").replace("SHOTS[name]","SHOTS[name]",1)
SEEDX=((None,None),((.7,-.5,-.3),(-.35,.25,-.95))); SOLVED.clear()
for w_ in os.environ.get("WARM","").split():
    z_=np.load(f"shots/{w_}.npz")
    if "x" in z_: SOLVED.append((z_["T"],z_["x"]))
if os.environ.get("ONLYWARM") and SOLVED: SEEDX=()
if os.environ.get("DP"): SEEDX=((None,None),); SOLVED.clear()
exec(compile(code,"solve","exec"),globals()); print("SHOT setup %.0f s"%(time.time()-T0),flush=True)
BETA=float(os.environ.get('BETA','15')); _T=np.arange(round(S0*FPS),round(sh['end']*FPS)+1)/FPS; _k=mj((_T+.84)/.50)*(1-mj((_T-(sh['T']['rel']+.10))/.62)); GRIP_BETA=np.radians(75.+(BETA-75.)*_k)      # the bottom hand settles behind the handle while the bat goes up
c=solve(NAME); o=c["o"]; T=c["T"]; n=len(T); ic=c["ic"]; act=bake(c); print("SHOT",NAME,"frames",n,"contact",ic,"%.0f s"%(time.time()-T0),"cost",round(o["cost"]),"drop",round(float(c["drop"]),3),"bat speed m/s",round(float(c["info"]["peak"]),1))
g=lambda k:nbc(c["Q"][k]); d=lambda v:np.degrees(v)
for q in SIDES:
    e=np.linalg.norm(np.diff(o[q]["el"],2,axis=0),axis=1)*FPS**2; print("SHOT",q,"wrist max",int(d(o[q]["sw"]).max()),"@%d"%o[q]["sw"].argmax(),"twist max",int(np.abs(d(o[q]["tw"])).max()),"@%d"%np.abs(o[q]["tw"]).argmax(),"upper twist",int(np.abs(d(o[q]["ut"])).max()),"reach",round(float(o[q]["reach"].max()),3),"elbow acc",int(e.max()),"@%d"%e.argmax(),"leg reach",round(float(c["reach"][q].max()),3))
_c=np.asarray(o["clear"]).reshape(n,-1).min(1); print("SHOT overlap frames",[(int(i),round(float(_c[i])*100,1)) for i in np.where(_c<-.005)[0]]); toe=nbc(o["H"]+o["t"]*BAT_TOE); print("SHOT toe lowest cm",round(toe[:,1].min()*100,1),"@%d"%toe[:,1].argmin(),"pad/bat clear cm",round(o["clear"].min()*100,1)); h=g("Head"); print("SHOT head travel per 10 frames cm",[np.round((h[i]-h[0])*100).astype(int).tolist() for i in range(0,n,15)])
act.name="S"; bpy.data.libraries.write(OUT_+f"/shots/{NAME}{TAG}.blend",{act}); np.savez(f"shots/{NAME}{TAG}.npz",H=o["H"],t=o["t"],n=o["n"],ball=ncb(np.array(c["ball"])),x=c["x"],T=T,ic=ic,touch=sh.get("touch",1)); print("SHOT saved %.0f s"%(time.time()-T0))
