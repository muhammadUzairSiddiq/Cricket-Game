import os,sys,json,time; exec(open("tapcore.py").read())
rng=np.random.default_rng(int(sys.argv[-1])); xs,o,dr,_,_=static(FIN["body"],FIN["bat"]); T0=time.time()
GRIP_BETA=rad(75.)
nam=["px","py","plean","clean","yaw","hx","hz","tx","tz","fa","cd","hy_"]
lo=np.array([-.28,.87,46,58,76,.18,-.12,.42,-.20,120,-6,0]); hi=np.array([-.14,.94,60,74,90,.36,.10,.66,.12,215,4,1])
V=lambda o,k,q:nbc(o[q][k][0])
def ev(v):
    px,py,pl,cl,yw,hx,hz,tx,tz,fa,cd,_=v; body=dict(FIN["body"],px=px,py=py,plean=pl,clean=cl,pyaw=yw,cyaw=yw+cd)
    try: x,o,dr,R,Q=static(body,batto((hx,hz),(tx,tz,.0072),(np.cos(rad(fa)),-.1,np.sin(rad(fa)))),((None,None),),x0=xs)
    except Exception as e: return 1e9,None
    h=lambda z:max(0,z); H=nbc(o["H"][0]); c=o["cost"]*.8; info={}
    for s in SIDES:
        a,e_,w=V(o,"a",s),V(o,"el",s),V(o,"c",s); d=(w-a)/np.linalg.norm(w-a); hang=np.degrees(np.arccos(-d[1])); hip=nbc(Q[s+"UpLeg"][0]); kn=nbc(Q[s+"Leg"][0]); an=nbc(Q[s+"Foot"][0]); u,l=kn-hip,an-kn; kb=np.degrees(np.arccos(u@l/np.linalg.norm(u)/np.linalg.norm(l)))
        us,ut,sw,tw=[np.degrees(o[s][k][0]) for k in ("us","ut","sw","tw")]; info[s[0]]=dict(hang=int(hang),knee=int(kb),us=int(us),ut=int(ut),sw=int(sw),tw=int(tw),reach=round(float(o[s]["reach"][0]),2))
        c+=h(hang-22)**2*.10+h(abs(ut)-25)**2*.03+h(22-kb)**2*.1+h(kb-42)**2*.1+h(sw-40)**2*.05+h(abs(tw)-45)**2*.03
    c+=((cl-pl-10)/4)**2+(cd/3)**2+((H[1]-.63)/.03)**2+((tx-hx-.31)/.05)**2*.6+h(abs(tz-hz)-.08)*40+((fa-175)/18)**2+dr*200
    com=.55*nbc(Q["Spine2"][0])[0]+.2*nbc(Q["Hips"][0])[0]+.15*nbc(Q["LeftLeg"][0])[0]+.10*nbc(Q["Head"][0])[0]; c+=(h(abs(com-.03)-.05)/.02)**2; info["com"]=round(com,3); info["sh"]=np.round(V(o,"a","Left"),2).tolist()
    return c,(x,o,dr,v,info)
cur=None
while time.time()-T0<48:
    el=time.time()-T0; v=lo+(hi-lo)*rng.random(len(lo)) if cur is None or el<13 else np.clip(cur[1][3]+(hi-lo)*rng.normal(size=len(lo))*(.12 if el<30 else .05)*(rng.random(len(lo))<.45),lo,hi)
    c=ev(v)
    if c[1] is not None and (cur is None or c[0]<cur[0]): cur=c
c,(x,o,dr,v,info)=cur; show("best %.0f"%c,o,dr); print("TAP",info); print("TAP",json.dumps(dict(zip(nam,np.round(v,3).tolist()))))
