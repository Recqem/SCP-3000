"""Re-unwraps folded / squeezed triangles of the skin atlas into free space. usage: CACHE   (run after m2_low, before m3_tex)"""
import bpy,sys,numpy as np,raster as Rz
from scipy.ndimage import binary_dilation
from scipy.signal import fftconvolve
p=sys.argv[1]+'/lo_body.npz'; z=dict(np.load(p)); f,uv,m=z['f'],z['uv'].astype(float),z['mat']; v=z['v'].astype(float); R=1024
e1,e2=v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]; n=np.cross(e1,e2); W=np.linalg.norm(n,axis=1)/2; n/=2*W[:,None]+1e-15
def stat(uv): a=uv[:,1]-uv[:,0];b=uv[:,2]-uv[:,0]; return .5*(a[:,0]*b[:,1]-a[:,1]*b[:,0])
def overlap(u): 
    t1,_=Rz.raster(u,R); t2,_=Rz.raster(u[::-1].copy(),R); t2=np.where(t2>=0,len(u)-1-t2,-1); q=(t1!=t2)&(t1>=0)&(t2>=0); return np.bincount(np.r_[t1[q],t2[q]],minlength=len(u)),(t1>=0)
for mt in(0,1):
    I=np.where(m==mt)[0]; A=stat(uv); d=np.sqrt(np.abs(A)/W); med=np.median(d[I]); ov,occ=overlap(uv[I]); px=np.abs(A[I])*R*R; bad=np.zeros(len(f),bool); bad[I]=(A[I]<0)|(d[I]<.45*med)|(ov>np.maximum(6,.25*px))
    E={}
    for t in I:
        for k in range(3): E.setdefault(tuple(sorted((f[t,k],f[t,(k+1)%3]))),[]).append(t)
    nb=lambda t:[q for k in range(3) for q in E[tuple(sorted((f[t,k],f[t,(k+1)%3])))] if q!=t]
    if mt==1:
        for _ in range(1): bad[[q for t in np.where(bad)[0] for q in nb(t) if d[q]<.7*med]]=True
    todo=set(np.where(bad)[0]); print('mat',mt,'bad',len(todo),'flips',(A[I]<0).sum(),'overlap texels',ov.sum()//2)
    ch=[]
    while todo:
        s=max(todo,key=lambda t:W[t]); C=[s]; todo.remove(s); N=n[s]; i=0
        while i<len(C):
            for q in nb(C[i]):
                if q in todo and n[q]@N>.64: C.append(q); todo.remove(q)
            i+=1
        ch.append(C)
    keep=I[~bad[I]]; _,occ=Rz.raster(uv[keep],R)[0],Rz.raster(uv[keep],R)[0]>=0; occ=binary_dilation(occ,iterations=2); occ[:3]=occ[-3:]=True; occ[:,:3]=occ[:,-3:]=True
    ch.sort(key=lambda c:-W[c].sum()); sc=1.
    for C in ch:
        N=(n[C]*W[C][:,None]).sum(0); N/=np.linalg.norm(N); x=np.cross([0,0,1.],N) if abs(N[2])<.9 else np.cross([0,1.,0],N); x/=np.linalg.norm(x); y=np.cross(N,x); P=np.stack([v[f[C]]@x,v[f[C]]@y],-1); P-=P.min((0,1)); q=P.reshape(-1,2)
        ok=False
        for s_ in (1,.85,.7,.55,.42,.3):
            Q=P*med*s_; w,h=(np.ceil(Q.max((0,1))*R).astype(int)+4); T=Q+2/R; tid=np.zeros((h,w),bool); K=max(h,w); t,_=Rz.raster(np.concatenate([T*R/K]),K); mk=binary_dilation(t>=0,iterations=1)[K-h:,:w]
            cnt=fftconvolve(occ.astype(np.float32),mk[::-1,::-1].astype(np.float32),mode='valid'); g=np.argwhere(cnt<.4)
            if len(g): j,i=g[0]; occ[j:j+h,i:i+w]|=binary_dilation(np.pad(mk,2),iterations=2)[2:-2,2:-2]; uv[C]=T+np.array([i,R-(j+h)])/R; ok=True; sc=min(sc,s_); break
        if not ok: print('NO ROOM',len(C))
    ov,_=overlap(uv[I]); A=stat(uv); print('  charts',len(ch),'min scale',sc,'-> flips',(A[I]<0).sum(),'overlap texels',ov.sum()//2,'min density',np.sqrt(np.abs(A[I])/W[I]).min()/med)
z['uv']=uv.astype(z['uv'].dtype); np.savez(p,**z)
