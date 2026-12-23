"""Separate animated parts and mining gear. Every builder returns (verts, tris, uv or None, {bone: weights} or bone name)."""
import numpy as np, sdf, creature as C
from creature import V,H,JW,HR,JR,JS,J,EYE,ER,GILL,lerp,basis,rx,ry,rz,Scene,mouth_arc
def join(L):
    v=[];f=[];u=[];b=[];n=0
    for a in L: v.append(a[0]);f.append(np.asarray(a[1])+n);u.append(a[2]);b+=list(a[3]);n+=len(a[0])
    return np.vstack(v),np.vstack(f),np.vstack(u),b          # b: per-vertex list of {bone:w}
def grid(P,closed_u=False,flip=False):
    n,m=P.shape[:2]; f=[]
    for i in range(n-1):
        for k in range(m-(0 if closed_u else 1)):
            a,b,c,d=i*m+k,i*m+(k+1)%m,(i+1)*m+(k+1)%m,(i+1)*m+k; f+=[[a,b,c],[a,c,d]]
    f=np.array(f); return f[:,::-1] if flip else f
def eye_frame(g):
    n=V(.60*g,.79,.05); n/=np.linalg.norm(n); up=V(0,.0,1)-n*n[2]; up/=np.linalg.norm(up); r=np.cross(n,up); a=np.radians(-13*g); up,r=up*np.cos(a)+r*np.sin(a),r*np.cos(a)-up*np.sin(a); return n,up,r     # local head space
def eyes(seg=20,rings=11):
    L=[]
    for sd,g in (('R',1),('L',-1)):
        n,up,r=eye_frame(g); c=EYE*[g,1,1]; P=[];U=[]
        for i in range(rings):
            a=np.pi*.72*(i/(rings-1))**.9; R=ER*(1+.075*np.exp(-(a/.42)**2)); q=[]; w=[]
            for k in range(seg+1):
                t=2*np.pi*k/seg; q.append(H(*(c+n*R*np.cos(a)+(r*np.cos(t)+up*np.sin(t))*R*np.sin(a)))); rr=a/(np.pi*.72)*.5; w.append([.5+rr*np.cos(t),.5+rr*np.sin(t)])
            P.append(q);U.append(w)
        P=np.array(P); L.append((P.reshape(-1,3),grid(P,flip=True),np.array(U).reshape(-1,2),[{f'eye.{sd}':1.}]*(rings*(seg+1))))
    return join(L)
LID_OPEN=dict(U=15.,D=-24.)
def lids(nu=13,nv=6):
    """upper/lower lids: thick spherical shells turning around the canthus axis"""
    L=[]
    for sd,g in (('R',1),('L',-1)):
        n,up,r=eye_frame(g); c=EYE*[g,1,1]
        for ud,s in (('U',1),('D',-1)):
            a0=abs(LID_OPEN[ud]); prof=[(a0+1.5,.0007),(a0-1.,.0020),(a0+1.,.0043),(a0+9,.0046),(a0+24,.0040),(a0+45,.0036),(a0+72,.0030),(a0+98,.0020)]
            P=[];U=[]
            for i,(an,th) in enumerate(prof):
                q=[];w=[]
                for k in range(nu):
                    b=np.radians(-97+194*k/(nu-1)); R=ER+th*(.55+.45*np.cos(b*.85))+.0007*np.sin(k*2.1+i)*(i>2)
                    av=an*(1-.10*(abs(b)/1.6)**4); al=np.radians(av)*s; d=n*np.cos(al)+up*np.sin(al)
                    q.append(H(*(c+(r*np.sin(b)+d*np.cos(b))*R))); w.append([k/(nu-1),i/(len(prof)-1)])
                P.append(q);U.append(w)
            P=np.array(P); L.append((P.reshape(-1,3),grid(P,flip=s<0),np.array(U).reshape(-1,2),[{f'lid{ud}.{sd}':1.}]*(P.shape[0]*nu)))
    return join(L)
def tube(pts,rad,ns=6,flat=1.,up=(0,0,1),cap=True):
    pts=np.asarray(pts,float); P=[];n=len(pts)
    for i in range(n):
        t=pts[min(i+1,n-1)]-pts[max(i-1,0)]; t/=np.linalg.norm(t); x=np.cross(up,t); x/=np.linalg.norm(x)+1e-9; y=np.cross(t,x)
        P.append([pts[i]+(x*np.cos(a)+y*np.sin(a)*flat)*rad[i] for a in np.linspace(0,2*np.pi,ns+1)])
    P=np.array(P); u=np.stack(np.meshgrid(np.linspace(0,1,n),np.linspace(0,1,ns+1),indexing='ij'),-1)[...,::-1]
    return P.reshape(-1,3),grid(P),u.reshape(-1,2)
def teeth():
    r=np.random.default_rng(11); L=[]
    for jaw,N in ((0,33),(1,30)):
        A=mouth_arc(400); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(A,axis=0),axis=1))]
        for i in range(N):
            u=.055+.89*(i+.5+r.uniform(-.28,.28))/N; q=np.array([np.interp(u*s[-1],s,A[:,k]) for k in (0,1)])
            if r.random()<.07: continue                                         # missing teeth
            sc=.91; x,y=q[0]*sc,.040+(q[1]-.040)*.94; cen=1-abs(2*u-1)
            hum=abs(u-.5)<.10 and r.random()<.75                                 # surviving human incisors
            l=(.0125 if hum else r.uniform(.015,.026)*(1.35 if .10<abs(u-.5)<.20 else 1))*(.55+.5*cen); w=.0043 if hum else r.uniform(.0024,.0034)
            inw=V(-x,.10-y,0); inw/=np.linalg.norm(inw); tang=V(-inw[1],inw[0],0); D=-1 if jaw==0 else 1
            lean=r.normal(0,.17); P=[];ns=6
            prof=[(-.32,1.0),(.0,1.12),(.30,1.0),(.62,.72 if not hum else .98),(.88,.36 if not hum else .85),(1.,.05 if not hum else .52)]
            for h,k in prof:
                c0=V(x,y,(-.0085 if jaw==0 else -.0165)+C.lipz(x/.91)*(1 if jaw==0 else .85))+V(0,0,D)*l*h+inw*l*(.30*max(h,0)**2+.03)+tang*lean*l*h
                P.append([c0+(tang*np.cos(a)*(1. if not hum else 1.05)+inw*np.sin(a)*(1 if not hum else .62-.2*h))*w*k for a in np.linspace(0,2*np.pi,ns+1)])
            P=np.array(P); Q=np.array([[H(*p) if jaw==0 else JW(*p) for p in R] for R in P])
            uv=np.stack(np.meshgrid(np.linspace(0,1,len(prof)),np.linspace(0,1,ns+1),indexing='ij'),-1)[...,::-1]*[1/64,1]+[(len(L)%64)/64,0]
            L.append((Q.reshape(-1,3),grid(Q,flip=(D>0)),uv.reshape(-1,2),[{('head','jaw')[jaw]:1.}]*(len(prof)*(ns+1))))
    v,f,u,b=join(L)
    return v,f,u,b
TONGUE=[V(0,.035,-.024),V(0,.085,-.017),V(0,.135,-.014),V(0,.183,-.0165)]
def tongue():
    s=Scene(); W=[.026,.031,.026,.012]
    for i in range(3):
        for t in np.linspace(0,1,4)[:-1]:
            p=lerp(TONGUE[i],TONGUE[i+1],t); w=lerp(W[i],W[i+1],t); s.ell(JW(*p),[w,.024,.0085],HR@JR,'t',.012)
    s.ell(JW(*TONGUE[3]),[.011,.015,.005],HR@JR,'t',.012)
    s.chain([JW(*(p+[0,0,.0125])) for p in TONGUE],[.0035]*4,'t',.006,1)
    return s
def gills(nf=22,ns=5):
    r=np.random.default_rng(3); L=[]
    for sd,g in (('R',1),('L',-1)):
        for gi,G in enumerate(GILL):
            from scipy.interpolate import CubicSpline
            cs=CubicSpline([0,.35,.7,1],np.array(G)*[g,1,1]); jit=r.normal(0,.006,3)
            torn=(sd=='L' and gi==1); end=.72 if torn else 1.
            pt=lambda t:H(*(cs(t)+jit*t*t)); bw=lambda t:{f'gill{gi}_0.{sd}':1-sdf.smooth(.30,.55,t),f'gill{gi}_1.{sd}':sdf.smooth(.30,.55,t)}
            T=np.linspace(0,end,9); v,f,u=tube([pt(t) for t in T],[.0078*(1-.72*t)+.0004 for t in T],7); u=u*[.12,1]
            L.append((v,f,u,[bw(t) for t in T for _ in range(8)]))
            for k in range(nf):
                for sgn in (1,-1):
                    t=.14+.84*(k+.5*(sgn>0)+r.uniform(-.2,.2))/nf*end; p=pt(t); d=pt(min(t+.03,1.03))-pt(t-.03); d/=np.linalg.norm(d)
                    sidev=np.cross(d,HR@V(g*.35,-.2,.9)); sidev/=np.linalg.norm(sidev); l=.056*np.sin(np.pi*min(1,(t*.80+.17)))**.8*r.uniform(.7,1.15)
                    if r.random()<.05: l*=.3
                    q=[p+(sidev*sgn*(h-.12*h*h)+d*(.42*h+.18*h*h)+V(0,0,-.34)*h*h+r.normal(0,.05,3)*h)*l for h in (0,.33,.68,1)]
                    v,f,u=tube(q,[.0021,.0019,.0013,.0002],3,.6); u=u*[.2,1]+[.15+.7*((k*2+(sgn>0))%11)/11,0]
                    L.append((v,f,u,[bw(t)]*len(v)))
    return join(L)
# ---------------------------------------------------------------- helmet (late-Soviet miner's helmet, headlamp bracket)
HC=V(0,-.006,.062); HT=HR@ry(7)@rx(13)
W=lambda *p:H(*HC)+HT@V(*p)
def helmet():
    s=Scene(); e=lambda c,r,**k:s.ell(W(*c),r,HT,**k)
    e((0,0,.0),[.114,.139,.104],k=.004); 
    s.cyl(W(0,.004,-.002),.1255,.0032,HT@np.diag([1,1,1.]),.003,k=.012)                # brim
    e((0,.108,-.004),[.074,.062,.0055],k=.010)                                  # peak
    for x in (-.030,0,.030): s.chain([W(x,.139*np.sin(a)*np.sqrt(1-(x/.114)**2),.104*np.cos(a)*np.sqrt(1-(x/.114)**2)) for a in np.linspace(-1.05,.75,9)],[.0052]*9,k=.006)
    s.chain([W(.1175*np.cos(a),.140*np.sin(a),.010) for a in np.linspace(0,2*np.pi,33)],[.0030]*33,k=.004)
    # cut: inside and below the brim
    e((0,0,-.003),[.1095,.1345,.0995],k=.002,op=1); s.box(W(0,0,-.108),[.3,.3,.1005],HT,k=.002,op=1)
    # damage: missing brim chunk, crack, dent
    s.ell(W(-.105,.070,.004),[.024,.030,.022],HT@rz(30),k=.003,op=1); s.ell(W(-.128,.045,.03),[.030,.028,.030],HT,k=.006,op=1)
    s.chain([W(*p) for p in [(-.10,.055,.022),(-.092,.05,.050),(-.080,.034,.066),(-.072,.036,.080),(-.052,.020,.094)]],[.0032,.0026,.0021,.0016,.0008],k=.002,op=1)
    s.ell(W(.098,-.055,.085),[.034,.034,.03],HT,k=.02,op=1)
    # rebuild shell where the dent cut through, strap lugs
    s.box(W(0,.132,.045),[.021,.006,.024],HT@rx(-18),.002,k=.003)                     # bracket plate
    for x in (-.017,.017): s.box(W(x,.137,.045),[.0028,.007,.022],HT@rx(-18),.001,k=.001)
    for x in (-.013,.013):
        for z in (.030,.062): s.cyl(W(x,.1395 if z<.05 else .130,z),.0032,.002,HT@rx(-108),.0008,k=.001)
    return s
LAMPC=(0,.158,.050); LR=HT@rx(-84)                 # lamp axis = local Z
LW=lambda *p:W(*LAMPC)+LR@V(*p)
def lamp():
    s=Scene()
    s.cyl(LW(0,0,-.006),.027,.013,LR,.004); s.cyl(LW(0,0,.010),.0315,.0065,LR,.0022); s.cyl(LW(0,0,-.021),.017,.006,LR,.003)
    for a in np.arange(0,360,30): s.box(LW(.0315*np.cos(np.radians(a)),.0315*np.sin(np.radians(a)),.010),[.0014,.0022,.0052],LR@rz(a),.0006,k=.001)
    s.cyl(LW(.027,0,-.006),.0075,.006,LR@ry(90),.0015); s.cyl(LW(.035,0,-.006),.0055,.004,LR@ry(90),.001)         # switch knob
    s.cyl(LW(0,-.028,-.010),.006,.007,LR@rx(90),.001)                                  # cable gland
    s.ell(LW(0,0,.0245),[.0268,.0268,.0205],LR,k=.001,op=1)                             # reflector bowl
    s.ell(LW(.030,.012,.017),[.008,.010,.007],LR,k=.002,op=1)                           # chipped bezel
    s.cyl(LW(0,0,.004),.0035,.004,LR,.001); s.ell(LW(0,0,.0105),[.0045,.0045,.0055],LR,k=.001)  # dead bulb
    return s
def lampglass():
    """cracked lens: remaining shards"""
    r=np.random.default_rng(5); c=V(-.007,.006,0); a=np.sort(r.uniform(0,2*np.pi,11)); v=[];f=[];u=[]
    for i in range(11):
        if i in (3,4,8): continue
        x,y=a[i],a[(i+1)%11]+(2*np.pi if i==10 else 0); k0=r.uniform(.05,.35); P=[c*(1-k0)+k0*V(.0275*np.cos((x+y)/2),.0275*np.sin((x+y)/2),0),V(.0275*np.cos(x),.0275*np.sin(x),0),V(.0275*np.cos((x+y)/2),.0275*np.sin((x+y)/2),0),V(.0275*np.cos(y),.0275*np.sin(y),0)]
        n=len(v); v+=[LW(p[0],p[1],.0125+r.normal(0,.0004)) for p in P]; u+=[[.5+p[0]*16,.5+p[1]*16] for p in P]; f+=[[n,n+1,n+2],[n,n+2,n+3]]
    return np.array(v),np.array(f),np.array(u),[{'head':1.}]*len(v)
# ---------------------------------------------------------------- belt, accumulator, cable
BC=lerp(J['pelvis'],J['spine1'],.80)+[0,0,-.045]; BN=J['spine1']-J['pelvis']; BN=BN/np.linalg.norm(BN)
_c=None
def smooth_cloth(X):
    global _c
    if _c is None:
        s=Scene(); j=J; s.chain([j['pelvis']+[0,-.05,.0],j['spine1']+[0,0,-.06],j['spine2']+[0,0,-.07],j['spine3']+[0,.01,-.09]],[.134,.112,.110,.135],'x',.06); _c=s.arr()     # trunk only, legs excluded
    return sdf.field(_c,X)
def F_belt(X):
    d=np.minimum(smooth_cloth(X),C.F_body(X)-.004); h=np.abs((X-BC)@BN)
    b=np.maximum(np.maximum(d-.0150,-(d-.0095)),h-.0215)+.0009; s=np.abs(h-.0165)-.0008
    return np.maximum(b,-np.maximum(-(d-.0143),s))                       # stitched groove
def on_belt(ang,off):
    """point on the belt surface at an angle around the belt axis"""
    x=V(1,0,0); y=np.cross(BN,x); y/=np.linalg.norm(y); d=x*np.cos(ang)+y*np.sin(ang); T=np.linspace(.03,.6,1500); f=smooth_cloth(BC+T[:,None]*d); assert (f>off).any(); t=T[np.argmax(f>off)]; return BC+d*t,d
def packs():
    s=Scene(); p,d=on_belt(np.radians(188),.036); R=np.stack([np.cross(BN,d),BN,d],1)
    s.box(p-BN*.03,[.045,.060,.021],R,.006); s.box(p+BN*.034,[.047,.012,.023],R,.004,k=.001)       # accumulator + lid
    for x in (-.03,.03): s.box(p+BN*.030+R[:,0]*x+d*.022,[.005,.014,.004],R,.0015,k=.001)
    s.box(p-BN*.034+d*.0205,[.032,.030,.0022],R,.001,k=.001); s.cyl(p+BN*.050+R[:,0]*.018,.0075,.008,basis(BN,d),.002)
    q,e=on_belt(np.radians(-38),.052); R2=basis(BN,e)                                              # self-rescuer canister
    s.cyl(q-BN*.035,.041,.066,R2,.005); 
    for z in (-.075,-.035,.012): s.cyl(q+BN*z,.0430,.0035,R2,.0015,k=.002)
    s.box(q-BN*.01+e*.042,[.010,.022,.005],np.stack([np.cross(BN,e),BN,e],1),.002,k=.001)
    b,f=on_belt(np.radians(90),.0155); R3=np.stack([np.cross(BN,f),BN,f],1)                        # buckle (belly side)
    s.box(b,[.030,.027,.0035],R3,.002); s.box(b,[.020,.017,.01],R3,.002,k=.001,op=1); s.box(b+f*.002,[.0025,.022,.0025],R3,.001,k=.001)
    return s
def cable():
    from scipy.interpolate import CubicSpline
    p,d=on_belt(np.radians(188),.036); R=np.cross(BN,d)
    hel=[LW(0,-.034,-.010),W(.012,.150,.088),W(.012,.085,.106),W(.010,.0,.1165),W(.004,-.085,.096),W(-.012,-.143,.034),W(-.02,-.158,-.014)]
    way=[(-.055,.375,.80),(-.075,.27,.86),(-.070,.12,.90),(-.045,-.02,.93),(-.062,-.16,.90),(-.105,-.27,.84),(-.15,-.345,.76)]; X=np.array(way)
    F=lambda q:np.minimum(C.F_cloth(q)*1.0,C.F_body(q))
    for _ in range(14): X=X-sdf.grad(F,X)*(F(X)[:,None]-.0055)*.8
    pts=np.vstack([hel,X,[p+BN*.075+R*.022,p+BN*.055+R*.018]]); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    S=np.linspace(0,s[-1],64); Q=CubicSpline(s,pts)(S)
    sl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))][6]; on=S>sl
    for _ in range(8):
        d_=F(Q); push=np.where((d_<.0045)&on,.0045-d_,0); Q=Q+sdf.grad(F,Q)*push[:,None]
    v,f,u=tube(Q,[.0040]*64,6); rg=f//7; y=Q[rg,1]; hel_=S[rg]<sl+.045; f=f[hel_.all(1)|((~hel_)&(y<.03)).all(1)]      # cable is torn between helmet and back
    return v,f,u*[1,24],np.repeat(S/s[-1],7),sl/s[-1]
