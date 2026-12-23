"""Hard-surface kit: numpy geometry with real chamfers, world-scale UVs, ray-cast AO in vertex colours, GLB writer with shared external textures."""
import numpy as np,json,struct,os
from creature import rx,ry,rz
V=lambda *a:np.array(a,float); I3=np.eye(3)
Q=0                                    # current LOD while building
def seg(n): return max((n,int(n*.6),int(n*.34))[Q],(8,6,5)[Q])
MATS=['paint','steel','rust','wood','rock','rubber','decal','glass']
# metres covered by one texture repeat
TILE=dict(paint=1.2,steel=.8,rust=1.,wood=1.,rock=2.4,rubber=.5,decal=1,glass=.5)
class Geo:
    """triangle soup with per-corner uv; colour = tint"""
    def __init__(s): s.v=[];s.uv=[];s.m=[];s.c=[];s.sm=[]
    def add(s,tris,mat,col=(1,1,1),uv=None,smooth=40):
        tris=np.asarray(tris,float).reshape(-1,3,3); n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]); ok=np.linalg.norm(n,axis=1)>1e-10
        if uv is None: uv=boxuv(tris,TILE[mat],s)
        s.v.append(tris[ok]); s.uv.append(np.asarray(uv,float).reshape(-1,3,2)[ok]); k=ok.sum(); s.m+=[MATS.index(mat)]*k; s.c.append(np.tile(np.asarray(col,float),(k,1))); s.sm+=[smooth]*k; return s
    def merge(s,g,R=I3,t=(0,0,0)):
        if g.v:
            s.v+=[a@np.asarray(R).T+np.asarray(t,float) for a in g.v]; s.uv+=g.uv; s.m+=g.m; s.c+=g.c; s.sm+=g.sm
        return s
    def tris(s): return np.vstack(s.v) if s.v else np.zeros((0,3,3))
_off=[0.]
def boxuv(T,tile,s=None,grain=None):
    n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); a=np.abs(n).argmax(1); o=(len(s.m)*.137+_off[0])%1 if s is not None else 0; uv=np.empty((len(T),3,2))
    for k,(i,j) in enumerate(((1,2),(0,2),(0,1))):
        m=a==k; p=T[m]; 
        if grain is not None:           # texture V runs along the grain axis
            j=grain; i=[q for q in range(3) if q not in(k,j)][0] if k!=grain else (grain+1)%3
            if k==grain: i,j=(grain+1)%3,(grain+2)%3
        uv[m]=np.stack([p[...,i],p[...,j]],-1)/tile+o
    return uv
def quads(P,closed_u=False,closed_v=False,flip=False):
    """grid of points [n,m,3] -> tris"""
    n,m=P.shape[:2]; A=[]
    i=np.arange(n if closed_v else n-1); j=np.arange(m if closed_u else m-1); I,J=[q.ravel() for q in np.meshgrid(i,j,indexing='ij')]; I2=(I+1)%n;J2=(J+1)%m
    a,b,c,d=P[I,J],P[I,J2],P[I2,J2],P[I2,J]; T=np.stack([np.stack([a,b,c],1),np.stack([a,c,d],1)],1).reshape(-1,3,P.shape[2]); return T[:,::-1] if flip else T
def orient(T,cen=None):
    """make a convex-ish solid face outward"""
    c=T.reshape(-1,3).mean(0) if cen is None else cen; n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); f=((T.mean(1)-c)*n).sum(1)<0; T=T.copy(); T[f]=T[f][:,::-1]; return T
def box(g,c,size,mat='paint',col=(1,1,1),R=I3,ch=.004,grain=None):
    """chamfered box, size = full extents"""
    h=np.asarray(size,float)/2; ch=0 if Q==2 else min(ch,h.min()*.45); T=[]
    if ch==0:
        S=np.array([[x,y,z] for x in(-1,1) for y in(-1,1) for z in(-1,1)])*h; F=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
        for a,b,c_,d in F: T+=[[S[a],S[b],S[c_]],[S[a],S[c_],S[d]]]
    else:
        from itertools import product
        P={}
        for s in product((-1,1),repeat=3):
            for k in range(3): p=np.array(s)*(h-ch); p[k]=s[k]*h[k]; P[s,k]=p
        for k in range(3):
            i,j=[q for q in range(3) if q!=k]
            for a in(-1,1):
                def cs(x,y): s=[0]*3; s[k]=a;s[i]=x;s[j]=y; return P[tuple(s),k]
                q=[cs(-1,-1),cs(1,-1),cs(1,1),cs(-1,1)]; T+=[[q[0],q[1],q[2]],[q[0],q[2],q[3]]]
            for x in(-1,1):            # edges parallel to k
                for y in(-1,1):
                    def e(z,f): s=[0]*3; s[k]=z;s[i]=x;s[j]=y; return P[tuple(s),f]
                    q=[e(-1,i),e(1,i),e(1,j),e(-1,j)]; T+=[[q[0],q[1],q[2]],[q[0],q[2],q[3]]]
        for s in product((-1,1),repeat=3): T.append([P[s,0],P[s,1],P[s,2]])
    T=orient(np.array(T),V(0,0,0)); uv=boxuv(T+np.asarray(c)@R*1.0,TILE[mat],g,grain); g.add(T@np.asarray(R).T+np.asarray(c,float),mat,col,uv,30)
def frame_z(d):
    d=np.asarray(d,float); d=d/np.linalg.norm(d); u=V(0,0,1) if abs(d[2])<.95 else V(1,0,0); x=np.cross(u,d); x/=np.linalg.norm(x); return np.stack([x,np.cross(d,x),d],1)
AX=dict(x=frame_z([1,0,0]),y=frame_z([0,1,0]),z=I3)
def lathe(g,prof,c=(0,0,0),ax='z',mat='steel',col=(1,1,1),n=20,smooth=40,sq=None):
    """revolve [(r,h),...] around an axis; open ends are fine when r=0"""
    n=seg(n) if sq is None else sq; R=AX[ax] if isinstance(ax,str) else frame_z(ax); a=np.arange(n+1)*2*np.pi/n+(np.pi/n if sq else 0); pr=np.array(prof,float); P=np.stack([pr[:,None,0]*np.cos(a),pr[:,None,0]*np.sin(a),np.repeat(pr[:,1:],n+1,1)],-1)
    l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pr,axis=0),axis=1))]; rm=max(pr[:,0].max(),1e-3); U=np.stack([np.tile(a*rm,(len(pr),1)),np.repeat(l[:,None],n+1,1)],-1)/TILE[mat]; rep=np.round(max(U[0,-1,0],1)); U[...,0]*=rep/max(U[0,-1,0],1e-6)
    T=quads(P); uT=quads(U); area=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); 
    # outward test by signed volume
    if (T[:,0]*np.cross(T[:,1],T[:,2])).sum()<0: T=T[:,::-1]; uT=uT[:,::-1]
    g.add(T@R.T+np.asarray(c,float),mat,col,uT,smooth)
def cyl(g,a,b,r,mat='steel',col=(1,1,1),n=14,ch=.003,r2=None,sq=None):
    a,b=np.asarray(a,float),np.asarray(b,float); L=np.linalg.norm(b-a); r2=r if r2 is None else r2; ch=min(ch,r*.4,L*.3) if Q<2 else 0; pr=[(0,0),(r-ch,0),(r,ch),(r2,L-ch),(r2-ch,L),(0,L)] if ch else [(0,0),(r,0),(r2,L),(0,L)]
    lathe(g,pr,a,b-a,mat,col,n,30,sq)
def tube(g,pts,r,mat='steel',col=(1,1,1),n=10,caps=True,closed=False,flat=1.,step=1):
    pts=np.asarray(pts,float); pts=pts[::1 if Q==0 or closed else min(step*Q,max(1,(len(pts)-1)//3))] if step and len(pts)>6 else pts; n=seg(n); m=len(pts); T=np.array([pts[(i+1)%m if closed else min(i+1,m-1)]-pts[(i-1)%m if closed else max(i-1,0)] for i in range(m)]); T/=np.linalg.norm(T,axis=1,keepdims=True)+1e-12
    x=frame_z(T[0])[:,0]; a=np.arange(n+1)*2*np.pi/n; P=[]; rr=np.broadcast_to(r,(len(pts),)) if np.ndim(r)==0 else np.interp(np.linspace(0,1,m),np.linspace(0,1,len(r)),r)
    for i in range(m): x=x-T[i]*(x@T[i]); x/=np.linalg.norm(x); y=np.cross(T[i],x); P.append(pts[i]+(np.cos(a)[:,None]*x+np.sin(a)[:,None]*y*flat)*rr[i])
    if closed: P.append(P[0])
    P=np.array(P); l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.vstack([pts,pts[:1]]) if closed else pts,axis=0),axis=1))]; U=np.stack([np.tile(np.arange(n+1)/n*max(1,np.round(2*np.pi*rr.max()/TILE[mat])),(len(P),1)),np.repeat(l[:,None],n+1,1)/TILE[mat]],-1)
    g.add(quads(P),mat,col,quads(U),50)
    if caps and not closed:
        for k,s in((0,1),(-1,0)): c=pts[k]; q=P[k]; t=np.stack([np.tile(c,(n,1)),q[:-1],q[1:]],1); g.add(t[:,::-1] if s else t,mat,col)
def extrude(g,poly,L,c=(0,0,0),R=I3,mat='steel',col=(1,1,1),caps=True,smooth=25,grain=None,n=1):
    """2D polygon (CCW, local XY) extruded along local Z by L, centred"""
    from mathutils.geometry import tessellate_polygon
    from mathutils import Vector
    p=np.array(poly,float); area=.5*np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]); p=p[::-1] if area<0 else p; z=np.linspace(-L/2,L/2,n+1); P=np.array([np.c_[p,np.full(len(p),h)] for h in z]); T=quads(P,closed_u=True); l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.vstack([p,p[:1]]),axis=0),axis=1))]; pu=np.array([np.c_[l,np.full(len(l),h)] for h in z])/TILE[mat]
    uT=quads(pu); nn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); inv=(nn*(T.mean(1)*[1,1,0])).sum()<0; T,uT=(T[:,::-1],uT[:,::-1]) if inv else (T,uT); g.add(T@np.asarray(R).T+np.asarray(c,float),mat,col,uT,smooth)
    if caps:
        ix=[t for t in tessellate_polygon([[Vector((*q,0)) for q in p]])]; ix=np.array(ix); t=p[ix]; s=(t[:,1,0]-t[:,0,0])*(t[:,2,1]-t[:,0,1])-(t[:,1,1]-t[:,0,1])*(t[:,2,0]-t[:,0,0]); ix[s<0]=ix[s<0][:,::-1]
        g.add(P[-1][ix]@np.asarray(R).T+np.asarray(c,float),mat,col); g.add(P[0][ix][:,::-1]@np.asarray(R).T+np.asarray(c,float),mat,col)
def bolt(g,p,d,r=.009,h=.007,mat='rust',col=(1,1,1)):
    if Q>0: return
    p=np.asarray(p,float); d=np.asarray(d,float)/np.linalg.norm(d); cyl(g,p,p+d*h*.35,r*1.35,mat,col,8,.0008); cyl(g,p+d*h*.35,p+d*h,r,mat,col,6,.0012,sq=6)
def bolts(g,ps,d,**k): 
    for p in ps: bolt(g,p,d,**k)
def ring(g,c,ax,R,r,mat='steel',col=(1,1,1),n=24,n2=8):
    F=AX[ax] if isinstance(ax,str) else frame_z(ax); a=np.arange(seg(n))*2*np.pi/seg(n); tube(g,np.asarray(c)+np.stack([np.cos(a),np.sin(a),0*a],1)@F.T*R,r,mat,col,n2,closed=True,step=0)
def plate(g,c,w,h,cell,R=I3,flip=False):
    """decal quad from the 2048 atlas; cell = (x0,y0,x1,y1) in 0..1, y down"""
    P=V([-w/2,-h/2,0],[w/2,-h/2,0],[w/2,h/2,0],[-w/2,h/2,0]).reshape(4,3)@np.asarray(R).T+np.asarray(c); x0,y0,x1,y1=cell; U=V([x0,y1],[x1,y1],[x1,y0],[x0,y0]).reshape(4,2); g.add([P[[0,1,2]],P[[0,2,3]]],'decal',(1,1,1),[U[[0,1,2]],U[[0,2,3]]])
FACE=dict(front=np.stack([V(-1,0,0),V(0,0,1),V(0,1,0)],1),back=np.stack([V(1,0,0),V(0,0,1),V(0,-1,0)],1),right=np.stack([V(0,1,0),V(0,0,1),V(1,0,0)],1),left=np.stack([V(0,-1,0),V(0,0,1),V(-1,0,0)],1),top=np.stack([V(1,0,0),V(0,1,0),V(0,0,1)],1))
def helix(p0,p1,R,turns,n): t=np.linspace(0,1,n); F=frame_z(np.asarray(p1)-p0); return np.asarray(p0)+t[:,None]*(np.asarray(p1)-p0)+np.stack([np.cos(t*2*np.pi*turns),np.sin(t*2*np.pi*turns),0*t],1)@F.T*R
def sag(a,b,d,n=16): t=np.linspace(0,1,n); return np.asarray(a)*(1-t)[:,None]+np.asarray(b)*t[:,None]-np.stack([0*t,0*t,4*d*t*(1-t)],1)
# ------------------------------------------------------------------ finishing
def finish(g,occ,dirt=.35,seed=0,ao=True):
    """angle-weighted smooth normals, welded index buffer, AO + grime into vertex colour"""
    T=g.tris(); fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); A=np.linalg.norm(fn,axis=1); fu=fn/A[:,None]; P=T.reshape(-1,3); key=np.unique(np.round(P,4),axis=0,return_inverse=True)[1].ravel(); o=np.argsort(key,kind='stable'); st=np.r_[0,np.flatnonzero(np.diff(key[o]))+1,len(o)]; N=np.repeat(fu,3,0).copy(); lim=np.cos(np.radians(np.repeat(g.sm,3)))
    for a,b in zip(st[:-1],st[1:]):
        k=o[a:b]
        if len(k)>1 and len(k)<200:
            f=k//3; D=fu[f]@fu[f].T; n=((D>=lim[k][:,None]-1e-6)*A[f][None])@fu[f]; N[k]=n/(np.linalg.norm(n,axis=1,keepdims=True)+1e-12)
    uv=np.vstack(g.uv).reshape(-1,2); col=np.repeat(np.vstack(g.c),3,0); col=col/np.maximum(col.max(1,keepdims=True),1); m=np.array(g.m)
    if ao and occ is not None:
        from mathutils import Vector
        k2=np.unique(np.round(np.c_[P,N*.5],3),axis=0,return_index=True,return_inverse=True); ui,inv=k2[1],k2[2].ravel(); rn=np.random.default_rng(seed); nr=26; i=np.arange(nr)+.5; ph=np.pi*(1+5**.5)*i; z=1-i/nr; L=np.stack([np.sqrt(1-z*z)*np.cos(ph),np.sqrt(1-z*z)*np.sin(ph),z],1); a=np.zeros(len(ui)); w=L[:,2].sum()
        for j,q in enumerate(ui):
            F=frame_z(N[q]); p=Vector(P[q]+N[q]*.004); s=0
            for l,d in zip(L,L@F.T):
                h=occ.ray_cast(p,Vector(d),.45); s+=l[2]*(1 if h[0] is None else min(1,(h[3]/.45))**.8)
            a[j]=s/w
        a=np.clip(a,0,1)**1.15; col=col*(.34+.66*a[inv])[:,None]
    return P,N,uv,col,np.repeat(m,3)
def bvh(gs):
    from mathutils.bvhtree import BVHTree
    T=[g.tris()@R.T+t for g,R,t in gs if len(g.m)]; T=np.vstack(T); return BVHTree.FromPolygons(T.reshape(-1,3).tolist(),np.arange(len(T)*3).reshape(-1,3).tolist())
class Node:
    """scene node: build(q)->Geo, pivot position in parent space; children move with it"""
    def __init__(s,name,geo=None,pos=(0,0,0),R=I3,col=None,extra=None): s.name=name;s.geo=geo;s.pos=np.asarray(pos,float);s.R=np.asarray(R,float);s.ch=[];s.col=col or [];s.extra=extra
    def add(s,*n): s.ch+=n; return s
C2G=np.array([[1,0,0],[0,0,1],[0,-1,0]],float)          # Blender-style Z-up -> glTF Y-up (+Y forward -> -Z)
def quat(R):
    from mathutils import Matrix
    q=Matrix(R).to_quaternion(); return [q.x,q.y,q.z,q.w]
def write(path,root,texrel,lods=(0,1,2),matdef=None,ao=True,seed=0):
    """GLB; textures are external (shared) files referenced by relative URI"""
    global Q
    J=dict(asset=dict(version='2.0',generator='PRIMORDIUM kit'),scene=0,scenes=[dict(nodes=[0])],nodes=[],meshes=[],accessors=[],bufferViews=[],materials=[],textures=[],images=[],samplers=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)]); buf=bytearray(); mi={}
    def acc(a,ct,ty,tgt,mm=False):
        while len(buf)%4: buf.append(0)
        b=a.tobytes(); J['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(b),target=tgt)); buf.extend(b); d=dict(bufferView=len(J['bufferViews'])-1,componentType=ct,count=len(a),type=ty)
        if mm: d.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        if ct==5121: d['normalized']=True
        J['accessors'].append(d); return len(J['accessors'])-1
    def tex(f): J['images'].append(dict(uri=f'{texrel}/{f}',name=os.path.splitext(f)[0])); J['textures'].append(dict(sampler=0,source=len(J['images'])-1)); return dict(index=len(J['textures'])-1)
    def mat(k):
        if k in mi: return mi[k]
        n=MATS[k]; d=dict(name='M_Mine_'+n.capitalize(),pbrMetallicRoughness=dict(metallicFactor=1.,roughnessFactor=1.))
        if n=='glass': d.update(name='M_Mine_Glass',pbrMetallicRoughness=dict(baseColorFactor=[.55,.66,.62,.16],metallicFactor=0,roughnessFactor=.12),alphaMode='BLEND')
        else:
            o=tex(f'mine_{n}_orm.jpg'); d['pbrMetallicRoughness'].update(baseColorTexture=tex(f'mine_{n}_albedo.jpg'),metallicRoughnessTexture=o); d['occlusionTexture']=dict(index=o['index']); d['normalTexture']=tex(f'mine_{n}_normal.jpg')
            if n=='decal': d['doubleSided']=False
        J['materials'].append(d); mi[k]=len(J['materials'])-1; return mi[k]
    stats={}
    def collect(nd,q,R,t,L):
        global Q
        Q=q; g=Geo(); 
        if nd.geo: nd.geo(g)
        R2=R@nd.R; t2=R@nd.pos+t; L.append((nd,g,R2,t2)); [collect(c,q,R2,t2,L) for c in nd.ch]; return L
    built={q:collect(root,q,I3,np.zeros(3),[]) for q in lods}; pos={}
    def node(nd):
        global Q
        i=len(J['nodes']); J['nodes'].append(dict(name=nd.name,translation=(C2G@nd.pos).tolist(),rotation=quat(C2G@nd.R@C2G.T))); 
        if nd.extra: J['nodes'][i]['extras']=nd.extra
        ch=[]
        for q in lods:
            e=[x for x in built[q] if x[0] is nd][0]
            if not len(e[1].m): continue
            mv=lambda x:bool(x.extra and 'axis' in x.extra); occ=bvh([(b,R,t) for x,b,R,t in built[q] if (x is nd if mv(nd) else not mv(x) or x is nd)]) if ao else None   # moving parts never bake AO onto what they uncover
            # evaluate AO in world space, store local
            gw=Geo(); gw.merge(e[1],e[2],e[3]); P,N,uv,col,m=finish(gw,occ,seed=seed); P=(P-e[3])@e[2]; N=N@e[2]; pr=[]
            for k in np.unique(m):
                s=m==k; X=np.c_[P[s],N[s],uv[s],col[s]]; u,ix,inv=np.unique(np.round(X,5),axis=0,return_index=True,return_inverse=True); X=X[ix]
                uvv=X[:,6:8].copy(); 
                if MATS[k]!='decal': uvv-=np.floor(uvv.min(0))
                a=dict(POSITION=acc((X[:,:3]@C2G.T).astype('<f4'),5126,'VEC3',34962,True),NORMAL=acc((X[:,3:6]@C2G.T).astype('<f4'),5126,'VEC3',34962),TEXCOORD_0=acc((uvv*[1,1]).astype('<f4'),5126,'VEC2',34962),COLOR_0=acc(np.c_[np.clip(X[:,8:11]*255,0,255),np.full(len(X),255)].astype('u1'),5121,'VEC4',34962)); inv=inv.ravel().astype('<u4'); pr.append(dict(attributes=a,indices=acc(inv if len(X)>65535 else inv.astype('<u2'),5125 if len(X)>65535 else 5123,'SCALAR',34963),material=mat(k)))
            J['meshes'].append(dict(name=f'{nd.name}_LOD{q}',primitives=pr)); J['nodes'].append(dict(name=f'{nd.name}_LOD{q}',mesh=len(J['meshes'])-1)); ch.append(len(J['nodes'])-1); stats[q]=stats.get(q,0)+len(P)//3
        for j,(c,s,*r) in enumerate(nd.col):         # simplified collision: convex boxes, Godot suffix
            gg=Geo(); q0=Q; Q=2; box(gg,c,s,R=r[0] if r else I3); Q=q0; T=gg.tris().reshape(-1,3)@C2G.T; u,inv=np.unique(np.round(T,5),axis=0,return_inverse=True); J['meshes'].append(dict(name=f'{nd.name}_col{j}',primitives=[dict(attributes=dict(POSITION=acc(u.astype('<f4'),5126,'VEC3',34962,True)),indices=acc(inv.ravel().astype('<u2'),5123,'SCALAR',34963))])); J['nodes'].append(dict(name=f'{nd.name}_col{j}-convcolonly',mesh=len(J['meshes'])-1)); ch.append(len(J['nodes'])-1)
        ch+=[node(c) for c in nd.ch]
        if ch: J['nodes'][i]['children']=ch
        return i
    node(root); 
    for k in ('materials','textures','images'): 
        if not J[k]: J.pop(k)
    J['buffers']=[dict(byteLength=len(buf))]; js=json.dumps(J,ensure_ascii=False,separators=(',',':')).encode(); js+=b' '*(-len(js)%4); buf+=b'\0'*(-len(buf)%4); os.makedirs(os.path.dirname(path),exist_ok=True)
    open(path,'wb').write(b'glTF'+struct.pack('<II',2,28+len(js)+len(buf))+struct.pack('<I',len(js))+b'JSON'+js+struct.pack('<I',len(buf))+b'BIN\0'+bytes(buf)); return stats
