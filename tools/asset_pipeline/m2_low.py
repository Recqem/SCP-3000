"""Stage 2: low-poly + charts + UVs"""
import sys,time,numpy as np,creature as C,sdf,parts as P,bl
OUT,what=sys.argv[1],sys.argv[2]; t=time.time(); bl.reset()
hi=lambda n:(lambda z:(z['v'],z['f']))(np.load(f'{OUT}/hi_{n}.npz'))
def fn(v,f): n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); return n/(np.linalg.norm(n,axis=1,keepdims=True)+1e-12)
def pack2(v,f,uvs,mats): np.savez(f'{OUT}/lo_{what}.npz',v=v,f=f,uv=uvs,mat=mats); print(what,len(f),round(time.time()-t))
def axis_side(X,a,b,u):
    d=b-a; s=np.clip(((X-a)@d)/(d@d),0,1)[:,None]; w=X-a-s*d; return w@u>0
if what=='body':
    v,f=hi('body'); q0=C.JS['R'];q1=C.JS['L']
    # magnify head/hands/feet before quadric decimation (denser there), undo the warp afterwards
    W=[(C.H(0,.12,.0),1.0,.20),(q0['f2'][1],.8,.13),(q1['f2'][1],.8,.13),(q0['t2'][0],.35,.11),(q1['t2'][0],.35,.11)]
    def warp(x,inv=False):
        x=np.asarray(x,float)
        for c,g,R in (W[::-1] if inv else W):
            d=x-c; r=np.linalg.norm(d,axis=1); rr=np.linspace(0,3,6000); ww=rr*(1+g*np.exp(-(rr/R)**2)); x=c+d*((np.interp(r,ww,rr) if inv else np.interp(r,rr,ww))/np.maximum(r,1e-9))[:,None]
        return x
    o=bl.obj(warp(v),f); bl.decimate(o,21000); v,f=bl.get(o); v=warp(v,True).astype(np.float32); print('dec',len(f),round(time.time()-t))
    X=v[f].mean(1); N=fn(v,f); Hl=(X-C.H0)@C.HR; print('head tris',(Hl[:,1]>-.03).sum(),'hands',((X[:,2]<.12)&(X[:,1]>.2)).sum())
    B=C.B(); D=sdf.prims(B.arr(),X,len(B.bones)); nm=np.array(B.bones); near=nm[D.argmin(1)]
    cut=[r for r in B.arr() if r[1]==1 and r[2]>.0075]; 
    inn=np.full(len(X),9.); 
    for r in cut[-3:]+cut[-4:-3]:
        rr=r.copy(); rr[1]=0; inn=np.minimum(inn,sdf.field(rr[None],X)) if r[7]*0==0 and (r[0]!=1 or r[7]>.05) else inn
    ub,lb=[],[]
    lab=np.empty(len(X),object)
    tg=lambda n:n.split('.')[0]
    for i,n in enumerate(near):
        b=tg(n); s=n[-1] if '.' in n else ''
        if b in('head','jaw') or b.startswith('gill'): lab[i]='jaw' if b=='jaw' else 'head'
        elif b in ('pelvis','spine1','spine2','spine3','chest','neck1','neck2','clav'): lab[i]='torso'
        elif b in('hand',) or b[0]=='f' and b[1].isdigit(): lab[i]='hand'+s
        elif b in('foot',) or b[0]=='t' and b[1].isdigit(): lab[i]='foot'+s
        else: lab[i]=b+s
    lab=np.array([str(q) for q in lab],dtype='U16')
    for s,q in C.JS.items():
        sg=1 if s=='R' else -1
        for b,a,e,u in (('upperarm','upperarm','forearm',[sg*.6,-.8,0]),('forearm','forearm','hand',[sg*.7,.7,0]),('thigh','thigh','shin',[sg*.7,0,.7]),('shin','shin','foot',[sg*1.,0,0.])):
            m=lab==b+s; lab[m]=np.where(axis_side(X[m],q[a],q[e],np.array(u,float)),b+s+'a',b+s+'b')
        for b in('hand','foot'): m=lab==b+s; lab[m]=np.where(N[m][:,2]>-.12,b+s+'a',b+s+'b')
    m=lab=='torso'; zc=np.interp(X[:,1],[-.5,-.33,-.18,0,.15,.33,.5],[.57,.62,.69,.69,.66,.61,.60]); lab[m]=np.where(X[m][:,2]>zc[m],'torsoA','torsoB')
    mouth=(inn<.0035)&((lab=='head')|(lab=='jaw')); lab[mouth]=np.where(lab[mouth]=='jaw','mouthD','mouthU')
    lab[(lab=='head')&(Hl[:,1]<.062)&(Hl[:,2]>.052)]='cran'
    m=lab=='jaw'; lab[m]=np.where(X[m][:,0]>0,'jawR','jawL')
    for s,q in C.JS.items():
        m=lab=='foot'+s+'b'; lab[m]=np.where((X[m]-q['foot'])@(q['ball']-q['foot'])>.045*.13,'foot'+s+'b','foot'+s+'c')
        m=lab=='foot'+s+'a'; lab[m]=np.where((X[m]-q['foot'])@(q['ball']-q['foot'])>.0,'foot'+s+'a','foot'+s+'c')
    chart,lab=bl.clean(lab,f); ch=len(np.unique(chart)); print('charts',ch,round(time.time()-t),{k:int((lab==k).sum()) for k in np.unique(lab)})
    mat=np.isin(lab,['head','cran','jawL','jawR','jaw','mouthD','mouthU']).astype(np.int32)
    UV=np.zeros((len(f),3,2),np.float32)
    for k in (0,1):
        i=np.where(mat==k)[0]; uq,ff=np.unique(f[i],return_inverse=True); q=bl.obj(v[uq],ff.reshape(-1,3)); UV[i]=bl.unwrap(q,chart[i],.003 if k==0 else .004)
    pack2(v,f,UV,mat)
if what=='cloth':
    v,f=hi('cloth'); o=bl.obj(v,f); bl.decimate(o,6500); v,f=bl.get(o); X=v[f].mean(1); N=fn(v,f)
    seg=[]; nm=[]
    for s,q in C.JS.items():
        sg=1 if s=='R' else -1; seg+=[(q['thigh']+[sg*.03,.03,-.03],q['foot'],[sg*.6,-.2,.75],.085,'leg'+s),(q['upperarm']+[sg*.02,-.02,-.02],q['hand'],[sg*.7,-.7,.1],.062,'arm'+s)]
    d=[]
    for a,b,u,r,n in seg:
        ks=C.JS[n[-1]]; mid=ks['shin'] if n[:3]=='leg' else ks['forearm']; e=9.
        for p,q in ((a,mid),(mid,b)): w=q-p; tt=np.clip(((X-p)@w)/(w@w),0,1)[:,None]; e=np.minimum(e,np.linalg.norm(X-p-tt*w,axis=1))
        d.append(e-r)
    c=[C.J['pelvis'],C.J['spine1'],C.J['spine2'],C.J['spine3'],C.J['chest'],C.J['neck1']]; e=9.
    for p,q in zip(c[:-1],c[1:]): p=p+[0,0,-.06];q=q+[0,0,-.06]; w=q-p; tt=np.clip(((X-p)@w)/(w@w),0,1)[:,None]; e=np.minimum(e,np.linalg.norm(X-p-tt*w,axis=1))
    d.append(e-.115); near=np.argmin(d,0); lab=np.empty(len(X),'U8')
    for i,(a,b,u,r,n) in enumerate(seg):
        m=near==i; ks=C.JS[n[-1]]; mid=ks['shin'] if n[:3]=='leg' else ks['forearm']; first=((X-mid)@(a-mid)/np.linalg.norm(a-mid)>(X-mid)@(b-mid)/np.linalg.norm(b-mid)); u=np.array(u,float)
        side=np.where(first,axis_side(X,a,mid,u),axis_side(X,mid,b,u)); lab[m]=np.where(side[m],n+'a',n+'b')
    m=near==4; zc=np.interp(X[:,1],[-.5,-.33,-.18,0,.15,.33,.5],[.57,.62,.69,.69,.66,.61,.60]); lab[m]=np.where(X[m][:,2]>zc[m],'tA','tB')
    chart,lab=bl.clean(lab,f,8,40); print('charts',len(np.unique(chart))); q=bl.obj(v,f); UV=bl.unwrap(q,chart,.004); pack2(v,f,UV,np.full(len(f),2))
if what=='gear':
    # one atlas for all rigid gear
    V=[];F=[];I=[];n=0
    for k,(nme,tg) in enumerate((('helmet',2300),('lamp',1100),('packs',1300),('belt',560))):
        v,f=hi(nme); o=bl.obj(v,f); bl.decimate(o,tg); v,f=bl.get(o); V.append(v);F.append(f+n);I.append(np.full(len(f),k)); n+=len(v)
    v,f,u,s,_=P.cable(); q=np.unique(np.round(v,6),axis=0,return_inverse=True); nv=q[0]; ff=q[1].ravel()[f]; ff=ff[(ff[:,0]!=ff[:,1])&(ff[:,1]!=ff[:,2])&(ff[:,0]!=ff[:,2])]
    V.append(nv);F.append(ff+n);I.append(np.full(len(ff),4)); n+=len(nv)
    v,f,_,_=P.lampglass(); V.append(v);F.append(f+n);I.append(np.full(len(f),5))
    v,f,I=np.vstack(V).astype(np.float32),np.vstack(F),np.concatenate(I); X=v[f].mean(1); N=fn(v,f)
    lab=np.empty(len(f),'U16'); L=(X-C.H(*P.HC))@P.HT; Ln=N@P.HT
    m=I==0; lab[m]=np.where((Ln*L/np.array([.114,.139,.104])**2).sum(1)[m]>0,'ho','hi')
    def boxlab(N,R): q=N@R; a=np.abs(q).argmax(1); return np.char.add(a.astype(str),(np.take_along_axis(q,a[:,None],1)[:,0]>0).astype(int).astype(str))
    m=I==1; lab[m]=np.char.add('l',boxlab(N[m],P.LR)); 
    m=I==2; lab[m]=np.char.add('p',boxlab(N[m],np.stack([np.cross(P.BN,[1,0,0]),P.BN,[1,0,0]],1)))
    m=I==3; ce=P.BC; r=X-ce; r=r-(r@P.BN)[:,None]*P.BN; lab[m]=np.where((r*N).sum(1)[m]>0,np.where(X[m][:,0]>0,'bo1','bo0'),np.where(X[m][:,0]>0,'bi1','bi0'))
    m=I==4; ax=np.array([P.cable()[0].reshape(-1,7,3)[:,:6].mean(1)])[0]
    from scipy.spatial import cKDTree
    kk=cKDTree(ax).query(X[m])[1]; tg=np.gradient(ax,axis=0)[kk]; sd=((X[m]-ax[kk])*np.cross(tg,[.3,.2,1.])).sum(1)>0; lab[m]=[f'c{k//6}{"ab"[int(s)]}' for k,s in zip(kk,sd)]; m=I==5; lab[m]='g'
    chart,lab=bl.clean(lab,f,2,4); print('charts',len(np.unique(chart))); q=bl.obj(v,f); UV=bl.unwrap(q,chart,.003,'ANGLE_BASED'); pack2(v,f,UV,I+10)
if what=='parts':
    v,f=hi('tongue'); o=bl.obj(v,f); bl.decimate(o,600); v,f=bl.get(o); N=fn(v,f); up=C.HR@C.JR@C.V(0,0,1); chart,_=bl.clean(np.where(N@up>-.1,'a','b'),f,4,30); q=bl.obj(v,f); UV=bl.unwrap(q,chart,.01); pack2(v,f,UV,np.full(len(f),20))
