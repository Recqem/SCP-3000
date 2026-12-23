"""First-person diver arms: sculpt -> low poly -> UV -> bake. usage: arms.py CACHE sculpt|low|tex SIZE
Rest pose (right arm, build axes +Y forward, +Z up, origin = camera): arm stretched along +Y, palm down. The left arm is the mirror image."""
import sys,time,numpy as np,sdf
from sdf import nfbm,nwor,smooth,field,grad,Scene
V=lambda *a:np.array(a,float)
SH=V(.18,-.04,-.24); UA,FA=.29,.27; EL=SH+[0,UA,0]; WR=EL+[0,FA,0]
FJ=[[(-.026,.020,-.012),(-.054,.052,-.022),(-.068,.086,-.027),(-.074,.114,-.029)]]+[[(x,y,z),(x*1.10,y+a,z+.001),(x*1.16,y+a+b,z-.002),(x*1.18,y+a+b+c,z-.006)] for x,y,z,a,b,c in ((-.0315,.092,.001,.045,.028,.023),(-.0095,.098,.004,.050,.031,.025),(.0130,.094,.002,.046,.029,.024),(.0335,.084,-.003,.036,.022,.021))]
FR=[(.0165,.0150,.0140,.0118),(.0135,.0128,.0120,.0104),(.0138,.0131,.0123,.0106),(.0134,.0127,.0118,.0102),(.0122,.0113,.0106,.0092)]
FJ=[[WR+np.array(p) for p in f] for f in FJ]
def glove():
    s=Scene(); w=lambda x,y,z:WR+[x,y,z]
    s.ell(w(.002,.052,-.002),(.043,.055,.0185),bone='hand',k=.010); s.ell(w(.000,.082,.001),(.043,.026,.0165),bone='hand',k=.010); s.ell(w(-.021,.040,-.012),(.022,.034,.0185),bone='hand',k=.012); s.ell(w(.024,.040,-.010),(.019,.036,.0165),bone='hand',k=.012); s.cone(w(0,-.03,0),w(0,.03,-.001),.035,.031,'hand',.014)
    for i,(p,r) in enumerate(zip(FJ,FR)):
        for m in range(3): s.cone(p[m],p[m+1],r[m],r[m+1],f'f{i}_{m}',.0045 if m else .009)
        for m in (1,2): s.ell(p[m]+[0,0,.0012],(r[m]*1.07,r[m]*.95,r[m]*1.05),bone=f'f{i}_{m}',k=.004)      # thick rubber at the joints
        if i: s.ell(p[0]+[0,-.002,.004],(r[0]*1.02,r[0]*1.15,r[0]*.95),bone='hand',k=.007)
        d=(p[3]-p[2]); d/=np.linalg.norm(d); s.ell(p[3]-d*.002+[0,0,-.001],(r[3]*1.06,r[3]*1.2,r[3]*1.02),bone=f'f{i}_2',k=.004)
    # gauntlet
    s.cone(w(0,-.012,0),w(0,-.098,0),.0385,.0535,'hand',.012); s.cyl(w(0,-.100,0),.0555,.0045,Ryz,.004,'hand',.004); s.cyl(w(0,-.030,0),.0430,.0035,Ryz,.003,'hand',.004)
    s.cone(w(0,-.028,0),w(0,-.125,0),.0375,.0505,'cut',.003,1); return s
Ryz=np.array([[1,0,0],[0,0,1],[0,-1,0]],float)
def band():
    s=Scene(); w=lambda x,y,z:WR+[x,y,z]
    s.cyl(w(0,-.066,0),.0505,.0085,Ryz,.0015,'strap',.001); s.cone(w(0,-.050,0),w(0,-.082,0),.0440,.0495,'cut',.001,1)
    s.box(w(.012,-.066,.0505),(.013,.0115,.0022),None,.001,'metal',.0008); s.box(w(.012,-.066,.0535),(.0075,.0060,.004),None,.001,'cut',.0008,1); s.cone(w(-.004,-.066,.0535),w(.022,-.066,.0530),.0016,.0014,'metal',.0008); s.box(w(-.022,-.066,.0455),(.012,.0078,.0018),ryy(-24),.001,'strap',.001)
    for x in (-.017,-.026): s.cyl(w(x,-.066,.0478 if x>-.02 else .0438),.0022,.002,ryy(-24),.0008,'metal',.0005)
    return s
def ryy(d): a=np.radians(d); return np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
GL,BA=glove().arr(),band().arr()
def F_glove(X): return np.minimum(field(GL,X),field(BA,X))
def sleeve_r(y): return np.interp(y,[-.08,.08,.19,.25,.31,.375,.405,.425,.49,.56],[.082,.074,.064,.062,.064,.062,.055,.0455,.038,.032])
def folds(X):
    y=X[:,1]; W=X+.020*np.stack([nfbm(X,16,1,2),nfbm(X,16,2,2),nfbm(X,16,3,2)],1); a=1-np.abs(nfbm(W*[1,3.1,1],7.5,11,3))*2.6; b=1-np.abs(nfbm(W*[1,2.3,1.2],16,15,3))*2.4; e=np.exp(-((y-EL[1])/.075)**2); c=np.exp(-((y-WR[1]+.16)/.045)**2); amp=.0036+.0050*e+.0034*c
    # tight compression folds inside the elbow, wide drape elsewhere
    q=np.sin((y-EL[1])*210+3.5*nfbm(X,20,19,2))*e*smooth(.03,-.03,X[:,2]-EL[2])*.0026
    return amp*(np.clip(a,-1,1)-.45)+.0013*np.clip(b,-1,1)+q
def F_sleeve(X):
    X=np.asarray(X,float); y=X[:,1]; r=np.hypot(X[:,0]-SH[0],(X[:,2]-SH[2])*1.04); d=(r-sleeve_r(y))*.95-folds(X)*smooth(WR[1]-.095,WR[1]-.13,y)
    p=field(PATCH,X); d=np.minimum(d,np.maximum(p,d-.0016)); return np.maximum(d,np.maximum(-.075-y,y-(WR[1]-.012)))
def _patch(): s=Scene(); s.ell(EL+[.045,-.005,-.045],(.055,.070,.055),bone='p'); return s.arr()
PATCH=_patch()
def tid(v,f): u,i=np.unique(f,return_inverse=True); return v[u].astype(np.float32),i.reshape(-1,3).astype(np.int32)
def pieces():
    return dict(glove=(F_glove,WR+[-.10,-.12,-.07],WR+[.07,.20,.07],.0011),sleeve=(F_sleeve,SH+[-.1,-.06,-.1],SH+[.1,.58,.1],.0016))
if __name__=='__main__':
    OUT,what=sys.argv[1:3]; t0=time.time()
    if what=='sculpt':
        import scipy.sparse as sp
        for n,(F,lo,hi,h) in pieces().items():
            v,f=sdf.mesh(F,lo,hi,h); k,l=sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(f)*2),(f[:,[0,1]].ravel(),f[:,[1,2]].ravel())),shape=(len(v),)*2)); c=np.bincount(l[f[:,0]],minlength=k); v,f=tid(v,f[c[l[f[:,0]]]>400]); np.savez(f'{OUT}/hi_{n}.npz',v=v,f=f); print(n,len(f),round(time.time()-t0))
    if what=='low':
        import bpy,bl; bl.reset(); Vs=[];Fs=[];Ls=[];n=0
        for k,(nm,tg) in enumerate((('glove',6400),('sleeve',2600))):
            z=np.load(f'{OUT}/hi_{nm}.npz'); o=bl.obj(z['v'],z['f']); bl.decimate(o,tg); v,f=bl.get(o); N=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12; X=v[f].mean(1)
            if nm=='sleeve': ph=np.arctan2(X[:,2]-SH[2],X[:,0]-SH[0]); lab=np.char.add(np.where(X[:,1]<EL[1],'u','l'),(np.floor((ph/np.pi+1)*1.0).clip(0,1)).astype(int).astype(str)); lab[X[:,1]<SH[1]-.033]='c'
            else:
                D=sdf.prims(GL,X.astype(float),30); names=glove().bones; b=np.array(names)[D[:,:len(names)].argmin(1)]; b=np.where(np.char.startswith(b,'f'),np.array([q[:2] for q in b]),'h'); up=np.where(N[:,2]>-.1,'a','b'); lab=np.char.add(b.astype('U8'),up); y=X[:,1]-WR[1]; r=np.hypot(X[:,0]-WR[0],X[:,2]-WR[2]); inn=(((X-WR)*N)[:,[0,2]].sum(1)<0)&(y<-.02)
                lab=np.where((y<-.018)&(b=='h'),np.where(inn,'i','g'),lab); lab=np.where(np.isin(lab,['i','g']),np.char.add(lab.astype('U8'),np.where(X[:,2]>WR[2],'a','b')),lab); lab=np.where(field(BA,X.astype(float))<field(GL,X.astype(float))-.0002,np.char.add('s',np.where(X[:,2]>WR[2],'a','b')),lab)
            Vs.append(v);Fs.append(f+n);Ls.append(np.char.add(f'{k}',lab.astype('U8')));n+=len(v)
        v,f,lab=np.vstack(Vs),np.vstack(Fs),np.concatenate(Ls); ch,lab=bl.clean(lab,f,4,14); print('tris',len(f),'charts',len(np.unique(ch)),round(time.time()-t0)); UV=bl.unwrap(bl.obj(v,f),ch,.003); np.savez(f'{OUT}/lo.npz',v=v,f=f,uv=UV,part=(np.arange(len(f))>=len(Fs[0])).astype(int)); print(round(time.time()-t0))
    if what=='tex':
        import raster as Rz; SZ=int(sys.argv[3]); z=np.load(f'{OUT}/lo.npz'); f,uv=z['f'],z['uv']; N,T,sg=Rz.tangents(z['v'],f,uv); tid_,bc=Rz.raster(uv,SZ); mask=tid_>=0; L=lambda a:Rz.lerp3(a.astype(float),tid_,bc,mask); X=L(z['v'][f]); nn=L(N); nn/=np.linalg.norm(nn,axis=1,keepdims=True); tt=L(T); tt/=np.linalg.norm(tt,axis=1,keepdims=True); ft=tid_[mask]; s=sg[ft][:,0]; part=z['part'][ft]; print('texels',len(X),mask.mean())
        F=lambda k:F_sleeve if k else F_glove; Y=X.copy(); G=nn.copy()
        for k in(0,1):
            i=np.where(part==k)[0]; y=Y[i]
            for _ in range(3): g=grad(F(k),y); y=y-g*np.clip(F(k)(y),-.004,.004)[:,None]*.9
            m=np.linalg.norm(y-X[i],axis=1)>.008; y[m]=X[i][m]; g=grad(F(k),y,.0005); bad=(g*nn[i]).sum(1)<.05; g[bad]=nn[i][bad]; Y[i]=y; G[i]=g
        both=lambda q:np.minimum(F_glove(q),F_sleeve(q)); A=0;tw=0;w=1.
        for d in(.003,.008,.018,.035): A=A+w*np.clip(both(Y+G*(d+.0004))/d,0,1); tw+=w; w*=.8
        A=np.clip(A/tw,0,1); isb=(field(BA,Y)<field(GL,Y))&(part==0); names=band().bones; D=sdf.prims(BA,Y,len(names)); mt=isb&(D[:,names.index('metal')]<D[:,names.index('strap')]); st=isb&~mt; rub=(part==0)&~isb; sl=part==1; p=Y-WR; print('proj',round(time.time()-t0))
        # ---- distance along / around every finger, for creases and mould seams
        def fing(Q):
            best=np.full(len(Q),9.); cr=np.zeros(len(Q)); seam=np.full(len(Q),9.)
            for P,R in zip(FJ,FR):
                for m in range(3):
                    a,b=P[m],P[m+1]; d=b-a; l=np.linalg.norm(d); d=d/l; h=(Q-a)@d; e=np.linalg.norm(Q-a-np.clip(h,0,l)[:,None]*d,axis=1); on=(e<best)&(e<R[0]*1.6); best=np.where(on,e,best); c=0
                    for t0_,k in((0,1. if m else .5),(l,1. if m<2 else 0)): q=h-t0_; c=c+k*np.exp(-(q/.0065)**2)*(.5+.5*np.cos(q*2*np.pi/.0034))
                    x=np.cross(d,[0,0,1.]); x/=np.linalg.norm(x); cr=np.where(on,c,cr); seam=np.where(on,np.abs((Q-a)[:,2]-(a+0*b)[2]+a[2]+0*h) if False else np.abs((Q-a)@np.cross(x,d)+.002),seam)
            return best,cr,seam
        def hrub(Q):
            q=Q-WR; e,cr,seam=fing(Q); W=Q+.004*np.stack([nfbm(Q,45,31,2),nfbm(Q,45,32,2),nfbm(Q,45,33,2)],1); w1=np.clip(1-np.abs(nfbm(W*[1,1.8,1],55,35,2))*4,0,1)**2; g=nwor(Q,900,37); pal=smooth(.35,.65,-grad(F_glove,Q,.001)[:,2])*smooth(-.005,.012,q[:,1]); u=(q[:,0]+q[:,1])/.0052; v=(q[:,0]-q[:,1])/.0052; dia=np.minimum(np.abs(u-np.round(u)),np.abs(v-np.round(v))); dia=smooth(.06,.17,dia)
            cuff=smooth(-.016,-.024,q[:,1]); rib=np.exp(-((q[:,1]+.045)/.0016)**2)+np.exp(-((q[:,1]+.051)/.0016)**2)+np.exp(-((q[:,1]+.085)/.0016)**2)
            return -.00055*cr*(1-pal*.6)-.00011*w1*(1-cuff*.5)+.00005*(1-g[:,0])+.00050*dia*pal+.00045*np.exp(-(seam/.0011)**2)*(1-pal)+.0006*rib*cuff+.00012*nfbm(Q,160,39,3)
        def ang(Q): return np.arctan2(Q[:,2]-SH[2],Q[:,0]-SH[0])
        def seams(Q): y=Q[:,1]; a=ang(Q); r=sleeve_r(y); d1=np.abs((a+np.pi*.5+np.pi)%(2*np.pi)-np.pi)*r; d2=np.abs(y-(EL[1]+.085)); d3=np.abs(field(PATCH,Q)+.004); return np.minimum(d1,d2),d3,np.where(d1<d2,y,a*r)
        def hsl(Q):
            y=Q[:,1]; a=ang(Q)*.062; P=2*np.pi/.0019; w=.5*np.sin(y*P)*np.sign(np.sin(a*P/2+1e-6))+.5*np.sin(a*P); d,dp,al=seams(Q); tape=smooth(.0095,.0080,d); stz=np.exp(-((d-.0062)/.0006)**2)*(np.sin(al*2*np.pi/.0042)>-.3); sp=np.exp(-(dp/.0006)**2)*(np.sin((Q[:,0]+y+Q[:,2])*2*np.pi/.0045)>-.3)
            return .00007*w*(1-tape)+.0006*tape+.00025*stz+.0003*sp+.00025*np.clip(1-np.abs(nfbm(Q*[1,1.6,1],60,43,3))*3,0,1)+.00006*nfbm(Q,420,45,2)
        def hba(Q): q=Q-WR; return .00012*nfbm(Q,300,47,2)+.00025*np.exp(-((np.abs(q[:,1]+.066)-.0065)/.0006)**2)*(np.sin(q[:,0]*2*np.pi/.0035)>-.2)
        def H(Q): h=np.zeros(len(Q)); h[rub]=hrub(Q[rub]); h[sl]=hsl(Q[sl]); h[isb]=hba(Q[isb]); return h
        e=.0002; g=0; tet=np.array([[1,-1,-1],[-1,-1,1],[-1,1,-1],[1,1,1]],float); h0=H(Y)
        for t in tet: g=g+t[None]*H(Y+t*e)[:,None]
        g=g/(4*e); g-=(g*G).sum(1,keepdims=True)*G; NN=G-g; NN/=np.linalg.norm(NN,axis=1,keepdims=True); print('height',round(time.time()-t0))
        c3=lambda *a:np.array(a,float)/255; mixc=lambda a,b,t:a+(np.asarray(b)-a)*np.clip(t,0,1)[:,None]; C=np.zeros((len(Y),3)); ro=np.full(len(Y),.6); me=np.zeros(len(Y)); n1=nfbm(Y,14,51,4); n2=nfbm(Y,55,53,4); n3=nfbm(Y,260,55,3); cav=np.clip(-h0*1800,0,1)*(part==0)
        # vulcanised rubber: brown-black, chalky bloom, worn to orange-brown on the knuckles
        c=np.tile(c3(58,45,36),(len(Y),1)); c=mixc(c,c3(92,62,40),smooth(-.1,.5,n1)*.6); kn=np.zeros(len(Y))
        for P,R in zip(FJ,FR):
            for m in(0,1,2): kn=np.maximum(kn,np.exp(-(np.linalg.norm(Y-P[m]-[0,0,R[m]*.95],axis=1)/.010)**2))
            kn=np.maximum(kn,.9*np.exp(-(np.linalg.norm(Y-P[3],axis=1)/.013)**2))
        c=mixc(c,c3(150,98,58),kn*smooth(-.25,.25,n2)*.62); c=mixc(c,c3(130,124,112),smooth(.10,.45,nfbm(Y,30,57,5))*.30); c=mixc(c,c3(18,16,15),cav*.6+smooth(.15,.5,nfbm(Y,22,59,4))*.55); c*=(1+.22*n3)[:,None]; C[rub]=c[rub]; ro[rub]=np.clip(.52+.14*n2+.14*smooth(.1,.45,nfbm(Y,30,57,5))-.14*kn+.05*n3,.25,.9)[rub]
        # rubberised canvas
        d,dp,al=seams(Y); c=np.tile(c3(112,103,76),(len(Y),1)); c=mixc(c,c3(134,122,88),smooth(-.1,.4,n1)*.7); c=mixc(c,c3(70,68,54),smooth(0,.45,-nfbm(Y,9,61,4))*.8); fo=folds(Y); c=mixc(c,c3(166,152,118),smooth(.0005,.0032,fo)*.45*smooth(-.3,.3,n2)); c=mixc(c,c3(40,37,31),smooth(-.0008,-.0045,fo)*.6); pat=field(PATCH,Y)<0; c=mixc(c,c3(60,56,46),pat*.65); tape=smooth(.0095,.0080,d); c=mixc(c,c3(52,46,38),tape*.8)
        c=mixc(c,c3(30,24,20),smooth(.12,.42,nfbm(Y,7,63,5))*.7); c=mixc(c,c3(104,58,30),smooth(.22,.45,nfbm(Y,12,65,5))*.5); wt=smooth(WR[1]-.20,WR[1]-.09,Y[:,1]+.02*n1); c*=(1-.35*wt)[:,None]*(1+.20*n3)[:,None]; C[sl]=c[sl]; ro[sl]=np.clip(.80-.28*wt+.08*n2-.10*tape,.3,.95)[sl]
        c=np.tile(c3(46,30,20),(len(Y),1)); c=mixc(c,c3(96,64,40),smooth(-.05,.4,n2)*.6); C[st]=c[st]; ro[st]=.62
        c=np.tile(c3(150,128,84),(len(Y),1)); ru=smooth(.05,.3,n2); c=mixc(c,c3(70,78,58),ru*.8); C[mt]=c[mt]; ro[mt]=(.32+.4*ru)[mt]; me[mt]=(1-.8*ru)[mt]
        C=np.clip(C*(.55+.45*A)[:,None],0,1)
        def img(a): I=np.zeros(mask.shape+((a.shape[1],) if a.ndim==2 else ()),np.float32); I[mask]=a; return np.clip(Rz.dilate(I,mask)*255+.5,0,255).astype(np.uint8)
        np.savez(f'{OUT}/tex_arms_main.npz',albedo=img(C.astype(np.float32)),normal=img((Rz.to_tangent(NN,nn,tt,s)*.5+.5).astype(np.float32)),roughness=img(ro.astype(np.float32)),ao=img(A.astype(np.float32)),metallic=img(me.astype(np.float32))); print('done',round(time.time()-t0))
