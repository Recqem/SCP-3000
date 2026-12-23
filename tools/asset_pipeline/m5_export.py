"""Stage 5: animated GLB per platform. usage: cache_dir assets_root platform"""
import sys,os,json,struct,shutil,numpy as np,bpy,bl,rig,anim,m4_build as M
from mathutils import Matrix,Quaternion,Vector
def bake(arm,clips=anim.CLIPS,mod=anim,names=None):
    names=names or rig.NAMES; bn=[n.replace('.','_') for n in names]; RM=[np.array(arm.data.bones[b].matrix_local)[:3,:3] for b in bn]; arm.animation_data_create()
    for b in bn: arm.pose.bones[b].rotation_mode='QUATERNION'
    for n,T,l,_,f in clips:
        R,L,_=mod.sample(n,T,l,f); act=bpy.data.actions.new(n+('-loop' if l else '')); arm.animation_data.action=act
        for k,b in enumerate(bn):
            pb=arm.pose.bones[b]; q=[Matrix(RM[k].T@r[k]@RM[k]).to_quaternion() for r in R]
            loc=(L-0)@RM[k] if names[k]=='pelvis' else None
            if loc is None and max(abs(abs(a.dot(Quaternion()))-1) for a in q)<1e-7: q=[q[0],q[-1]]; fr=[0,len(R)-1]
            else: fr=range(len(R))
            for i,(j,a) in enumerate(zip(fr,q)):
                if i and a.dot(q[i-1])<0: a.negate()
                pb.rotation_quaternion=a; pb.keyframe_insert('rotation_quaternion',frame=j)
                if loc is not None: pb.location=loc[j]; pb.keyframe_insert('location',frame=j)
        arm.animation_data.action=None; t=arm.animation_data.nla_tracks.new(); t.name=act.name; s=t.strips.new(act.name,0,act); t.mute=False
        for b in bn: arm.pose.bones[b].matrix_basis=Matrix()
def export(path,objs,anims=True,**k):
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',use_selection=True,export_yup=True,export_apply=False,export_tangents=True,export_animations=anims,export_animation_mode='NLA_TRACKS',export_force_sampling=True,export_optimize_animation_size=True,export_skins=True,export_influence_nb=4,export_image_format='AUTO',export_jpeg_quality=93,export_extras=True,export_def_bones=False,**k)
def patch(path,fn):
    b=open(path,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; J=json.loads(b[20:20+n]); rest=b[20+n:]; fn(J); s=json.dumps(J,separators=(',',':'),ensure_ascii=False).encode(); s+=b' '*(-len(s)%4); open(path,'wb').write(b'glTF'+struct.pack('<II',2,20+len(s)+len(rest))+struct.pack('<I',len(s))+b'JSON'+s+rest); return J
def mats(J):
    for m in J.get('materials',[]):
        if 'Cloth' in m['name'] or 'Cutout' in m['name']: m.update(alphaMode='MASK',alphaCutoff=.5,doubleSided=True)
        else: m.pop('alphaMode',None); m.pop('alphaCutoff',None)
if __name__=='__main__':
    OUT,ROOT,pl=sys.argv[1:4]; S={'pc':2048,'android':1024}[pl]; bl.reset(); bpy.context.scene.render.fps=30
    D=f'{ROOT}/monsters/amphibian_miner'; os.makedirs(D,exist_ok=True); TD=f'{ROOT}/textures/amphibian_miner/{pl}_{S}'; M.write_tex(OUT,TD,S)
    arm=M.armature(); O=[]
    for l in ((0,1,2) if pl=='pc' else (1,2,3)): O+=M.build(OUT,TD,l,arm)
    tris={o.name:len(o.data.polygons) for o in O}; bake(arm)
    p=f'{D}/amphibian_miner_{pl}.glb'; export(p,[arm]+O); J=patch(p,mats); print(tris,os.path.getsize(p)/1e6,[a['name'] for a in J['animations']],len(J['skins'][0]['joints']))
    if pl=='pc':
        AD=f'{ROOT}/animations/amphibian_miner'; os.makedirs(AD,exist_ok=True); export(f'{AD}/amphibian_miner_animations.glb',[arm])
        json.dump(dict(fps=30,root_motion=False,note='Root never moves. Move the CharacterBody at ground_speed (scale AnimationPlayer speed with the real speed) to avoid foot sliding.',clips={n:dict(length=T,loop=bool(l),ground_speed_mps=round(anim.SPEED.get(n,0),3),**({'hit_time':[.52,.72]} if n=='Attack' else {'hit_time':[.29,.40]} if n=='Bite' else {'sound_time':.55} if n=='Scream' else {})) for n,T,l,_,f in anim.CLIPS}),open(f'{AD}/clips.json','w'),indent=1)
    json.dump(tris,open(f'{OUT}/tris_{pl}.json','w'))
