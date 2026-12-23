"""Signed-distance sculpting kernel (numba). Each primitive is one row, tagged with the bone that owns it."""
import numpy as np
from numba import njit, prange
from skimage import measure
N=28
CONE,ELL,CYL,BOX,TRI=0,1,2,3,4
def row(t,op,k,bone):
    r=np.zeros(N); r[0]=t; r[1]=op; r[2]=k; r[3]=bone; return r
class Scene:
    def __init__(s): s.rows=[]; s.bones=[]
    def b(s,n):
        if n not in s.bones: s.bones.append(n)
        return s.bones.index(n)
    def cone(s,a,b,ra,rb,bone='x',k=.012,op=0):
        r=row(CONE,op,k,s.b(bone)); a=np.asarray(a,float); b=np.asarray(b,float)
        if np.linalg.norm(b-a)<1e-5: b=a+np.array([0,0,1e-4])
        r[4:7]=a; r[7:10]=b; r[10]=ra; r[11]=rb; s.rows.append(r)
    def chain(s,pts,rad,bone='x',k=.012,op=0):
        n=len(pts)-1
        for i in range(n): s.cone(pts[i],pts[i+1],rad[i],rad[i+1],bone if isinstance(bone,str) else bone[i],k,3 if (op==0 and i<n-1) else op)
    def ell(s,c,rad,R=None,bone='x',k=.012,op=0):
        r=row(ELL,op,k,s.b(bone)); r[4:7]=c; r[7:10]=rad; r[12:21]=(np.eye(3) if R is None else np.asarray(R)).T.ravel(); s.rows.append(r)
    def cyl(s,c,rad,h,R=None,round=.002,bone='x',k=.002,op=0):   # axis = local Z, h = half height
        r=row(CYL,op,k,s.b(bone)); r[4:7]=c; r[7:10]=[rad,h,round]; r[12:21]=(np.eye(3) if R is None else np.asarray(R)).T.ravel(); s.rows.append(r)
    def box(s,c,half,R=None,round=.002,bone='x',k=.002,op=0):
        r=row(BOX,op,k,s.b(bone)); r[4:7]=c; r[7:10]=half; r[10]=round; r[12:21]=(np.eye(3) if R is None else np.asarray(R)).T.ravel(); s.rows.append(r)
    def tri(s,a,b,c,th,bone='x',k=.006,op=0):
        r=row(TRI,op,k,s.b(bone)); r[4:7]=a; r[7:10]=b; r[12:15]=c; r[10]=th; s.rows.append(r)
    def arr(s): return np.array(s.rows)
    def proj(s,pts,depth):
        """drop points onto the current surface, then sink them by depth"""
        P=s.arr(); X=np.array(pts,float)
        for _ in range(12):
            d=field(P,X)[:,None]; X=X-grad(lambda q:field(P,q),X)*(d+depth)*.8
        return X

@njit(fastmath=True,cache=True)
def prim(r,x,y,z):
    t=int(r[0])
    if t==0:
        bx=r[7]-r[4];by=r[8]-r[5];bz=r[9]-r[6]; px=x-r[4];py=y-r[5];pz=z-r[6]
        l2=bx*bx+by*by+bz*bz; rr=r[10]-r[11]; a2=l2-rr*rr
        if a2<=1e-12: 
            return np.sqrt(px*px+py*py+pz*pz)-max(r[10],r[11])
        il2=1/l2; yy=px*bx+py*by+pz*bz; zz=yy-l2
        cx=px*l2-bx*yy;cy=py*l2-by*yy;cz=pz*l2-bz*yy
        x2=cx*cx+cy*cy+cz*cz; y2=yy*yy*l2; z2=zz*zz*l2
        k=np.sign(rr)*rr*rr*x2
        if np.sign(zz)*a2*z2>k: return np.sqrt(x2+z2)*il2-r[11]
        if np.sign(yy)*a2*y2<k: return np.sqrt(x2+y2)*il2-r[10]
        return (np.sqrt(x2*a2*il2)+yy*rr)*il2-r[10]
    if t==4:
        ax,ay,az=r[4],r[5],r[6]; bx,by,bz=r[7],r[8],r[9]; cx,cy,cz=r[12],r[13],r[14]
        def_=0.
        e0=(bx-ax,by-ay,bz-az); e1=(cx-bx,cy-by,cz-bz); e2=(ax-cx,ay-cy,az-cz)
        q0=(x-ax,y-ay,z-az); q1=(x-bx,y-by,z-bz); q2=(x-cx,y-cy,z-cz)
        nx=e0[1]*-e2[2]+e0[2]*e2[1]; ny=-e0[2]*e2[0]+e0[0]*e2[2]; nz=-e0[0]*e2[1]+e0[1]*e2[0]
        ins=True; best=1e9
        for e,q in ((e0,q0),(e1,q1),(e2,q2)):
            mx=e[1]*nz-e[2]*ny; my=e[2]*nx-e[0]*nz; mz=e[0]*ny-e[1]*nx
            if mx*q[0]+my*q[1]+mz*q[2]>0: ins=False
            h=min(1.,max(0.,(q[0]*e[0]+q[1]*e[1]+q[2]*e[2])/(e[0]**2+e[1]**2+e[2]**2)))
            d=(q[0]-h*e[0])**2+(q[1]-h*e[1])**2+(q[2]-h*e[2])**2
            if d<best: best=d
        if ins: best=(nx*q0[0]+ny*q0[1]+nz*q0[2])**2/(nx*nx+ny*ny+nz*nz)
        return np.sqrt(best)-r[10]
    px=x-r[4];py=y-r[5];pz=z-r[6]
    lx=r[12]*px+r[13]*py+r[14]*pz; ly=r[15]*px+r[16]*py+r[17]*pz; lz=r[18]*px+r[19]*py+r[20]*pz
    if t==1:
        a=lx/r[7];b=ly/r[8];c=lz/r[9]; k0=np.sqrt(a*a+b*b+c*c)
        if k0<1e-6: return -min(r[7],min(r[8],r[9]))
        a/=r[7];b/=r[8];c/=r[9]; return k0*(k0-1)/np.sqrt(a*a+b*b+c*c)
    if t==2:
        dx=np.sqrt(lx*lx+ly*ly)-r[7]+r[9]; dy=abs(lz)-r[8]+r[9]
        return min(max(dx,dy),0.)+np.sqrt(max(dx,0.)**2+max(dy,0.)**2)-r[9]
    dx=abs(lx)-r[7]+r[10];dy=abs(ly)-r[8]+r[10];dz=abs(lz)-r[9]+r[10]
    return min(max(dx,max(dy,dz)),0.)+np.sqrt(max(dx,0.)**2+max(dy,0.)**2+max(dz,0.)**2)-r[10]

@njit(fastmath=True,cache=True)
def field1(P,x,y,z):
    d=1e3; g=1e3
    for i in range(P.shape[0]):
        q=prim(P[i],x,y,z); k=P[i,2]; op=P[i,1]
        if op==3: g=min(g,q); continue      # chain member: hard union first, blended once at the end
        if g<1e3: q=min(q,g); g=1e3
        if op==0:
            h=max(k-abs(d-q),0.)/k; d=min(d,q)-h*h*k*.25
        elif op==1:
            q=-q; h=max(k-abs(d-q),0.)/k; d=max(d,q)+h*h*k*.25
        else:
            h=max(k-abs(d-q),0.)/k; d=max(d,q)+h*h*k*.25
    return d
@njit(fastmath=True,cache=True)
def hsh(i,j,k,s):
    n=(i*73856093)^(j*19349663)^(k*83492791)^(s*2654435)
    n=(n^(n>>13))*1274126177; n=n^(n>>16)
    return (n&0xffffff)/16777215.
@njit(fastmath=True,cache=True)
def vn(x,y,z,s):
    i=int(np.floor(x));j=int(np.floor(y));k=int(np.floor(z)); u=x-i;v=y-j;w=z-k
    u=u*u*u*(u*(u*6-15)+10);v=v*v*v*(v*(v*6-15)+10);w=w*w*w*(w*(w*6-15)+10)
    a=0.
    for di in (0,1):
        for dj in (0,1):
            for dk in (0,1):
                a+=hsh(i+di,j+dj,k+dk,s)*(u if di else 1-u)*(v if dj else 1-v)*(w if dk else 1-w)
    return a*2-1
@njit(fastmath=True,cache=True)
def fb(x,y,z,s,o):
    a=0.;g=.5
    for i in range(o): 
        a+=g*vn(x,y,z,s+i*17); g*=.5; x=x*2.03+3.1;y=y*2.03+1.7;z=z*2.03+5.3
    return a
@njit(fastmath=True,cache=True)
def wor(x,y,z,s):
    i=int(np.floor(x));j=int(np.floor(y));k=int(np.floor(z)); a=9.;b=9.;c=0.
    for di in (-1,0,1):
        for dj in (-1,0,1):
            for dk in (-1,0,1):
                I=i+di;J=j+dj;K=k+dk
                d=(I+hsh(I,J,K,s)-x)**2+(J+hsh(I,J,K,s+1)-y)**2+(K+hsh(I,J,K,s+2)-z)**2
                if d<a: b=a;a=d;c=hsh(I,J,K,s+3)
                elif d<b: b=d
    return np.sqrt(a),np.sqrt(b),c
@njit(parallel=True,fastmath=True,cache=True)
def _field_all(P,X):
    o=np.empty(X.shape[0],np.float32)
    for i in prange(X.shape[0]): o[i]=field1(P,X[i,0],X[i,1],X[i,2])
    return o
@njit(parallel=True,fastmath=True,cache=True)
def _field_cells(P,X,order,start,cen,h,grp,ng):
    o=np.empty(X.shape[0],np.float32); km=P[:,2].max()
    for c in prange(len(start)-1):
        n=P.shape[0]; q=np.empty(n); m=1e9
        for i in range(n):
            q[i]=prim(P[i],cen[c,0],cen[c,1],cen[c,2])
            if P[i,1]!=1 and q[i]<m: m=q[i]
        keep=np.zeros(ng,np.bool_)
        for i in range(n):
            if P[i,1]==1: k=-q[i]+1.4*h>m-1.4*h-.03-P[i,2]
            elif P[i,1]==2: k=True
            else: k=q[i]-1.4*h<m+1.4*h+km
            if k: keep[grp[i]]=True
        cnt=0
        for i in range(n): cnt+=keep[grp[i]]
        Q=np.empty((cnt,P.shape[1])); j=0
        for i in range(n):
            if keep[grp[i]]: Q[j]=P[i]; j+=1
        for a in range(start[c],start[c+1]):
            b=order[a]; o[b]=field1(Q,X[b,0],X[b,1],X[b,2])
    return o
def field(P,X,cell=.035):
    X=np.asarray(X,float)
    if len(X)<4000 or len(P)<12: return _field_all(P,X)
    I=np.floor(X/cell).astype(np.int64); lo=I.min(0); I-=lo; d=I.max(0)+1; key=(I[:,0]*d[1]+I[:,1])*d[2]+I[:,2]; order=np.argsort(key,kind='stable'); ks=key[order]; st=np.r_[0,np.flatnonzero(np.diff(ks))+1,len(ks)]
    if len(st)*6>len(X): return _field_all(P,X)
    u=ks[st[:-1]]; cen=(np.stack([u//d[2]//d[1],u//d[2]%d[1],u%d[2]],1)+lo+.5)*cell
    g=np.zeros(len(P),np.int64); c=0
    for i in range(len(P)): g[i]=c; c+=P[i,1]!=3            # a chain is kept or dropped as a whole
    return _field_cells(P,X,order,st,cen,cell*.8661,g,c)
@njit(parallel=True,fastmath=True,cache=True)
def prims(P,X,nb):
    """min distance to each bone's primitives"""
    o=np.full((X.shape[0],nb),9.,np.float32)
    for i in prange(X.shape[0]):
        for j in range(P.shape[0]):
            if P[j,1]!=0 and P[j,1]!=3: continue
            b=int(P[j,3]); q=prim(P[j],X[i,0],X[i,1],X[i,2])
            if q<o[i,b]: o[i,b]=q
    return o
@njit(parallel=True,fastmath=True,cache=True)
def nfbm(X,f,s,o):
    r=np.empty(X.shape[0],np.float32)
    for i in prange(X.shape[0]): r[i]=fb(X[i,0]*f,X[i,1]*f,X[i,2]*f,s,o)
    return r
@njit(parallel=True,fastmath=True,cache=True)
def nwor(X,f,s):
    r=np.empty((X.shape[0],3),np.float32)
    for i in prange(X.shape[0]): r[i,0],r[i,1],r[i,2]=wor(X[i,0]*f,X[i,1]*f,X[i,2]*f,s)
    return r
def smooth(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def grad(F,X,e=.0008):
    T=np.array([[1,-1,-1],[-1,-1,1],[-1,1,-1],[1,1,1]],float); g=0
    for t in T: g=g+t[None]*F(X+t*e)[:,None]
    return g/(np.linalg.norm(g,axis=1,keepdims=True)+1e-9)
def mesh(F,lo,hi,vox,band=None):
    """sparse evaluation + marching cubes"""
    lo=np.array(lo,float);hi=np.array(hi,float); B=8
    n=(np.ceil((hi-lo)/vox/B).astype(int))*B+1
    cn=(n-1)//B
    ax=[lo[i]+(np.arange(cn[i])+.5)*B*vox for i in range(3)]
    C=np.stack(np.meshgrid(*ax,indexing='ij'),-1).reshape(-1,3)
    d=F(C).reshape(cn); R=band or B*vox*1.35
    V=np.empty(n,np.float32)
    full=np.pad(d,((0,1),)*3,mode='edge'); V[:]=np.repeat(np.repeat(np.repeat(full,B,0),B,1),B,2)[:n[0],:n[1],:n[2]]
    V=np.where(np.abs(V)<1e-4,1e-4,V)
    act=np.argwhere(np.abs(d)<R); g=np.stack(np.meshgrid(*[np.arange(B+1)]*3,indexing='ij'),-1).reshape(-1,3)
    for c in range(0,len(act),4000):
        I=(act[c:c+4000,None,:]*B+g[None]).reshape(-1,3)
        V[I[:,0],I[:,1],I[:,2]]=F(lo+I*vox)
    v,f,_,_=measure.marching_cubes(V,0.); return v*vox+lo,f.copy()
