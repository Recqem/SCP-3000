"""Amphibian miner: anatomy as bone-tagged SDF primitives. Blender axes: +Y forward, +Z up, metres. .R = +X."""
import numpy as np, sdf
from sdf import Scene
V=lambda *a:np.array(a,float)
def rx(d): a=np.radians(d);c,s=np.cos(a),np.sin(a); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def ry(d): a=np.radians(d);c,s=np.cos(a),np.sin(a); return np.array([[c,0,s],[0,1,0],[-s,0,c]])
def rz(d): a=np.radians(d);c,s=np.cos(a),np.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1]])
def basis(z,up=(0,0,1)):
    z=np.asarray(z,float);z=z/np.linalg.norm(z);x=np.cross(up,z);x/=np.linalg.norm(x);return np.stack([x,np.cross(z,x),z],1)
mir=lambda p:np.asarray(p,float)*[-1,1,1]
lerp=lambda a,b,t:np.asarray(a)*(1-t)+np.asarray(b)*t
rng=np.random.default_rng(7)
# ---------------------------------------------------------------- joints
J=dict(pelvis=V(0,-.44,.585),spine1=V(.004,-.33,.69),spine2=V(.026,-.18,.775),spine3=V(.034,-.01,.795),chest=V(.012,.15,.755),
       neck1=V(-.004,.33,.665),neck2=V(-.006,.425,.625),head=V(0,.505,.625))
HR=ry(-4)@rx(-7); H0=J['head']
H=lambda *p:H0+HR@V(*p)
JA=24.; JH=V(0,.006,-.030)            # jaw hinge (head space), bind-pose opening
JR=rx(-JA)
JW=lambda *p:H(*(JH+JR@(V(*p)-JH)))
SIDE={}
def side(sg):
    S=lambda *p:V(p[0]*sg,p[1],p[2])
    j=dict(clav=S(.035,.27,.70),upperarm=S(.185,.245,.635),forearm=S(.355,.12,.375),hand=S(.315,.375,.075),
           thigh=S(.105,-.445,.565),shin=S(.335,-.185,.385),foot=S(.305,-.515,.115),ball=S(.355,-.385,.028))
    if sg<0: j['hand']=j['hand']+[0,-.07,0]; j['forearm']=j['forearm']+[0,-.02,.005]; j['shin']+=[.01,.03,-.01]
    # fingers
    ang=[-52,-14,3,20,38]; L=[.115,.185,.205,.195,.155]; base=[(-.030,.022),(-.026,.088),(-.004,.098),(.019,.092),(.038,.076)]
    out=8
    for i in range(5):
        A=np.radians(ang[i]+out); d=V(np.sin(A),np.cos(A),0)
        o=np.radians(out); bx,by=base[i]; b=V(bx*np.cos(o)+by*np.sin(o),by*np.cos(o)-bx*np.sin(o),0)
        h=j['hand']*[sg,1,0]+b; l=L[i]
        P=[h+V(0,0,.036),h+d*l*.44+V(0,0,.050 if i else .036),h+d*l*.76+V(0,0,.026),h+d*l+V(0,0,.0105)]
        j[f'f{i}']=[S(*p) for p in P]
    ang=[-22,-4,10,24,40]; L=[.105,.125,.13,.12,.10]; base=[(-.034,.0),(-.018,.012),(0,.014),(.018,.006),(.034,-.010)]
    for i in range(5):
        A=np.radians(ang[i]+14); d=V(np.sin(A),np.cos(A),0); o=np.radians(18); bx,by=base[i]
        h=j['ball']*[sg,1,0]+V(bx*np.cos(o)+by*np.sin(o),by*np.cos(o)-bx*np.sin(o),0)
        P=[h+V(0,0,.024),h+d*L[i]*.5+V(0,0,.028),h+d*L[i]+V(0,0,.0095)]
        j[f't{i}']=[S(*p) for p in P]
    return j
JS={'R':side(1),'L':side(-1)}
EYE=V(.0655,.1235,.0425); ER=.0190
GILL=[]
for i,(y,z,L,up) in enumerate([(-.018,.052,.15,.62),(-.042,.022,.175,.22),(-.052,-.012,.15,-.16)]):
    b=V(.098-.008*abs(i-1),y,z); d=V(.62,-.72,up); d/=np.linalg.norm(d)
    GILL.append([b,b+d*L*.35+V(0,0,.008),b+d*L*.7+V(0,-.012,.006),b+d*L+V(0,-.034,-.012)])

def body(k=1.):
    s=Scene(); c=s.cone; j=J
    # ---- trunk: emaciated, kyphotic, with scoliosis
    s.chain([j['pelvis']+[0,-.03,-.005],j['spine1']+[0,.0,-.05],j['spine2']+[0,0,-.062]],[.090,.075,.079],['pelvis','spine1'],.06)
    s.chain([j['spine2']+[0,0,-.062],j['spine3']+[0,.01,-.095],j['chest']+[0,0,-.10],j['neck1']+[0,-.04,-.035]],[.079,.108,.112,.070],['spine2','spine3','chest'],.06)
    s.ell(j['spine3']+[0,.05,-.125],[.128,.175,.105],rx(-14),'spine3',.05)
    s.ell(j['chest']+[0,.035,-.105],[.135,.125,.098],rx(-22),'chest',.05)
    s.ell(j['spine1']+[0,.06,-.13],[.082,.13,.055],rx(24),'spine1',.05)      # sagging belly
    # vertebrae (spinous processes) + erector spinae
    pts=[j['pelvis']+[0,-.02,.07],j['spine1']+[0,-.012,.022],j['spine2']+[0,-.004,.012],j['spine3']+[0,0,.010],j['chest']+[0,.0,.012],j['neck1']+[0,.0,.035],j['neck2']+[0,.0,.045]]
    bn=['pelvis','spine1','spine2','spine3','chest','neck1']
    pp=np.array(pts); 
    from scipy.interpolate import CubicSpline
    cs=CubicSpline(np.arange(len(pp)),pp)
    for q,u in enumerate(np.linspace(.12,5.7,23)):
        p=cs(u); t=cs(u,1); t/=np.linalg.norm(t); up=np.cross([1,0,0],t); b=bn[min(int(u),5)]
        r=.0115+.004*np.sin(u*1.1)+(.0025 if 2<u<4 else 0)
        c(p-up*.018,p+up*.004-t*.008,r*1.2,r*.72,b,.013)
        if .8<u<4.8:
            for sg in (1,-1): c(p+V(sg*.030,0,-.012)-t*.018,p+V(sg*.031,0,-.012)+t*.018,.021,.021,b,.02)
    # ribs
    RB=[]
    for sg in (1,-1):
        for i in range(9):
            u=1.95+i*.27; p=cs(u); b=['spine2','spine3','chest'][min(int(u)-2,2)]
            w=.106+.036*np.sin(i/7*np.pi*.9+.35); dz=.17-.012*abs(i-4)
            P=[p+V(sg*w*np.sin(a)*1.02,.085*(a/2.6)**1.3-.01,-.018-dz*.5*(1-np.cos(a))) for a in np.linspace(.30,2.35,7)]
            RB.append((P,b))
        c(j['chest']+[sg*.02,.12,-.17],j['spine3']+[sg*.035,.02,-.215],.028,.02,'chest',.03)
    for (P,_),Q in zip(RB,[s.proj(P,.0035) for P,_ in RB]): s.chain(list(Q),[.004,.0075,.0085,.0085,.0085,.0075,.004],_,.009)
    # pelvis: iliac crests, sacrum
    for sg in (1,-1):
        s.chain([j['pelvis']+[sg*.035,-.055,.075],j['pelvis']+[sg*.092,.01,.070],j['pelvis']+[sg*.105,.075,.028]],[.018,.021,.017],'pelvis',.03)
    s.ell(j['pelvis']+[0,-.055,.0],[.088,.075,.085],None,'pelvis',.05)
    # neck + throat
    s.chain([j['neck1']+[0,-.06,-.03],j['neck2']+[0,0,-.012],H(0,-.02,.012)],[.078,.069,.070],['neck1','neck2'],.045)
    s.chain([j['chest']+[0,.17,-.14],j['neck2']+[0,.0,-.06],JW(0,.055,-.050)],[.045,.044,.040],['neck1','neck2'],.04)
    for sg in (1,-1):
        c(j['chest']+[sg*.03,.175,-.11],H(sg*.078,-.035,.0),.016,.021,'neck2',.018)       # sternocleidomastoid
        c(j['neck1']+[sg*.028,-.03,.02],H(sg*.045,-.045,.045),.028,.028,'neck2',.025)      # trapezius upper
        for i in range(3): # throat folds
            y=.02+.032*i; c(lerp(j['neck1'],j['neck2'],y*9)+[sg*.018,.0,-.088-.006*i],lerp(j['neck1'],j['neck2'],y*9)+[sg*.062,-.02,-.045],.008,.007,'neck1',.012)
    for sd,sg in (('R',1),('L',-1)): limb(s,JS[sd],sd,sg)
    head(s)
    return s

def limb(s,q,sd,sg):
    c=s.cone; O=lambda *p:V(p[0]*sg,p[1],p[2]); n=lambda x:f'{x}.{sd}'
    a,e,w=q['upperarm'],q['forearm'],q['hand']; ch=J['chest']
    # shoulder girdle
    c(q['clav'],a+[0,.0,.035],.013,.016,n('clav'),.02)
    s.chain([ch+O(.045,-.125,.005),ch+O(.105,-.07,-.012),a+[0,-.035,.035]],[.022,.027,.026],n('clav'),.03)  # scapular spine
    c(ch+O(.05,-.15,.0),ch+O(.118,-.155,-.09),.026,.022,n('clav'),.03)
    c(ch+O(.028,.02,.012),a+[0,0,.028],.032,.030,n('clav'),.035)             # trapezius
    c(ch+O(.035,.12,-.13),a+O(.005,.03,-.045),.042,.024,'chest',.03)       # pectoral
    c(J['spine3']+O(.09,-.03,-.09),a+O(-.012,-.03,-.05),.034,.022,'chest',.035) # latissimus
    s.ell(lerp(a,e,.12)+O(.012,.004,.015),[.047,.05,.062],basis(a-e),n('upperarm'),.022) # deltoid
    d=e-a
    c(a,e,.027,.0215,n('upperarm'),.02)
    c(lerp(a,e,.25)+O(-.008,.026,-.002),lerp(a,e,.78)+O(-.004,.022,.004),.0255,.0135,n('upperarm'),.007)  # biceps
    c(lerp(a,e,.22)+O(.014,-.026,-.004),lerp(a,e,.68)+O(.014,-.022,.0),.0275,.017,n('upperarm'),.007)  # triceps
    c(e+O(.004,-.022,.004),e+O(.0,-.008,-.01),.018,.018,n('forearm'),.012)         # olecranon
    c(e+O(.024,.004,.004),e+O(-.022,.012,.002),.017,.016,n('forearm'),.014)       # condyles
    c(e,w,.019,.0165,n('forearm'),.018)
    c(lerp(e,w,.06)+O(.019,.010,.012),lerp(e,w,.55)+O(.011,.004,.010),.0255,.010,n('forearm'),.006)  # brachioradialis
    c(lerp(e,w,.08)+O(-.016,-.002,-.008),lerp(e,w,.52)+O(-.010,.0,-.004),.0245,.010,n('forearm'),.006)  # flexors
    c(lerp(e,w,.5)+O(.004,.010,.010),lerp(e,w,.97)+O(.0,.006,.010),.009,.0065,n('forearm'),.008)   # tendon
    c(w+O(.019,-.012,.008),w+O(.021,-.004,.004),.0125,.010,n('forearm'),.010)     # ulna head
    # palm
    k0=q['f1'][0];k3=q['f4'][0]
    c(w,lerp(k0,k3,.5)+[0,-.03,-.004],.0235,.021,n('hand'),.02)
    for i in range(1,5):
        c(w+O((i-2.5)*.009,.012,-.004),q[f'f{i}'][0],.0155,.0128,n('hand'),.012)
        c(w+O((i-2.5)*.006,.0,.016),q[f'f{i}'][0]+[0,-.004,.0095],.0042,.0036,n('hand'),.006)    # extensor tendons
    c(w+O(-.012,.01,-.008),q['f0'][0],.018,.0155,n('hand'),.014)
    c(w+O(.018,.01,-.018),k3+[0,-.02,-.016],.0145,.012,n('hand'),.014)
    fin(s,q,'f',sd,sg,[.0128,.0116,.0120,.0113,.0102],3)
    webs(s,q,'f',sd,range(1,5),.62,.40,n('hand'))
    webs(s,q,'f',sd,[0,1],.42,.30,n('hand'))
    # ---- leg
    h,kn,an,b=q['thigh'],q['shin'],q['foot'],q['ball']
    s.ell(h+O(.004,-.045,.005),[.068,.074,.072],None,n('thigh'),.04)          # gluteus
    c(h,kn,.052,.030,n('thigh'),.035)
    c(lerp(h,kn,.12)+[0,.025,.03],lerp(h,kn,.80)+[0,.010,.022],.041,.020,n('thigh'),.009)     # rectus femoris
    c(lerp(h,kn,.35)+O(.026,.0,.020),lerp(h,kn,.86)+O(.021,.004,.006),.030,.017,n('thigh'),.007) # vastus lat.
    c(lerp(h,kn,.10)+[0,-.02,-.035],lerp(h,kn,.88)+[0,-.024,-.016],.039,.015,n('thigh'),.009)  # hamstrings
    s.ell(kn+O(.008,.024,.010),[.024,.021,.026],None,n('shin'),.014)         # patella
    c(kn+O(.020,-.004,-.01),kn+O(-.024,.002,-.01),.022,.022,n('shin'),.016)
    c(kn,an,.023,.0185,n('shin'),.02)
    c(lerp(kn,an,.10)+[0,.012,-.020],lerp(kn,an,.92)+[0,.012,-.010],.013,.010,n('shin'),.010)   # tibial crest
    c(lerp(kn,an,.14)+O(.014,-.006,.020),lerp(kn,an,.52)+O(.010,-.004,.020),.033,.012,n('shin'),.007) # gastrocnemius lat
    c(lerp(kn,an,.14)+O(-.014,-.004,.014),lerp(kn,an,.48)+O(-.010,-.004,.016),.031,.012,n('shin'),.007)
    heel=an+O(-.004,-.048,-.082)
    c(lerp(kn,an,.55)+[0,-.004,.020],an+O(0,-.030,-.018),.012,.012,n('shin'),.02)   # Achilles
    s.ell(lerp(an,heel,.45)+[0,.004,0],[.023,.040,.042],None,n('foot'),.025); c(lerp(kn,an,.75)+[0,-.012,-.0],heel+[0,.004,.01],.014,.020,n('foot'),.025)
    c(an+O(.024,0,-.004),an+O(-.026,.006,.004),.013,.014,n('foot'),.012)           # malleoli
    c(an,heel,.030,.025,n('foot'),.02)
    c(heel,b+[0,0,.004],.021,.018,n('foot'),.018)
    c(an+[0,.01,-.012],b+[0,0,.016],.027,.017,n('foot'),.022)
    for i in range(5): c(an+[0,.02,-.012],q[f't{i}'][0],.012,.0118,n('foot'),.012)
    fin(s,q,'t',sd,sg,[.0135,.0112,.011,.0108,.0115],2)
    webs(s,q,'t',sd,range(5),.72,.50,n('foot'))

def fin(s,q,p,sd,sg,R,nseg):
    for i in range(5):
        P=q[f'{p}{i}']; r=R[i]
        for m in range(nseg):
            b=f'{p}{i}_{m}.{sd}'; x,y=P[m],P[m+1]; last=m==nseg-1
            s.cone(x,y,r*(1-.12*m),r*(.80-.10*m),b,.006)
            s.ell(x+[0,0,.002],[r*1.06]*3,None,b,.009)           # knuckle
            if last:
                d=(y-x)/np.linalg.norm(y-x)
                s.ell(y-d*.002,[r*.86,r*.98,r*.66],basis(d)[:,[0,2,1]],b,.006)          # adhesive pad
                n=y+V(0,0,r*.50); s.cone(n-d*.010,n+d*.010+V(0,0,-.004),.0046,.0015,b,.002) # remnant of a human nail
def webs(s,q,p,sd,idx,mid,cen,bone):
    idx=list(idx)
    def at(P,u):
        u=u*(len(P)-1); i=min(int(u),len(P)-2); return lerp(P[i],P[i+1],u-i)
    for i,k in zip(idx[:-1],idx[1:]):
        A,B=q[f'{p}{i}'],q[f'{p}{k}']; dz=V(0,0,-.004)
        a=[at(A,u)+dz for u in (0,mid*.5,mid)]; b=[at(B,u)+dz for u in (0,mid*.5,mid)]
        c0=lerp(a[1],b[1],.5)*.5+lerp(a[0],b[0],.5)*.5+[0,0,-.003]; c1=lerp(at(A,cen),at(B,cen),.5)+dz+[0,0,-.004]
        t=.0027; bb=[f'{p}{i}_0.{sd}',f'{p}{k}_0.{sd}']
        for tr,bn in (((a[0],b[0],c0),bone),((a[0],a[1],c0),bb[0]),((b[0],b[1],c0),bb[1]),((a[1],c1,c0),bb[0]),((b[1],c1,c0),bb[1]),((a[1],a[2],c1),f'{p}{i}_1.{sd}'),((b[1],b[2],c1),f'{p}{k}_1.{sd}')):
            s.tri(*tr,t,bn,.004)

def mouth_arc(n=25,w=.108,y0=.040,y1=.243,p=2.5):
    """superelliptic lip line, right corner to left corner"""
    a=np.linspace(0,np.pi,n); cx=np.cos(a); sx=np.sin(a)
    return np.stack([w*np.sign(cx)*np.abs(cx)**(2/p),y0+(y1-y0)*np.abs(sx)**(2/p)],1)
def lipz(x,w=.108): return -.024*(np.abs(x)/w)**2.2+.004*np.exp(-(x/.03)**2)
def head(s):
    c=s.cone; h='head'
    s.ell(H(0,.012,.040),[.093,.112,.068],HR,h,.03)                    # cranium
    s.ell(H(0,.122,.022),[.095,.117,.044],HR@rx(-6),h,.03)               # broad salamander muzzle
    s.ell(H(0,-.055,.030),[.075,.05,.055],HR,h,.03)
    for g in (1,-1):
        S=lambda x,y,z:H(x*g,y,z)
        s.chain([S(.016,.160,.050),S(.050,.147,.066),S(.084,.112,.0625),S(.099,.070,.044)],[.0095,.0135,.0135,.009],h,.014)
        s.chain([S(.020,.152,.052),S(.052,.151,.0605),S(.086,.121,.0565)],[.006,.0085,.007],h,.006)        # hooded fold over the eye
        s.chain([S(.044,.160,.024),S(.066,.153,.0195),S(.088,.128,.022)],[.0045,.0060,.0045],h,.007)       # bag under the eye   # brow
        s.chain([S(.063,.165,.020),S(.094,.130,.013),S(.112,.075,.012),S(.112,.02,.012)],[.014,.0185,.020,.018],h,.018)     # zygomatic
        s.ell(S(.090,.000,-.010),[.032,.050,.038],HR,h,.025)                         # jaw muscle
        s.ell(S(.050,.010,.080),[.040,.058,.028],HR,h,.025)                           # temporalis
        c(S(.016,.215,.026),S(.020,.223,.020),.0125,.0115,h,.012)                   # nasal ala
        c(S(.026,.205,.010),S(.050,.190,.002),.010,.009,h,.014)
        c(S(.034,.215,.016),S(.072,.140,.002),.0055,.006,h,.009)                      # nasolabial fold
        c(S(.108,-.028,.022),S(.112,-.040,.002),.010,.008,h,.010)                       # shrivelled ear remnant
        c(S(.112,-.030,.030),S(.106,-.046,.026),.006,.005,h,.005)
    s.chain([H(0,.140,.062),H(0,.175,.057),H(0,.210,.040),H(0,.224,.026)],[.0135,.0140,.0110,.0085],h,.012)       # human nose bridge
    A=mouth_arc()
    s.chain([H(x,y,-.004+lipz(x)) for x,y in A],[.0085]*len(A),h,.014)      # upper lip
    for g in (1,-1):
        S=lambda x,y,z:H(x*g,y,z)
        s.ell(S(.121,.090,-.004),[.018,.040,.011],HR,h,.022,1)                      # hollow cheek
        s.ell(S(.106,.045,.060),[.018,.034,.020],HR,h,.030,1)                       # hollow temple
        s.ell(S(.031,.180,.0475),[.010,.028,.010],HR,h,.022,1)                       # beside the nasal bone
        c(S(.030,.120,.098),S(.012,.150,.074),.004,.003,h,.012,1)                    # frown lines
    # labial skin joining the drooping upper lip to the muzzle, frayed near the right corner
    U=[H(x,y,-.004+lipz(x)) for x,y in A]; Q=[H(x*.93,.040+(y-.040)*.95,.012) for x,y in A]
    for i in range(len(A)-1): s.tri(U[i],U[i+1],Q[i],.0050,h,.012); s.tri(U[i+1],Q[i+1],Q[i],.0050,h,.012)
    # carve palate, orbits, nostrils
    s.ell(H(0,.112,-.018),[.080,.102,.024],HR,h,.008,1)
    for g in (1,-1):
        S=lambda x,y,z:H(x*g,y,z)
        n=V(.60,.76,.08); 
        s.ell(S(*(EYE+n*.004)),[ER+.0012]*3,None,h,.006,1)
        s.chain([S(.0060,.237,.030),S(.0135,.237,.020),S(.0210,.226,.017)],[.0026,.0050,.0024],h,.005,1)
    # ---- mandible (closed-pose coordinates, opened by JW)
    m='jaw'; R=HR@JR
    s2=Scene(); s2.bones=s.bones
    s.ell(JW(0,.112,-.036),[.086,.116,.0215],R,m,.010)
    s.chain([JW(x*.99,y-.004,-.021+lipz(x)*.85) for x,y in A],[.0078]*len(A),m,.014)
    for g in (1,-1):
        s.chain([JW(.100*g,.018,-.026),JW(.092*g,.085,-.040),JW(.055*g,.185,-.044),JW(0,.222,-.042)],[.019,.0155,.013,.014],m,.016)
        c(JW(.030*g,.06,-.052),JW(.020*g,.17,-.050),.016,.011,m,.02)
        # stretched cheek membrane between the jaws
        for t in np.linspace(0,1,5): pass
        a0,a1=H(.104*g,.052,-.004),H(.104*g,.018,-.006); b0,b1=JW(.103*g,.050,-.022),JW(.103*g,.015,-.02)
        s.tri(a0,a1,b0,.0034,h,.010); s.tri(a1,b1,b0,.0034,m,.010)
    s.ell(JW(0,.103,-.013),[.077,.101,.0185],R,m,.008,1)
    s.chain([H(0,.085,-.022),H(0,.02,-.030),H(0,-.05,-.026)],[.026,.031,.020],h,.012,1)    # pharynx
    # gum ridges
    s.chain([H(x*.915,.040+(y-.040)*.945,-.007+lipz(x)) for x,y in A],[.0062]*len(A),h,.007)
    s.chain([JW(x*.905,.036+(y-.040)*.940,-.0185+lipz(x)*.85) for x,y in A],[.0062]*len(A),m,.007)
    # gill roots (operculum folds)
    for g in (1,-1):
        for i,G in enumerate(GILL):
            b=G[0]*[g,1,1]; s.cone(H(*(b+[-g*.018,.010,0])),H(*(G[1]*[g,1,1]*.55+b*.45)),.017,.0085,f'gill{i}_0.'+('R' if g>0 else 'L'),.012)
    for g in (1,-1):
        for i in range(3): c(H(.085*g,-.058-.010*i,.045-.02*i),H(.078*g,-.050-.012*i,-.032-.01*i),.006,.005,'neck2',.008)

def macro(X):  # low-frequency organic irregularity and skin folds, metres
    W=X+.02*np.stack([sdf.nfbm(X,16,61,2),sdf.nfbm(X,16,62,2),sdf.nfbm(X,16,63,2)],1)
    neck=sdf.smooth(.24,.33,X[:,1])*(1-sdf.smooth(.47,.53,X[:,1]))*sdf.smooth(.42,.5,X[:,2]); fold=np.clip(1-np.abs(sdf.nfbm(W*[.45,1.6,.6],38,71,2))*3.0,0,1)
    all_=np.clip(1-np.abs(sdf.nfbm(W*[1,1,.6],26,73,2))*3.2,0,1)
    low=.18+.82*sdf.smooth(.05,.16,X[:,2]); return low*( .0030*sdf.nfbm(X,14,3,3)+.0011*sdf.nfbm(X,55,9,3)+.0042*neck*fold+.0016*all_*(1-neck))
_B=None
def B():
    global _B
    if _B is None: _B=body()
    return _B
def F_body(X): return sdf.field(B().arr(),X)+macro(X)

# ---------------------------------------------------------------- coveralls
def cloth_scene():
    s=Scene(); c=s.cone; j=J
    s.chain([j['pelvis']+[0,-.05,.0],j['spine1']+[0,0,-.06],j['spine2']+[0,0,-.07],j['spine3']+[0,.01,-.09],j['chest']+[0,.01,-.09],j['neck1']+[0,-.07,-.03]],[.132,.108,.108,.135,.135,.085],'x',.06)
    for sd,sg in (('R',1),('L',-1)):
        q=JS[sd]; h,kn,an=q['thigh'],q['shin'],q['foot']; a,e,w=q['upperarm'],q['forearm'],q['hand']
        c(h+[0,-.02,.0],kn+[0,0,-.004],.098,.062,'x',.05); c(kn+[0,-.004,-.006],an+[0,-.004,-.012],.062,.052,'x',.03)
        c(j['chest']+[sg*.05,-.02,-.02],a,.072,.066,'x',.05); c(a,e,.066,.052,'x',.04); c(e,w,.052,.040,'x',.03)
    return s
_C=None
def F_cloth(X):
    global _C
    if _C is None: _C=cloth_scene().arr()
    d=sdf.field(_C,X)
    # folds: warped ridged noise stretched along gravity and seams
    W=X+.035*np.stack([sdf.nfbm(X,9,21,2),sdf.nfbm(X,9,22,2),sdf.nfbm(X,9,23,2)],1)
    r=1-np.abs(sdf.nfbm(W*[1.0,1.0,.40],13,31,2))*2.3; r2=1-np.abs(sdf.nfbm(W*[.5,1.0,1.0],24,37,2))*2.2
    from parts import BC,BN
    ci=.25+.75*sdf.smooth(.02,.075,np.abs((X-BC)@BN)); d=d-ci*(.0120*np.clip(r,0,1)**1.5+.0040*np.clip(r2,0,1)**2)+.007
    b=F_body(X); m=-(b-.0065); k=.012; h=np.maximum(k-np.abs(d+m*-1*-1),0)/k  # stay at least 6.5 mm outside of the skin
    return np.minimum(d,b-.0065)
def cloth_mask(X):
    """>0 where fabric survives (metres-ish margin). Drives alpha-scissor tears."""
    j=J; n=.045*sdf.nfbm(X,11,51,4)+.010*sdf.nfbm(X,70,57,3)
    def along(a,b): d=b-a; return ((X-a)@d)/(d@d),np.linalg.norm(X-a-np.clip(((X-a)@d)/(d@d),0,1)[:,None]*d,axis=1),np.linalg.norm(d)
    m=np.full(len(X),-1.)
    lab=np.full((len(X),6),9.)
    seg=[]
    for sd in 'RL':
        q=JS[sd]; seg+=[(q['thigh'],q['shin']),(q['shin'],q['foot']),(q['upperarm'],q['forearm']),(q['forearm'],q['hand'])]
    rad=[.098,.058,.062,.048]*2
    D=[]; T=[]; Ls=[]
    for (a,b),r in zip(seg,rad): t,d,l=along(a,b); D.append(d-r); T.append(t); Ls.append(l)
    ts=[along(j['pelvis'],j['spine1']),along(j['spine1'],j['spine2']),along(j['spine2'],j['spine3']),along(j['spine3'],j['chest']),along(j['chest'],j['neck1'])]
    for (t,d,l),r in zip(ts,[.13,.11,.125,.135,.09]): D.append(d-r-.02); T.append(t); Ls.append(l)
    D=np.array(D);T=np.array(T); near=D.argmin(0); t=T[near,np.arange(len(X))]
    L=np.array(Ls)[near]
    # legs
    m=np.where(near==0,.3,m); m=np.where(near==1,(.60-t)*L,m); m=np.where(near==4,.3,m); m=np.where(near==5,(.10-t)*L,m)
    # sleeves: right torn off at the shoulder, left reaches past the elbow
    m=np.where(near==2,(.30-t)*L,m); m=np.where(near==6,.3,m); m=np.where(near==7,(.42-t)*L,m); m=np.where(near==3,-.2,m)
    tor=near>=8; m=np.where(tor,.3,m)
    # back split open along the spine by the growing vertebrae
    y=X[:,1]; cx=np.interp(y,[-.44,-.18,-.01,.15,.33],[0,.026,.034,.012,0]); top=np.interp(y,[-.44,-.33,-.18,-.01,.15,.33],[.62,.67,.74,.75,.72,.63])
    half=np.interp(y,[-.42,-.36,-.2,.0,.17,.30],[-.05,.01,.055,.075,.050,-.02]); 
    rip=np.abs(X[:,0]-cx)-half; m=np.where(tor&(X[:,2]>top-.10),np.minimum(m,rip),m)
    flank=np.linalg.norm((X-[.13,-.06,.64])/[1,1.25,1],axis=1)-.085; m=np.where(tor,np.minimum(m,flank),m)     # ribs exposed on the right
    m=np.where(near==4,np.minimum(m,np.linalg.norm(X-[-.30,-.22,.44],axis=1)-.060),m)       # left knee worn through
    m=np.minimum(m,.415+.02-X[:,1]-.16*np.clip((X[:,2]-.62)/.2,-1,1)*0-(.0))                     # collar line below
    m=np.where(X[:,1]>.31,np.minimum(m,(.345-X[:,1])),m)
    hole=sdf.nfbm(X,8,91,3); m=np.minimum(m,(.40-hole)*.12)
    return m+n
