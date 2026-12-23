"""Skin weights of an exported GLB: every vertex weighted, and how much each mesh drifts from the nearest body skin during clips. usage: GLB"""
import sys,json,struct,numpy as np
from scipy.spatial import cKDTree
b=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',b[12:16])[0]; J=json.loads(b[20:20+n]); B=b[28+n:]
def acc(i):
    a=J['accessors'][i]; v=J['bufferViews'][a['bufferView']]; dt={5121:np.uint8,5123:np.uint16,5125:np.uint32,5126:np.float32}[a['componentType']]; k=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)[a['type']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',0) or k*dt().nbytes
    q=np.frombuffer(B,np.uint8,count=st*(a['count']-1)+k*dt().nbytes,offset=o); r=np.lib.stride_tricks.as_strided(q,(a['count'],k*dt().nbytes),(st,1)).copy().view(dt).reshape(a['count'],k); return r.astype(float)/({5121:255,5123:65535}[a['componentType']] if a.get('normalized') else 1)
def M(t,q,s): x,y,z,w=q/np.linalg.norm(q); R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]); m=np.eye(4); m[:3,:3]=R*s; m[:3,3]=t; return m
N=J['nodes']; par={c:i for i,x in enumerate(N) for c in x.get('children',[])}; sk=J['skins'][0]; IB=acc(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
def pose(an,u):
    T=[[np.array(x.get('translation',[0,0,0.])),np.array(x.get('rotation',[0,0,0,1.])),np.array(x.get('scale',[1,1,1.]))] for x in N]
    if an:
        for c in an['channels']:
            s=an['samplers'][c['sampler']]; k=int(np.abs(acc(s['input'])[:,0]-u).argmin()); T[c['target']['node']][dict(translation=0,rotation=1,scale=2)[c['target']['path']]]=acc(s['output'])[k]
    G={}
    def g(i): 
        if i not in G: G[i]=(g(par[i]) if i in par else np.eye(4))@M(*T[i])
        return G[i]
    return np.array([g(j) for j in sk['joints']])@IB
V={}; lv=min(x['name'][-4:] for x in N if '_LOD' in x.get('name',''))
for i,x in enumerate(N):
    if 'mesh' in x and 'skin' in x and x['name'].endswith(lv):
        q=[[acc(p['attributes'][k]) for k in('POSITION','JOINTS_0','WEIGHTS_0')] for p in J['meshes'][x['mesh']]['primitives']]; V[x['name']]=[np.vstack(z) for z in zip(*q)]
sn=[sk['joints'].index(j) for j in sk['joints']]; nm=[N[j]['name'] for j in sk['joints']]
for k,(p,j,w) in V.items(): print(k,len(p),'weight sum min %.3f'%w.sum(1).min(),'root-only verts',int(((j[np.arange(len(w)),w.argmax(1)]==nm.index('root')) if 'root' in nm else np.zeros(1)).sum()))
def skin(p,j,w,S): h=np.c_[p,np.ones(len(p))]; return sum(w[:,c:c+1]*np.einsum('nij,nj->ni',S[j[:,c].astype(int)],h) for c in range(4))[:,:3]
rest=pose(None,0); base={k:skin(*v,rest) for k,v in V.items()}; bk=[k for k in V if 'Coveralls' in k][0]
for k in V:
    if k.split('_')[0] not in('Belt','Helmet'): continue
    d0,_=cKDTree(base[bk]).query(base[k]); o={}
    for a in J['animations']:
        T=max(acc(s['input'])[-1,0] for s in a['samplers'][:1]); m=0
        for u in np.linspace(0,T,7): S=pose(a,u); d,_=cKDTree(skin(*V[bk],S)).query(skin(*V[k],S)); m=max(m,(d-d0).max())
        o[a['name'].replace('-loop','')]=round(m*1e3)
    print(k,'max extra gap to coveralls, mm',o)
