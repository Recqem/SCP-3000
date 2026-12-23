"""Mine environment props. Authoring axes: +Y forward (-> Godot -Z), +Z up, metres. Origin = floor / mounting point."""
import bpy,sys,os,json,numpy as np,kit as K
from kit import *
GR=(.42,.55,.44); BL=(.36,.47,.58); YE=(.86,.62,.16); GY=(.62,.63,.60); RD=(.62,.13,.09); BK=(.16,.16,.16); OL=(.45,.46,.33); CR=(.80,.76,.62); O1=(1,1,1)
rng=np.random.default_rng; CE={'mpa':(0,0,.25,.25),'amp':(.25,0,.5,.25),'volt':(.5,0,.75,.25),'rad':(.75,0,1,.25),'hv':(0,.25,.375,.375),'nosw':(.375,.25,.6875,.375),'shaft':(.6875,.25,1,.375),'gen':(0,.375,.25,.5),'pump':(.25,.375,.5,.5),'panel':(.5,.375,.75,.5),'expl':(.75,.375,1,.5),'haz':(0,.5,.5,.5625),'start':(.5,.5,.625,.5625),'stop':(.625,.5,.75,.5625),'load':(.75,.5,1,.5625),'scope':(0,.5625,.25,.78),'spk':(.25,.5625,.46875,.78),'dial':(.46875,.5625,.6875,.78),'radp':(.6875,.5625,1,.78),'lift':(0,.78125,.375,.875),'gas':(.375,.78125,.625,.875),'cart':(.625,.78125,1,.875),'ammo':(0,.875,.25,1),'osc':(.25,.875,.5,1),'exit':(.5,.875,.75,1),'cage':(.75,.875,1,1)}
P={}
def prop(sub='environments/mine',**meta):
    def d(f): P[f.__name__]=(f,sub,meta); return f
    return d
sm=lambda f:(lambda g:f(g) if K.Q<2 else None)          # detail dropped at LOD2
def beam(g,a,b,w,h,mat='wood',col=O1,ch=.01,seed=0):
    a,b=np.asarray(a,float),np.asarray(b,float); d=b-a; L=np.linalg.norm(d); F=frame_z(d); box(g,(a+b)/2,(w,h,L),mat,col,F,ch,grain=2 if mat=='wood' else None)
def log(g,a,b,r,seed=0,col=O1):
    """hewn round timber with taper, bend and split ends"""
    q=rng(seed); a,b=np.asarray(a,float),np.asarray(b,float); n=9; t=np.linspace(0,1,n); F=frame_z(b-a); off=np.cumsum(q.normal(0,.0035,(n,2)),0); off-=off[0]+(off[-1]-off[0])*t[:,None]; pts=a+(b-a)*t[:,None]+off@F[:,:2].T; tube(g,pts,r*(1+q.normal(0,.025,n)),'wood',col,14)
def angle(g,a,b,w,t=.006,mat='rust',col=O1,roll=0):
    d=np.asarray(b,float)-a; F=frame_z(d)@rz(roll); extrude(g,[(0,0),(w,0),(w,t),(t,t),(t,w),(0,w)],np.linalg.norm(d),(np.asarray(a)+b)/2,F,mat,col)
def flange(g,p,d,R,t=.018,nb=8,mat='rust',col=O1,bore=None):
    p=np.asarray(p,float); d=np.asarray(d,float); ri=bore or R*.52; lathe(g,[(ri,-t/2),(R-.003,-t/2),(R,-t/2+.003),(R,t/2-.003),(R-.003,t/2),(ri,t/2),(ri,-t/2)],p,d,mat,col,20,30); F=frame_z(d)
    for i in range(nb): a=2*np.pi*(i+.5)/nb; q=p+F@V(np.cos(a)*R*.80,np.sin(a)*R*.80,0); bolt(g,q+d*t/2,d,.009,.012); bolt(g,q-d*t/2,-d,.009,.012)
def handwheel(g,R,r=.011,sp=5,mat='paint',col=RD,dish=.03):
    """axis +Z, centre at the origin"""
    ring(g,(0,0,dish),'z',R,r,mat,col,28,8); cyl(g,(0,0,-.012),(0,0,.022),R*.17,mat,col,14); cyl(g,(0,0,.022),(0,0,.034),.010,'steel',O1,6,sq=6)
    for i in range(sp): a=2*np.pi*i/sp; d=V(np.cos(a),np.sin(a),0); tube(g,[d*R*.12+V(0,0,.004),d*R*.55+V(0,0,.010),d*R+V(0,0,dish)],r*.75,mat,col,7,flat=.7)
def rotnode(name,geo,pos,axis,lim=None,**k):
    e=dict(axis=(C2G@np.asarray(axis,float)).round(4).tolist()); 
    if lim: e['limits_deg']=lim
    return Node(name,geo,pos,extra=e,**k)
# ================================================================== rails / carts
GA=.30
RAIL=[(-.040,0),(.040,0),(.040,.006),(.010,.013),(.0055,.020),(.0055,.060),(.017,.066),(.019,.071),(.019,.080),(.013,.085),(-.013,.085),(-.019,.080),(-.019,.071),(-.017,.066),(-.0055,.060),(-.0055,.020),(-.010,.013),(-.040,.006)]
RL2=[(-.040,0),(.040,0),(.0055,.018),(.0055,.062),(.019,.070),(.019,.085),(-.019,.085),(-.019,.070),(-.0055,.062),(-.0055,.018)]
def rail(g,a,b,mat='rust'): d=np.asarray(b,float)-a; F=np.stack([np.cross(d/np.linalg.norm(d),V(0,0,1)),V(0,0,1),-d/np.linalg.norm(d)],1); F[:,0]=np.cross(F[:,1],F[:,2]); po=RAIL if K.Q<1 else RL2; extrude(g,po,np.linalg.norm(d),(np.asarray(a)+b)/2,F,mat); T=box(g,(np.asarray(a)+b)/2+V(0,0,.0853),(.022,.0012,np.linalg.norm(d)),'steel',O1,F,0) if K.Q<2 else None
def sleeper(g,p,yaw=0,seed=0,L=1.05):
    q=rng(seed); R=rz(yaw+q.normal(0,1.2)); c=V(0,0,.055)+p; box(g,c+[q.normal(0,.012),0,-.008*q.random()],(L*(1+q.normal(0,.03)),.15+q.normal(0,.008),.115),'wood',tuple([.72+.25*q.random()]*3),R,.012,grain=0)
def rail_pair(g,y0,y1,z=.112):
    for s in(-1,1): rail(g,(s*(GA+.019),y0,z),(s*(GA+.019),y1,z))
def spikes(g,p,yaw=0,z=.112):
    if K.Q>0: return
    R=rz(yaw)
    for s in(-1,1):
        box(g,p+R@V(s*(GA+.019),0,z+.001),(.16,.11,.008),'rust',O1,R,.002)
        for t,o in((-1,.03),(1,-.03)): q=p+R@V(s*(GA+.019)+t*.050,o,z+.006); box(g,q+V(0,0,.008),(.015,.015,.020),'rust',O1,R@ry(t*8),.002); box(g,q+R@V(-t*.007,0,.019),(.032,.020,.008),'rust',O1,R,.002)
@prop()
def rail_straight_2m():
    def f(g):
        rail_pair(g,-1,1)
        for i,y in enumerate((-.75,-.25,.25,.75)): sleeper(g,V(0,y,0),0,i); spikes(g,V(0,y,0))
    return Node('RailStraight',f,col=[((0,0,.055),(1.05,2,.11))])
@prop()
def rail_curve_30deg():
    R=4.
    def f(g):
        n=(12,8,5)[K.Q]; a=np.radians(np.linspace(0,30,n+1))
        for s in(-1,1):
            r=R+s*(GA+.019); pt=lambda t:V(R-r*np.cos(t),r*np.sin(t)-1.,.112)
            for x,y in zip(a[:-1],a[1:]): rail(g,pt(x),pt(y))
        for i,t in enumerate(np.linspace(2.5,27.5,5)): b=np.radians(t); p=V(R-R*np.cos(b),R*np.sin(b)-1.,0); sleeper(g,p,-t,i+9); spikes(g,p,-t)
    return Node('RailCurve',f,extra=dict(end_offset=[round(float(R-R*np.cos(np.pi/6)),4),0,round(float(-(R*.5-1)),4)],end_yaw_deg=-30,note='starts at z=+1.0, radius 4 m, turns right'),col=[((.15,0,.055),(1.3,2.1,.11))])
@prop()
def rail_broken():
    def f(g):
        rail(g,(-(GA+.019),-1,.112),(-(GA+.019),.9,.112)); rail(g,((GA+.019),-1,.112),((GA+.019),.05,.112)); 
        for a,b in(((GA+.019,.08,.112),(GA+.06,.42,.15)),((GA+.06,.42,.15),(GA+.16,.72,.25)),((GA+.16,.72,.25),(GA+.30,.95,.39))): rail(g,a,b)
        for i,(y,w,dx) in enumerate(((-.75,0,0),(-.25,0,0),(.27,9,.05),(.8,-21,-.14))): sleeper(g,V(dx,y,-.02*(i>1)),w,i+30,1.05 if i<3 else .7); 
        spikes(g,V(0,-.75,0)); spikes(g,V(0,-.25,0))
    return Node('RailBroken',f,col=[((0,0,.055),(1.05,2,.11))])
def wheelset(g):
    cyl(g,(-.40,0,0),(.40,0,0),.026,'steel',O1,12)
    for s in(-1,1): x=s*(GA+.016); lathe(g,[(0,-.030),(.040,-.030),(.045,-.012),(.10,-.008),(.125,-.026),(.150,-.026),(.150,.020),(.172,.024),(.174,.034),(.150,.036),(.125,.036),(.10,.010),(.045,.012),(.0,.012)],(x,0,0),(-s,0,0),'rust',(.8,.8,.8),24,30); lathe(g,[(.1502,-.022),(.1502,.018)],(x,0,0),(-s,0,0),'steel',O1,24); [cyl(g,(s*.40,0,0),(s*.425,0,0),.034,'rust',O1,10) if K.Q<2 else None]
def tub_section(y): return None
@prop(sub='machinery')
def minecart():
    zt=.198+.174+.0   # wheel centre height: rail top .197 + radius .15
    zw=.197+.150
    def body(g):
        W,H,L=.42,.66,.80; z0=.50; a=np.radians(np.linspace(180,360,11 if K.Q<2 else 7)); pr=[(-W,H)]+[(W*.98*np.cos(t),.30+.30*np.sin(t)) for t in a]+[(W,H)]; pr=np.array(pr); inn=pr*[.965,1]+[0,0]; inn[1:-1]=np.c_[W*.945*np.cos(a),.30+.283*np.sin(a)]
        ys=np.linspace(-L,L,7 if K.Q<1 else 3); r=rng(4)
        def sheet(p,fl,push): 
            G=np.array([[V(x*(1+push*.02*np.sin(3*y+z*7)),y,z+z0) for x,z in p] for y in ys]); T=quads(G); g.add(T[:,::-1] if fl else T,'paint',BL,smooth=35)
        sheet(pr,True,1); sheet(inn,False,1)
        for s in(-1,1):                                   # end plates, double sided
            for k,q in((0,pr),(1,inn)):
                y=s*(L-(.0 if k==0 else .012)); c=V(0,y,.42+z0); T=[[c,V(q[i][0],y,q[i][1]+z0),V(q[i+1][0],y,q[i+1][1]+z0)] for i in range(len(q)-1)]+[[c,V(q[-1][0],y,q[-1][1]+z0),V(q[0][0],y,q[0][1]+z0)]]; T=np.array(T); n=np.cross(T[0,1]-T[0,0],T[0,2]-T[0,0])[1]; want=s*(1 if k==0 else -1); g.add(T if n*want>0 else T[:,::-1],'paint',BL)
        rim=[V(-W,-L,H+z0),V(W,-L,H+z0),V(W,L,H+z0),V(-W,L,H+z0)]
        for i in range(4): p,q=rim[i],rim[(i+1)%4]; d=(q-p)/np.linalg.norm(q-p); box(g,(p+q)/2,(np.linalg.norm(q-p)+(.05 if i%2==0 else -.049),.05,.035),'rust',O1,np.stack([d,np.cross(V(0,0,1),d),V(0,0,1)],1),.005)
        for y in(-.52,0,.52):                             # pressed ribs
            tube(g,[V(x*1.012,y,z+z0) for x,z in pr],.016,'paint',BL,6,flat=.6,step=1)
        for s in(-1,1):
            box(g,(0,s*(L+.012),z0+.36),(.70,.02,.05),'rust',O1); bolts(g,[(x,s*(L+.022),z0+.36) for x in np.linspace(-.3,.3,6)],(0,s,0)); bolts(g,[(x,s*(L+.001),z0+.60) for x in np.linspace(-.36,.36,7)],(0,s,0),r=.006)
        plate(g,(W*1.035,0.26,z0+.52),.34,.085,CE['cart'],FACE['right']); plate(g,(0,L+.0235,z0+.50),.30,.11,CE['load'],FACE['front'])
        # frame
        for s in(-1,1): extrude(g,[(-.03,-.05),(.03,-.05),(.03,-.038),(-.018,-.038),(-.018,.038),(.03,.038),(.03,.05),(-.03,.05)],1.72,(s*.245,0,.455),np.stack([V(-s,0,0),V(0,0,1),V(0,s,0)],1),'rust'); [box(g,(s*.245,y,.385),(.07,.17,.10),'rust',(.8,.8,.8),ch=.012) for y in(-.36,.36)]
        for y in(-.84,.84): box(g,(0,y,.455),(.66,.07,.12),'rust',O1,ch=.01); cyl(g,(-.13,y,.455),(-.13,y+np.sign(y)*.075,.455),.055,'rust',O1,14); cyl(g,(.13,y,.455),(.13,y+np.sign(y)*.075,.455),.055,'rust',O1,14)
        for y in(-.45,.0,.45): box(g,(0,y,.47),(.46,.05,.05),'rust')
    def hook(g): ring(g,(0,.0,-.05),'x',.045,.011,'steel',O1,14,6); ring(g,(0,.03,-.13),'y',.040,.011,'steel',O1,14,6)
    def coal(g):
        n=(22,13,7)[K.Q]; from sdf import nfbm; xs=np.linspace(-.40,.40,n); ys=np.linspace(-.785,.785,n*2-1); X,Y=np.meshgrid(xs,ys,indexing='ij'); Pp=np.stack([X,Y,0*X],-1).reshape(-1,3); h=.055*nfbm(Pp,9,5,4)+.03*nfbm(Pp,31,6,2); Z=1.02+.13*(1-(X/.42)**2)*(1-(Y/.80)**2)+h.reshape(X.shape); G=np.stack([X,Y,Z],-1); g.add(quads(G,flip=False) if np.cross(G[1,0]-G[0,0],G[0,1]-G[0,0])[2]<0 else quads(G)[:,::-1],'rock',(.30,.30,.32),smooth=18)
    n=Node('Minecart',body,col=[((0,0,.52),(.90,1.70,.24)),((-.41,0,.88),(.05,1.62,.56)),((.41,0,.88),(.05,1.62,.56)),((0,-.80,.88),(.84,.04,.56)),((0,.80,.88),(.84,.04,.56))])
    return n.add(rotnode('Axle_Front',wheelset,(0,.36,zw),(1,0,0)),rotnode('Axle_Rear',wheelset,(0,-.36,zw),(1,0,0)),rotnode('Coupler_Front',hook,(0,.90,.455),(1,0,0),[-20,80]),rotnode('Coupler_Rear',hook,(0,-.90,.455),(1,0,0),[-80,20]),Node('CoalLoad',coal,extra=dict(optional=True)))
# ================================================================== timber, rock
def boards(g,y0,y1,side,seed):
    q=rng(seed)
    for i in range(8): z=.13+i*.262; box(g,(side*1.17,(y0+y1)/2+q.normal(0,.01),z+q.normal(0,.03)),(.028,(y1-y0),.20+q.normal(0,.02)),'wood',tuple([.6+.35*q.random()]*3),rx(q.normal(0,1.2)),.004,grain=1)
@prop()
def timber_frame():
    def f(g):
        for s in(-1,1): log(g,(s*1.14,0,0),(s*.98,0,2.12),.095,3+s); box(g,(s*1.14,0,.03),(.34,.30,.06),'wood',(.7,.7,.7),ch=.01,grain=0)
        log(g,(-1.22,0,2.21),(1.22,0,2.21),.105,8); 
        for s in(-1,1): beam(g,(s*1.05,.03,1.62),(s*.62,.03,2.12),.09,.07,'wood',(.85,.85,.85)); sm(lambda g:[box(g,(s*.98,k*.10,2.12),(.05,.012,.30),'rust',O1) for k in(-1,1)])(g); bolts(g,[(s*.98,.107,z) for z in(2.02,2.21)],(0,1,0)); box(g,(s*.90,0,2.335),(.16,.22,.045),'wood',(.6,.6,.6),ry(6*s),.006,grain=0)
    return Node('TimberFrame',f,col=[((-1.06,0,1.05),(.24,.22,2.1)),((1.06,0,1.05),(.24,.22,2.1)),((0,0,2.21),(2.45,.22,.22))])
@prop()
def timber_lagging_1m():
    def f(g):
        [boards(g,-.5,.5,s,i) for i,s in enumerate((-1,1))]; q=rng(5)
        for i in range(8): x=-.98+i*.28; box(g,(x+q.normal(0,.01),q.normal(0,.01),2.345+.01*q.random()),(.22,1.02,.030),'wood',tuple([.6+.35*q.random()]*3),ry(q.normal(0,1.)),.004,grain=1)
    return Node('TimberLagging',f,col=[((-1.17,0,1.05),(.04,1,2.1)),((1.17,0,1.05),(.04,1,2.1)),((0,0,2.35),(2.3,1,.05))])
@prop()
def timber_prop():
    def f(g): log(g,(0,0,.05),(0,0,2.2),.085,21); box(g,(0,0,.025),(.36,.26,.05),'wood',(.7,.7,.7),ch=.01,grain=0); box(g,(0,0,2.225),(.42,.20,.05),'wood',(.8,.8,.8),ry(2),.008,grain=0); box(g,(.04,0,2.265),(.24,.12,.035),'wood',O1,ry(-6),.005,grain=0); sm(lambda g:ring(g,(0,0,1.25),'z',.089,.005,'rust',O1,16,5))(g)
    return Node('TimberProp',f,col=[((0,0,1.12),(.2,.2,2.24))])
@prop()
def timber_broken():
    def f(g):
        log(g,(0,0,0),(.06,.0,.85),.09,31); log(g,(.16,.02,.92),(1.25,.10,.055),.085,32)
        q=rng(9)
        for i in range((12,6,0)[K.Q]): a=q.uniform(0,6.28); r=.06*q.random()**.5; p=V(.06+r*np.cos(a),r*np.sin(a),.80); beam(g,p,p+V(q.normal(.03,.03),q.normal(0,.02),q.uniform(.10,.24)),.022,.014,'wood',(1.1,1.05,.95),.002)
        for i in range((9,5,0)[K.Q]): a=q.uniform(0,6.28); r=.06*q.random()**.5; p=V(.20,.02+r*np.cos(a),.88+r*np.sin(a)); beam(g,p,p+V(-q.uniform(.08,.18),q.normal(0,.02),q.uniform(.02,.12)),.020,.013,'wood',(1.1,1.05,.95),.002)
        beam(g,(-.6,-.35,.03),(.7,-.22,.05),.18,.03,'wood',(.7,.7,.7)); beam(g,(-.5,.3,.03),(.3,.42,.03),.16,.03,'wood',(.6,.6,.6))
    return Node('TimberBroken',f,col=[((.03,0,.45),(.2,.2,.9)),((.7,.06,.5),(1.3,.2,.2),ry(37))])
def rockmesh(g,seed,size,sub=5):
    import bmesh; from sdf import nfbm; bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=max(1,(sub,sub-1,sub-2)[K.Q]),radius=1); bm.faces.ensure_lookup_table(); T=np.array([[v.co[:] for v in f.verts] for f in bm.faces]); bm.free(); q=rng(seed); X=T.reshape(-1,3)
    D=q.normal(size=(15,3)); D/=np.linalg.norm(D,axis=1,keepdims=True); d=q.uniform(.60,.92,15); pr=X@D.T; s=np.min(np.where(pr>1e-3,d/np.maximum(pr,1e-3),9),1); X=X*np.minimum(s,1.05)[:,None]; r=X*np.asarray(size); n=X/np.linalg.norm(X,axis=1,keepdims=True); m=np.mean(size); r=r+n*m*(.16*nfbm(X+seed,2.2,seed,4)+.035*nfbm(X+seed,9,seed,3))[:,None]; r[:,2]-=np.percentile(r[:,2],6); r[:,2]=np.maximum(r[:,2],-.02); g.add(r.reshape(-1,3,3),'rock',smooth=32)
def _rock(name,seed,size,sub):
    def f(): return Node(name,lambda g:rockmesh(g,seed,size,sub),col=[((0,0,size[2]*.75),(size[0]*1.45,size[1]*1.45,size[2]*1.5))])
    f.__name__=name.lower(); return f
for nm,s,z,k in(('Rock_Large_A',11,(.75,.55,.50),5),('Rock_Large_B',12,(.55,.70,.62),5),('Rock_Medium_A',13,(.32,.26,.20),4),('Rock_Medium_B',14,(.24,.33,.24),4),('Rock_Small',15,(.12,.10,.08),3)): prop()(_rock(nm,s,z,k))
@prop()
def rock_rubble():
    def f(g):
        q=rng(3)
        for i in range((26,15,8)[K.Q]):
            h=Geo(); s=q.uniform(.07,.30)*(1.2 if i<8 else .7); rockmesh(h,50+i,(s,s*q.uniform(.7,1.1),s*q.uniform(.6,.9)),3); r=1.0*(i/26)**.55 if i>5 else .35*q.random(); r=float(r); a=q.uniform(0,6.28); g.merge(h,rz(q.uniform(0,360))@rx(q.uniform(-25,25)),(r*np.cos(a),r*np.sin(a)*.8,max(0,.40*(1-r*1.05))-.02))
    return Node('RockRubble',f,col=[((0,0,.18),(1.9,1.5,.36)),((0,0,.45),(1.0,.8,.3))])
def tunnel(L,nm,seed,open_=True):
    """arched drift, 2.9 x 2.6 m clear. Displacement fades at both mouths so that segments tile."""
    from sdf import nfbm
    def shell(g):
        nl=(int(L*9),int(L*5),int(L*2.5))[K.Q]; na=(56,32,16)[K.Q]; a=np.linspace(0,1,na+1); w,h=1.45,2.62
        pth=[(-w,0)]+[(-w*(1-.10*t),1.25*t) for t in np.linspace(.12,1,8)]+[(-w*.90*np.cos(t),1.25+(h-1.25)*np.sin(t)) for t in np.linspace(.05,np.pi-.05,22)]+[(w*(.90+.10*t),1.25*(1-t)) for t in np.linspace(0,.88,8)]+[(w,0)]; pth=np.array(pth); l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pth,axis=0),axis=1))]; q=np.stack([np.interp(a*l[-1],l,pth[:,i]) for i in(0,1)],1); n=np.stack([np.gradient(q[:,1]),-np.gradient(q[:,0])],1); n/=np.linalg.norm(n,axis=1,keepdims=True); n=-n
        ys=np.linspace(-L/2,L/2,nl+1); X=np.array([[V(q[i,0],y,q[i,1]) for i in range(na+1)] for y in ys]); per=lambda p,f,s,o:nfbm(np.c_[p[:,0],np.cos(p[:,1]*2*np.pi/L)*L/6.283,np.sin(p[:,1]*2*np.pi/L)*L/6.283+p[:,2]*0]+np.c_[0*p[:,0],0*p[:,0],p[:,2]*1.0],f,s,o)
        Y=X.reshape(-1,3); e=np.minimum(1,(L/2-np.abs(Y[:,1]))/.55); com=nfbm(Y*[1,0,1],1.6,seed0,3)*.16+nfbm(Y*[1,0,1],6,seed0+1,3)*.05; var=nfbm(Y,1.5,seed,4)*.34+nfbm(Y,5,seed+1,3)*.10; r=1-np.abs(nfbm(Y,2.4,seed+2,3))*2; d=com+e*(var+.07*np.clip(r,0,1)); d*=np.clip(Y[:,2]/.12+.35,.35,1); nn=np.tile(np.c_[n[:,0],0*n[:,0],n[:,1]],(nl+1,1)); G=(Y+nn*d[:,None]).reshape(X.shape); U=np.stack([np.tile(a*l[-1],(nl+1,1)),np.repeat(ys[:,None]+L/2,na+1,1)],-1)/TILE['rock']; U[...,0]*=np.round(l[-1]/TILE['rock'])*TILE['rock']/l[-1]; T=quads(G);uT=quads(U); c=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); inw=((V(0,0,1.2)*[1,0,1]-T.mean(1)*[1,0,1])*c).sum(1); fl=inw.sum()<0; g.add(T[:,::-1] if fl else T,'rock',O1,uT[:,::-1] if fl else uT,smooth=30)
    def floor(g):
        nx,ny=(18,10,5)[K.Q],(int(L*6),int(L*3),int(L*1.5))[K.Q]; xs=np.linspace(-1.75,1.75,nx+1); ys=np.linspace(-L/2,L/2,ny+1); X,Yy=np.meshgrid(xs,ys,indexing='ij'); Y=np.stack([X,Yy,0*X],-1).reshape(-1,3); e=np.minimum(1,(L/2-np.abs(Y[:,1]))/.5); h=nfbm(Y*[1,0,1],3,seed0+7,3)*.03+e*(nfbm(Y,2.5,seed+9,4)*.07+nfbm(Y,11,seed+8,2)*.02); h=h*sdf_s(.35,.8,np.abs(Y[:,0]))+.0+.10*sdf_s(1.0,1.6,np.abs(Y[:,0])); G=np.c_[Y[:,:2],h].reshape(nx+1,ny+1,3); T=quads(G); T=T[:,::-1] if np.cross(T[0,1]-T[0,0],T[0,2]-T[0,0])[2]<0 else T; g.add(T,'rock',(.74,.72,.70),T[...,:2]/TILE['rock'],smooth=40)
    c=[((s*1.62,0,.65),(.35,L,1.3)) for s in(-1,1)]+[((s*1.30,0,1.75),(.35,L,1.1),ry(s*-28)) for s in(-1,1)]+[((0,0,2.72),(1.9,L,.3)),((0,0,-.1),(3.6,L,.2))]
    return Node(nm,None).add(Node('Shell',shell),Node('Floor',floor),Node('Collision',None,col=c))
from sdf import smooth as sdf_s
seed0=700
@prop()
def tunnel_segment_4m_a(): return tunnel(4.,'TunnelSegmentA',801)
@prop()
def tunnel_segment_4m_b(): return tunnel(4.,'TunnelSegmentB',851)
@prop()
def tunnel_collapse():
    def f(g):
        q=rng(17); n=(34,20,10)[K.Q]
        for i in range(n):
            h=Geo(); s=q.uniform(.22,.62); rockmesh(h,90+i,(s,s*q.uniform(.7,1.1),s*q.uniform(.6,.95)),(4 if s>.4 else 3) if K.Q==0 else 3 if K.Q==1 else 4); z=2.3*(i/n)**1.1; w=1.35-.32*z; g.merge(h,rz(q.uniform(0,360))@rx(q.uniform(-30,30)),(q.uniform(-w,w),q.uniform(-.75,.75)*(1-z/3.2),z))
        log(g,(-1.1,-.75,.1),(.9,-.95,1.35),.09,71); beam(g,(-.2,-1.1,.25),(1.2,-.8,.65),.2,.03,'wood',(.7,.7,.7))
    return Node('TunnelCollapse',f,col=[((0,0,1.2),(3.,1.3,2.4)),((0,-.6,.5),(2.6,.8,1.))])
# ================================================================== pipes, valves, cables, chains
PR=.057
def pip(g,a,b,r=PR,col=O1,mat='rust',ends=(1,1),depth=.09):
    """pipe with real open bores at the chosen ends"""
    a,b=np.asarray(a,float),np.asarray(b,float); L=np.linalg.norm(b-a); ri=r-.007; e0=[(0,depth),(ri,depth),(ri,0)] if ends[0] else [(0,0)]; e1=[(ri,L),(ri,L-depth),(0,L-depth)] if ends[1] else [(0,L)]; lathe(g,e0+[(r,0),(r,L)]+e1,a,b-a,mat,col,18,30)
def clampb(g,p,ax='y',r=PR):
    p=np.asarray(p,float); c,s=np.cos,np.sin; a=np.linspace(0,np.pi,7); U=V(1,0,0) if ax=='y' else V(0,1,0); tube(g,[p+U*(r+.007)*c(t)+V(0,0,1)*(r+.007)*s(t) for t in a],.006,'steel',O1,6); box(g,p+V(0,0,-r-.012),(.20,.05,.014) if ax=='y' else(.05,.20,.014),'rust')
    bolts(g,[p+U*k*(r+.007)+V(0,0,-r-.004) for k in(-1,1)],(0,0,1))
@prop(sub='props')
def pipe_straight_2m(): return Node('PipeStraight',lambda g:(pip(g,(0,-1,0),(0,1,0)),flange(g,(0,-.99,0),V(0,1,0),.105),flange(g,(0,.99,0),V(0,1,0),.105),clampb(g,(0,0,0)),ring(g,(0,.42,0),'y',.058,.004,'rust',O1,16,5) if K.Q<2 else 0),col=[((0,0,0),(.13,2,.13))])
@prop(sub='props')
def pipe_elbow():
    def f(g): a=np.linspace(0,np.pi/2,9); R=.16; tube(g,[(R-R*np.cos(t),-.16+R*np.sin(t),0) for t in a],PR,'rust',O1,18); pip(g,(0,-.25,0),(0,-.16,0),ends=(1,0),depth=.08); pip(g,(.16,0,0),(.25,0,0),ends=(0,1),depth=.08); ring(g,(0,-.16,0),'y',PR,.0055,'rust',O1,18,5); ring(g,(.16,0,0),'x',PR,.0055,'rust',O1,18,5); flange(g,(0,-.24,0),V(0,1,0),.105); flange(g,(.24,0,0),V(1,0,0),.105)
    return Node('PipeElbow',f,col=[((.06,-.07,0),(.24,.3,.2))])
@prop(sub='props')
def pipe_tee():
    def f(g): pip(g,(0,-.25,0),(0,.25,0),PR*1.08,depth=.15); pip(g,(0,0,0),(.25,0,0),PR,ends=(0,1),depth=.15); [flange(g,p,d,.105) for p,d in(((0,-.24,0),V(0,1,0)),((0,.24,0),V(0,1,0)),((.24,0,0),V(1,0,0)))]; ring(g,(.055,0,0),'x',.062,.006,'rust',O1,16,5)
    return Node('PipeTee',f,col=[((.05,0,0),(.32,.5,.2))])
@prop(sub='props')
def pipe_broken_1m():
    def f(g):
        n=(20,12,7)[K.Q]; q=rng(2); a=np.linspace(0,2*np.pi,n+1); e=.42+.10*q.random(n+1)+.05*np.sin(a*3); e[-1]=e[0]; fl=1+.35*q.random(n+1)**2; fl[-1]=fl[0]
        for r,s in((PR,1),(PR-.006,-1)):
            G=np.array([[V(np.cos(t)*r,-.5,np.sin(t)*r) for t in a],[V(np.cos(t)*r,.32,np.sin(t)*r) for t in a],[V(np.cos(t)*r*k,y,np.sin(t)*r*k) for t,k,y in zip(a,fl,e)]]); T=quads(G); o=((T.mean(1)*[1,0,1])*np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])).sum(); g.add(T if o*s>0 else T[:,::-1],'rust',O1 if s>0 else(.5,.5,.5))
        flange(g,(0,-.49,0),V(0,1,0),.105); clampb(g,(0,-.1,0))
    return Node('PipeBroken',f,col=[((0,0,0),(.13,1,.13))])
def valvebody(g,r=PR,col=GR):
    lathe(g,[(0,-.10),(r*.88,-.10),(r*.88,-.17),(r,-.17),(r*1.05,-.10),(r*1.7,-.06),(r*1.85,0),(r*1.7,.06),(r*1.05,.10),(r,.17),(r*.88,.17),(r*.88,.10),(0,.10)],(0,0,0),'y','paint',col,20); flange(g,(0,-.165,0),V(0,1,0),.105,mat='paint',col=col); flange(g,(0,.165,0),V(0,1,0),.105,mat='paint',col=col)
    lathe(g,[(.055,.04),(.055,.115),(.085,.118),(.085,.142),(.050,.146),(.034,.20),(.026,.22),(0,.22)],(0,0,0),'z','paint',col,18); bolts(g,[(.072*np.cos(a),.072*np.sin(a),.142) for a in np.arange(6)*np.pi/3],(0,0,1),r=.007)
    [box(g,(s*.040,0,.255),(.012,.022,.11),'paint',col) for s in(-1,1)]; box(g,(0,0,.312),(.10,.036,.018),'paint',col)
@prop(sub='machinery')
def valve_wheel(): return Node('ValveWheel',lambda g:(valvebody(g),cyl(g,(0,0,.2),(0,0,.405),.010,'steel',O1,10)),col=[((0,0,.05),(.21,.36,.5))]).add(rotnode('Wheel',lambda g:handwheel(g,.13),(0,0,.355),(0,0,1),None,col=[((0,0,.02),(.27,.27,.05))]))
@prop(sub='machinery')
def valve_wheel_large():
    r=.11
    def f(g): lathe(g,[(0,-.16),(r*.9,-.16),(r*.9,-.26),(r,-.26),(r*1.05,-.16),(r*1.6,-.10),(r*1.72,0),(r*1.6,.10),(r*1.05,.16),(r,.26),(r*.9,.26),(r*.9,.16),(0,.16)],(0,0,0),'y','paint',GR,26); [flange(g,(0,s*.25,0),V(0,1,0),.19,.026,12,'paint',GR) for s in(-1,1)]; lathe(g,[(.10,.05),(.10,.21),(.15,.215),(.15,.245),(.09,.25),(.05,.36),(.04,.39),(0,.39)],(0,0,0),'z','paint',GR,22); bolts(g,[(.128*np.cos(a),.128*np.sin(a),.245) for a in np.arange(8)*np.pi/4],(0,0,1),r=.010); [box(g,(s*.07,0,.46),(.018,.034,.20),'paint',GR) for s in(-1,1)]; box(g,(0,0,.565),(.17,.055,.028),'paint',GR); cyl(g,(0,0,.38),(0,0,.74),.016,'steel',O1,12); plate(g,(.191,0,.0),.14,.07,CE['pump'],FACE['right'])
    return Node('ValveWheelLarge',f,col=[((0,0,.15),(.38,.54,.9))]).add(rotnode('Wheel',lambda g:handwheel(g,.24,.016,6,dish=.05),(0,0,.64),(0,0,1),None,col=[((0,0,.04),(.5,.5,.07))]))
@prop(sub='machinery')
def valve_lever():
    def f(g): lathe(g,[(0,-.04),(PR*.88,-.04),(PR*.88,-.10),(PR,-.10),(PR*1.5,-.05),(PR*1.5,.05),(PR,.10),(PR*.88,.10),(PR*.88,.04),(0,.04)],(0,0,0),'y','paint',GY,18); [flange(g,(0,s*.095,0),V(0,1,0),.10,mat='paint',col=GY) for s in(-1,1)]; cyl(g,(0,0,.07),(0,0,.125),.022,'steel',O1,12)
    def h(g): box(g,(0,0,.006),(.05,.05,.014),'paint',YE); tube(g,[(0,0,.010),(0,.08,.014),(0,.13,.030),(0,.30,.034)],.009,'paint',YE,8,flat=.6); cyl(g,(0,.20,.033),(0,.31,.034),.014,'rubber',O1,10); bolt(g,(0,0,.013),(0,0,1))
    return Node('ValveLever',f,col=[((0,0,.03),(.2,.22,.24))]).add(rotnode('Lever',h,(0,0,.125),(0,0,1),[0,90],col=[((0,.16,.03),(.05,.32,.04))]))
@prop(sub='props')
def cable_bundle_3m():
    def f(g):
        q=rng(6)
        for i in range(5): r=(.017,.013,.011,.009,.013)[i]; o=V((-.03,.028,0,.045,-.05)[i],0,(.022,.02,.045,.047,.05)[i]); tube(g,np.vstack([sag(V(0,-1.5,0)+o,V(0,0,0)+o,.10+q.uniform(0,.07),12),sag(V(0,0,0)+o,V(0,1.5,0)+o,.10+q.uniform(0,.07),12)[1:]]),r,'rubber',(1,1,1) if i!=2 else(2.2,1.0,.8),8,step=2)
        for y in(-1.5,0,1.5): box(g,(0,y,0),(.16,.035,.008),'rust'); box(g,(-.078,y,.06),(.008,.035,.12),'rust'); box(g,(.078,y,.03),(.008,.035,.06),'rust'); bolt(g,(-.083,y,.09),(-1,0,0))
    return Node('CableBundle',f)
@prop(sub='props')
def cable_coil():
    def f(g):
        n=(150,80,34)[K.Q]; t=np.linspace(0,1,n); a=t*2*np.pi*6; R=.24+.018*np.sin(a*.37)+.012*np.sin(a*1.7+1); p=np.stack([R*np.cos(a),R*np.sin(a),.016+.075*np.abs(((t*3)%2)-1)+.01*np.sin(a*2.3)],1); e=[p[-1]+V(.06,.12,-.02),p[-1]+V(.18,.30,-.05),p[-1]+V(.42,.38,-.055)]; p=np.vstack([p,e]); p[:,2]=np.maximum(p[:,2],.013); tube(g,p,.013,'rubber',O1,8,step=0); [ring(g,V(.24*np.cos(b),.24*np.sin(b),.055),(-np.sin(b),np.cos(b),0),.052,.004,'steel',O1,12,5) for b in(.6,2.7,4.8)] if K.Q<2 else 0
    return Node('CableCoil',f,col=[((0,0,.06),(.55,.55,.12))])
@prop(sub='props')
def cable_torn_hanging():
    def f(g):
        t=np.linspace(0,1,22); p=np.stack([.05*np.sin(t*5)*t,.04*np.sin(t*7+1)*t,-1.25*t],1); tube(g,p,.016,'rubber',O1,9,step=2); q=rng(8)
        for i in range((7,4,0)[K.Q]): a=i*.9; d=V(np.cos(a),np.sin(a),0); tube(g,[p[-1]+d*.006,p[-1]+d*.012+V(0,0,-.03),p[-1]+d*q.uniform(.02,.05)+V(0,0,-q.uniform(.06,.11))],.0028,'steel',(1.5,.75,.4),5)
        box(g,(0,0,.01),(.07,.07,.02),'rust')
    return Node('CableTorn',f)
def link(g,c,vert,w=.020,h=.034,r=.0062,mat='rust'):
    a=np.linspace(0,np.pi,(7,5,3)[K.Q]); u=V(1,0,0) if vert else V(0,1,0); p=[c+u*w*np.cos(t)+V(0,0,h-w+w*np.sin(t)) for t in a]+[c-u*w*np.cos(t)-V(0,0,h-w+w*np.sin(t)) for t in a]; tube(g,p,r,mat,O1,(8,6,4)[K.Q],closed=True,step=0)
@prop(sub='props')
def chain_hanging_1_5m():
    st=.0555; m=9
    def segm(k): 
        def f(g): [link(g,V(0,0,-.028-st*i),(i+k*m)%2==0) for i in range(m)]
        return f
    root=Node('ChainHanging',lambda g:(box(g,(0,0,.030),(.09,.09,.012),'rust'),ring(g,(0,0,.012),'x',.016,.006,'rust',O1,12,6),bolts(g,[(x,y,.024) for x in(-.03,.03) for y in(-.03,.03)],(0,0,-1)))); cur=root
    for k in range(3): n=rotnode(f'ChainSegment{k+1}',segm(k),(0,0,0 if k==0 else -st*m),(1,0,0),[-60,60]); cur.add(n); cur=n
    def hook(g): cyl(g,(0,0,-.075),(0,0,-.02),.012,'steel',O1,10); a=np.linspace(np.pi*.5,-np.pi*.95,14); tube(g,[(0,0,-.07)]+[(.045*np.cos(t),0,-.135+.045*np.sin(t)) for t in a],[.013,.016,.017,.013,.006],'steel',O1,10); ring(g,(0,0,-.012),'y',.016,.006,'rust',O1,12,6)
    cur.add(rotnode('Hook',hook,(0,0,-st*m),(0,1,0),[-180,180])); return root
@prop(sub='props')
def chain_pile():
    def f(g):
        n=(70,40,16)[K.Q]; q=rng(4); t=np.linspace(0,1,n); a=t*21; R=.02+.20*np.sqrt(t)*(1+.18*np.sin(a*1.7)); p=np.stack([R*np.cos(a),R*np.sin(a),.012+.075*(1-t)**1.2+.012*q.random(n)],1)
        for i in range(n-1): d=p[i+1]-p[i]; h=Geo(); link(h,V(0,0,0),i%2==0,h=.034 if K.Q==0 else .05); g.merge(h,frame_z(d+V(1e-4,0,0)),(p[i]+p[i+1])/2)
    return Node('ChainPile',f)
# ================================================================== lamps
@prop(sub='props')
def lamp_bulkhead_cage():
    def f(g): lathe(g,[(0,0),(.085,0),(.088,-.01),(.088,-.045),(.075,-.055),(0,-.055)],(0,0,0),'z','paint',GY,20); [box(g,(s*.10,0,-.012),(.05,.04,.012),'paint',GY) for s in(-1,1)]; bolts(g,[(s*.11,0,-.018) for s in(-1,1)],(0,0,-1)); cyl(g,(.08,0,-.028),(.135,0,-.028),.014,'steel',O1,10); tube(g,[(.13,0,-.028),(.18,0,-.024),(.21,0,.0)],.008,'rubber',O1,7); ring(g,(0,0,-.066),'z',.078,.007,'steel',O1,22,6)
    def cage(g):
        for i in range(6): a=i*np.pi/3; d=V(np.cos(a),np.sin(a),0); tube(g,[d*.078+V(0,0,-.066),d*.080+V(0,0,-.12),d*.066+V(0,0,-.17),d*.030+V(0,0,-.200),V(0,0,-.206)],.0042,'steel',O1,6)
        ring(g,(0,0,-.125),'z',.080,.004,'steel',O1,20,5); ring(g,(0,0,-.17),'z',.066,.004,'steel',O1,18,5)
    return Node('LampBulkhead',f,extra=dict(light_offset=[0,-.12,0]),col=[((0,0,-.1),(.18,.18,.2))]).add(Node('Cage',cage),Node('Glass',lambda g:lathe(g,[(.064,-.055),(.066,-.11),(.056,-.155),(.030,-.182),(0,-.188)],(0,0,0),'z','glass',O1,18)),Node('Bulb',lambda g:lathe(g,[(0,-.055),(.013,-.055),(.014,-.085),(.024,-.105),(.027,-.125),(.018,-.145),(0,-.151)],(0,0,0),'z','paint',(1.25,1.2,1.05),14),extra=dict(note='set emission here when the lamp is on')))
@prop(sub='props')
def lamp_fluorescent():
    def f(g): extrude(g,[(-.06,0),(.06,0),(.085,-.03),(.085,-.045),(-.085,-.045),(-.085,-.03)],1.24,(0,0,0),np.stack([V(-1,0,0),V(0,0,1),V(0,1,0)],1),'paint',GY,n=(6,4,2)[K.Q]); [box(g,(0,s*.635,-.035),(.18,.03,.09),'paint',GY) for s in(-1,1)]; [box(g,(0,y,.012),(.05,.07,.024),'rust') for y in(-.4,.4)]; [box(g,(x,s*.60,-.066),(.022,.03,.04),'rubber') for x in(-.035,.035) for s in(-1,1)]; [tube(g,[(-.082,y,-.045),(-.07,y,-.09),(0,y,-.108),(.07,y,-.09),(.082,y,-.045)],.0032,'steel',O1,5) for y in np.linspace(-.5,.5,6)] if K.Q<2 else 0
    tb=lambda x:(lambda g:cyl(g,(x,-.60,-.066),(x,.60,-.066),.013,'paint',(1.2,1.25,1.2),12))
    return Node('LampFluorescent',f,extra=dict(light_offset=[0,-.08,0]),col=[((0,0,-.04),(.18,1.3,.12))]).add(Node('Tube1',tb(-.035)),Node('Tube2',tb(.035)))
@prop(sub='props')
def lamp_floor_work():
    def f(g): [tube(g,[(s*.16,-.12,.012),(s*.16,.14,.012),(s*.16,.16,.02),(s*.15,.02,.34)],.011,'paint',YE,8) for s in(-1,1)]; [cyl(g,(-.16,y,.012),(.16,y,.012),.010,'paint',YE,8) for y in(-.11,.13)]; tube(g,[(-.15,.02,.34),(0,.02,.42),(.15,.02,.34)],.013,'paint',YE,8)
    def h(g): lathe(g,[(0,-.09),(.05,-.09),(.07,-.05),(.115,.03),(.122,.045),(.122,.055),(.112,.055),(.06,-.03),(0,-.04)],(0,0,0),'y','paint',YE,22); [cyl(g,(s*.11,0,0),(s*.155,0,0),.016,'steel',O1,10) for s in(-1,1)]; [tube(g,[(x,.056,-np.sqrt(max(.0144-x*x,0))),(x,.066,0),(x,.056,np.sqrt(max(.0144-x*x,0)))],.003,'steel',O1,5) for x in(-.06,0,.06)] if K.Q<2 else 0; tube(g,[(0,-.09,0),(.02,-.15,-.05),(.05,-.17,-.16),(.10,-.16,-.255),(.3,-.24,-.262)],.007,'rubber',O1,7)
    return Node('LampFloor',f,col=[((0,0,.17),(.34,.3,.34))]).add(rotnode('Head',h,(0,.02,.28),(1,0,0),[-60,90]).add(Node('Glass',lambda g:lathe(g,[(0,.050),(.112,.050)],(0,0,0),'y','glass',O1,20))))
# ================================================================== electrics
def panel_box(g,w,h,d,col,z0=0,t=.012,mat='paint'):
    """open-front cabinet, front = +Y"""
    box(g,(0,-d/2+t/2,z0+h/2),(w-2*t+.002,t,h-2*t+.002),mat,col); [box(g,(s*(w/2-t/2),0,z0+h/2),(t,d,h),mat,col) for s in(-1,1)]; [box(g,(0,0,z0+z),(w-2*t+.002,d-.002,t),mat,col) for z in(t/2,h-t/2)]
def door(w,h,col,plates=(),louv=True,hs=1,handle=True,mat='paint'):
    """hinge on local x=0; the leaf extends to x=hs*w"""
    def f(g):
        box(g,(hs*w/2,0,0),(w-.006,.016,h-.006),mat,col,ch=.004); box(g,(hs*w/2,.010,0),(w-.10,.008,h-.10),mat,col,ch=.004)
        if louv and K.Q<2: [box(g,(hs*w/2,.016,-h/2+.12+i*.028),(w*.5,.010,.013),mat,col,rx(-25),.002) for i in range(5)]
        [cyl(g,(0,.010,z-.03),(0,.010,z+.03),.009,'steel',O1,8) for z in(-h*.36,h*.36)]
        if handle: cyl(g,(hs*(w-.05),.008,0),(hs*(w-.05),.032,0),.014,'steel',O1,12); box(g,(hs*(w-.05),.036,-.028),(.018,.010,.085),'rubber')
        for c,x,z,pw,ph in plates: plate(g,(hs*x,.0155,z),pw,ph,CE[c],FACE['front'])
    return f
@prop(sub='machinery')
def electrical_panel():
    w,h,d=.70,1.05,.26
    def f(g):
        panel_box(g,w,h,d,GR); box(g,(0,-.09,h/2),(w-.08,.012,h-.10),'paint',CR); 
        for i in range(3): x=-.21+.21*i; box(g,(x,-.055,.80),(.13,.075,.17),'rubber',O1,ch=.008); [cyl(g,(x+k*.036,-.05,.885),(x+k*.036,-.05,.955),.005,'steel',(1.5,.8,.45),7) for k in(-1,0,1)] if K.Q<2 else 0
        for i in range(6): x=-.25+.10*i; cyl(g,(x,-.084,.50),(x,-.02,.50),.020,'paint',CR,12); cyl(g,(x,-.02,.50),(x,-.012,.50),.013,'steel',O1,10)
        [box(g,(0,-.07,z),(.54,.025,.010),'steel',(1.5,.8,.45)) for z in(.62,.38,.34)]; q=rng(3)
        for i in range((9,5,0)[K.Q]): x=-.25+.062*i; tube(g,[(x,-.07,.335),(x+q.normal(0,.02),-.04+q.normal(0,.01),.25),(x*.6,-.05,.15),(x*.35,-.06,.02)],.005,'rubber',[(1,1,1),(4,1.,.8),(1.2,2.2,3.5),(3.8,3.2,.8)][i%4],6)
        [cyl(g,(x,0,-.08),(x,0,.02),.026,'steel',O1,12) for x in(-.18,0,.18)]; [tube(g,[(x,0,-.06),(x,.0,-.3),(x*1.1,-.03,-.6)],.015,'rubber',O1,8) for x in(-.18,0,.18)]; [box(g,(x,-d/2-.012,z),(.05,.024,.05),'rust') for x in(-.3,.3) for z in(.1,.95)]
    lever=lambda g:(box(g,(0,.010,0),(.045,.022,.045),'rubber'),cyl(g,(0,.018,0),(0,.075,.05),.008,'steel',O1,8),lathe(g,[(0,0),(.013,.004),(.015,.02),(.010,.034),(0,.038)],(0,.07,.045),(0,.75,.66),'rubber',(6,1.,.8),12))
    n=Node('ElectricalPanel',f,col=[((0,0,h/2),(w,d,h))])
    for i in range(3): n.add(rotnode(f'Breaker{i+1}',lever,(-.21+.21*i,-.02,.80),(1,0,0),[-70,0]))
    return n.add(rotnode('Door',door(w,h-.01,GR,[('hv',.35,.28,.36,.12),('panel',.35,.08,.28,.14)]),(-w/2,d/2+.008,h/2),(0,0,1),[0,125],col=[((w/2,.005,0),(w,.03,h))]))
def dial_unit(g,cell,s,p,F='front'): R=FACE[F]; lathe(g,[(s*.56,-.02),(s*.56,.012),(s*.52,.018),(s*.485,.012),(s*.485,.004)],p,R[:,2],'rubber',O1,24); plate(g,np.asarray(p)+R[:,2]*.004,s*.96,s*.96,CE[cell],R)
def needle(s): return lambda g:(box(g,(0,.001,s*.17),(s*.018,.0015,s*.46),'rubber',(3,.5,.4),ch=0),cyl(g,(0,0,0),(0,.004,0),s*.035,'steel',O1,8))
@prop(sub='machinery')
def switchboard():
    """free-standing control board 1970s: meters, knife switch, indicator lamps"""
    w,h,d=1.6,1.95,.45
    def f(g):
        panel_box(g,w,h,d,GR); box(g,(0,d/2-.012,h/2),(w-.02,.012,h-.02),'paint',GR); box(g,(0,0,.05),(w+.02,d+.02,.10),'steel',BK); [box(g,(x,d/2+.001,h/2),(.012,.010,h-.1),'steel') for x in(-.27,.27)]
        [dial_unit(g,c,.20,(x,d/2+.006,1.62)) for c,x in(('amp',-.62),('amp',-.38),('volt',.38),('volt',.62))]; dial_unit(g,'volt',.30,(0,d/2+.006,1.60)); plate(g,(0,d/2+.0062,1.32),.44,.22,CE['panel'],FACE['front']); plate(g,(-.53,d/2+.0062,.45),.40,.133,CE['hv'],FACE['front']); plate(g,(.53,d/2+.0062,.45),.40,.16,CE['nosw'],FACE['front'])
        for i in range(8): x=(-.68+i*.10) if i<4 else(.38+(i-4)*.10); lathe(g,[(.022,0),(.022,.010),(.016,.014)],(x,d/2-.004,1.40),'y','steel',O1,14); lathe(g,[(.015,.008),(.014,.020),(.008,.027),(0,.029)],(x,d/2-.004,1.40),'y','paint',[(1.3,.15,.1),(.2,.9,.3),(1.2,.8,.15),(.9,.9,.85)][i%4],12)
        for x in(-.53,.53): box(g,(x,d/2+.012,1.02),(.36,.03,.36),'rubber',O1,ch=.006); [box(g,(x+k*.10,d/2+.034,z),(.022,.03,.05),'steel',(1.5,.8,.45)) for k in(-1,0,1) for z in(.92,1.13)]
        [plate(g,(-.10+.20*i,d/2+.0062,1.09),.12,.06,CE[c],FACE['front']) for i,c in enumerate(('start','stop'))]; [box(g,(0,-d/2+.1,h+.05),(.12,.12,.10),'steel')]; [tube(g,[(x,-.1,h+.08),(x,-.1,h+.5)],.018,'rubber',O1,8) for x in(-.03,.03)]
    knife=lambda g:([box(g,(k*.10,.028,.10),(.012,.010,.22),'steel',(1.5,.8,.45)) for k in(-1,0,1)],box(g,(0,.030,.20),(.25,.018,.022),'rubber'),cyl(g,(0,.035,.20),(0,.13,.215),.012,'rubber',O1,10))
    but=lambda c:(lambda g:lathe(g,[(.022,0),(.022,.014),(.019,.018),(0,.018)],(0,0,0),'y','paint',c,14))
    n=Node('Switchboard',f,col=[((0,0,h/2),(w,d,h))]); [n.add(rotnode(f'KnifeSwitch{i+1}',knife,(x,d/2+.03,.92),(1,0,0),[-95,0])) for i,x in enumerate((-.53,.53))]; n.add(Node('ButtonStart',but((.2,.7,.3)),(-.10,d/2,1.02),extra=dict(press_axis=[0,0,1],travel_m=.008)),Node('ButtonStop',but((1.,.1,.08)),(.10,d/2,1.02),extra=dict(press_axis=[0,0,1],travel_m=.008))); n.add(rotnode('Needle',needle(.30),(0,d/2+.014,1.60),(0,1,0),[-70,70])); return n
@prop(sub='machinery')
def generator():
    def f(g):
        for s in(-1,1): extrude(g,[(-.03,-.06),(.03,-.06),(.03,-.048),(-.018,-.048),(-.018,.048),(.03,.048),(.03,.06),(-.03,.06)],2.3,(s*.32,0,.06),np.stack([V(-s,0,0),V(0,0,1),V(0,s,0)],1),'rust')
        [box(g,(0,y,.085),(.64,.08,.06),'rust') for y in(-1.0,-.35,.35,1.0)]
        # diesel block
        box(g,(0,-.28,.46),(.40,.92,.46),'paint',GR,ch=.02); box(g,(0,-.28,.20),(.30,.86,.14),'paint',GR,ch=.03); box(g,(0,-.28,.72),(.27,.90,.10),'paint',GR,ch=.02)
        for i in range(4):
            y=-.60+.215*i; box(g,(0,y,.80),(.23,.17,.09),'paint',GR,ch=.018); bolts(g,[(x,y+k*.06,.845) for x in(-.08,.08) for k in(-1,1)],(0,0,1),r=.008); cyl(g,(-.05,y,.84),(-.05,y,.90),.012,'steel',O1,8); tube(g,[(-.05,y,.89),(-.12,y,.92),(-.235,y+.02,.86),(-.245,-.30,.62)],.005,'steel',O1,6); tube(g,[(.13,y,.70),(.22,y,.70),(.255,y,.74)],.030,'rust',O1,10); [box(g,(.203,y,.40+.05*j),(.012,.16,.018),'paint',GR) for j in range(4)] if K.Q<1 else 0
        cyl(g,(.265,-.68,.74),(.265,.10,.74),.042,'rust',O1,16); tube(g,[(.265,.08,.74),(.265,.17,.76),(.265,.20,.86),(.265,.20,1.30)],.036,'rust',O1,14); cyl(g,(.265,.20,1.02),(.265,.20,1.24),.070,'rust',O1,18); box(g,(-.255,-.42,.55),(.11,.36,.14),'steel',O1,ch=.012); cyl(g,(-.27,-.05,.42),(-.27,-.05,.62),.055,'paint',YE,16); cyl(g,(-.20,.02,.86),(.02,.02,.86),.085,'paint',GY,18)
        # radiator
        box(g,(0,-.93,.58),(.60,.10,.74),'paint',GR,ch=.012); box(g,(0,-.93,.98),(.56,.13,.09),'paint',GR,ch=.025); cyl(g,(0,-.93,1.02),(0,-.93,1.06),.035,'steel',O1,14); [box(g,(0,-.984,.28+.034*i),(.50,.006,.006),'steel') for i in range((18,9,0)[K.Q])]; tube(g,[(.15,-.90,.94),(.15,-.80,.92),(.10,-.72,.82)],.026,'rubber',O1,10)
        # bell housing + alternator
        cyl(g,(0,.18,.46),(0,.32,.46),.25,'paint',GR,26,.015); lathe(g,[(0,.32),(.22,.32),(.235,.36),(.235,.92),(.20,.98),(.09,1.0),(0,1.0)],(0,0,.46),'y','paint',BL,28)
        [box(g,(.237*np.cos(a),.64,.46+.237*np.sin(a)),(.014,.50,.020),'paint',BL,ry(-np.degrees(a)),.003) for a in np.arange(0,2*np.pi,np.pi/8)] if K.Q<2 else 0; [box(g,(s*.16,.64,.18),(.07,.46,.12),'paint',BL) for s in(-1,1)]; box(g,(0,.62,.78),(.26,.34,.16),'paint',GY,ch=.01); plate(g,(.1302,.62,.78),.24,.12,CE['gen'],FACE['right'])
        # control box
        [box(g,(s*.16,1.02,.70),(.03,.03,1.1),'rust') for s in(-1,1)]; box(g,(0,1.02,1.12),(.48,.16,.42),'paint',GR,ch=.01); [dial_unit(g,c,.13,(x,1.102,1.21)) for c,x in(('amp',-.15),('volt',0),('mpa',.15))]; [plate(g,(x,1.1005,1.09),.09,.045,CE[c],FACE['front']) for c,x in(('start',-.08),('stop',.08))]
        # fuel tank
        cyl(g,(-.10,-.05,1.16),(-.10,.62,1.16),.15,'paint',YE,24,.02); [box(g,(s*.12-.10,y,.93),(.03,.03,.34),'rust') for s in(-1,1) for y in(.05,.52)]; tube(g,[(-.10,.0,1.01),(-.16,-.02,.92),(-.27,-.05,.64)],.007,'rubber',O1,6)
    def fan(g): cyl(g,(0,-.02,0),(0,.05,0),.05,'steel',O1,14); cyl(g,(0,.03,0),(0,.07,0),.085,'rust',O1,18); [box(g,(.13*np.cos(a),0,.13*np.sin(a)),(.17,.006,.07),'paint',YE,ry(-np.degrees(a))@rx(28),.002) for a in np.arange(5)*2*np.pi/5]
    but=lambda c:(lambda g:lathe(g,[(.018,0),(.018,.014),(0,.016)],(0,0,0),'y','paint',c,12))
    return Node('Generator',f,col=[((0,.05,.5),(.72,2.3,1.)),((0,.35,1.15),(.5,1.5,.4))]).add(rotnode('Fan',fan,(0,-.82,.52),(0,1,0)),rotnode('Throttle',lambda g:(cyl(g,(-.01,0,0),(.03,0,0),.014,'steel',O1,10),tube(g,[(.025,0,0),(.03,0,.09),(.04,0,.13)],.006,'steel',O1,6),cyl(g,(.036,0,.12),(.044,0,.155),.012,'rubber',O1,8)),(.21,-.10,.60),(1,0,0),[-35,35]),Node('ButtonStart',but((.2,.7,.3)),(-.08,1.10,1.015),extra=dict(press_axis=[0,0,1],travel_m=.006)),Node('ButtonStop',but((1.,.1,.08)),(.08,1.10,1.015),extra=dict(press_axis=[0,0,1],travel_m=.006)))
@prop(sub='machinery')
def pump():
    def f(g):
        for s in(-1,1): extrude(g,[(-.025,-.04),(.025,-.04),(.025,-.03),(-.015,-.03),(-.015,.03),(.025,.03),(.025,.04),(-.025,.04)],1.25,(s*.17,0,.04),np.stack([V(-s,0,0),V(0,0,1),V(0,s,0)],1),'rust')
        [box(g,(0,y,.085),(.42,.10,.02),'rust') for y in(-.45,.0,.45)]
        # volute
        n=(26,16,9)[K.Q]; t=np.linspace(0,2*np.pi,n); r=np.linspace(.055,.092,n); tube(g,np.stack([-(.135+r*.35)*np.cos(t),0*t-.42,.33+(.135+r*.35)*np.sin(t)],1),r,'paint',GR,14,step=0); lathe(g,[(0,-.10),(.13,-.095),(.19,-.05),(.19,.05),(.13,.075),(.07,.12),(.055,.16),(0,.16)],(0,-.42,.33),'y','paint',GR,24)
        cyl(g,(0,-.62,.33),(0,-.50,.33),.062,'paint',GR,18); flange(g,(0,-.63,.33),V(0,1,0),.115,mat='paint',col=GR); cyl(g,(-.165,-.42,.33),(-.165,-.42,.60),.052,'paint',GR,16); flange(g,(-.165,-.42,.61),V(0,0,1),.10,mat='paint',col=GR); box(g,(0,-.42,.13),(.24,.12,.10),'paint',GR,ch=.015); box(g,(0,-.17,.20),(.12,.20,.24),'paint',GR,ch=.02); cyl(g,(0,-.29,.33),(0,-.08,.33),.055,'paint',GR,18)
        # motor
        cyl(g,(0,.06,.33),(0,.52,.33),.155,'paint',BL,26,.012); [box(g,(.165*np.cos(a),.29,.33+.165*np.sin(a)),(.030,.40,.006),'paint',BL,ry(-np.degrees(a)),.001) for a in np.linspace(-.6,np.pi+.6,(22,11,0)[K.Q])]; cyl(g,(0,.52,.33),(0,.60,.33),.165,'paint',BL,26,.02); [box(g,(s*.12,y,.13),(.06,.09,.09),'paint',BL) for s in(-1,1) for y in(.14,.44)]; box(g,(.0,.27,.52),(.15,.16,.09),'paint',GY,ch=.008); tube(g,[(.07,.27,.52),(.16,.28,.53),(.26,.34,.35),(.30,.5,.02)],.012,'rubber',O1,8); plate(g,(.0755,.27,.52),.12,.06,CE['pump'],FACE['right'])
        lathe(g,[(.013,0),(.013,.06),(.0,.06)],(.0,-.42,.51),'z','steel',O1,10); dial_unit(g,'mpa',.11,(0,-.395,.62)); cyl(g,(0,-.42,.62),(0,-.395,.62),.055,'rubber',O1,18); [ring(g,(0,y,.33),'y',.12,.006,'paint',YE,20,6) for y in(-.055,.035)] if K.Q<2 else 0
    cp=lambda g:(cyl(g,(0,-.055,0),(0,-.006,0),.075,'steel',O1,20),cyl(g,(0,.006,0),(0,.055,0),.075,'steel',O1,20),cyl(g,(0,-.09,0),(0,.09,0),.022,'steel',O1,12),[cyl(g,(.053*np.cos(a),-.06,.053*np.sin(a)),(.053*np.cos(a),.06,.053*np.sin(a)),.009,'rubber',O1,7) for a in np.arange(6)*np.pi/3])
    return Node('Pump',f,col=[((0,0,.3),(.46,1.3,.6))]).add(rotnode('Coupling',cp,(0,-.005,.33),(0,1,0)),rotnode('Needle',needle(.11),(0,-.386,.62),(0,1,0),[-135,135]))
# ================================================================== doors, storage
@prop(sub='machinery')
def door_blast():
    """hermetic steel door 1.0 x 2.0 m, spoked wheel drives the dogs"""
    W,H=1.0,2.0
    def f(g):
        for s in(-1,1): box(g,(s*(W/2+.09),0,(H+.04)/2),(.18,.22,H+.04),'rust',(.8,.8,.8),ch=.012); bolts(g,[(s*(W/2+.13),.11,z) for z in np.linspace(.2,H,7)],(0,1,0),r=.013,h=.012)
        box(g,(0,0,H+.13),(W+.36,.22,.18),'rust',(.8,.8,.8),ch=.012); box(g,(0,0,.03),(W+.02,.22,.06),'rust',(.8,.8,.8),ch=.012); [cyl(g,(-W/2-.055,.125,z-.09),(-W/2-.055,.125,z-.005),.028,'steel',O1,12) for z in(.40,1.75)]; plate(g,(0,.1105,H+.13),.62,.10,CE['haz'],FACE['front'])
        [box(g,(W/2+.03,.11,z),(.05,.05,.12),'steel',O1,ch=.006) for z in(.45,1.05,1.65)]
    def leaf(g):
        w=W-.02; x=w/2+.055; box(g,(x,0,0),(w,.075,H-.03),'paint',GR,ch=.012); box(g,(x,.045,0),(w-.14,.02,H-.17),'paint',GR,ch=.01)
        [box(g,(x,.065,z),(w-.16,.03,.055),'paint',GR,ch=.006) for z in(-.62,.62)]; [box(g,(x+s*.30,.062,0),(.05,.024,H-.3),'paint',GR,ch=.005) for s in(-1,1)]; [box(g,(.03,.012,z),(.16,.05,.08),'steel',O1,ch=.008) for z in(-.615,.735)]; [cyl(g,(0,0,z-.045),(0,0,z+.045),.027,'steel',O1,12) for z in(-.615,.735)]
        lathe(g,[(.09,.0),(.09,.03),(.07,.04),(.035,.05),(.03,.075),(0,.075)],(x,.05,.0),'y','paint',GR,20); lathe(g,[(.105,.05),(.105,.075),(.095,.082),(.080,.078),(.080,.058)],(x,.0,.40),'y','steel',O1,22); plate(g,(x,.0835,-.36),.46,.153,CE['hv'],FACE['front']) if K.Q<9 else 0; n=(16,10,0)[K.Q]; bolts(g,[(x+s*(w/2-.035),.0375,z) for s in(-1,1) for z in np.linspace(-.9,.9,n//2)],(0,1,0),r=.009) if n else 0
    dog=lambda g:(cyl(g,(0,-.01,0),(0,.05,0),.022,'steel',O1,12),box(g,(.055,.035,0),(.15,.022,.036),'steel',O1,ch=.005))
    l=rotnode('Leaf',leaf,(-W/2-.055,.125,1.02),(0,0,1),[0,110],col=[((W/2+.045,0,0),(W-.02,.10,H-.03))]); x=(W-.02)/2+.055
    l.add(Node('WheelMount',None,(x,.13,0),R=rx(-90)).add(rotnode('Wheel',lambda g:handwheel(g,.19,.013,5,'steel',O1,.03),(0,0,0),(0,0,1),[0,540])),Node('WindowGlass',lambda g:lathe(g,[(0,.066),(.082,.066)],(x,0,.40),'y','glass',O1,20))); [l.add(rotnode(f'Dog{i+1}',dog,(W-.055,.05,z),(0,1,0),[-90,0])) for i,z in enumerate((-.57,.03,.63))]
    return Node('DoorBlast',f,col=[((-W/2-.09,0,1.1),(.18,.22,2.2)),((W/2+.09,0,1.1),(.18,.22,2.2)),((0,0,H+.13),(W+.36,.22,.18))]).add(l)
@prop(sub='props')
def door_service():
    W,H=.85,1.95
    def f(g): [box(g,(s*(W/2+.035),0,H/2),(.07,.13,H),'paint',GY) for s in(-1,1)]; box(g,(0,0,H+.035),(W+.14,.13,.07),'paint',GY); box(g,(0,0,.008),(W,.12,.016),'steel')
    def lf(g): door(W,H-.03,BL,[('nosw',W/2,.45,.34,.14)],True,1,False)(g); box(g,(W-.075,.024,0),(.05,.012,.20),'steel')
    hd=lambda g:(cyl(g,(0,0,0),(0,.05,0),.011,'steel',O1,10),tube(g,[(0,.045,0),(-.03,.05,0),(-.12,.05,-.004)],.0095,'steel',O1,8))
    return Node('DoorService',f,col=[((-W/2-.035,0,1),(.07,.13,2)),((W/2+.035,0,1),(.07,.13,2)),((0,0,H+.035),(1,.13,.07))]).add(rotnode('Leaf',lf,(-W/2,.03,H/2+.01),(0,0,1),[0,115],col=[((W/2,0,0),(W,.04,H-.03))]).add(rotnode('Handle',hd,(W-.075,.028,.02),(0,1,0),[-45,0])))
@prop(sub='props')
def crate_explosives():
    L,W,H=.62,.40,.26
    def f(g):
        q=rng(5); c=lambda:tuple([.80+.3*q.random()]*3); box(g,(0,0,.018),(L,W,.018),'wood',c(),grain=0)
        for s in(-1,1): [box(g,(0,s*(W/2-.009),.028+.058+z),(L,.018,.112),'wood',c(),ch=.003,grain=0) for z in(0,.116)]; [box(g,(s*(L/2-.009),0,.028+.058+z),(.018,W-.036,.112),'wood',c(),ch=.003,grain=1) for z in(0,.116)]; [box(g,(k*.21,s*(W/2+.008),.142),(.05,.016,.23),'wood',c(),ch=.003,grain=2) for k in(-1,1)]; tube(g,[(s*(L/2+.004),-.07,.17),(s*(L/2+.02),-.05,.15),(s*(L/2+.024),0,.135),(s*(L/2+.02),.05,.15),(s*(L/2+.004),.07,.17)],.008,'wood',(1.4,1.3,1.1),6)
        plate(g,(0,W/2+.0005,.142),.30,.15,CE['ammo'],FACE['front']); bolts(g,[(k*.21+j*.012,W/2+.016,z) for k in(-1,1) for j in(-1,1) for z in(.06,.22)],(0,1,0),r=.003,h=.002)
    def lid(g): q=rng(8); [box(g,(0,.066+.132*i,.009),(L+.01,.128,.018),'wood',tuple([.8+.3*q.random()]*3),ch=.003,grain=0) for i in range(3)]; [box(g,(k*.21,.198,.026),(.05,.37,.016),'wood',ch=.003,grain=1) for k in(-1,1)]; [box(g,(k*.21,.39,.0),(.035,.012,.07),'rust') for k in(-1,1)]
    return Node('CrateExplosives',f,col=[((0,0,.13),(L,W,.26))]).add(rotnode('Lid',lid,(0,-W/2,.262),(1,0,0),[0,110],col=[((0,W/2,.015),(L,W,.03))]))
@prop(sub='props')
def crate_large():
    S=.80
    def f(g):
        q=rng(15)
        for F in('front','back','left','right'):
            R=FACE[F]; n=R[:,2]; u=R[:,0]; c=V(0,0,S/2)
            [box(g,c+n*(S/2-.03)+u*(-.32+.16*i),(.152,S-.04,.020),'wood',tuple([.7+.35*q.random()]*3),R,.003,grain=1) for i in range(5)]; [box(g,c+n*(S/2-.01)+V(0,0,z),(S if F in('front','back') else S-.044,.09,.022),'wood',tuple([.8+.3*q.random()]*3),R,.004,grain=0) for z in(-S/2+.05,S/2-.05)]; a=1 if F in('front','left') else -1; box(g,c+n*(S/2-.01),(.085,.92,.018),'wood',tuple([.8+.3*q.random()]*3),R@rz(45*a),.004,grain=1) if K.Q<2 else 0
            bolts(g,[c+n*(S/2)+u*x+V(0,0,z) for x in(-.35,.35) for z in(-.35,.35)],n,r=.005,h=.003)
        [box(g,(0,-.33+.165*i,S-.012),(S,.158,.022),'wood',tuple([.7+.35*q.random()]*3),ch=.003,grain=0) for i in range(5)]; box(g,(0,0,.03),(S-.06,S-.06,.02),'wood'); plate(g,(0,.4015,.70),.26,.065,CE['load'],FACE['front'])
    return Node('CrateLarge',f,col=[((0,0,.4),(.82,.82,.8))])
@prop(sub='props')
def locker_double():
    w,h,d=.80,1.85,.48
    def f(g): panel_box(g,w,h,d,BL,.08); box(g,(0,0,.08+h/2),(.014,d,h),'paint',BL); [box(g,(s*.2,0,.08+z),(.37,d-.03,.012),'paint',BL) for s in(-1,1) for z in(1.5,.25)]; [box(g,(x,y,.04),(.05,.05,.08),'steel') for x in(-.36,.36) for y in(-.2,.2)]; [cyl(g,(s*.36,0,1.42),(s*.04,0,1.42),.009,'steel',O1,8) for s in(-1,1)]
    n=Node('LockerDouble',f,col=[((0,-.22,1.),(w,.04,h)),((-.39,0,1.),(.03,d,h)),((.39,0,1.),(.03,d,h)),((0,0,1.93),(w,d,.03)),((0,0,.1),(w,d,.05))])
    for i,s in enumerate((-1,1)): n.add(rotnode(f'Door{i+1}',door(.395,h-.03,BL,(),True,-s),(s*.40,d/2+.008,.08+h/2),(0,0,1),[0,120] if s<0 else[-120,0],col=[((-s*.2,0,0),(.39,.03,h-.03))]))
    return n
@prop(sub='props')
def barrel():
    def f(g): lathe(g,[(0,.03),(.27,.03),(.275,.0),(.288,.0),(.288,.015),(.284,.03),(.284,.27),(.294,.285),(.284,.30),(.284,.57),(.294,.585),(.284,.60),(.284,.845),(.288,.86),(.288,.875),(.275,.875),(.27,.850),(0,.850)],(0,0,0),'z','paint',YE,30); cyl(g,(.17,0,.85),(.17,0,.868),.030,'steel',O1,12); cyl(g,(-.18,.05,.85),(-.18,.05,.862),.017,'steel',O1,10)
    return Node('Barrel',f,col=[((0,0,.44),(.52,.52,.88))])
@prop(sub='props')
def shelf_metal():
    def f(g): [angle(g,V(sx*.5,sy*.2,0),V(sx*.5,sy*.2,1.9),.04,.004,'paint',GY,{(1,1):180,(-1,1):270,(-1,-1):0,(1,-1):90}[sx,sy]) for sx in(-1,1) for sy in(-1,1)]; [(box(g,(0,0,z),(.99,.39,.010),'paint',GY),box(g,(0,.195,z-.018),(.98,.006,.035),'paint',GY),box(g,(0,-.195,z-.018),(.98,.006,.035),'paint',GY)) for z in(.15,.70,1.25,1.80)]; [beam(g,(s*.5,-.19,.3),(s*.5,.19,1.1),.004,.025,'paint',GY,.001) for s in(-1,1)]
    return Node('ShelfMetal',f,col=[((0,0,z),(1,.4,.03)) for z in(.15,.7,1.25,1.8)])
# ================================================================== hoist cage
@prop(sub='machinery')
def lift_cage():
    W,D,H=1.5,1.9,2.25
    def f(g):
        for sx in(-1,1):
            for sy in(-1,1): angle(g,V(sx*W/2,sy*D/2,0),V(sx*W/2,sy*D/2,H),.075,.008,'rust',O1,{(1,1):180,(-1,1):270,(-1,-1):0,(1,-1):90}[sx,sy])
        for z in(.05,1.1,H-.04): [box(g,(s*(W/2-.012),0,z),(.02,D-.042,.08),'rust') for s in(-1,1)]; 
        [box(g,(0,s*(D/2-.01),z),(W,.02,.10),'rust') for s in(-1,1) for z in(.05,H-.05)]
        [box(g,(x,0,.018),(.06,D-.042,.05),'rust') for x in(-.5,0,.5)]; n=8; [box(g,(0,-D/2+D*(i+.5)/n,.062),(W-.03,D/n-.006,.030),'wood',tuple([.6+.3*((i*7)%5)/5]*3),ch=.004,grain=0) for i in range(n)]
        # side sheets below, expanded mesh above
        for s in(-1,1):
            box(g,(s*(W/2-.004),0,.57),(.004,D-.06,.98),'paint',GR,ch=.001); 
            for k in range((13,8,4)[K.Q]):
                y=-D/2+.05+(D-.1)*k/((13,8,4)[K.Q]-1); cyl(g,(s*(W/2-.012),y,1.12),(s*(W/2-.012),y,H-.08),.006,'steel',O1,6)
            [cyl(g,(s*(W/2-.012),-D/2+.03,z),(s*(W/2-.012),D/2-.03,z),.006,'steel',O1,6) for z in(1.4,1.7,1.98)]
        # roof, bonnet, rope attachment
        [box(g,(s*W/4,0,H+.03),(W/2+.02,D+.04,.010),'paint',GR,ry(s*7),.001) for s in(-1,1)]; box(g,(0,0,H+.10),(.12,D+.02,.08),'rust'); [box(g,(s*.035,0,H+.24),(.016,.14,.34),'steel') for s in(-1,1)]; cyl(g,(-.07,0,H+.34),(.07,0,H+.34),.022,'steel',O1,12); lathe(g,[(.02,.30),(.05,.36),(.05,.44),(.025,.60),(.015,.62)],(0,0,H),'z','steel',O1,14); cyl(g,(0,0,H+.6),(0,0,H+1.6),.0145,'steel',(.7,.7,.7),10); [tube(g,[(sx*(W/2-.05),sy*(D/2-.1),H+.02),(sx*.3,sy*.4,H+.35),(sx*.03,0,H+.40)],.009,'steel',O1,6) for sx in(-1,1) for sy in(-1,1)]
        # guide shoes
        [box(g,(s*(W/2+.06),0,z),(.10,.16,.20),'steel',O1,ch=.012) for s in(-1,1) for z in(.25,H-.2)]
        cyl(g,(-W/2+.09,-.55,1.05),(-W/2+.09,.75,1.05),.016,'steel',O1,10); box(g,(W/2-.05,.62,1.28),(.07,.20,.26),'paint',GR,ch=.008); plate(g,(W/2-.0855,.62,1.33),.17,.085,CE['lift'],FACE['left']); plate(g,(0,D/2+.0005,H-.05),.60,.09,CE['haz'],FACE['front']); plate(g,(W/2-.0065,-.35,.75),.44,.22,CE['cage'],FACE['left']); lathe(g,[(0,0),(.05,0),(.055,-.02),(.05,-.06),(.03,-.085),(0,-.09)],(0,0,H-.01),'z','paint',(1.2,1.15,1.),14)
    def gate(g):
        w=W/2-.03; [box(g,(w/2,0,z),(w,.03,.035),'paint',YE) for z in(-.62,0,.62)]; [box(g,(x,0,0),(.03,.03,1.27),'paint',YE) for x in(.015,w-.015)]; [cyl(g,(w*(i+1)/6,0,-.62),(w*(i+1)/6,0,.62),.007,'steel',O1,6) for i in range(5)]; [cyl(g,(0,0,z-.04),(0,0,z+.04),.02,'steel',O1,10) for z in(-.5,.5)]
    lev=lambda g:(cyl(g,(-.012,0,0),(.012,0,0),.024,'steel',O1,12),tube(g,[(0,0,0),(-.03,0,.10),(-.035,0,.17)],.008,'steel',O1,7),lathe(g,[(0,0),(.016,.006),(.018,.022),(0,.036)],(-.035,0,.165),'z','rubber',(6,1,.8),12))
    n=Node('LiftCage',f,extra=dict(note='move the whole node along Y; rope top at 3.85 m'),col=[((0,0,.04),(W,D,.08)),((-W/2,0,1.1),(.05,D,2.2)),((W/2,0,1.1),(.05,D,2.2)),((0,0,H+.05),(W,D,.12))])
    for nm,sy in(('Front',1),('Rear',-1)):
        for sd,s in(('L',-1),('R',1)): R=I3 if s<0 else rz(180); n.add(Node(f'Gate{nm}_{sd}_Mount',None,(s*(W/2-.02),sy*(D/2-.03),.80),R).add(rotnode(f'Gate{nm}_{sd}',gate,(0,0,0),(0,0,1),[0,100] if s*sy<0 else[-100,0],col=[((W/4,0,0),(W/2-.03,.04,1.27))])))
    return n.add(rotnode('ControlLever',lev,(W/2-.09,.56,1.20),(0,1,0),[-40,40]))
# ================================================================== Soviet instruments 1970-1980
def knob(r,c=(1,1,1)): return lambda g:(lathe(g,[(r,0),(r,.006),(r*.82,.008),(r*.78,.020),(r*.7,.023),(0,.023)],(0,0,0),'y','rubber',c,16),box(g,(0,.0235,r*.45),(r*.12,.002,r*.6),'paint',(1.3,1.25,1.1),ch=0))
def knobs(n,L): 
    for nm,x,y,z,r in L: n.add(rotnode(nm,knob(r),(x,y,z),(0,1,0),[-150,150]))
    return n
@prop(sub='machinery')
def oscilloscope():
    w,h,d=.26,.34,.46
    def f(g): box(g,(0,-.01,h/2+.02),(w,d,h),'paint',(.52,.56,.52),ch=.012); box(g,(0,d/2-.008,h/2+.02),(w-.012,.014,h-.012),'paint',(.80,.80,.74),ch=.004); lathe(g,[(.072,0),(.072,.014),(.064,.020),(.058,.010)],(-.03,d/2-.002,.255),'y','rubber',O1,26); plate(g,(-.03,d/2+.0022,.255),.112,.098,CE['scope'],FACE['front']); plate(g,(.045,d/2-.0005,.055),.13,.065,CE['osc'],FACE['front']); [box(g,(x,y,.01),(.03,.03,.02),'rubber') for x in(-.1,.1) for y in(-.18,.16)]; tube(g,[(0,-.14,h+.02),(0,-.13,h+.05),(0,.09,h+.05),(0,.10,h+.02)],.009,'rubber',O1,8); [cyl(g,(x,d/2,.10),(x,d/2+.016,.10),.009,'steel',O1,10) for x in(-.10,-.065)]; [box(g,(s*w/2,-.02+.03*i,.22),(.004,.012,.16),'rubber') for s in(-1,1) for i in range(5)] if K.Q<1 else 0
    n=Node('Oscilloscope',f,col=[((0,0,.19),(w,d,h+.03))]); return knobs(n,[(f'Knob{i+1}',x,d/2,z,r) for i,(x,z,r) in enumerate(((.085,.31,.016),(.085,.26,.016),(.085,.205,.020),(-.09,.155,.018),(-.035,.155,.018),(.025,.155,.018),(.085,.15,.018)))])
@prop(sub='props')
def radiometer():
    """field dosimeter in a carry case, with a probe on a cable"""
    def f(g): box(g,(0,0,.062),(.245,.14,.125),'paint',OL,ch=.012); box(g,(0,0,.128),(.235,.13,.010),'rubber',O1,ch=.003); R=FACE['top']@rz(180); lathe(g,[(.050,0),(.050,.012),(.044,.016),(.042,.006)],(-.055,.005,.130),'z','rubber',O1,22); plate(g,(-.055,.005,.1365),.082,.082,CE['rad'],R); plate(g,(.062,.036,.1335),.10,.045,CE['radp'],R); [box(g,(s*.124,0,.10),(.006,.03,.05),'steel') for s in(-1,1)]; tube(g,[(-.124,0,.12),(-.15,.0,.20),(-.10,.02,.27),(.0,.02,.29),(.10,.02,.27),(.15,0,.20),(.124,0,.12)],.006,'wood',(.8,.6,.5),6,flat=.3); a=np.linspace(0,1,(40,22,10)[K.Q]); tube(g,np.vstack([[(.11,.04,.05)],np.stack([.17+.025*np.cos(a*30),.10+.10*a+.025*np.sin(a*30),.012+0*a],1),[(.18,.30,.02)]]),.0045,'rubber',O1,6,step=0); [cyl(g,(.18,.29,.02),(.18,.47,.02),.018,'steel',O1,14),cyl(g,(.18,.47,.02),(.18,.56,.02),.013,'rubber',O1,12)]
    n=Node('Radiometer',f,col=[((0,0,.07),(.25,.15,.14))]); n.add(Node('NeedleMount',None,(-.055,-.012,.138),rx(-90)@np.eye(3)).add(rotnode('Needle',lambda g:box(g,(0,0,-.014),(.0016,.0012,.034),'rubber',(3,.4,.3),ch=0),(0,0,0),(0,1,0),[-60,60]))); n.add(Node('SelectorMount',None,(.062,-.030,.133),rx(90)).add(rotnode('Selector',knob(.018),(0,0,0),(0,1,0),[-120,120]))); return n
@prop(sub='props')
def telephone_mine():
    """cast-iron wall telephone"""
    def f(g): box(g,(0,.055,0),(.24,.11,.34),'paint',(.30,.33,.31),ch=.022); box(g,(0,.0,0),(.28,.016,.38),'paint',(.30,.33,.31),ch=.005); bolts(g,[(x,.008,z) for x in(-.125,.125) for z in(-.17,.17)],(0,1,0)); lathe(g,[(.066,0),(.066,.010),(.058,.014)],(0,.108,-.045),'y','rubber',O1,26); [box(g,(s*.055,.125,.125),(.03,.05,.02),'steel',O1,ch=.004) for s in(-1,1)]; plate(g,(0,.1105,-.140),.10,.034,CE['exit'],FACE['front']); cyl(g,(-.05,.05,-.17),(-.05,.05,-.215),.016,'steel',O1,12); tube(g,[(-.05,.05,-.21),(-.05,.045,-.45)],.009,'rubber',O1,7); [lathe(g,[(.036,0),(.034,.02),(.018,.033),(0,.036)],(s*.045,.05,.17),'z','steel',O1,16) for s in(-1,1)]
    def hs(g): tube(g,[(-.10,.0,.0),(-.05,.018,0),(.05,.018,0),(.10,0,0)],[.013,.016,.016,.013],'rubber',O1,12); [lathe(g,[(0,.0),(.018,.0),(.030,-.022),(.032,-.036),(.026,-.040),(0,-.038)],(s*.105,.008,0),'y','rubber',O1,18) for s in(-1,1)]; p=helix(V(-.10,-.0,-.01),V(-.10,-.06,-.30),.012,(16,9,1)[K.Q],(130,48,6)[K.Q]); tube(g,p,.0026,'rubber',O1,5,step=0)
    crank=lambda g:(cyl(g,(0,0,0),(.03,0,0),.008,'steel',O1,10),box(g,(.03,0,.03),(.008,.016,.075),'steel'),cyl(g,(.03,0,.06),(.075,0,.06),.010,'rubber',O1,10))
    return Node('TelephoneMine',f,col=[((0,.05,0),(.28,.13,.38))]).add(Node('Handset',hs,(0,.155,.140),extra=dict(pickup=True)),rotnode('Dial',lambda g:plate(g,(0,.001,0),.112,.112,CE['dial'],FACE['front']),(0,.1215,-.045),(0,1,0),[-300,0]),rotnode('Crank',crank,(.12,.055,.03),(1,0,0)))
@prop(sub='props')
def loudspeaker(): return Node('Loudspeaker',lambda g:(lathe(g,[(0,-.10),(.035,-.10),(.045,-.02),(.030,.0),(.035,.05),(.06,.12),(.11,.18),(.155,.21),(.160,.215),(.152,.217),(.105,.188),(.05,.12),(0,.06)],(0,.14,0),'y','paint',GY,28),tube(g,[(-.055,.12,0),(-.06,.05,-.03),(-.04,.0,-.05),(.04,0,-.05),(.06,.05,-.03),(.055,.12,0)],.008,'steel',O1,7),box(g,(0,-.004,-.05),(.12,.012,.09),'steel')),col=[((0,.2,0),(.3,.32,.3))])
@prop(sub='props')
def radio_receiver():
    w,h,d=.44,.24,.20
    def f(g): box(g,(0,0,h/2+.01),(w,d,h),'wood',(1.1,.75,.5),ch=.014,grain=0); box(g,(0,d/2-.003,h/2+.01),(w-.03,.012,h-.03),'paint',CR,ch=.004); plate(g,(-.095,d/2+.0035,h/2+.022),.19,.175,CE['spk'],FACE['front']); box(g,(.115,d/2+.004,.185),(.16,.006,.055),'rubber'); [box(g,(.115,d/2+.0075,.172+.012*i),(.15,.0008,.0015),'paint',(1.4,1.3,1)) for i in range(3)]; [box(g,(.06+.035*i,d/2+.008,.128),(.028,.016,.014),'paint',(1.3,1.25,1.1),ch=.002) for i in range(4)]; [cyl(g,(x,y,0),(x,y,.012),.014,'rubber',O1,10) for x in(-.17,.17) for y in(-.06,.06)]; tube(g,[(.18,-.09,.24),(.20,-.09,.45),(.26,-.09,.80)],.003,'steel',O1,6)
    n=Node('RadioReceiver',f,col=[((0,0,.13),(w,d,.25))]); knobs(n,[('KnobVolume',.07,d/2+.003,.065,.022),('KnobTuning',.155,d/2+.003,.065,.026)]); return n.add(Node('TuningNeedle',lambda g:box(g,(0,0,0),(.002,.001,.05),'paint',(1.4,.2,.1),ch=0),(.10,d/2+.0085,.185),extra=dict(slide_axis=[1,0,0],limits_m=[-.06,.09])))
@prop(sub='machinery')
def gas_analyzer():
    def f(g): box(g,(0,.06,0),(.30,.12,.38),'paint',(.80,.78,.68),ch=.014); [dial_unit(g,'mpa' if i==0 else'amp',.105,(-.07+.14*i,.124,.105)) for i in(0,1)]; plate(g,(0,.1205,-.01),.22,.082,CE['gas'],FACE['front']); [(lathe(g,[(.013,0),(.013,.008),(.010,.010)],(-.08+.08*i,.118,-.085),'y','steel',O1,12),lathe(g,[(.0095,.006),(.008,.017),(0,.021)],(-.08+.08*i,.118,-.085),'y','paint',c,10)) for i,c in enumerate(((.2,.9,.3),(1.2,.8,.1),(1.3,.12,.1)))]; [cyl(g,(-.09+.06*i,.06,-.19),(-.09+.06*i,.06,-.225),.012,'steel',O1,10) for i in range(4)]; [tube(g,[(-.09+.06*i,.06,-.22),(-.09+.06*i,.05,-.38),(-.09+.05*i,.03,-.55)],.007,'rubber',(1,1,1) if i%2 else(3,2.4,1.2),7) for i in range(4)]
    n=Node('GasAnalyzer',f,col=[((0,.06,0),(.3,.13,.4))]); [n.add(rotnode(f'Needle{i+1}',needle(.105),(-.07+.14*i,.131,.105),(0,1,0),[-90,90])) for i in(0,1)]; return knobs(n,[('KnobZero',-.05,.12,-.145,.016),('KnobRange',.05,.12,-.145,.016)])
@prop(sub='machinery')
def control_console():
    """hoist operator desk"""
    w=1.3
    def f(g):
        A=np.stack([V(0,1,0),V(0,0,1),V(1,0,0)],1); extrude(g,[(-.30,0),(.24,0),(.30,.70),(.30,.76),(-.02,.90),(-.12,1.28),(-.30,1.28)],w-.03,(0,0,0),A,'paint',GR,smooth=20,n=(6,4,2)[K.Q]); [extrude(g,[(-.32,0),(.26,0),(.325,.70),(.325,.785),(-.005,.925),(-.105,1.305),(-.32,1.305)],.03,(s*w/2,0,0),A,'steel',(.6,.6,.6),smooth=20) for s in(-1,1)]
        n=V(0,.40,.916);n=V(0,.38,.10); d=V(0,-.10,.38); n=V(0,.967,.2545); u=V(0,-.2545,.967); R=np.stack([V(-1,0,0),u,n],1); c=V(0,-.07,1.09)
        for i,k in enumerate(('amp','volt','mpa','amp')): x=.42-.28*i; p=c+V(x,0,0); lathe(g,[(.098,-.02),(.098,.012),(.090,.018),(.085,.012),(.085,.004)],p,n,'rubber',O1,24); plate(g,p+n*.0045,.166,.166,CE[k],R)
        n2=V(0,.4009,.9161); u2=V(0,-.9161,.4009); R2=np.stack([V(-1,0,0),u2,n2],1); c2=V(0,.14,.83); plate(g,c2+n2*.0012+u2*.115,.46,.115*.9,CE['lift'],R2)
        for i in range(8): x=-.52+.148*i; p=c2+V(x,0,0)+u2*(.045 if abs(x)>.24 else .02); lathe(g,[(.014,-.004),(.014,.008),(.011,.010)],p,n2,'steel',O1,12); lathe(g,[(.010,.004),(.009,.016),(0,.021)],p,n2,'paint',[(1.3,.12,.1),(.2,.9,.3),(1.2,.8,.1),(.9,.9,.85)][i%4],10)
        box(g,(0,.29,.40),(w-.12,.006,.52),'paint',GR,rx(-4.9),ch=.002)
    n=Node('ControlConsole',f,col=[((0,0,.4),(w,.6,.8)),((0,-.18,1.03),(w,.26,.5))]); M=lambda nm,x,k,c:Node(nm+'_Mount',None,V(x,.14,.83)+k*V(0,-.9161,.4009),np.stack([V(1,0,0),V(0,.4009,.9161)*-0+V(0,.9161,-.4009),V(0,.4009,.9161)],1)).add(c)
    lev=lambda g:(box(g,(0,0,.004),(.06,.10,.010),'rubber'),cyl(g,(0,0,0),(0,0,.16),.009,'steel',O1,9),lathe(g,[(0,.14),(.018,.146),(.022,.165),(.016,.185),(0,.190)],(0,0,0),'z','rubber',(6,1,.8),14)); bt=lambda c,r=.020:(lambda g:lathe(g,[(r,0),(r,.012),(r*.9,.016),(0,.016)],(0,0,0),'z','paint',c,14))
    n.add(M('LeverHoist',.42,-.05,rotnode('LeverHoist',lev,(0,0,0),(1,0,0),[-35,35])),M('LeverBrake',-.42,-.05,rotnode('LeverBrake',lev,(0,0,0),(1,0,0),[-35,35])))
    for i,(nm,c) in enumerate((('ButtonSignal',(1.2,.8,.1)),('ButtonDown',(.9,.9,.85)),('ButtonUp',(.9,.9,.85)),('ButtonEmergency',(1.1,.1,.08)))): n.add(M(nm,.18-.12*i,-.075,Node(nm,bt(c,.030 if i==3 else .020),extra=dict(press_axis=[0,-1,0],travel_m=.008))))
    return n
# ================================================================== player equipment
@prop(sub='player/arms')
def flashlight():
    """right-angle dive/mine torch. Origin = centre of the grip, handle +Z, beam +Y"""
    def f(g):
        lathe(g,[(0,-.066),(.0125,-.066),(.0155,-.062),(.0155,-.052),(.0142,-.050),(.0142,.050),(.0165,.054),(.0165,.064),(0,.064)],(0,0,0),'z','rubber',O1,20)
        [ring(g,(0,0,z),'z',.0142,.0011,'rubber',O1,20,6) for z in np.linspace(-.044,.044,12)] if K.Q<2 else 0
        cyl(g,(0,0,-.074),(0,0,-.064),.0150,'steel',(1.5,1.15,.6),6,sq=6); ring(g,(0,-.004,-.082),'x',.009,.0016,'steel',O1,14,6)
        cyl(g,(0,0,.060),(0,0,.096),.0185,'paint',YE,20,.003); cyl(g,(0,-.026,.098),(0,.040,.098),.0265,'paint',YE,24,.004)
        [ring(g,(0,y,.098),'y',.0268,.0016,'paint',YE,24,6) for y in(-.014,-.006,.002,.010)] if K.Q<2 else 0
        lathe(g,[(.0265,.036),(.034,.052),(.0385,.060),(.0385,.082),(.0365,.086),(.0315,.086),(.0310,.080)],(0,0,.098),'y','steel',(1.45,1.1,.6),28); lathe(g,[(.0312,.082),(.026,.066),(.015,.052),(.006,.047),(0,.047)],(0,0,.098),'y','steel',(2.2,2.2,2.2),24)
        n=12; [box(g,(.0392*np.cos(a),.071,.098+.0392*np.sin(a)),(.0022,.018,.0045),'steel',(1.45,1.1,.6),ry(-np.degrees(a)),.0005) for a in np.arange(n)*2*np.pi/n] if K.Q<2 else 0
        [tube(g,[(.036*np.cos(a),.084,.098+.036*np.sin(a)),(.030*np.cos(a),.093,.098+.030*np.sin(a)),(0,.097,.098),(-.030*np.cos(a),.093,.098-.030*np.sin(a)),(-.036*np.cos(a),.084,.098-.036*np.sin(a))],.0014,'steel',O1,6) for a in(np.pi/4,3*np.pi/4)]
        [tube(g,[(s*.014,-.022,.080),(s*.0165,-.030,.060),(s*.0165,-.032,.0),(s*.012,-.026,-.055),(0,-.014,-.062)],.0018,'steel',O1,6) for s in(0,)]; box(g,(0,-.0275,.098),(.018,.004,.022),'steel',O1,ch=.0015); plate(g,(.0268,.004,.098),.030,.012,CE['ammo'],FACE['right']) if False else 0
    sw=lambda g:(cyl(g,(0,0,0),(0,-.0045,0),.0062,'rubber',(5,.8,.6),12,.001))
    return Node('Flashlight',f,extra=dict(light_offset=[0,.098,-.10],note='put a SpotLight3D at light_offset, it already points to -Z'),col=[((0,0,0),(.034,.034,.15)),((0,.02,.098),(.08,.14,.08))]).add(Node('Lens',lambda g:lathe(g,[(0,.0835),(.0315,.0835)],(0,0,.098),'y','glass',O1,24)),Node('Bulb',lambda g:lathe(g,[(0,.047),(.0035,.047),(.004,.056),(.0025,.061),(0,.062)],(0,0,.098),'y','paint',(1.3,1.25,1.1),10),extra=dict(note='emission here when lit')),Node('Switch',sw,(0,-.0290,.098),extra=dict(press_axis=[0,0,-1],travel_m=.002)))
@prop(sub='player/arms')
def wristwatch():
    """big diver watch worn over the sleeve. Origin = under the case, +Z out of the dial, 12 o'clock = +Y, forearm runs along X"""
    r0=.0600; LU=(1.0,1.35,.85)
    def f(g):
        lathe(g,[(0,.0),(.0225,.0),(.0240,.002),(.0240,.0095),(.0232,.0110),(.0215,.0112),(.0215,.0155),(.0205,.0165),(.0182,.0165),(.0178,.0125),(0,.0125)],(0,0,0),'z','steel',O1,32); lathe(g,[(.0177,.0126),(0,.0126)],(0,0,0),'z','rubber',(.7,.7,.7),32)
        [box(g,(.0225*np.cos(a),.0225*np.sin(a),.0135),(.0016,.0016,.0040),'steel',O1,rz(np.degrees(a)),.0003) for a in np.arange(30)*2*np.pi/30] if K.Q<1 else 0
        for i in range(12): a=np.pi/2-i*np.pi/6; L=.0042 if i%3==0 else .0026; box(g,(.0145*np.cos(a),.0145*np.sin(a),.0129),(L,.0014 if i%3==0 else .0008,.0005),'paint',LU,rz(np.degrees(a)),0); 
        box(g,(.0196,0,.0168),(.0028,.0010,.0006),'paint',LU,rz(90)@I3,0) if False else 0
        cyl(g,(.0235,0,.0060),(.0290,0,.0060),.0030,'steel',O1,12,.0006); [box(g,(.0265*1,s*.0055,.0060),(.0050,.0022,.0060),'steel',O1,ch=.0006) for s in(-1,1)]
        for sy in(-1,1): [box(g,(sx*.0125,sy*.0245,.0035),(.0035,.0090,.0060),'steel',O1,rx(-sy*18),.0008) for sx in(-1,1)]
        n=(30,20,12)[K.Q]; a=np.linspace(np.radians(90-24),np.radians(-270+24),n); c=V(0,0,-r0+.002); w=.0105
        for rr,s in((r0+.0024,1),(r0,-1)): G=np.array([[c+V(x,rr*np.cos(t),rr*np.sin(t)) for x in(-w,w)] for t in a]); T=quads(G); o=((T.mean(1)-c)*[0,1,1]*np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])).sum(); g.add(T if o*s>0 else T[:,::-1],'rubber',(1.3,.95,.75),smooth=40)
        for x in(-w,w): G=np.array([[c+V(x,q*np.cos(t),q*np.sin(t)) for q in(r0,r0+.0024)] for t in a]); T=quads(G); o=(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])[:,0]).sum()*np.sign(x); g.add(T if o>0 else T[:,::-1],'rubber',(1.3,.95,.75),smooth=40)
        box(g,(0,0,c[2]-r0-.0030),(.0270,.0180,.0022),'steel',O1,ch=.0008); [ring(g,c,'x',r0+.0030,.0010,'rubber',(1.3,.95,.75),n,5)] if K.Q<1 else 0
    hand=lambda L,w,c,z:(lambda g:(box(g,(0,L*.42,z),(w,L,.0004),'paint',c,ch=0),cyl(g,(0,0,z-.0002),(0,0,z+.0006),.0013,'steel',O1,10,0)))
    e=lambda h:dict(period_s=h,note='clockwise = negative rotation about local +Y')
    return Node('Wristwatch',f).add(rotnode('HandHour',hand(.0088,.0017,LU,.0133),(0,0,0),(0,0,1)),rotnode('HandMinute',hand(.0135,.0012,LU,.0140),(0,0,0),(0,0,1)),rotnode('HandSecond',hand(.0145,.0005,(1.5,.2,.1),.0147),(0,0,0),(0,0,1)),rotnode('Bezel',lambda g:box(g,(0,.0200,.0168),(.0016,.0026,.0006),'paint',(1.4,.3,.1),ch=0),(0,0,0),(0,0,1)),Node('Crystal',lambda g:lathe(g,[(.0182,.0160),(.012,.0170),(0,.0174)],(0,0,0),'z','glass',O1,24)))
if __name__=='__main__':
    ROOT=sys.argv[1]; names=sys.argv[2:] or list(P); st={}
    for n in names:
        f,sub,meta=P[n]
        for pl,td in(('pc','pc_2048'),('android','android_1024')):
            D=f'{ROOT}/{sub}/{pl}'; rel=os.path.relpath(f'{ROOT}/textures/mine/{td}',D); st[n]=write(f'{D}/{n}.glb',f(),rel,ao=True,seed=1) if pl=='pc' else st[n]
            if pl=='android':
                b=open(f'{ROOT}/{sub}/pc/{n}.glb','rb').read(); import struct; k=struct.unpack('<I',b[12:16])[0]; J=b[20:20+k].decode().replace('pc_2048','android_1024').rstrip(' ').encode(); J+=b' '*(-len(J)%4); os.makedirs(D,exist_ok=True); r=b[20+k:]; open(f'{D}/{n}.glb','wb').write(b'glTF'+struct.pack('<II',2,20+len(J)+len(r))+struct.pack('<I',len(J))+b'JSON'+J+r)
        print(n,st[n],flush=True)
