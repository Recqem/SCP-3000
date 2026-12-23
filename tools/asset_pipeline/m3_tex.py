"""Stage 3: analytic baking. Every texel is projected on the high-poly field; normals/AO/cavity come from it, micro relief from 3D noise."""
# skin colour needs CACHE/skin.npy from skin_photo.py; run uvfix.py first
import sys,time,numpy as np,creature as C,sdf,parts as P,raster as Rz,bl
from sdf import nfbm,nwor,smooth,field,grad
OUT,what,S=sys.argv[1],sys.argv[2],int(sys.argv[3]); t0=time.time(); bl.reset()
mix=lambda a,b,t:a*(1-t)+b*t
def cm(a,b,t): return np.asarray(a)*(1-t[:,None])+np.asarray(b)*t[:,None]
def srgb(*h): return np.array(h,float)/255
def ridge(X,f,s,o,k): return np.clip(1-np.abs(nfbm(X,f,s,o))*k,0,1)
def bump(h,X,n,e):
    T=np.array([[1,-1,-1],[-1,-1,1],[-1,1,-1],[1,1,1]],float); g=0
    for t in T: g=g+t[None]*h(X+t*e)[:,None]
    g=g/(4*e); g=g-(g*n).sum(1,keepdims=True)*n; r=n-g; return r/np.linalg.norm(r,axis=1,keepdims=True)
def ao(F,X,n,ds=(.004,.010,.022,.045,.08)):
    o=0;w=1.;tot=0
    for d in ds: q=np.clip(F(X+n*d)/d,0,1); o=o+w*q; tot+=w; w*=.8
    return np.clip(o/tot,0,1)
def out(name,mask,alb,nt,ro,aoc,me,alpha=None):
    full=lambda a:(lambda I:(I.__setitem__(mask,a),Rz.dilate(I,mask))[1])(np.zeros(mask.shape+((a.shape[1],) if a.ndim==2 else ()),np.float32))
    A=full(np.clip(alb,0,1).astype(np.float32)); N=full((nt*.5+.5).astype(np.float32)); 
    if alpha is not None: A=np.dstack([A,full(alpha.astype(np.float32))])
    np.savez(f'{OUT}/tex_{name}.npz',**{k:np.clip(v*255+.5,0,255).astype(np.uint8) for k,v in dict(albedo=A,normal=N,roughness=full(ro.astype(np.float32)),ao=full(aoc.astype(np.float32)),metallic=full(np.broadcast_to(me,ro.shape).astype(np.float32))).items()})
    print(name,round(time.time()-t0))
def setup(z,sel):
    f,uv=z['f'],z['uv']; N,T,s=Rz.tangents(z['v'],f,uv); tid,bc=Rz.raster(uv[sel],S); mask=tid>=0; idx=np.where(sel)[0]
    X=Rz.lerp3(z['v'][f[sel]].astype(float),tid,bc,mask); n=Rz.lerp3(N[sel].astype(float),tid,bc,mask); n/=np.linalg.norm(n,axis=1,keepdims=True); t=Rz.lerp3(T[sel].astype(float),tid,bc,mask); t/=np.linalg.norm(t,axis=1,keepdims=True)
    return X,n,t,s[sel][tid[mask]][:,0],mask,idx[tid[mask]],Rz.lerp3(uv[sel].astype(float),tid,bc,mask)
def project(F,X,n,lim=.006,it=3):
    Y=X.copy()
    for _ in range(it): g=grad(F,Y); Y=Y-g*np.clip(F(Y),-lim,lim)[:,None]*.9
    m=np.linalg.norm(Y-X,axis=1)>lim*2; Y[m]=X[m]; g=grad(F,Y); bad=(g*n).sum(1)<.05; g[bad]=n[bad]; return Y,g
# ------------------------------------------------------------------ skin
_hel=None
def F_all(X):
    """occluders for skin: body + helmet"""
    global _hel
    if _hel is None:
        s=C.Scene(); s.ell(P.W(0,0,.0),[.114,.139,.104],P.HT); s.cyl(P.W(0,.02,-.002),.130,.004,P.HT); _hel=s.arr()
    return np.minimum(C.F_body(X),field(_hel,X)+.004)
def warp(X,f,a,s): return X+a*np.stack([nfbm(X,f,s,2),nfbm(X,f,s+1,2),nfbm(X,f,s+2,2)],1)
def skin_height(X,fine):
    """metres of micro relief"""
    W=warp(X,28,.010,101); w1=ridge(W*[1,1,.55],75,111,2,3.2)**2; w2=ridge(W*[.6,1,1],150,113,2,3.0)**2
    a=nwor(X,62,121); wart=(a[:,2]>.52)*np.clip(1-a[:,0]*2.1,0,1)**1.4; b=nwor(X,185,125); gran=np.clip(1-b[:,0]*1.5,0,1)*(.35+.65*b[:,2]); cr=np.clip((b[:,1]-b[:,0])*3,0,1)
    dens=smooth(-.25,.35,nfbm(X,7,131,3))
    h=-.00030*w1-.00016*w2+.0015*wart*dens+.00030*gran*(.35+.65*dens)+.00012*cr
    if fine: p=nwor(X,560,141); h=h-.00010*np.clip(1-p[:,0]*2.2,0,1)+.00005*nfbm(X,900,145,2)
    return h
_ph=None
def photo(X,n,per=.17):
    """log-colour detail of real hellbender skin (skin_photo.py), triplanar"""
    global _ph
    if _ph is None: _ph=np.load(f'{OUT}/skin.npy') if __import__('os').path.exists(f'{OUT}/skin.npy') else np.zeros((4,4,3),np.float32)
    from scipy.ndimage import map_coordinates; T=_ph.shape[0]; w=np.abs(n)**5; w/=w.sum(1,keepdims=True); Z=X+.006*np.stack([nfbm(X,16,s,2) for s in(881,882,883)],1); o=np.zeros((len(X),3))
    for k,(i,j) in enumerate(((1,2),(0,2),(0,1))):
        C2=np.stack([Z[:,j]/per*T+k*271,Z[:,i]/per*T+k*97]); o+=w[:,k:k+1]*np.stack([map_coordinates(_ph[...,q],C2,order=1,mode='grid-wrap') for q in range(3)],1)
    return o
def skin_color(X,n,cav,A,interior,lipd):
    dors=smooth(-.55,.55,n[:,2]+.45*nfbm(X,6,201,3)); limb=smooth(.42,.15,X[:,2])
    m1=nfbm(warp(X,9,.05,205),10,211,4); m2=nfbm(warp(X,20,.02,215),34,221,3); f1=nfbm(X,260,225,2)
    pale=srgb(184,164,142); sick=srgb(150,146,116); olive=srgb(98,98,70); dark=srgb(44,44,34); flesh=srgb(150,96,84)
    c=cm(pale,sick,smooth(-.2,.35,m1)); c=c+(olive-c)*(dors*.66)[:,None]; bl_=smooth(.10,.20,m1+.35*m2)*smooth(.15,.75,dors); c=c+(dark-c)*(bl_*.62)[:,None]
    sp=nwor(X,48,231); s=smooth(.36,.28,sp[:,0]+.10*m2)*(sp[:,2]>.62)*dors; c=c+(srgb(150,116,42)-c)*(s*.55)[:,None]     # faint salamander spots
    red=smooth(.05,.5,nfbm(X,15,241,3))*(1-dors*.7)*.55; c=c+(flesh-c)*red[:,None]
    ex=np.maximum(smooth(.085,.03,X[:,2]),0); c=c+(srgb(120,78,64)-c)*(ex*.42)[:,None]                               # cold, bloodshot extremities
    W=warp(X,14,.03,251); v=ridge(W,21,255,2,9)**2*smooth(.55,.1,dors)+.5*ridge(W,46,257,2,9)**2*(1-dors); c=c+(srgb(74,60,82)-c)*np.clip(v*.42,0,1)[:,None]  # veins
    c*=(1+.16*f1+.10*m2)[:,None]
    c=c*np.exp(np.clip(photo(X,n)*(1.15+.25*dors)[:,None],-1.1,.4))
    # mouth
    pk=cm(srgb(134,58,58),srgb(70,24,30),smooth(-.2,.5,nfbm(X,30,261,3))); pk=pk+(srgb(168,110,98)-pk)*(ridge(X,90,265,2,5)*.35)[:,None]; c=c+(pk-c)*interior[:,None]
    c=c+(srgb(112,46,42)-c)*(lipd*.75)[:,None]
    dirt=np.clip(smooth(-.02,-.45,cav)*.55+smooth(.55,.15,A)*.45,0,1)*(1-interior)+smooth(.22,.55,nfbm(X,8,271,4))*.34*(1-interior); dirt=np.clip(dirt,0,.75); c=c+(srgb(17,16,16)-c)*dirt[:,None]           # coal dust packed in folds
    return c*(.62+.38*A)[:,None],dirt,bl_
if what in('body','head'):
    z=np.load(f'{OUT}/lo_body.npz'); sel=z['mat']==(0 if what=='body' else 1); X,n,t,s,mask,_,_=setup(z,sel); Y,g=project(C.F_body,X,n); print('proj',len(X),round(time.time()-t0))
    A=ao(F_all,Y+g*.0005,g); cav=np.clip(C.F_body(Y+g*.006)/.006-1,-1,1)*-1; cav=-cav     # concave < 0
    H=(Y-C.H0)@C.HR
    if what=='head':
        cr=[r.copy() for r in C.B().arr() if r[1]==1]; q=np.full(len(Y),9.)
        for r in cr:
            big=(r[0]==1 and .06<r[7]<.1) or (r[0]==0 and r[10]>.018)
            if big: r[1]=0; q=np.minimum(q,field(r[None],Y))
        interior=smooth(.0070,.0020,q); lipd=smooth(.0150,.0050,q)*(1-interior)
        e=np.minimum(*[np.linalg.norm(H-C.EYE*[k,1,1],axis=1) for k in(1,-1)]); lipd=np.maximum(lipd*.8,smooth(C.ER+.007,C.ER+.001,e)); hh=skin_height
    else: interior=lipd=np.zeros(len(Y))
    fine=True; amp=np.ones(len(Y))*(1-.75*interior); amp*=np.where(what=='head',.85,1)
    nn=bump(lambda q:skin_height(q,fine)*amp,Y,g,.00022 if what=='head' else .0005)
    if what in('body','head'): pl=lambda q:.00042*np.clip(photo(q,g)@np.array([.3,.59,.11]),-.5,.4)*amp; nn=nn+bump(pl,Y,g,.0005)-g; nn/=np.linalg.norm(nn,axis=1,keepdims=True)
    hv=skin_height(Y,False); c,dirt,blk=skin_color(Y,g,cav+hv*220,A,interior,lipd)
    c*=(1+np.clip(hv*200,-.25,.25))[:,None]
    wet=smooth(-.1,.35,nfbm(Y,5,281,3)); ro=.33-.15*wet+.18*dirt+.08*nfbm(Y,120,283,2)-.10*interior-.05*blk; ro=np.clip(ro,.13,.72)
    out('miner_'+what,mask,c,Rz.to_tangent(nn,n,t,s),ro,A,0.)
# ------------------------------------------------------------------ cloth
if what=='cloth':
    z=np.load(f'{OUT}/lo_cloth.npz'); X,n,t,s,mask,_,uv=setup(z,np.ones(len(z['f']),bool)); Y,g=project(C.F_cloth,X,n,.012); m=C.cloth_mask(Y)
    A=ao(lambda q:np.minimum(C.F_cloth(q),9),Y+g*.0008,g,(.006,.015,.03,.055)); cav=np.clip(C.F_cloth(Y+g*.012)/.012-1,-1,1)
    # tailored seams: outer leg / sleeve lines and centre back, double stitching
    d=np.full(len(Y),9.); al=np.zeros(len(Y))
    for sd,q in C.JS.items():
        sg=1 if sd=='R' else -1
        for a,b,u in ((q['thigh'],q['shin'],[sg*.8,-.2,.5]),(q['shin'],q['foot'],[sg*.9,-.1,.3]),(q['upperarm'],q['forearm'],[sg*.6,-.7,.2]),(q['forearm'],q['hand'],[sg*.7,.4,.4])):
            w=b-a; L=np.linalg.norm(w); w=w/L; h=(Y-a)@w; r=Y-a-h[:,None]*w; u=np.array(u,float); u-=(u@w)*w; u/=np.linalg.norm(u); x=np.cross(w,u); on=(h>-.03)&(h<L+.03)&(np.linalg.norm(r,axis=1)<.14)&(r@u>0); dd=np.where(on,np.abs(r@x),9); k=dd<d; d[k]=dd[k]; al[k]=h[k]
    st=lambda o:np.exp(-((d-o)/.0010)**2)*(np.sin(al*2*np.pi/.0065)>-.25)
    seam=smooth(.0085,.0070,d); stitch=st(.0030)+st(.0062)
    U=uv*S/2048*2048; w=np.sin(uv[:,0]*2*np.pi*430)*np.sin(uv[:,1]*2*np.pi*430)
    def hc(q): W=warp(q,20,.012,301); return .0011*ridge(W,45,303,2,3)**2+.0004*nfbm(q,170,307,3)+.00022*nfbm(q*[1,1,3],420,309,2)
    nn=bump(hc,Y,g,.0005); T2=t-(t*nn).sum(1,keepdims=True)*nn; B2=np.cross(nn,T2); px=S
    nn=nn+T2*(.16*np.cos(uv[:,0]*2*np.pi*430)*np.sin(uv[:,1]*2*np.pi*430))[:,None]+B2*(.16*np.sin(uv[:,0]*2*np.pi*430)*np.cos(uv[:,1]*2*np.pi*430))[:,None]; 
    nn+=g*0; nn-= (T2*0); nn/=np.linalg.norm(nn,axis=1,keepdims=True)
    a1=nfbm(Y,7,311,4);a2=nfbm(Y,30,313,3); worn=smooth(.0,.35,cav+.25*a2); c=cm(srgb(40,47,57),srgb(66,72,76),smooth(-.4,.4,a1+.4*a2)); c=c+(srgb(112,112,104)-c)*(worn*.42)[:,None]
    coal=np.clip(smooth(.0,.5,-cav+.6*a1)+smooth(.75,.35,A)*.5,0,1); c=c+(srgb(15,15,16)-c)*(coal*.72)[:,None]
    rust=smooth(.18,.45,nfbm(Y,10,321,4)); c=c+(srgb(74,48,30)-c)*(rust*.30)[:,None]
    gore=smooth(.20,.42,nfbm(Y,9,331,4)+.35*smooth(.06,.0,m)); c=c+(srgb(38,20,17)-c)*(gore*.34)[:,None]
    edge=smooth(.016,.0,m); c=c+(srgb(120,116,104)-c)*(edge*.45*smooth(-.2,.3,a2))[:,None]; c*=(1+.10*w+.18*nfbm(Y,300,341,2)-.35*seam*0)[:,None]; c=c*(1-.28*np.exp(-((d-.0085)/.0012)**2))[:,None]; c=c+(srgb(128,120,98)-c)*np.clip(stitch*.6,0,1)[:,None]
    slime=smooth(.25,.45,nfbm(Y,6,351,3)); ro=np.clip(.90-.42*slime-.22*gore+.05*a2,.28,1); c*=(1-.30*slime)[:,None]
    fr=m+.010*nfbm(np.c_[uv*[260,18],Y[:,0]*0],1.,361,2)+.010*nfbm(np.c_[uv*[18,260],Y[:,0]*0],1.,363,2)+.004*nfbm(Y,240,365,2); alpha=(fr>0).astype(float)
    full=np.zeros(mask.shape,np.float32); full[mask]=fr; from scipy.ndimage import gaussian_filter; 
    out('miner_cloth',mask,c*(.60+.40*A)[:,None],Rz.to_tangent(nn,n,t,s),ro,A,0.,np.clip(.5+fr/.0022*.5,0,1))
# ------------------------------------------------------------------ helmet, lamp, accumulator, canister, belt, cable, lens
if what=='gear':
    z=np.load(f'{OUT}/lo_gear.npz'); X,n,t,s,mask,ti,uv=setup(z,np.ones(len(z['f']),bool)); I=z['mat'][ti]-10; N0=len(X)
    c=np.zeros((N0,3)); ro=np.full(N0,.5); me=np.zeros(N0); A=np.ones(N0); nn=n.copy()
    FL=lambda s_:(lambda a:(lambda q:field(a,q)))(s_.arr()); Fs=[FL(P.helmet()),FL(P.lamp()),FL(P.packs()),P.F_belt]
    def scr(q,f,sd): W=q@C.rx(35)@C.ry(20); return ridge(W*[.12,1,1],f,sd,1,14)*smooth(.1,.4,nfbm(q,20,sd+5,2))+ridge((q@C.rz(60))*[1,.1,1],f*1.2,sd+9,1,14)*smooth(.1,.4,nfbm(q,22,sd+7,2))
    for k in range(4):
        i=np.where(I==k)[0]; F=Fs[k]; Y,g=project(F,X[i],n[i],.003); e=(.0035,.0018,.0025,.002)[k]
        a=ao(F,Y+g*.0004,g,(.003,.008,.018,.035)); cv=np.clip((F(Y+g*e)+F(Y-g*e))/e,-1,1)   # + convex edge
        lap=sum(F(Y+d*e) for d in np.vstack([np.eye(3),-np.eye(3)]))/(6*e); edge=smooth(.10,.32,lap+.10*nfbm(Y,90,400+k,3)); cavi=smooth(-.04,-.25,lap)
        n1=nfbm(Y,14,410+k,4); n2=nfbm(Y,60,420+k,3); sc=np.clip(scr(Y,55,430+k),0,1); grime=np.clip(smooth(.0,.45,n1+.3*n2)*.8+cavi*.8+smooth(.75,.3,a)*.5,0,1)
        if k==0:
            H=(Y-C.H(*P.HC))@P.HT; ins=((g@P.HT)*H/np.array([.114,.139,.104])**2).sum(1)<0
            q=cm(srgb(150,70,18),srgb(116,62,26),smooth(-.3,.4,n1)); q=q+(srgb(188,140,92)-q)*np.clip(edge*.55+sc*.55,0,1)[:,None]; q[ins]=srgb(60,46,34)
            # stencilled number on the left/right flanks
            r_=.52-.12*edge+.25*grime+.15*sc; m_=np.zeros(len(i)); hb=lambda p:-.00035*np.clip(scr(p,55,430),0,1)+.00025*nfbm(p,60,440,3)+.0007*nfbm(p,16,441,2)
            grime=np.clip(grime+smooth(.03,-.01,H[:,2])*.35,0,1)
        elif k==1:
            L=(Y-P.LW(0,0,0))@P.LR; rr=np.hypot(L[:,0],L[:,1]); bowl=(rr<.0262)&(L[:,2]>-.002)&(rr>.0045); bez=(rr>.0262)&(L[:,2]>.002)
            q=np.tile(srgb(24,23,22),(len(i),1)); q=q+(srgb(92,86,78)-q)*np.clip(edge*.5+sc*.3,0,1)[:,None]; q[bez]=cm(srgb(112,104,90),srgb(84,46,24),smooth(-.1,.3,n2+n1))[bez]; q[bowl]=cm(srgb(170,166,150),srgb(92,62,36),smooth(-.05,.35,n1+n2))[bowl]
            m_=np.where(bez|bowl,.85*(1-smooth(0,.3,n1+n2)*.7),0.); r_=np.where(bowl,.24+.4*smooth(0,.3,n2),.55-.1*edge); hb=lambda p:.00022*nfbm(p,130,442,3)-.0002*np.clip(scr(p,80,430),0,1); grime=grime*np.where(bowl,.6,1)
        elif k==2:
            can=Y[:,0]>P.BC[0]+.05; q=np.where(can[:,None],cm(srgb(74,80,62),srgb(62,66,54),smooth(-.3,.3,n1)),cm(srgb(34,33,32),srgb(44,42,38),smooth(-.3,.3,n1))); wear=np.clip(edge*1.1+sc*.6,0,1); rst=smooth(.05,.35,n1+.5*n2+.3*cavi)
            q=q+(srgb(126,122,114)-q)*(wear*.8)[:,None]; q=q+(cm(srgb(98,48,20),srgb(52,28,16),smooth(-.2,.3,n2))-q)*(rst*.85)[:,None]; m_=np.clip(wear*.85*(1-rst),0,1); r_=.50-.12*wear+.35*rst; hb=lambda p:.0005*nfbm(p,70,443,4)*smooth(-.1,.3,nfbm(p,14,412,4))+.00015*nfbm(p,260,444,2)
            bk=(Y@P.BN-P.BC@P.BN>-.05)&(np.abs(Y[:,0])<.05); q[bk]=cm(srgb(120,100,62),srgb(60,38,22),smooth(-.1,.3,n1+n2))[bk]; m_[bk]=.8; r_[bk]=.42
        else:
            h=(Y-P.BC)@P.BN; q=cm(srgb(62,38,22),srgb(36,22,14),smooth(-.3,.3,n1+n2)); q=q+(srgb(116,84,56)-q)*np.clip(edge*.7+smooth(.2,.5,n2)*.3,0,1)[:,None]; ang=np.arctan2(Y[:,0]-P.BC[0],(Y-P.BC)@np.cross(P.BN,[1,0,0])); stz=np.exp(-((np.abs(h)-.0165)/.0011)**2)*(np.sin(ang*170)>-.2); q=q+(srgb(150,132,96)-q)*(stz*.7)[:,None]; m_=np.zeros(len(i)); r_=.62-.15*edge+.1*n2; hb=lambda p:.0005*ridge(p,120,445,2,3)+.0002*nfbm(p,420,446,2)
        q=q+(srgb(14,14,14)-q)*(np.clip(grime,0,1)*.74)[:,None]; r_=r_+.22*grime; m_=m_*(1-.75*grime); nn[i]=bump(hb,Y,g,.0004); c[i]=q*(.65+.35*a)[:,None]; ro[i]=np.clip(r_,.15,.98); me[i]=m_; A[i]=a
    i=np.where(I==4)[0]; q=nfbm(X[i],40,450,3); c[i]=cm(srgb(16,16,17),srgb(48,44,40),smooth(.0,.5,q)); ro[i]=.55+.2*q; nn[i]=bump(lambda p:.0003*nfbm(p,150,451,3),X[i],n[i],.0004)
    i=np.where(I==5)[0]; q=nfbm(X[i],80,452,3); c[i]=cm(srgb(112,120,112),srgb(40,38,32),smooth(-.1,.4,q)); ro[i]=np.clip(.08+.5*smooth(0,.4,q),.05,1)
    out('miner_gear',mask,c,Rz.to_tangent(nn,n,t,s),ro,A,me)
# ------------------------------------------------------------------ eyes, lids, teeth, tongue, gills (shared atlas, painted in UV space)
if what=='parts':
    yy,xx=np.mgrid[0:S,0:S]; u=(xx+.5)/S; v=1-(yy+.5)/S; alb=np.zeros((S,S,3)); ro=np.full((S,S),.4); hh=np.zeros((S,S)); aoM=np.ones((S,S))
    def reg(x0,x1,y0,y1): m=(u>=x0)&(u<x1)&(v>=y0)&(v<y1); return m,(u[m]-x0)/(x1-x0),(v[m]-y0)/(y1-y0)
    P3=lambda a,b,c=0.:np.stack([a,b,np.zeros_like(a)+c],1)
    m,a,b=reg(0,.5,.5,1); x,y=(a-.5),(b-.5); r=np.hypot(x,y); th=np.arctan2(y,x); R=.185
    fib=nfbm(P3(np.cos(th)*9,np.sin(th)*9,r*7),1.,501,4); fib2=nfbm(P3(np.cos(th)*30,np.sin(th)*30,r*16),1.,503,3); rr=r/R
    iris=cm(srgb(214,140,22),srgb(104,46,6),smooth(-.35,.45,fib+.5*fib2+.7*(rr-.6))); iris=iris+(srgb(246,204,84)-iris)*(smooth(.62,.40,rr)*.55)[:,None]; iris=iris+(srgb(30,14,4)-iris)*np.clip(smooth(.1,.4,fib2)*.6,0,1)[:,None]; iris*=(1-.85*smooth(.80,1.0,rr))[:,None]
    pup=np.hypot(x/.088,(y+.010*np.abs(np.sin(x*40)))/.030); iris=iris*smooth(.86,1.10,pup)[:,None]
    ve=ridge(P3(np.cos(th)*2.2,np.sin(th)*2.2,r*5)+.12*np.stack([fib,fib2,fib],1),2.6,511,3,7)**2; scl=cm(srgb(150,122,74),srgb(98,54,34),smooth(.25,.5,r+.1*fib)); scl=scl+(srgb(116,20,14)-scl)*(ve*.75)[:,None]
    c=cm(iris,scl,smooth(.97,1.06,rr)); alb[m]=c; ro[m]=.06+.10*smooth(.28,.5,r); hh[m]=-.10*ve*(rr>1)
    m,a,b=reg(.5,1,.75,1); q=P3(a*.05,b*.028,.31); h=skin_height(q,True); n=np.tile([0,0,.35],(len(q),1)); c,_,_=skin_color(q+[0,0,.35],n,np.zeros(len(q))+h*300,np.full(len(q),.75),np.zeros(len(q)),smooth(.34,.10,b)*1.0); c=c+(srgb(150,62,54)-c)*(smooth(.20,.06,b)*.8)[:,None]; alb[m]=c; ro[m]=.24; hh[m]=h*420+.35*np.sin(b*34+3*nfbm(q,40,521,2))*smooth(.2,.5,b)
    m,a,b=reg(.5,1,.5,.75); q=P3(a*64,b*3); n1=nfbm(q,1.3,531,4); n2=nfbm(q*[1,.25,1],5,533,2); sh=((np.floor(a*64)*.618)%1); c=cm(srgb(116,78,44),srgb(186,168,122),smooth(.22,.70,b+.12*n1)); c*=(.72+.35*sh)[:,None]; c=c+(srgb(48,30,18)-c)*(smooth(.05,.4,n1+.4*n2-.5*(b-.4)))[:,None]*.8; c=c+(srgb(96,24,22)-c)*smooth(.30,.18,b)[:,None]; alb[m]=c; ro[m]=.26+.2*smooth(.1,.4,n1); hh[m]=.5*n2+.4*n1; aoM[m]=.45+.55*smooth(.12,.5,b)
    m,a,b=reg(0,.5,0,.5); q=P3(a*.12,b*.12); pa=nwor(q,420,541); n1=nfbm(q,40,543,4); c=cm(srgb(128,52,54),srgb(72,28,40),smooth(-.3,.35,n1)); c=c+(srgb(178,120,112)-c)*(np.clip(1-pa[:,0]*2,0,1)*.6)[:,None]; c=c+(srgb(60,24,48)-c)*(ridge(q,60,545,2,7)*.5)[:,None]; alb[m]=c; ro[m]=.33+.1*n1; hh[m]=.8*np.clip(1-pa[:,0]*1.6,0,1)+1.5*n1
    m,a,b=reg(.5,1,0,.5); q=P3(a*4,b*5); n1=nfbm(q,2.,551,4); vs=ridge(q*[2,.5,1],3,553,2,6); c=cm(srgb(92,22,22),srgb(150,34,30),smooth(-.3,.3,n1)); c=c+(srgb(46,12,18)-c)*np.clip(smooth(.70,1.,b)*.75+vs*.3,0,1)[:,None]; st=a<.13; c[st]=cm(srgb(120,82,66),srgb(104,34,30),smooth(.15,.65,b+.2*n1))[st]; alb[m]=c; ro[m]=.22+.1*n1; hh[m]=.9*n1+.6*vs
    gx=np.gradient(hh,axis=1)*S/2048*1.6*(2048/S)*1.; gy=-np.gradient(hh,axis=0)*1.6; k=S/1024
    nt=np.dstack([-gx*k,-gy*k,np.ones_like(hh)]); nt/=np.linalg.norm(nt,axis=2,keepdims=True)
    np.savez(f'{OUT}/tex_miner_parts.npz',**{k_:np.clip(q*255+.5,0,255).astype(np.uint8) for k_,q in dict(albedo=alb,normal=nt*.5+.5,roughness=ro,ao=aoM,metallic=ro*0).items()}); print('parts',round(time.time()-t0))
