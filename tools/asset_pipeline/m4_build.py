"""Stage 4: assemble meshes + armature + materials for one LOD set"""
import sys,os,numpy as np,bpy,creature as C,parts as P,rig,bl,sdf
from PIL import Image
def write_tex(OUT,TD,S,sets=('body','head','cloth','gear','parts'),pre='miner_'):
    """engine set: albedo / normal / ORM"""
    os.makedirs(TD,exist_ok=True)
    for n in sets:
        z=np.load(f'{OUT}/tex_{pre}{n}.npz'); rs=lambda a:np.asarray(Image.fromarray(a).resize((S,S),Image.LANCZOS)) if a.shape[0]!=S else a
        A=rs(z['albedo']); N=rs(z['normal']); O=np.dstack([rs(z['ao']),rs(z['roughness']),rs(z['metallic'])])
        if A.shape[2]==4: Image.fromarray(A).save(f'{TD}/{pre}{n}_albedo.png')
        else: Image.fromarray(A).save(f'{TD}/{pre}{n}_albedo.jpg',quality=93,subsampling=0)
        Image.fromarray(N).save(f'{TD}/{pre}{n}_normal.jpg',quality=95,subsampling=0); Image.fromarray(O).save(f'{TD}/{pre}{n}_orm.jpg',quality=93,subsampling=0)
        for i,c in enumerate(('ao','roughness','metallic')): Image.fromarray(O[...,i]).save(f'{TD}/{pre}{n}_{c}.jpg',quality=92)
def occl_group():
    g=bpy.data.node_groups.get('glTF Material Output')
    if not g: g=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree'); g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    return g
def material(name,TD,key,coat=0.,spec=.5,sss=0.,two=False):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m=bpy.data.materials.new(name); m.use_nodes=True; T=m.node_tree; b=T.nodes['Principled BSDF']; L=T.links.new
    al=f'{TD}/{key}_albedo.png'; al=al if os.path.exists(al) else f'{TD}/{key}_albedo.jpg'
    def im(p,data):
        n=T.nodes.new('ShaderNodeTexImage'); n.image=bpy.data.images.load(p,check_existing=True); 
        if data: n.image.colorspace_settings.name='Non-Color'
        return n
    a=im(al,0); L(a.outputs[0],b.inputs['Base Color'])
    if al.endswith('png'): L(a.outputs[1],b.inputs['Alpha'])
    n=T.nodes.new('ShaderNodeNormalMap'); L(im(f'{TD}/{key}_normal.jpg',1).outputs[0],n.inputs[1]); L(n.outputs[0],b.inputs['Normal'])
    s=T.nodes.new('ShaderNodeSeparateColor'); L(im(f'{TD}/{key}_orm.jpg',1).outputs[0],s.inputs[0]); L(s.outputs[1],b.inputs['Roughness']); L(s.outputs[2],b.inputs['Metallic'])
    g=T.nodes.new('ShaderNodeGroup'); g.node_tree=occl_group(); L(s.outputs[0],g.inputs[0]); m.use_backface_culling=not two; return m
def mk(name,v,f,uv,W,mats,mi=None):
    o=bl.obj(v,f,name,uv); k,w=rig.top4(W)
    for n in rig.NAMES: o.vertex_groups.new(name=n.replace('.','_'))
    for j in range(4):
        for b in np.unique(k[:,j]):
            i=np.where((k[:,j]==b)&(w[:,j]>0))[0]
            for q in np.unique(np.round(w[i,j],3)): o.vertex_groups[int(b)].add(i[np.round(w[i,j],3)==q].tolist(),float(q),'REPLACE')
    for m in mats: o.data.materials.append(m)
    if mi is not None: o.data.polygons.foreach_set('material_index',np.asarray(mi,np.int32))
    return o
def atlas(u,r): return np.asarray(u)*[r[1]-r[0],r[3]-r[2]]+[r[0],r[2]]
def armature():
    A=bpy.data.armatures.new('MinerSkeleton'); o=bpy.data.objects.new('AmphibianMiner',A); bpy.context.scene.collection.objects.link(o); bl.act(o); bpy.ops.object.mode_set(mode='EDIT')
    from mathutils import Vector
    for n,h,t,p,up in rig.bones():
        b=A.edit_bones.new(n.replace('.','_')); b.head=h; b.tail=t; b.align_roll(Vector(up))
        if p: b.parent=A.edit_bones[p.replace('.','_')]
    bpy.ops.object.mode_set(mode='OBJECT'); return o
def build(OUT,TD,lod=0,arm=None):
    """lod -> triangle budgets"""
    q=[dict(b=None,c=None,g=None,f=22,t=1),dict(b=7000,c=2700,g=2300,f=7,t=.36),dict(b=2900,c=1100,g=950,f=4,t=.17),dict(b=1300,c=520,g=430,f=3,t=.08)][lod]
    M=[material('M_Miner_Skin',TD,'miner_body'),material('M_Miner_Head',TD,'miner_head'),material('M_Miner_Cloth',TD,'miner_cloth',two=True),material('M_Miner_Gear',TD,'miner_gear',two=True),material('M_Miner_Parts',TD,'miner_parts')]
    O=[]
    cache=f'{OUT}/w.npz'
    if not os.path.exists(cache):
        z=np.load(f'{OUT}/lo_body.npz'); c=np.load(f'{OUT}/lo_cloth.npz'); np.savez(cache,b=rig.body_weights(z['v'],z['f']),c=rig.body_weights(c['v'],c['f'],True))
    w=np.load(cache); z=np.load(f'{OUT}/lo_body.npz'); O.append(mk('Skin',z['v'],z['f'],z['uv'],w['b'],M[:2],z['mat'])); 
    if q['b']: bl.decimate(O[-1],q['b'])
    z=np.load(f'{OUT}/lo_cloth.npz'); O.append(mk('Coveralls',z['v'],z['f'],z['uv'],w['c'],[M[2]])); 
    if q['c']: bl.decimate(O[-1],q['c'])
    # gear: helmet + lamp follow the head, belt set follows the pelvis, cable follows skin
    z=np.load(f'{OUT}/lo_gear.npz'); v,f,I=z['v'],z['f'],z['mat']-10; vi=np.zeros(len(v),int); vi[f.ravel()]=np.repeat(I,3); W=np.zeros((len(v),len(rig.NAMES))); W[np.isin(vi,(0,1,5)),rig.IX['head']]=1
    pw=lambda X,s1:np.stack([1-s1,s1],1); m=np.isin(vi,(2,3)); W[m,rig.IX['pelvis']]=.65; W[m,rig.IX['spine1']]=.35
    from scipy.spatial import cKDTree; m=vi==3; cz=np.load(f'{OUT}/lo_cloth.npz'); D_,K_=cKDTree(cz['v']).query(v[m],k=24); g_=1/(D_+.004)**2; g_/=g_.sum(1,keepdims=True); bw=(w['c'][K_]*g_[...,None]).sum(1)      # belt follows the cloth under it
    D_,K_=cKDTree(v[m]).query(v[m],k=28); bw=bw[K_].mean(1); W[m]=bw/bw.sum(1,keepdims=True)
    m=vi==4; cv,_,_,cs,sl=P.cable(); from scipy.spatial import cKDTree; s=cs[cKDTree(cv).query(v[m])[1]]; wb=rig.body_weights(v[m],np.zeros((0,3),int),True); hd=s<sl+.10
    ob=np.argsort(s); ker=np.ones(30)/30; w2=wb[ob]; bk=~hd[ob]; w2[bk]=np.stack([np.convolve(np.pad(w2[bk][:,i],(15,14),'edge'),ker,'valid') for i in range(w2.shape[1])],1); wb[ob]=w2; e=sdf.smooth(.93,.98,s)[:,None]
    wb=wb*(1-e)+(rig.rigid(len(wb),'pelvis')*.65+rig.rigid(len(wb),'spine1')*.35)*e; wb[hd]=0; wb[hd,rig.IX['head']]=1; W[m]=wb
    keep=np.ones(len(f),bool) if lod<2 else I!=5
    he=np.isin(I,(0,1,5))
    for nm,sel in (('Helmet',he&keep),('Belt',~he&keep)):
        uq,ff=np.unique(f[sel],return_inverse=True); O.append(mk(nm,v[uq],ff.reshape(-1,3),z['uv'][sel],W[uq],[M[3]]))
        if q['g']: bl.decimate(O[-1],int(q['g']*sel.sum()/len(f)))
    L=[]
    e=P.eyes(*[(20,11),(14,8),(10,6),(8,5)][lod]); L.append((e[0],e[1],atlas(e[2][e[1]],(0,.5,.5,1)),rig.named(e[3])))
    e=P.lids(*[(13,6),(9,6),(7,6),(5,6)][lod]); L.append((e[0],e[1],atlas(e[2][e[1]],(.5,1,.75,1)),rig.named(e[3])))
    e=P.teeth(); T=(e[0],e[1],atlas(e[2][e[1]],(.5,1,.5,.75)),rig.named(e[3]))
    if q['t']<1: L.append(dec(T,q['t'])) 
    else: L.append(T)
    t=np.load(f'{OUT}/lo_parts.npz'); T=(t['v'],t['f'],atlas(t['uv'],(0,.5,0,.5)),rig.tongue_w(t['v'])); L.append(dec(T,q['t']) if q['t']<1 else T)
    e=P.gills(max(q['f'],3)); T=(e[0],e[1],atlas(e[2][e[1]],(.5,1,0,.5)),rig.named(e[3])); L.append(dec(T,.7) if lod>=2 else T)
    v=np.vstack([a[0] for a in L]); n=np.cumsum([0]+[len(a[0]) for a in L]); f=np.vstack([a[1]+k for a,k in zip(L,n)]); O.append(mk('HeadParts',v,f,np.vstack([a[2] for a in L]),np.vstack([a[3] for a in L]),[M[4]]))
    for o in O:
        o.name=f'{o.name}_LOD{lod}'; o.data.name=o.name
        if arm: o.parent=arm; mo=o.modifiers.new('Armature','ARMATURE'); mo.object=arm
    return O
def dec(T,r):
    o=mk('tmp',T[0],T[1],T[2],T[3],[]); bl.decimate(o,int(len(T[1])*r)); v,f=bl.get(o); uv=bl.getuv(o); W=np.zeros((len(v),len(rig.NAMES)))
    for x in o.data.vertices:
        for g in x.groups: W[x.index,g.group]=g.weight
    bpy.data.objects.remove(o); return v,f,uv,W/np.maximum(W.sum(1,keepdims=True),1e-9)
