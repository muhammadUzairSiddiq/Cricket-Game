import numpy as np,os,re
D=os.path.dirname(os.path.abspath(__file__))+"/bvh/"
def rot(ax,a):
    c,s=np.cos(a),np.sin(a); R=np.zeros((len(a),3,3)); R[:,ax,ax]=1; i,j=(ax+1)%3,(ax+2)%3; R[:,i,i]=c; R[:,j,j]=c; R[:,i,j]=-s; R[:,j,i]=s; return R
def load(nm):
    """-> dict joints, parent, off, Rl (local rotations n,3,3), G (global), P (positions, metres), 120 fps; first (T-pose) frame dropped"""
    T=open(D+nm+".bvh").read().split(); names=[];par=[];off=[];ch=[];st=[];i=0;end=False
    while T[i]!="MOTION":
        k=T[i]
        if k in("ROOT","JOINT"): names.append(T[i+1]);par.append(st[-1] if st else -1);st.append(len(names)-1);off.append(None);ch.append(None);i+=2;continue
        if k=="End": end=True;i+=2;continue
        if k=="OFFSET":
            if not end: off[st[-1]]=[float(x) for x in T[i+1:i+4]]
            i+=4;continue
        if k=="CHANNELS": n=int(T[i+1]);ch[st[-1]]=T[i+2:i+2+n];i+=2+n;continue
        if k=="}":
            if end: end=False
            else: st.pop()
        i+=1
    n=int(T[i+2]);V=np.array(T[i+6:],float).reshape(n,-1); s=.0564444; off=np.array(off)*s; Rl={};c=0;root=None
    for j,nme in enumerate(names):
        R=np.tile(np.eye(3),(len(V),1,1))
        for q in ch[j]:
            v=V[:,c];c+=1
            if q.endswith("position"): root=np.zeros((len(V),3)) if root is None else root; root[:,"XYZ".index(q[0])]=v*s
            else: R=R@rot("XYZ".index(q[0]),np.radians(v))
        Rl[nme]=R
    G={};P={}
    for j,nme in enumerate(names):
        if par[j]<0: G[nme]=Rl[nme];P[nme]=root
        else: p=names[par[j]];G[nme]=G[p]@Rl[nme];P[nme]=P[p]+np.einsum("nij,j->ni",G[p],off[j])
    G0={k:v[0].copy() for k,v in G.items()}; m=dict(names=names,par=par,off=off,G0=G0,G={k:v[1:] for k,v in G.items()},P={k:v[1:] for k,v in P.items()},n=len(V)-1); m["ct"],m["lo"]=contacts(m); return m
def contacts(m):
    """touch-downs and lift-offs [(frame, "L"/"R")] from the height and speed of the ball of the foot"""
    ct=[];lo=[];hs=np.linalg.norm(np.gradient(m["P"]["Hips"][:,[0,2]],axis=0)*120,axis=1)
    for sd in("Left","Right"):
        a=m["P"][sd+"ToeBase"];an=m["P"][sd+"Foot"];v=np.linalg.norm(np.gradient(a,axis=0)*120,axis=1);g=np.percentile(a[:,1],2);on=(a[:,1]<g+.06)&(v<np.maximum(1.5,.42*hs));f=np.flatnonzero(on)
        if not len(f): continue
        runs=np.split(f,np.flatnonzero(np.diff(f)>10)+1)
        for r in runs:
            if len(r)<7: continue
            x=r[0]                                      # the heel or ball reaches the ground a little before the foot stands still
            while x>1 and r[0]-x<8 and min(a[x-1,1]-g,an[x-1,1]-np.percentile(an[:,1],2))<.035 and a[x-1,1]<g+.12: x-=1
            ct.append((int(x),sd[0]));lo.append((int(r[-1]),sd[0]))
    return sorted(ct),sorted(lo)
if __name__=="__main__":
    for f in sorted(os.listdir(D)):
        m=load(f[:-4]);h=m["P"]["Hips"];v=np.linalg.norm(np.gradient(h[:,[0,2]],axis=0)*120,axis=1);k=max(1,len(v)//6);d=h[-1]-h[0]
        print(f[:-4],m["n"],"spd"," ".join("%.1f"%x for x in v[::k]),"max %.1f"%np.percentile(v,95),"dist %.1f"%np.hypot(d[0],d[2]),"hip %.2f"%h[:,1].mean()," ".join("%s%d"%(c,f) for f,c in m["ct"]))
