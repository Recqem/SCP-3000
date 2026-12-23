"""Per limb: how far the IK target is out of reach (mm). usage: [clip...]"""
import bpy,sys,numpy as np,anim,creature as C
from anim import *
for n,T,l,_,f in anim.CLIPS:
    if sys.argv[1:] and n not in sys.argv[1:]: continue
    o={}
    for i in range(int(round(T*60))+1):
        t=i/60; p=Pose(); neutral(p); f(p,t,T); p.solve()
        for sd in 'RL':
            q=C.JS[sd]
            for k,a,b,c in(('hand','upperarm','forearm','hand'),('foot','thigh','shin','foot')):
                h=getattr(p,k)[sd]; tg=p.G@(q[c]+h['p'])+p.g if k=='hand' else p.G@(q['ball']+h['p']+h['R']@rx(-h['heel'])@(q[c]-q['ball']))+p.g
                m=np.linalg.norm(tg-p.P[IX[c+'.'+sd]])*1e3; o.setdefault(k+sd,[]).append((m,t))
    print(n,{k:'%.0f @%.2fs'%max(v)+(' [%.2f-%.2f]'%(min(t for m,t in v if m>3),max(t for m,t in v if m>3)) if max(v)[0]>3 else '') for k,v in o.items()})
