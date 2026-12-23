"""Finds same-facing coplanar overlapping faces (z-fighting) in the props. usage: [names]"""
import bpy,sys,numpy as np,mine,kit as K
from kit import MATS
for q in(0,1,2):
  K.Q=q
  for n in sys.argv[1:] or mine.P:
    Ts=[];Ms=[]
    def go(nd,R,t):
        g=K.Geo(); nd.geo and nd.geo(g); R2=R@nd.R;t2=R@nd.pos+t
        if len(g.m): Ts.append(g.tris()@R2.T+t2);Ms.extend(g.m)
        [go(c,R2,t2) for c in nd.ch]
    go(mine.P[n][0](),np.eye(3),np.zeros(3)); T=np.vstack(Ts);M=np.array(Ms); N=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);A=np.linalg.norm(N,axis=1);N/=A[:,None]+1e-15;A/=2; D=(N*T[:,0]).sum(1); lo,hi=T.min(1),T.max(1); hit=0;ex=[]
    for i in np.where(A>1e-4)[0]:
        for w in((1/3,1/3,1/3),(.6,.2,.2),(.2,.6,.2),(.2,.2,.6)):
            p=np.array(w)@T[i]; j=np.where((np.abs(N@p-D)<1.5e-4)&(N@N[i]>.9995)&(A>1e-6)&(lo<=p+1e-5).all(1)&(hi>=p-1e-5).all(1))[0]; j=j[j!=i]
            if len(j):
                a,b,c=T[j,0],T[j,1],T[j,2]; s=np.stack([(np.cross(y-x,p-x)*N[j]).sum(1) for x,y in((a,b),(b,c),(c,a))],1); k=j[(s>1e-7).all(1)]
                if len(k): hit+=A[i]/4; ex.append((MATS[M[i]],MATS[M[k[0]]],p.round(3).tolist()))
    if hit>5e-4: print(f'LOD{q} {n:22s} {hit*1e4:7.1f} cm2',ex[0],ex[len(ex)//2])
