"""Stage 1: high-poly sculpts -> cache"""
import sys,time,numpy as np,creature as C,sdf,parts as P
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
OUT=sys.argv[1]; what=sys.argv[2:]
lo,hi=[-.57,-.68,-.02],[.57,.88,.97]; hb=C.H(0,.02,.08)
FL=lambda s:(lambda a:(lambda X:sdf.field(a,X)))(s.arr())
def big(v,f,mn=400):
    n,l=connected_components(coo_matrix((np.ones(len(f)*2),(f[:,[0,1]].ravel(),f[:,[1,2]].ravel())),shape=(len(v),)*2)); c=np.bincount(l[f[:,0]],minlength=n); return v,f[c[l[f[:,0]]]>mn]
def tid(v,f):
    u,i=np.unique(f,return_inverse=True); return v[u].astype(np.float32),i.reshape(-1,3).astype(np.int32)
for n in what:
    t=time.time()
    if n=='body': v,f=sdf.mesh(C.F_body,lo,hi,.0022); v,f=big(v,f,20000)
    if n=='cloth': 
        v,f=sdf.mesh(C.F_cloth,lo,hi,.0042); m=C.cloth_mask(v); v,f=big(v,f[(m[f]>-.007).any(1)],300)
    if n=='gear':
        for k,F,c,r,h in (('helmet',FL(P.helmet()),hb,.23,.0015),('lamp',FL(P.lamp()),P.W(*P.LAMPC),.06,.0008),('packs',FL(P.packs()),P.BC,.34,.0019),('belt',P.F_belt,P.BC,.26,.0022),('tongue',FL(P.tongue()),C.JW(0,.1,-.02),.12,.0014)):
            v,f=sdf.mesh(F,c-r,c+r,h); v,f=big(v,f,100); v,f=tid(v,f); np.savez(f'{OUT}/hi_{k}.npz',v=v,f=f); print(k,len(f),round(time.time()-t))
        continue
    v,f=tid(v,f); np.savez(f'{OUT}/hi_{n}.npz',v=v,f=f); print(n,len(f),round(time.time()-t))
