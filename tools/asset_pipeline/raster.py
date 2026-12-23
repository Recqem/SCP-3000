import numpy as np
from numba import njit,prange
from scipy import ndimage
@njit(cache=True)
def _r(uv,S,tid,bc):
    for t in range(uv.shape[0]):
        x=uv[t,:,0]*S-.5; y=(1-uv[t,:,1])*S-.5
        d=(y[1]-y[2])*(x[0]-x[2])+(x[2]-x[1])*(y[0]-y[2])
        if abs(d)<1e-12: continue
        for j in range(max(0,int(np.floor(y.min()))),min(S,int(np.ceil(y.max()))+1)):
            for i in range(max(0,int(np.floor(x.min()))),min(S,int(np.ceil(x.max()))+1)):
                a=((y[1]-y[2])*(i-x[2])+(x[2]-x[1])*(j-y[2]))/d; b=((y[2]-y[0])*(i-x[2])+(x[0]-x[2])*(j-y[2]))/d; c=1-a-b
                m=min(a,min(b,c))
                if m>=-1e-6 or (tid[j,i]<0 and m>-.5/np.sqrt(abs(d))): tid[j,i]=t; bc[j,i,0]=a;bc[j,i,1]=b;bc[j,i,2]=c
def raster(uv,S):
    tid=np.full((S,S),-1,np.int32); bc=np.zeros((S,S,3),np.float32); _r(np.asarray(uv,np.float64),S,tid,bc); return tid,bc
def tangents(v,f,uv):
    """MikkTSpace tangents from Blender so the baked normal map matches glTF/Godot"""
    import bl
    o=bl.obj(v,f,'t',uv); m=o.data; m.calc_tangents(); n=len(m.loops); T=np.empty(n*3,np.float32); m.loops.foreach_get('tangent',T); s=np.empty(n,np.float32); m.loops.foreach_get('bitangent_sign',s); N=np.empty(n*3,np.float32); m.loops.foreach_get('normal',N)
    return N.reshape(-1,3,3),T.reshape(-1,3,3),s.reshape(-1,3)
def lerp3(A,tid,bc,mask): t=tid[mask]; return (A[t]*bc[mask][:,:,None]).sum(1)
def dilate(img,mask):
    i=ndimage.distance_transform_edt(~mask,return_distances=False,return_indices=True); return img[tuple(i)]
def to_tangent(n,N,T,s):
    B=np.cross(N,T)*s[:,None]; r=np.stack([(n*T).sum(1),(n*B).sum(1),(n*N).sum(1)],1); r[:,2]=np.maximum(r[:,2],.12); return r/np.linalg.norm(r,axis=1,keepdims=True)
def save(path,img,q=94):
    from PIL import Image
    a=np.clip(img*255+.5,0,255).astype(np.uint8); Image.fromarray(a if a.ndim==3 else a,mode=None).save(path,quality=q,subsampling=0) if path.endswith('jpg') else Image.fromarray(a).save(path,optimize=False,compress_level=6)
