import bpy,bmesh,numpy as np
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def obj(v,f,name='o',uv=None):
    m=bpy.data.meshes.new(name); m.vertices.add(len(v)); m.vertices.foreach_set('co',np.asarray(v,np.float32).ravel()); f=np.asarray(f,np.int32)
    m.loops.add(f.size); m.loops.foreach_set('vertex_index',f.ravel()); m.polygons.add(len(f)); m.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype=np.int32)); m.update(calc_edges=True)
    if uv is not None: m.uv_layers.new(name='UVMap').data.foreach_set('uv',np.asarray(uv,np.float32).ravel())
    m.polygons.foreach_set('use_smooth',np.ones(len(f),bool)); o=bpy.data.objects.new(name,m); bpy.context.scene.collection.objects.link(o); return o
def act(o):
    for q in bpy.context.selected_objects: q.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active=o
def decimate(o,target,vg=None,fac=1.,inv=False):
    for _ in range(2):
        n=len(o.data.polygons)
        if n<=target*1.02: break
        m=o.modifiers.new('d','DECIMATE'); m.ratio=target/n; m.use_collapse_triangulate=True
        if vg: m.vertex_group=vg; m.vertex_group_factor=fac; m.invert_vertex_group=inv
        act(o); bpy.ops.object.modifier_apply(modifier=m.name)
def get(o):
    m=o.data; v=np.empty(len(m.vertices)*3,np.float32); m.vertices.foreach_get('co',v); m.calc_loop_triangles(); f=np.empty(len(m.loop_triangles)*3,np.int32); m.loop_triangles.foreach_get('vertices',f)
    return v.reshape(-1,3),f.reshape(-1,3)
def getuv(o):
    u=np.empty(len(o.data.loops)*2,np.float32); o.data.uv_layers.active.data.foreach_get('uv',u); return u.reshape(-1,3,2)
def unwrap(o,label,margin=.004,method=None,hard=None,limit=1.7,rounds=5):
    """charts that cannot be flattened with low distortion are bisected and solved again"""
    label=np.asarray(label).astype(int).copy()
    for r in range(rounds):
        U,sc=_unwrap(o,label,margin,hard=hard); bad=np.where((sc>limit)&(sc<1e9))[0]
        if not len(bad) or r==rounds-1: print('worst chart distortion',round(float(sc[sc<1e9].max()),2)); return U
        v,f=get(o); X=v[f].mean(1)
        for k in bad:
            i=np.where(label==k)[0]
            if len(i)<12: continue
            d=X[i]-X[i].mean(0); a=np.linalg.svd(d,full_matrices=False)[2][0]; label[i[d@a>0]]=label.max()+1
        label,_=clean(label,f,2,6)
def _unwrap(o,label,margin=.004,method='MINIMUM_STRETCH',hard=None,aspect=None):
    """seams on chart-label borders"""
    m=o.data
    if not m.uv_layers: m.uv_layers.new(name='UVMap')
    bm=bmesh.new(); bm.from_mesh(m); bm.faces.ensure_lookup_table()
    for e in bm.edges:
        L=e.link_faces; e.seam=bool(len(L)!=2 or label[L[0].index]!=label[L[1].index] or (hard is not None and L[0].normal.angle(L[1].normal,0)>hard))
    bm.to_mesh(m); bm.free(); act(o); v,f=get(o); label=np.asarray(label); X=v[f].astype(float); best=None; sc=np.full(label.max()+1,1e9)
    # try several solvers and keep the least distorted result for every chart
    for me,kw in (('MINIMUM_STRETCH',dict(iterations=60)),('ANGLE_BASED',{}),('CONFORMAL',{})):
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.unwrap(method=me,margin=margin,**kw); bpy.ops.object.mode_set(mode='OBJECT')
        U=getuv(o).astype(float); s=distort(X,U,label)
        if best is None: best=U.copy()
        for k in np.where(s<sc-.02)[0]: i=label==k; best[i]=U[i]; sc[k]=s[k]
    m.uv_layers.active.data.foreach_set('uv',best.astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=margin,rotate=True,shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT'); return getuv(o),sc
def distort(X,U,label):
    """area-weighted symmetric Dirichlet energy per chart after normalising scale (1 = isometric); flipped area is penalised"""
    e1,e2=X[:,1]-X[:,0],X[:,2]-X[:,0]; l1=np.linalg.norm(e1,axis=1)+1e-12; x2=(e1*e2).sum(1)/l1; n=np.linalg.norm(np.cross(e1,e2),axis=1); y2=n/l1+1e-12
    u1,u2=U[:,1]-U[:,0],U[:,2]-U[:,0]; a=u1/l1[:,None]; b=(u2-a*x2[:,None])/y2[:,None]; det=a[:,0]*b[:,1]-a[:,1]*b[:,0]; A=n/2; K=label.max()+1
    At=np.bincount(label,A,K); s2=np.bincount(label,A*np.abs(det),K)/np.maximum(At,1e-12); s2=np.maximum(s2,1e-12); fr=((a**2).sum(1)+(b**2).sum(1))/s2[label]; d=np.abs(det)/s2[label]
    E=np.minimum(.25*(fr+fr/np.maximum(d,1e-6)**2),40); E=np.where(det<=0,40,E); return np.bincount(label,A*E,K)/np.maximum(At,1e-12)+np.where(At>0,0,1e9)
def adj(f):
    e=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),1); k=e[:,0].astype(np.int64)*(f.max()+1)+e[:,1]; o=np.argsort(k,kind='stable'); fi=np.tile(np.arange(len(f)),3)[o]; k=k[o]; s=k[1:]==k[:-1]; return fi[:-1][s],fi[1:][s]
def clean(label,f,it=8,minf=60):
    """majority smoothing + absorb small islands"""
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    a,b=adj(f); n=len(f); A=coo_matrix((np.ones(len(a)*2),(np.r_[a,b],np.r_[b,a])),shape=(n,n)).tocsr(); u,l=np.unique(label,return_inverse=True)
    for _ in range(it): O=np.eye(len(u))[l]; l=np.argmax(A@O+O*.9,1)
    for _ in range(6):
        s=l[a]==l[b]; c,k=connected_components(coo_matrix((np.ones(s.sum()),(a[s],b[s])),shape=(n,n))); sz=np.bincount(k); small=sz[k]<minf
        if not small.any(): break
        O=np.eye(len(u))[l]; O[small]=0; W=np.zeros((c,len(u))); np.add.at(W,k,A@O); best=W.argmax(1); ok=W.max(1)>0; l=np.where(small&ok[k],best[k],l)
    s=l[a]==l[b]; c,k=connected_components(coo_matrix((np.ones(s.sum()),(a[s],b[s])),shape=(n,n))); return k,u[l]
