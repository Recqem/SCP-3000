"""Procedural animation: armature-space FK, two-bone IK, planted contacts, spring-driven gills. In-place (root never moves)."""
import numpy as np,rig,creature as C
from creature import V,rx,ry,rz,HR,JA
B=rig.bones(); N=[b[0] for b in B]; IX=rig.IX; HD=np.array([b[1] for b in B]); TL=np.array([b[2] for b in B]); PAR=rig.PAR; FPS=30
def ax(a,d): a=np.asarray(a,float);a=a/np.linalg.norm(a);t=np.radians(d);K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]); return np.eye(3)+np.sin(t)*K+(1-np.cos(t))*K@K
def eul(p=0,r=0,y=0): return rz(y)@ry(r)@rx(p)     # +pitch nose up, +yaw to the left
def st(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def keys(t,ks):
    """smooth key interpolation [(time,value)...]"""
    T=[k[0] for k in ks]; 
    if t<=T[0]: return np.asarray(ks[0][1],float)
    for (a,x),(b,y) in zip(ks[:-1],ks[1:]):
        if t<=b: s=st(a,b,t); return np.asarray(x,float)*(1-s)+np.asarray(y,float)*s
    return np.asarray(ks[-1][1],float)
def frame(d,n): d=d/np.linalg.norm(d); n=n-d*(n@d); n/=np.linalg.norm(n); return np.stack([d,n,np.cross(d,n)],1)
class Pose:
    def __init__(s):
        s.r={}; s.pel=np.zeros(3); s.G=np.eye(3); s.g=np.zeros(3); s.hand={k:dict(p=np.zeros(3),R=np.eye(3),curl=np.zeros(5),spread=0.) for k in 'RL'}; s.foot={k:dict(p=np.zeros(3),R=np.eye(3),heel=0.,curl=0.) for k in 'RL'}
        s.jaw=5.; s.lid=dict(U=0.,D=0.); s.look=(0.,0.); s.gill=np.zeros((3,2)); s.tong=(0,0,0); s.pole=0.; s.fk={}
    def rot(s,n,p=0,r=0,y=0): s.r[n]=s.r.get(n,np.eye(3))@eul(p,r,y)
    def solve(s):
        n=len(N); Rt=[None]*n; Ps=np.zeros((n,3)); r=[np.eye(3)]*n
        def put(i,loc): 
            p=PAR[i]
            if p<0: Rt[i]=np.eye(3); Ps[i]=HD[i]; return
            Rt[i]=Rt[p]@loc; Ps[i]=Ps[p]+Rt[p]@(HD[i]-HD[p]); r[i]=loc
        Hx=HR[:,0]
        for i,nm in enumerate(N):
            b,sd=(nm.split('.')+[''])[:2]; g=1 if sd=='R' else -1; loc=s.r.get(nm,np.eye(3))
            if b=='pelvis': 
                Rt[i]=s.G@loc; r[i]=Rt[i]; Ps[i]=s.G@(HD[i]+s.pel)+s.g; s.ploc=Ps[i]-HD[i]; continue
            if b=='jaw': loc=ax(Hx,JA-s.jaw)
            elif b[:6]=='tongue': loc=ax(Hx,s.tong[int(b[6])])@loc
            elif b=='eye': loc=ax(HR[:,2],s.look[0])@ax(Hx,s.look[1])
            elif b[:3]=='lid':
                import parts as P; e,up,rr=P.eye_frame(g); k=s.lid[b[3]]; loc=ax(HR@rr,(-k if b[3]=='U' else k))
            elif b[:4]=='gill': k=int(b[4]); q=s.gill[k]; loc=ax(HR[:,2],-g*q[0]*(1 if b[-1]=='0' else 1.5))@ax(Hx,q[1]*(1 if b[-1]=='0' else 1.5))@loc
            elif b in('upperarm','thigh'):
                arm=b=='upperarm'; q=C.JS[sd]; ks=('upperarm','forearm','hand') if arm else('thigh','shin','foot'); a0,b0,c0=[q[x] for x in ks]; p=PAR[i]; o=Ps[p]+Rt[p]@(HD[i]-HD[p])
                L1,L2=np.linalg.norm(b0-a0),np.linalg.norm(c0-b0)
                if nm in s.fk: loc=s.fk[nm]
                else:
                    if arm: h=s.hand[sd]; T=s.G@(c0+h['p'])+s.g; RH=s.G@h['R']
                    else: h=s.foot[sd]; RH=s.G@h['R']@rx(-h['heel']); T=s.G@(q['ball']+h['p']+h['R']@rx(-h['heel'])@(c0-q['ball']))+s.g
                    d=T-o; D=np.linalg.norm(d); D0=D; Dm=(L1+L2)*.992
                    if D>Dm: T=o+d*Dm/D; d=T-o; D=Dm
                    s.miss=max(getattr(s,'miss',0),D0-Dm); s.reach=max(getattr(s,'reach',0),np.linalg.norm(d)/(L1+L2)); u=d/D; rest=(b0-a0)-((c0-a0)*((b0-a0)@(c0-a0))/((c0-a0)@(c0-a0))); pole=s.G@(rest/np.linalg.norm(rest)*(1-s.pole)+V(g,0,.55)*s.pole)
                    pole=pole-u*(pole@u); pole/=np.linalg.norm(pole); x=(L1**2-L2**2+D*D)/(2*D); y=np.sqrt(max(L1**2-x*x,1e-9)); E=o+u*x+pole*y
                    n0=np.cross(b0-a0,c0-b0); n1=np.cross(E-o,T-E); R1=frame(E-o,n1)@frame(b0-a0,n0).T; R2=frame(T-E,n1)@frame(c0-b0,n0).T
                    loc=Rt[p].T@R1; s.r[ks[1]+'.'+sd]=R1.T@R2; s.r[ks[2]+'.'+sd]=R2.T@RH
            elif b[0]=='f' and b[1].isdigit():
                h=s.hand[sd]; k,m=int(b[1]),int(b[3]); d=TL[i]-HD[i]; d[2]=0; a=np.cross(V(0,0,1),d); loc=ax(a,h['curl'][k]*(.7,1.,.8)[m]); 
                if m==0: loc=ax(V(0,0,1),-g*h['spread']*(k-2.2))@loc
            elif b[0]=='t' and b[1].isdigit():
                h=s.foot[sd]; k,m=int(b[1]),int(b[3]); d=TL[i]-HD[i]; d[2]=0; a=np.cross(V(0,0,1),d); loc=ax(a,h['curl']); 
                if m==0: loc=rx(min(h['heel'],55))@loc
            put(i,loc)
        s.Rt=Rt; s.P=Ps; return r,s.ploc
# ------------------------------------------------------------------ building blocks
S2=2*np.pi
def pn(t,T,seed,k=3):
    """periodic smooth noise"""
    r=np.random.default_rng(seed); return sum(np.sin(S2*(i+1)*t/T+r.uniform(0,S2))*r.normal(0,1/(i+1)) for i in range(k))
def breathe(p,t,T,a=1.):
    b=np.sin(S2*t/T); p.rot('spine3',.9*a*b); p.rot('chest',.7*a*b); p.rot('neck1',-1.3*a*b); p.pel=p.pel+[0,0,.004*a*b]
    for sd,g in (('R',1),('L',-1)): p.rot(f'clav.{sd}',0,-g*1.6*a*b,0)
    p.tong=(2*b,1.5*b,0); return b
def twitch(p,t,T,seed,a=1.):
    for j,sd in enumerate('RL'):
        for k in range(5): p.hand[sd]['curl'][k]+=a*max(0,pn(t,T,seed+j*9+k,4))*2.2
def blink(p,t,times,d=.20):
    for x in times: q=max(0,1-abs(t-x)/(d*.5)); q=q*q*(3-2*q); p.lid=dict(U=max(p.lid['U'],q*20),D=max(p.lid['D'],q*20))
def gait(p,ph,duty,stride,lift,which,sd,wrist=50,x=0.,y=0.,z=0.):
    """ph in cycles; stance slides back at constant speed (matches ground speed), swing arcs forward"""
    ph=ph%1; g=1 if sd=='R' else -1
    if ph<duty: s=ph/duty; yy=stride*(.5-s); zz=0; sw=0
    else: s=(ph-duty)/(1-duty); e=s*s*(3-2*s); yy=stride*(-.5+e)-stride*.10*np.sin(np.pi*s)*(1-s)*2*.5; zz=lift*np.sin(np.pi*s**.8); sw=np.sin(np.pi*s)
    o=V(g*(x+.02*sw),y+yy,z+zz)
    if which=='hand':
        h=p.hand[sd]; h['p']=h['p']+o; roll=st(.72,1.,ph/duty)*(ph<duty)+((1-st(0,.75,s)) if ph>=duty else 0); h['R']=h['R']@rx(-wrist*.45*roll-wrist*.35*sw); h['p']=h['p']+V(0,.02*roll,.055*roll*wrist/50)
        h['curl']=h['curl']+np.array([14,24,27,25,20])*(roll*.55*(ph<duty)*0+sw*1.)+ (wrist*.45*roll*-.7 if ph<duty else 0); h['spread']+=3*(ph<duty*.5)*np.sin(np.pi*min(1,ph/duty*2))-3*sw
    else:
        h=p.foot[sd]; h['p']=h['p']+o; h['heel']=34*st(.55,1.,ph/duty)*(ph<duty)+(34*(1-st(0,.7,s))+16*sw if ph>=duty else 0); h['curl']=(14*sw if ph>=duty else 0)
def neutral(p):
    p.lid=dict(U=0.,D=0.)
# ------------------------------------------------------------------ clips: (name, duration, loop, ground speed m/s, fn)
def idle(p,t,T):
    breathe(p,t,T/2,1.5); s=np.sin(S2*t/T); p.pel+=[.012*s,0,-.02]; p.rot('pelvis',0,1.2*s,0); p.rot('spine2',0,0,1.5*s); p.rot('neck2',0,0,3.5*pn(t,T,3)*.6); p.rot('head',-2+1.5*pn(t,T,5)*.6,2.5*pn(t,T,6)*.6,2*pn(t,T,7)*.6)
    p.jaw=6+2.5*np.sin(S2*t/(T/2)+.6)+1.2*np.sin(S2*6*t/T); twitch(p,t,T,20,1.); blink(p,t,(1.1,3.9)); p.look=(5*pn(t,T,8)*.6,0)
def walk(p,t,T,crouch=0.):
    f=t/T; du=.66; ST=.40; p.pel+=[0,0,-.045]; 
    for sd,o in (('R',0),('L',.5)): gait(p,f+o,du,ST,.075,'hand',sd,50,y=-.015); gait(p,f+o+.55,du,ST,.06,'foot',sd,y=.0)
    w=lambda k:np.sin(S2*(f+k)); p.pel+=[.020*w(.10),0,.010*np.sin(S2*2*(f+.1))]; p.rot('pelvis',1.2*np.sin(S2*2*f),2.5*w(.05),5*w(.30)); 
    for b,a,k in (('spine1',-3.2,.28),('spine2',-3.2,.22),('spine3',-3.0,.16),('chest',-2.4,.10)): p.rot(b,.5*np.sin(S2*2*(f+k)),0,a*w(k))
    p.rot('chest',0,-2.5*w(.1),0); p.rot('neck1',1.5*np.sin(S2*2*(f+.2)),0,2.6*w(.10)); p.rot('neck2',0,1.*w(.2),2.6*w(.05)); p.rot('head',-3-1.2*np.sin(S2*2*(f+.25)),1.5*w(.3),1.8*w(0.0))
    for sd,g in (('R',1),('L',-1)): p.rot(f'clav.{sd}',0,0,g*0+4*np.cos(S2*(f+(0 if g>0 else .5)))*g*1.)
    p.jaw=6+2*np.sin(S2*f*1+.3); twitch(p,t,T,40,.5); blink(p,t,(.9,))
def crawl(p,t,T):
    f=t/T; du=.70; ST=.36; p.pole=.62; p.pel+=[0,.02,-.300]
    for sd,o in (('R',0),('L',.5)): gait(p,f+o,du,ST,.055,'hand',sd,38,x=.10,y=-.03); gait(p,f+o+.5,du,ST,.045,'foot',sd,x=.10,y=.03)
    w=lambda k:np.sin(S2*(f+k)); p.pel+=[.03*w(.25),0,.006*np.sin(S2*2*f)]; p.rot('pelvis',2,4*w(.0),10*w(.25))
    for b,a,k,pt in (('spine1',-6.5,.25,-5),('spine2',-6.5,.20,-4),('spine3',-6,.14,1),('chest',-5,.08,4)): p.rot(b,pt,0,a*w(k))
    p.rot('neck1',5,0,5*w(.08)); p.rot('neck2',4,0,5*w(.02)); p.rot('head',-3,3*w(.2),4*w(-.05)); p.jaw=4+2*w(.4); twitch(p,t,T,60,.6); blink(p,t,(1.3,)); p.gill+=[4,-3]
def run(p,t,T):
    f=t/T; du=.32; ST=.52; w=lambda k:np.sin(S2*(f+k)); p.pel+=[0,0,-.055+.045*w(.12)]
    for sd,o in (('R',0),('L',.09)): gait(p,f+o,du,ST,.17,'hand',sd,75,y=.02); gait(p,f+o+.52,du,ST,.15,'foot',sd,y=.09)
    fx=w(.30); p.rot('pelvis',9*fx,0,2*w(.5)); 
    for b,a in (('spine1',-7),('spine2',-6),('spine3',-5),('chest',-3)): p.rot(b,a*w(.24),0,.8*w(.5))
    p.rot('neck1',5*w(.12)+4,0,0); p.rot('neck2',5*w(.05)+5,0,0); p.rot('head',4*w(.0)-1,2*w(.5),0); p.jaw=17+7*w(.15); p.tong=(5*w(0),6*w(.1),7*w(.2)); p.lid=dict(U=-7.,D=-4.); p.gill+=[-13,-5]
    for sd,g in (('R',1),('L',-1)): p.rot(f'clav.{sd}',7*w(.25),0,g*5*w(.2))
def attack(p,t,T):
    e=keys(t,[(0,0),(.30,1),(.42,1),(.58,0),(9,0)]); l=keys(t,[(.34,0),(.56,1),(.80,1),(T,0)]); c=keys(t,[(.0,0),(.34,1),(.46,1),(.60,-1),(.78,-.8),(T,0)])
    p.pel+=V(0,-.13,-.12)*e+V(0,.25,-.12)*l; p.rot('pelvis',-3*e+11*l,0,6*c); p.rot('spine1',-6*e+5*l,0,3*c); p.rot('spine2',-5*e+3*l,0,4*c); p.rot('spine3',4*e+2*l,0,5*c); p.rot('chest',5*e-2*l,0,6*c)
    p.rot('neck1',10*e-9*l,0,-6*c); p.rot('neck2',8*e-10*l,0,-6*c); p.rot('head',3*e-10*l,0,-4*c)
    a=keys(t,[(0,[0,0,0]),(.20,[.03,-.02,.18]),(.38,[.24,.02,.66]),(.46,[.22,.18,.72]),(.58,[-.20,.52,.42]),(.72,[-.34,.38,.10]),(.92,[-.12,.16,.06]),(T,[0,0,0])]); h=p.hand['R']; h['p']=h['p']+a; k=keys(t,[(0,0),(.36,1),(.46,1),(.58,.35),(.74,.7),(T,0)])
    h['R']=ax([0,0,1],keys(t,[(0,0),(.38,-20),(.58,50),(.74,45),(T,0)]))@rx(keys(t,[(0,0),(.36,38),(.46,45),(.60,-42),(.8,-40),(T,0)])); h['curl']=np.array([20,34,36,34,30])*k; h['spread']=6*k
    b=keys(t,[(0,[0,0,0]),(.34,[0,0,0]),(.48,[-.06,.10,.12]),(.60,[-.12,.18,.0]),(.92,[-.12,.18,0]),(1.08,[-.05,.09,.07]),(T,[0,0,0])]); p.hand['L']['p']+=b*[-1,1,1]
    for sd in 'RL': p.foot[sd]['heel']=20*l
    p.jaw=keys(t,[(0,6),(.30,14),(.50,38),(.66,36),(.74,3),(.86,16),(.98,4),(T,6)]); p.lid=dict(U=-9*max(e,l),D=-5*max(e,l)); p.gill+=[-18*max(e,l),-6*l]; p.tong=(8*l,4*l,-6*l)
def listen(p,t,T):
    a=st(0,.35,t)*(1-st(T-.5,T,t)); br=breathe(p,t,T/2,.5*(1-a)+.12*a); p.pel+=V(0,-.03,.005)*a; q=keys(t,[(.3,0),(.62,1),(1.7,1),(1.95,-1),(3.0,-1),(T,0)])
    p.rot('chest',4*a,0,2*q); p.rot('neck1',11*a,0,8*q); p.rot('neck2',10*a,3*q,10*q); p.rot('head',-4*a,-17*q,9*q); p.jaw=6-3*a+.8*pn(t,T,9)*a
    fl=a*(1+.35*np.sin(S2*t*4)*max(0,np.sin(S2*t/1.6))); p.gill+=np.array([[-26,9],[-24,3],[-20,-7]])*fl
    h=p.hand['L']; li=keys(t,[(.2,0),(.55,1),(2.9,1),(3.3,0)]); h['p']=h['p']+V(.02,-.02,.085)*li; h['R']=rx(-34*li); h['curl']=np.array([10,20,24,22,16])*li+3*pn(t,T,31)*li; p.look=(14*keys(t,[(.2,0),(.4,-1),(1.6,-1),(1.75,1),(3,1),(3.3,0)]),0); blink(p,t,(1.82,)); p.lid['U']=p.lid['U']-6*a*(p.lid['U']<1)
def investigate(p,t,T):
    f=t/T; w=lambda k,n=1:np.sin(S2*(n*f+k)); p.pel+=[.02*w(0),.02,-.075+.008*w(.2,2)]; p.rot('pelvis',-6,0,3*w(.1)); p.rot('spine1',-2,0,-2*w(.05)); p.rot('spine3',-3,0,3*w(0)); p.rot('chest',-6,0,5*w(0))
    p.rot('neck1',-17+2*w(.1,2),0,9*w(-.04)); p.rot('neck2',-8+3*w(.3,2),0,11*w(-.08)); p.rot('head',13+3*w(.55,3),6*w(.1),7*w(-.12)); p.jaw=7+4*max(0,w(.0,6)); p.tong=(4*w(.1,6),7*w(.15,6),11*w(.2,6)); p.look=(9*w(-.15),-9); blink(p,t,(.9,3.1))
    s=keys(t,[(.5,0),(.8,1),(1.05,1),(1.25,0),(1.45,.7),(1.65,0),(T,0)]); h=p.hand['R']; y=keys(t,[(.5,0),(1.05,.12),(2.5,.12),(3.3,0),(T,0)]); l2=keys(t,[(2.6,0),(2.95,1),(3.35,0)]); h['p']=h['p']+[.02*s,y,.055*max(s,l2)]; h['R']=rx(-22*max(s,l2)); h['curl']=h['curl']+np.array([8,18,20,18,14])*max(s,l2); twitch(p,t,T,80,1.6); breathe(p,t,T/3,.6)
def scream(p,t,T):
    a=keys(t,[(0,0),(.35,-.6),(.62,1),(1.75,1),(T,0)]); u=max(a,0); d=max(-a,0); tr=u*np.sin(S2*13*t); p.pel+=V(0,-.06,-.12)*u+V(0,-.03,-.09)*d; p.rot('pelvis',6*u-4*d+.3*tr); p.rot('spine1',3*u-5*d); p.rot('spine2',3*u-5*d,0,.4*tr); p.rot('spine3',3*u-4*d); p.rot('chest',4*u-3*d,.5*tr,0)
    sh=u*np.sin(S2*2.1*t)*5; p.rot('neck1',13*u-12*d,0,sh*.5); p.rot('neck2',12*u-8*d,0,sh*.7); p.rot('head',7*u-5*d+.8*tr,sh*.6,sh*.6); p.jaw=6+keys(t,[(0,0),(.35,2),(.62,40),(1.7,36),(2.05,8),(T,0)])+1.4*tr; p.tong=(-6*u+2*tr,9*u+3*tr,16*u+4*tr); p.lid=dict(U=9*u,D=9*u); p.gill+=np.array([[-32,12],[-30,3],[-24,-9]])*u+np.array([10,0])*d; p.gill+=1.8*tr
    for sd in 'RL': h=p.hand[sd]; h['curl']=h['curl']+np.array([6,13,14,13,10])*u; h['p']=h['p']+V(0,-.05,.0)*u; h['spread']=3*u
def bite(p,t,T):
    a=keys(t,[(0,0),(.14,-1),(.28,1),(.42,.85),(T,0)]); u=max(a,0);d=max(-a,0); p.pel+=V(0,.09,-.01)*u+V(0,-.05,-.03)*d; p.rot('chest',4*d-4*u); p.rot('neck1',10*d-9*u); p.rot('neck2',9*d-6*u); p.rot('head',-3*d+8*u,0,7*keys(t,[(.28,0),(.36,1),(.44,-1),(.52,.6),(T,0)])); p.jaw=keys(t,[(0,6),(.16,34),(.24,37),(.31,1),(.40,1),(.47,12),(.53,1),(T,6)]); p.tong=(-4*d,0,0); p.lid=dict(U=10*u,D=8*u); p.gill+=[-14*(u+d),0]
def climb(p,t,T):
    f=t/T; du=.74; p.pole=.60; p.pel+=[0,.0,-.285]; 
    for sd,o in (('R',0),('L',.5)): gait(p,f+o,du,.32,.075,'hand',sd,38,x=.06,y=.03); gait(p,f+o+.5,du,.32,.06,'foot',sd,x=.09,y=.05)
    w=lambda k:np.sin(S2*(f+k)); p.pel+=[.025*w(.25),.012*np.sin(S2*2*f),0]; p.rot('pelvis',1,2*w(0),8*w(.25))
    for b,k,pt in (('spine1',.25,-4),('spine2',.2,-3),('spine3',.14,1),('chest',.08,3)): p.rot(b,pt,0,-5*w(k))
    p.rot('neck1',9,0,3*w(.08)); p.rot('neck2',9,0,3*w(0)); p.rot('head',6,2*w(.1),3*w(-.05)); p.jaw=5+2*w(.2); blink(p,t,(.8,))
    for sd in 'RL': p.hand[sd]['curl']=p.hand[sd]['curl']+6*(p.hand[sd]['p'][2]<.02)
    p.G=rx(90); p.g=V(0,.38,.62)
def stun(p,t,T):
    a=keys(t,[(0,0),(.14,.35),(.45,1),(2.5,1),(T,0)]); j=keys(t,[(0,0),(.10,1),(.30,0),(T,0)]); w=lambda n,k=0:np.sin(S2*(n*t+k)); p.pole=.55*a; p.pel+=V(.03*w(.45),-.05,-.335)*a+V(0,-.10,.03)*j; p.rot('pelvis',2*a,9*a+2*w(.45)*a,0); p.rot('spine1',-4*a,0,3*w(.45)*a); p.rot('spine2',-3*a,-3*a,3*w(.45,.1)*a); p.rot('spine3',1*a,0,3*w(.45,.2)*a); p.rot('chest',2*a+12*j,-4*a,0)
    p.rot('neck1',-2*a+14*j,0,8*w(.45,.2)*a); p.rot('neck2',-4*a+12*j,4*w(.45)*a,9*w(.45,.3)*a); p.rot('head',2*a+3*w(.9)*a+8*j,14*a+7*w(.45,.4)*a,6*w(.45,.4)*a); p.jaw=6+13*a+3*w(.9)*a+20*j; p.tong=(6*a,-9*a,-20*a); p.lid=dict(U=(13+5*w(.45))*a,D=9*a); p.look=(14*w(.7)*a,8*w(.5,.2)*a); p.gill+=np.array([[14,-12],[15,-14],[12,-12]])*a
    for sd,g in (('R',1),('L',-1)):
        h=p.hand[sd]; h['p']=h['p']+V(g*.13,-.02 if g>0 else .05,0)*a; h['curl']=h['curl']+a*(np.array([5,9,11,9,7])+5*np.maximum(0,[pn(t,T,90+k+g,5) for k in range(5)])); q=p.foot[sd]; q['p']=q['p']+V(g*.12,.04,0)*a
        lift=max(0,np.sin(np.pi*np.clip((t-(.12 if g>0 else .2))/.25,0,1)))+max(0,np.sin(np.pi*np.clip((t-(2.6 if g>0 else 2.8))/.35,0,1))); h['p']=h['p']+[0,0,.05*lift]; q['p']=q['p']+[0,0,.035*lift]
CLIPS=[('Idle',5.,1,0,idle),('Walk',1.4,1,None,walk),('Crawl',1.9,1,None,crawl),('Run',.5,1,None,run),('Attack',1.4,0,0,attack),('Listen',3.6,0,0,listen),('Investigate',4.,1,0,investigate),('Scream',2.6,0,0,scream),('Bite',.7,0,0,bite),('Climb',1.4,1,None,climb),('Stun',3.4,0,0,stun)]
SPEED=dict(Walk=.40/(1.4*.66),Crawl=.36/(1.9*.70),Run=.52/(.5*.32),Climb=.32/(1.4*.74))
def sample(name,T,loop,fn):
    """-> rotations [frames,bones,3,3] (armature axes, relative to parent), pelvis offset [frames,3]; gills follow the head through damped springs"""
    n=int(round(T*FPS)); sub=4; dt=1/(FPS*sub)
    def pose(t,g=None):
        p=Pose(); neutral(p); 
        if name not in('Idle','Listen','Investigate') and not loop: breathe(p,t,T,.0)
        fn(p,t,T)
        if name in('Walk','Crawl','Climb','Run'): pass
        for i in range(3): p.gill[i]+=[4*np.sin(S2*t/(T if loop else 1.5)*(1 if T<2 else 2)-i*.8)*(1 if loop else st(0,.3,t)*(1-st(T-.3,T,t))),3*np.sin(S2*t/(T if loop else 1.5)*(1 if T<2 else 2)-i*.7-1)*(1 if loop else st(0,.3,t)*(1-st(T-.3,T,t)))]
        if g is not None: p.gill=p.gill+g
        return p
    # head angular velocity -> springs
    m=n*sub; Hs=[]
    for i in range(m+1): p=pose(i*dt); p.solve(); Hs.append((p.Rt[IX['head']],p.P[IX['head']]))
    om=np.zeros((m,2)); 
    for i in range(m): 
        D=Hs[i][0].T@Hs[(i+1)][0]; w=np.array([D[2,1]-D[1,2],D[0,2]-D[2,0],D[1,0]-D[0,1]])/2/dt; v=Hs[i][0].T@(Hs[i+1][1]-Hs[i][1])/dt; om[i]=[w@HR[:,2],w@HR[:,0]+2.2*v[2]]
    x=np.zeros((3,2)); vel=np.zeros((3,2)); G=np.zeros((m+1,3,2)); K=np.array([95.,120,90])[:,None]
    for rep in range(4 if loop else 1):
        for i in range(m):
            G[i]=x; F=-K*x-9.5*vel-np.degrees(om[i])*[0.,1]*1.3*7; vel=vel+F*dt; x=x+vel*dt
        G[m]=G[0] if loop and rep==3 else x
    G=np.clip(G,-24,24)
    if not loop: e=1-st(T-.35,T,np.arange(m+1)*dt); G*=e[:,None,None]
    R=[];L=[];rc=0
    for i in range(n+1): p=pose(i/FPS,G[i*sub]); r,l=p.solve(); R.append(r); L.append(l); rc=max(rc,p.miss)
    return np.array(R),np.array(L),rc
