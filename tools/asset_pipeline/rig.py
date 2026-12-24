"""Skeleton definition + skin weights"""
import numpy as np,sdf,creature as C,parts as P
J=C.J; H=C.H; V=C.V
def bones():
    L=[]; a=lambda n,h,t,p,up=(0,0,1):L.append((n,np.array(h,float),np.array(t,float),p,up))
    a('root',(0,0,0),(0,.25,0),None)
    ch=['pelvis','spine1','spine2','spine3','chest','neck1','neck2','head']; pr='root'
    for i,n in enumerate(ch): a(n,J[n],J[ch[i+1]] if i<7 else H(0,.20,.02),pr); pr=n
    a('jaw',H(*C.JH),C.JW(0,.21,-.04),'head')
    for i in range(3): a(f'tongue{i}',C.JW(*P.TONGUE[i]),C.JW(*P.TONGUE[i+1]),'jaw' if i==0 else f'tongue{i-1}')
    for s,g in (('R',1),('L',-1)):
        n,up,r=P.eye_frame(g); c=H(*(C.EYE*[g,1,1])); f=C.HR@n; u=C.HR@up
        a(f'eye.{s}',c,c+f*.03,'head',u)
        for q in 'UD': a(f'lid{q}.{s}',c,c+f*.026,'head',u)
        for i,G in enumerate(C.GILL): p=[H(*(x*[g,1,1])) for x in G]; m=p[1]*.6+p[2]*.4; a(f'gill{i}_0.{s}',p[0],m,'head'); a(f'gill{i}_1.{s}',m,p[3],f'gill{i}_0.{s}')
        q=C.JS[s]; a(f'clav.{s}',q['clav'],q['upperarm'],'chest'); a(f'upperarm.{s}',q['upperarm'],q['forearm'],f'clav.{s}'); a(f'forearm.{s}',q['forearm'],q['hand'],f'upperarm.{s}'); a(f'hand.{s}',q['hand'],(q['f2'][0]+q['f3'][0])/2,f'forearm.{s}')
        a(f'thigh.{s}',q['thigh'],q['shin'],'pelvis'); a(f'shin.{s}',q['shin'],q['foot'],f'thigh.{s}'); a(f'foot.{s}',q['foot'],q['ball'],f'shin.{s}')
        for i in range(5):
            for m in range(3): a(f'f{i}_{m}.{s}',q[f'f{i}'][m],q[f'f{i}'][m+1],f'hand.{s}' if m==0 else f'f{i}_{m-1}.{s}')
            for m in range(2): a(f't{i}_{m}.{s}',q[f't{i}'][m],q[f't{i}'][m+1],f'foot.{s}' if m==0 else f't{i}_{m-1}.{s}')
    return L
NAMES=[b[0] for b in bones()]; IX={n:i for i,n in enumerate(NAMES)}; PAR=[IX[b[3]] if b[3] else -1 for b in bones()]
def hops():
    n=len(NAMES); D=np.full((n,n),99); np.fill_diagonal(D,0)
    for i,p in enumerate(PAR):
        if p>=0: D[i,p]=D[p,i]=1
    for k in range(n): D=np.minimum(D,D[:,k:k+1]+D[k:k+1])
    return D
def smooth_w(W,f,it,lam=.5):
    if not len(f): return W
    from scipy.sparse import coo_matrix
    n=len(W); r=np.r_[f[:,0],f[:,1],f[:,2],f[:,1],f[:,2],f[:,0]]; c=np.r_[f[:,1],f[:,2],f[:,0],f[:,0],f[:,1],f[:,2]]; A=coo_matrix((np.ones(len(r)),(r,c)),shape=(n,n)).tocsr(); A.data[:]=1; d=np.maximum(np.asarray(A.sum(1)).ravel(),1)[:,None]
    for _ in range(it): W=(1-lam)*W+lam*(A@W)/d
    return W
def top4(W):
    k=np.argsort(-W,1)[:,:4]; w=np.take_along_axis(W,k,1); w[w<.01]=0; z=w.sum(1)==0; w[z,0]=1; k[z,0]=IX['head'] if not z.all() else 0; w/=w.sum(1,keepdims=True); return k,w
def body_weights(X,f,cloth=False):
    B=C.B(); D=sdf.prims(B.arr(),np.asarray(X,float),len(B.bones)).astype(float); W=np.full((len(X),len(NAMES)),9.)
    for i,n in enumerate(B.bones): W[:,IX[n]]=D[:,i]
    if cloth:
        for n in NAMES:
            if n in('head','jaw','neck2') or n[:4] in('gill',) or n[0]=='f' and n[1].isdigit() or n[0]=='t' and n[1].isdigit(): W[:,IX[n]]=9
    near=W.argmin(1); s=np.array([.020 if n in('pelvis','spine1','spine2','spine3','chest') else .013 if n in('neck1','neck2') else .0055 if n in('head','jaw') else .013 if n.split('.')[0] in('clav','thigh','upperarm') else .010 if n.split('.')[0] in('forearm','shin','hand','foot') else .0038 for n in NAMES])[near][:,None]
    if cloth: s=s*1.8
    w=np.exp(-np.minimum((W-W.min(1,keepdims=True))/s,40))*(hops()[near]<=3); w/=w.sum(1,keepdims=True)
    return smooth_w(w,f,10 if cloth else 3)
def named(b): 
    W=np.zeros((len(b),len(NAMES))); 
    for i,d in enumerate(b):
        for k,x in d.items(): W[i,IX[k]]=x
    return W
def tongue_w(X):
    L=(((np.asarray(X)-H(*C.JH))@C.HR)@C.JR)+C.JH; y=L[:,1]; c=[.055,.110,.160]; W=np.zeros((len(X),len(NAMES))); k=np.stack([np.exp(-((y-q)/.030)**2) for q in c],1); k[y>.16,2]+=5; k/=k.sum(1,keepdims=True)
    for i in range(3): W[:,IX[f'tongue{i}']]=k[:,i]
    j=sdf.smooth(.055,.030,y); W*=(1-j)[:,None]; W[:,IX['jaw']]=j; return W
def rigid(n,name): W=np.zeros((n,len(NAMES))); W[:,IX[name]]=1; return W
