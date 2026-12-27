import sys, numpy as np, OpenImageIO as o
def rd(p): i=o.ImageInput.open(p); s=i.spec(); a=np.array(i.read_image("uint8")).reshape(s.height,s.width,-1)[...,:3]; i.close(); return a
n,ks,fs,st,out=sys.argv[1],sys.argv[2].split("+"),[int(q) for q in sys.argv[3].split(",")],int(sys.argv[4]),sys.argv[5]
O=np.concatenate([np.concatenate([rd(f"shots/{n}/{k}_{f:03d}.jpg")[::st,::st] for f in fs],1) for k in ks],0)
q=o.ImageOutput.create(out); q.open(out,o.ImageSpec(O.shape[1],O.shape[0],3,"uint8")); q.write_image(np.ascontiguousarray(O)); q.close()
