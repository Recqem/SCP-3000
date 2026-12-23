"""usage: CACHE ASSETS pc|android"""
import sys,os,json,numpy as np,bpy,bl,arms as A,armrig as G,m4_build as M,m5_export as X5
from mathutils import Vector
OUT,ROOT,pl=sys.argv[1:4]; S={'pc':2048,'android':1024}[pl]; bl.reset(); bpy.context.scene.render.fps=30; D=f'{ROOT}/player/arms'; TD=f'{ROOT}/textures/arms/{pl}_{S}'; os.makedirs(D,exist_ok=True); M.write_tex(OUT,TD,S,('main',),'arms_')
a=bpy.data.armatures.new('ArmsSkeleton'); arm=bpy.data.objects.new('PlayerArms',a); bpy.context.scene.collection.objects.link(arm); bl.act(arm); bpy.ops.object.mode_set(mode='EDIT')
for n,h,t,p,up in G.BN:
    b=a.edit_bones.new(n.replace('.','_')); b.head=h; b.tail=t; b.align_roll(Vector(up)); b.parent=a.edit_bones[p.replace('.','_')] if p else None
bpy.ops.object.mode_set(mode='OBJECT'); z=np.load(f'{OUT}/lo.npz'); mat=M.material('M_Player_Arms',TD,'arms_main'); O=[]; tris={}
for l,tg in enumerate((None,4600,2200) if pl=='pc' else (4600,2600,1300)):
    o=bl.obj(z['v'],z['f'],'r',z['uv']); 
    if tg: bl.decimate(o,tg)
    v,f=bl.get(o); uv=bl.getuv(o); bpy.data.objects.remove(o); W=G.weights(v)
    for s in 'RL':
        vv=v if s=='R' else v*[-1,1,1]; ff=f if s=='R' else f[:,::-1]; u=uv if s=='R' else uv[:,::-1]; o=bl.obj(vv,ff,f'Arm_{s}_LOD{l}',u); o.data.materials.append(mat); k=np.argsort(-W,1)[:,:4]; w=np.take_along_axis(W,k,1); w[w<.01]=0; w/=w.sum(1,keepdims=True)
        for n in G.NAMES: o.vertex_groups.new(name=n.replace('.','_'))
        for i in range(len(v)):
            for q in range(4):
                if w[i,q]>0: o.vertex_groups[G.IX[f'{G.NS[k[i,q]]}.{s}']].add([i],float(w[i,q]),'REPLACE')
        o.parent=arm; m=o.modifiers.new('Armature','ARMATURE'); m.object=arm; O.append(o); tris[o.name]=len(ff)
X5.bake(arm,G.CLIPS,G,G.NAMES); p=f'{D}/player_arms_{pl}.glb'; X5.export(p,[arm]+O); J=X5.patch(p,X5.mats); print(tris,round(os.path.getsize(p)/1e6,2),[q['name'] for q in J['animations']])
if pl=='pc':
    AD=f'{ROOT}/animations/player_arms'; os.makedirs(AD,exist_ok=True); X5.export(f'{AD}/player_arms_animations.glb',[arm]); json.dump(dict(fps=30,origin='camera position, forward -Z',clips={n:dict(length=T,loop=bool(l),**G.META.get(n,{})) for n,T,l in G.CL}),open(f'{AD}/clips.json','w'),indent=1)
