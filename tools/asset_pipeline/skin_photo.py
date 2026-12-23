"""Seamless skin detail tile quilted from a photograph of a real hellbender. usage: PHOTO OUT.npy
Photo: Cryptobranchus alleganiensis, (c) Evan M. Raskin, iNaturalist photo 561673772, CC BY 4.0."""
import sys,numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
im=np.asarray(Image.open(sys.argv[1]).convert('RGB').resize((2800,2100),Image.LANCZOS)).astype(np.float32)/255
X=lambda x:int((.12+.73*x/1500)*2800); Y=lambda y:int((.27+.49*y/755)*2100)
R=[(X(190),X(840),Y(300),Y(500)),(X(880),X(1270),Y(330),Y(520)),(X(300),X(1130),Y(550),Y(660))]
P=[]
for a,b,c,d in R:
    q=im[c:d,a:b]; g=np.stack([gaussian_filter(q[...,i],70,mode='nearest') for i in range(3)],-1); r=np.log(np.clip(q,.02,1)/g); r=np.where(r>0,np.tanh(r/.45)*.45,r); P.append(r)      # lighting removed, wet glints compressed
B,O,N=96,28,12; st=B-O; T=N*st; out=np.zeros((T,T,3),np.float32); fil=np.zeros((T,T),bool); rg=np.random.default_rng(5)
def cut(e):
    c=e.copy()
    for i in range(1,len(c)): p=np.pad(c[i-1],1,constant_values=9e9); c[i]+=np.minimum(np.minimum(p[:-2],p[1:-1]),p[2:])
    k=int(c[-1].argmin()); m=np.zeros(e.shape,np.float32)
    for i in range(len(c)-1,-1,-1):
        m[i,k:]=1
        if i: lo=max(k-1,0); k=lo+int(c[i-1,lo:k+2].argmin())
    return m
for j in range(N):
    for i in range(N):
        yy=(np.arange(B)+j*st)%T; xx=(np.arange(B)+i*st)%T; ix=np.ix_(yy,xx); cur=out[ix]; f=fil[ix]; best=None
        for _ in range(500):
            p=P[rg.integers(len(P)) if _%3 else 0]; y=rg.integers(p.shape[0]-B+1); x=rg.integers(p.shape[1]-B+1); q=p[y:y+B,x:x+B]; e=(((q-cur)**2).sum(-1)*f).sum()
            if best is None or e<best[0]: best=(e,q)
        q=best[1]; d=((q-cur)**2).sum(-1)*f; m=np.ones((B,B),np.float32)
        if f[O+4:B-O-4,:O].any(): m[:,:O]*=cut(d[:,:O])
        if f[O+4:B-O-4,-O:].any(): m[:,-O:]*=cut(d[:,-O:][:,::-1])[:,::-1]
        if f[:O,O+4:B-O-4].any(): m[:O]*=cut(d[:O].T).T
        if f[-O:,O+4:B-O-4].any(): m[-O:]*=cut(d[-O:].T[:,::-1])[:,::-1].T
        m=gaussian_filter(m,1.2)*1.; m=np.where(f,m,1)[...,None]; out[ix]=cur*(1-m)+q*m; fil[ix]=True
out-=out.mean((0,1)); np.save(sys.argv[2],out); print(out.shape,out.std((0,1)))
Image.fromarray((np.clip(np.exp(np.tile(out,(1,2,1)))*np.array([.5,.44,.36]),0,1)*255).astype(np.uint8)).save(sys.argv[2]+'.png')
