"""Rig, weights and hand animation for the first-person arms. All poses are written for the right side; the left side is mirrored in X."""
import numpy as np,arms as A
from arms import V,SH,EL,WR,FJ
from sdf import smooth
FPS=30; M=np.diag([-1.,1,1])
PALM=WR+V(-.002,.078,-.034)                       # centre of a 28 mm bar held in the fist
def _side():
    L=[('upperarm',SH,EL,'arms_root'),('forearm',EL,(EL+WR)/2,'upperarm'),('wristtwist',(EL+WR)/2,WR,'forearm'),('hand',WR,WR+V(0,.09,0),'wristtwist')]
    for i,p in enumerate(FJ):
        for m in range(3): L.append((f'f{i}_{m}',p[m],p[m+1],'hand' if m==0 else f'f{i}_{m-1}'))
    L.append(('grip',PALM,PALM+V(0,.05,0),'hand')); L.append(('watch',EL+V(0,.142,.0615),EL+V(0,.142+.03,.0615),'wristtwist')); return L
def bones():
    L=[('arms_root',V(0,-.10,-.24),V(0,-.05,-.24),None,(0,0,1))]
    for s,m in(('R',np.eye(3)),('L',M)):
        for n,h,t,p in _side(): L.append((f'{n}.{s}',m@h,m@t,p if p=='arms_root' else f'{p}.{s}',(0,0,1)))
    return L
BN=bones(); NAMES=[b[0] for b in BN]; IX={n:i for i,n in enumerate(NAMES)}; NS=[b[0] for b in _side()]
def weights(v):
    """right side, columns in _side() order"""
    v=np.asarray(v,float); W=np.zeros((len(v),len(NS))); y=v[:,1]; e=smooth(EL[1]-.055,EL[1]+.055,y); t=smooth(EL[1]+.06,WR[1]-.02,y); h=smooth(WR[1]-.030,WR[1]+.014,y)
    r=np.hypot(v[:,0]-WR[0],v[:,2]-WR[2]); cuff=(y<WR[1]-.012)&(r>.036); h=np.where(cuff,h*0,h)                     # stiff gauntlet follows the forearm
    W[:,0]=1-e; W[:,1]=e*(1-t); W[:,2]=e*t*(1-h); hand=e*t*h; T=[np.full(len(v),9.)]*0; D=np.full((len(v),5,3),9.); U=np.zeros((len(v),5,3))
    for i,(P,R) in enumerate(zip(A.FJ,A.FR)):
        for m in range(3): a,b=P[m],P[m+1]; d=b-a; q=((v-a)@d)/(d@d); U[:,i,m]=q; k=np.clip(q,0,1)[:,None]; D[:,i,m]=np.linalg.norm(v-a-k*d,axis=1)-(R[m]*(1-k[:,0])+R[m+1]*k[:,0])
    fd=D.min(2); f=fd.argmin(1); w=np.zeros((len(v),16))
    for i in range(5):
        P=A.FJ[i]; c=[]
        for m in range(3):
            d0=(P[m]-P[m-1])/np.linalg.norm(P[m]-P[m-1]) if m else (P[1]-P[0])/np.linalg.norm(P[1]-P[0]); d1=(P[m+1]-P[m])/np.linalg.norm(P[m+1]-P[m]); n=d0+d1; n/=np.linalg.norm(n); s=(v-P[m])@n; z=.012 if m==0 else .0068; z=.024 if (m==0 and i==0) else z; c.append(smooth(-z,z,s))
        g=np.exp(-np.maximum(fd[:,i]-fd.min(1),0)/.0022)                       # only the closest finger, soft in the webs
        w[:,1+3*i]=g*c[0]*(1-c[1]); w[:,2+3*i]=g*c[0]*c[1]*(1-c[2]); w[:,3+3*i]=g*c[0]*c[1]*c[2]
    far=np.exp(-np.maximum(fd.min(1),0)/.012); w[:,1:]*=far[:,None]; s=w.sum(1); w[:,1:]/=np.maximum(s,1)[:,None]; w[:,0]=np.maximum(1-s,0); w/=w.sum(1,keepdims=True); W[:,3:19]=w*hand[:,None]; return W/np.maximum(W.sum(1,keepdims=True),1e-9)
# ---------------------------------------------------------------- maths
def ax(a,d): a=np.asarray(a,float);a=a/np.linalg.norm(a);t=np.radians(d);K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); return np.eye(3)+np.sin(t)*K+(1-np.cos(t))*K@K
def fr(d,n): d=d/np.linalg.norm(d); n=n-d*(n@d); n=n/np.linalg.norm(n); return np.stack([d,n,np.cross(d,n)],1)
def H(back,fing):
    """hand orientation from back-of-hand and finger directions"""
    z=np.asarray(back,float); z=z/np.linalg.norm(z); y=np.asarray(fing,float); y=y-z*(y@z); y/=np.linalg.norm(y); return np.stack([np.cross(y,z),y,z],1)
def slerp(a,b,t):
    d=a.T@b; c=np.clip((np.trace(d)-1)/2,-1,1); w=np.arccos(c)
    if w<1e-5: return a
    if w>np.pi-1e-3: k=np.linalg.eigh((d+d.T)/2)[1][:,-1]
    else: k=np.array([d[2,1]-d[1,2],d[0,2]-d[2,0],d[1,0]-d[0,1]])
    return a@ax(k,np.degrees(w)*t)
OPEN=((0,0,0),(8,10,6),(8,10,6),(10,12,8),(12,14,8)); 
class P:
    """hand pose: palm centre c (metres, camera space), orientation R, finger flexion [mcp,pip,dip]x5, spread, elbow pole"""
    def __init__(s,c,R,f=OPEN,spread=0,pole=(.55,-.25,-1),wrist=False): s.c=np.array(c,float);s.R=np.array(R,float);s.f=np.array(f,float);s.sp=float(spread);s.pole=np.array(pole,float)
    def mix(a,b,t): q=P(a.c*(1-t)+b.c*t,slerp(a.R,b.R,t),a.f*(1-t)+b.f*t,a.sp*(1-t)+b.sp*t,a.pole*(1-t)+b.pole*t); return q
    def off(s,d=(0,0,0),r=None): return P(s.c+np.array(d,float),(r@s.R if r is not None else s.R),s.f,s.sp,s.pole)
LAST={}
def solve(p):
    """-> local armature-space deltas for the right side"""
    out={n:np.eye(3) for n in NS}; w=p.c-p.R@(PALM-WR); a,b=np.linalg.norm(EL-SH),np.linalg.norm(WR-EL); d=w-SH; L=np.linalg.norm(d); lim=(a+b)*.995; LAST['over']=max(0,L-lim); u=d/L; L=min(L,lim); x=(a*a-b*b+L*L)/(2*L); h=np.sqrt(max(a*a-x*x,0)); po=p.pole-u*(p.pole@u); po/=np.linalg.norm(po); e=SH+u*x+po*h; w=SH+u*L
    n=np.cross(po,u); n0=np.cross(V(.0,0,-1),V(0,1,0)); F0=fr(V(0,1,0),n0); RU=fr(e-SH,n)@F0.T; RF=fr(w-e,n)@F0.T
    rel=RF.T@p.R; y=rel[:,1]; tw=np.degrees(np.arctan2(rel[0,2]-rel[2,0],rel[0,0]+rel[2,2])); tw=(tw+110)%360-110; LAST['twist']=tw; LAST['bend']=np.degrees(np.arccos(np.clip(y[1],-1,1)))
    # the upper arm and forearm share the pronation so that the sleeve never candy-wraps
    RF=RF@ax((0,1,0),tw*.40); RT=RF@ax((0,1,0),tw*.42); out['upperarm']=RU@ax((0,1,0),tw*.14); out['forearm']=out['upperarm'].T@RF; out['wristtwist']=RF.T@RT; out['hand']=RT.T@p.R
    for i in range(1,5):
        sp=(-1.5,-.4,.6,1.6)[i-1]*p.sp
        for m in range(3): out[f'f{i}_{m}']=(ax((0,0,1),-sp) if m==0 else np.eye(3))@ax((1,0,0),-p.f[i][m])
    # thumb: [opposition, mcp flex, ip flex]; axes derived from its rest direction
    t=[A.FJ[0][k+1]-A.FJ[0][k] for k in range(3)]; t=[q/np.linalg.norm(q) for q in t]; nail=V(-.55,-.30,.78); fx=np.cross(nail,t[1]); fx/=np.linalg.norm(fx)
    out['f0_0']=ax((0,1,0),-p.f[0][0])@ax((0,0,1),-p.f[0][0]*.12); out['f0_1']=ax(fx,p.f[0][1]); out['f0_2']=ax(fx,p.f[0][2]); return out
# ---------------------------------------------------------------- pose library
UP=(0,0,1); hs=lambda y=0,p=0,r=0:ax((0,0,1),y)@ax((1,0,0),p)@H((1,0,0),(0,1,0))@ax((0,1,0),r)       # handshake: thumb up, yaw+ inwards, pitch+ up
FIST=((38,34,38),(66,84,46),(70,86,46),(72,86,46),(74,84,46)); BAR=((34,30,32),(52,74,42),(56,76,42),(58,76,42),(60,74,42)); RELAX=((14,14,16),(26,34,18),(30,38,20),(34,42,22),(38,44,22)); REACH=((4,4,2),(10,16,8),(8,14,8),(10,16,8),(14,20,10)); TORCH=((22,16,14),(58,78,44),(62,80,44),(64,80,44),(66,78,44)); POINT=((34,30,30),(4,6,4),(66,80,44),(70,82,44),(74,82,44))
R0=P((.150,.430,-.245),ax((0,0,1),16)@ax((1,0,0),8)@H((.52,0,.85),(0,1,0)),RELAX); T0=P((.150,.440,-.205),hs(1,14),TORCH); RD=P((.24,.12,-.46),hs(8,-10),RELAX); E0=R0.off((.012,-.012,-.012))
st=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def seq(t,ks,ease=None):
    """[(time,pose)...] eased with overlap: fingers close slightly later than the hand travels"""
    if t<=ks[0][0]: return ks[0][1]
    for (a,x),(b,y) in zip(ks[:-1],ks[1:]):
        if t<=b: return x.mix(y,st(a,b,t))
    return ks[-1][1]
def life(p,t,T,k=1.,ph=0.):
    w=2*np.pi*t/T; return p.off((k*.0018*np.sin(w+ph),k*.0012*np.sin(2*w+ph),k*.0034*np.sin(w)),ax((1,0,0),k*.9*np.sin(w-.6+ph)))
fg=lambda p,f,sp=None:P(p.c,p.R,f,p.sp if sp is None else sp,p.pole)
def walk(t,T,k,torch):
    w=2*np.pi*t/T; o=lambda ph:(k*.010*np.sin(w),k*.012*np.sin(w+ph),-k*.009*np.abs(np.sin(w))+k*.004); r=lambda ph:ax((0,1,0),k*2.2*np.sin(w))@ax((1,0,0),k*1.6*np.sin(2*w+ph)); return R0.off(o(0),r(0)),(T0 if torch else E0).off(np.array(o(np.pi))*[-1,1,1],r(.6))
WC=V(0,.515,-.135); WRAD=.130; TURN=70.                       # valve_wheel.glb rim radius
def rim(th,open_=0.,back=0.):
    """right hand on the wheel rim; th degrees counter-clockwise from 3 o'clock as the player sees it"""
    a=np.radians(th); rad=V(np.cos(a),0,np.sin(a)); tan=V(-np.sin(a),0,np.cos(a)); z=rad*.97+V(0,.10,0); X=-tan; y=np.cross(z/np.linalg.norm(z),X); R=np.stack([X,y,np.cross(X,y)],1); f=np.array(BAR)*(1-open_)+np.array(REACH)*open_; return P(WC+rad*(WRAD+.030*open_)+V(0,-.035*open_-back,0),R,f,2*open_,(.62,-.35,-1.))
def valve(t):
    """one stroke: 0-.12 grip, .12-.62 turn 70 deg clockwise, .62-1 regrip. Returns (right,left mirrored,wheel angle fraction)"""
    k=st(.10,.60,t); o=np.clip(st(.60,.68,t)-st(.90,1.,t),0,1); ret=st(.66,.92,t); d=TURN*(k-ret); return rim(28-d,o),rim(28+d-TURN,o),k      # clockwise: right hand goes down, left hand goes up
def clip(n,t,T,torch=True):
    L=life(T0,t,T); R=life(R0,t,T)
    if n=='Idle': return life(R0,t,T),life(T0,t,T,1,.5)
    if n=='IdleEmpty': return life(R0,t,T),life(E0,t,T,1,.5)
    if n=='Walk': return walk(t,T,1.,True)
    if n=='Run': return walk(t,T,2.3,True)
    if n=='Grab':
        rch=P((.050,.500,-.095),hs(10,6,-28),REACH,4,(.9,-.3,-1)); g=fg(rch.off((-.004,.020,0)),BAR,0); h=P((.085,.385,-.165),hs(12,10,-20),BAR,0); return seq(t,[(0,R0),(.34,rch),(.40,rch.off((0,.012,0))),(.54,g),(.60,g),(.92,h),(1.,h),(T,R0)]),T0.off((-.004*0,-.010*np.sin(np.pi*t/T),-.006*np.sin(np.pi*t/T)))
    if n=='PickUp':
        dn=P((.070,.470,-.315),ax((1,0,0),-28)@H((.18,-.1,1),(-.12,1,0)),REACH,5,(1,-.2,-.35)); lo=dn.off((-.004,.012,-.030)); g=fg(lo,((40,26,28),(48,56,34),(50,58,34),(52,58,34),(54,56,34)),0); v=P((.060,.350,-.150),ax((0,0,1),20)@ax((1,0,0),24)@H((.55,-.2,-.80),(0,1,.1)),g.f,0,(.8,-.2,-1)); return seq(t,[(0,R0),(.42,dn),(.56,lo),(.74,g),(.80,g),(1.28,v),(1.75,v.off((0,0,.004),ax((0,1,0),6))),(T,R0)]),T0.off((0,-.012*np.sin(np.pi*min(t/1.2,1)),-.022*np.sin(np.pi*min(t/1.2,1))),ax((1,0,0),-9*np.sin(np.pi*min(t/1.2,1))))
    if n=='OpenDoor':
        c=V(.045,.470,-.120); R=H((.10,-.55,.83),(-.05,.83,.55)); a=P(c+[.0,-.035,.035],R,REACH,3,(1,-.2,-.7)); g=P(c,R,BAR,0,(1,-.2,-.7)); k=ax((0,1,0),38); piv=c+V(-.085,0,0); turn=lambda p,q:P(piv+q@(p.c-piv),q@p.R,p.f,p.sp,p.pole); dn=turn(g,ax((0,1,0),32)); sw=lambda p,y,r:P(p.c+[r,y,0],ax((0,0,1),-r*110)@p.R,p.f,p.sp,p.pole); pl=sw(dn,-.050,.022); pl2=sw(dn,-.095,.055); return seq(t,[(0,R0),(.36,a),(.52,g),(.60,g),(.80,dn),(.88,dn),(1.18,pl),(1.45,pl2),(1.56,fg(pl2.off((.01,-.02,.02)),REACH)),(T,R0)]),T0
    if n in('TurnValve','TurnValveEnter','TurnValveExit'):
        if n=='TurnValve': r,l,_=valve(t/T); return r,l
        r,l,_=valve(0); ro,lo=rim(28,1.,.03),rim(28-TURN,1.,.03)
        if n=='TurnValveEnter': return seq(t,[(0,R0),(.36,ro),(.50,r)]),seq(t,[(0,E0),(.36,lo),(.50,l)])
        return seq(t,[(0,r),(.14,ro),(T,R0)]),seq(t,[(0,l),(.14,lo),(T,E0)])
    if n=='FlashlightToggle':
        k=np.clip(st(0,.10,t)-st(.16,.32,t),0,1); f=np.array(T0.f); f[0]=f[0]+np.array([-6,10,14])*k; f[1:]+=2*k; return R0,fg(T0.off((0,-.002*k,-.003*k),ax((1,0,0),-1.6*k)),f)
    if n=='FlashlightDraw': return R0,seq(t,[(0,fg(RD,TORCH)),(T*.85,T0.off((0,.006,.004),ax((1,0,0),3))),(T,T0)])
    if n=='FlashlightStow': return R0,seq(t,[(0,T0),(T,fg(RD,TORCH))])
    if n=='CheckWatch':
        w=P((-.215,.315,-.100),H((.10,-.66,.75),(-1,.10,.10)),FIST,0,(1.,.50,-.45)); w2=w.off((0,-.004,.004),ax((1,0,0),4)); return R0.off((.01,-.02*np.sin(np.pi*t/T),-.02*np.sin(np.pi*t/T))),seq(t,[(0,E0),(.45,w),(1.7,w2),(T,E0)])
    raise KeyError(n)
CL=[('Idle',4.,1),('IdleEmpty',4.,1),('Walk',1.,1),('Run',.66,1),('Grab',1.4,0),('PickUp',2.2,0),('OpenDoor',2.,0),('TurnValveEnter',.5,0),('TurnValve',1.4,1),('TurnValveExit',.5,0),('FlashlightToggle',.36,0),('FlashlightDraw',.6,0),('FlashlightStow',.5,0),('CheckWatch',2.3,0)]
CLIPS=[(n,T,l,0,None) for n,T,l in CL]
META=dict(Grab=dict(contact_time=.54,event='attach the item to grip.R'),PickUp=dict(contact_time=.74,event='attach the item to grip.R; free it at 1.95'),OpenDoor=dict(grip_time=.52,handle_turn=[.60,.80],pull=[.88,1.45],release_time=1.50),TurnValve=dict(turn_time=[.14,.84],turn_deg=-TURN,wheel_centre_from_camera=[0,round(float(WC[2]),3),round(-float(WC[1]),3)],wheel_radius=WRAD,note='wheel axis points at the camera; needs both hands, hide the flashlight or call FlashlightStow first'),FlashlightToggle=dict(click_time=.10),CheckWatch=dict(readable=[.45,1.7],note='left hand must be empty'))
def sample(n,T,l,_=None):
    k=int(round(T*FPS))+1; out=np.tile(np.eye(3),(k,len(NAMES),1,1)); chk=dict(over=0,twist=0,bend=0)
    for i in range(k):
        t=min(i/FPS,T); r,lf=clip(n,(t%T if l else t),T)
        for s,p in(('R',r),('L',lf)):
            d=solve(p); 
            for q in chk: chk[q]=max(chk[q],abs(LAST[q]))
            for b in NS: out[i,IX[f'{b}.{s}']]=d[b] if s=='R' else M@d[b]@M
    if l: out[-1]=out[0]
    return out,np.zeros((k,3)),chk
def fk(D):
    G=[None]*len(NAMES); X=np.zeros((len(NAMES),3))
    for i,b in enumerate(BN):
        if b[3] is None: G[i]=np.eye(3); X[i]=b[1]; continue
        j=IX[b[3]]; G[i]=G[j]@D[i]; X[i]=X[j]+G[j]@(b[1]-BN[j][1])
    return np.array(G),X
if __name__=='__main__':
    for c in CLIPS:
        o,_,k=sample(*c[:3]); d=np.abs(np.diff(o,axis=0)).max(); print(f'{c[0]:18s} frames {len(o):3d} reach_over {k["over"]*1000:5.1f}mm twist {k["twist"]:5.0f} wrist {k["bend"]:4.0f} seam {np.abs(o[0]-o[-1]).max() if c[2] else 0:.4f} maxstep {d:.2f} nan {np.isnan(o).any()}')
