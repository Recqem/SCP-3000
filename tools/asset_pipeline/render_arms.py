"""First-person renders from the exported GLBs. usage: ASSETS OUT W H SPP [hero] clip:frame[:item] ..."""
import sys,numpy as np,bpy,bl,armrig as G,arms as A
from mathutils import Matrix,Vector
R,OUT,W,HH,SPP=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:6]); specs=sys.argv[6:]
bl.reset(); S=bpy.context.scene; S.render.fps=30; I=lambda p:(lambda b:(bpy.ops.import_scene.gltf(filepath=p),[o for o in S.objects if o not in b])[1])(set(S.objects))
ob=I(f'{R}/player/arms/player_arms_pc.glb'); arm=[o for o in ob if o.type=='ARMATURE'][0]
def hide(o,v): 
    for q in [o]+list(o.children_recursive): q.hide_render=v or (q.type=='MESH' and not q.name.split('.')[0].endswith('LOD0'))
hide(arm,False)
for o in S.objects:
    if o.name.startswith('Icosphere'): o.hide_render=True
def root(L): return [o for o in L if o.parent is None][0]
fl=root(I(f'{R}/player/arms/pc/flashlight.glb')); wt=root(I(f'{R}/player/arms/pc/wristwatch.glb')); vl=root(I(f'{R}/machinery/pc/valve_wheel.glb')); cr=root(I(f'{R}/props/pc/radiometer.glb')); ds=root(I(f'{R}/props/pc/door_service.glb'))
m4=lambda M3,p:Matrix(np.vstack([np.c_[M3,p],[0,0,0,1]]).tolist())
import mine
FLR=m4(G.M@mine.np.array([[0,0,-1],[0,1,0],[1,0,0]],float).T.T if False else np.array([[0,0,1],[0,1,0],[-1,0,0]],float)@G.ax((1,0,0),-14),G.M@G.PALM); WTR=m4(G.ax((0,0,1),90),G.M@(A.EL+[0,.142,.0590]))
hide(wt,False)
def put(o,bone,T): b=arm.pose.bones[bone]; o.rotation_mode='QUATERNION'; o.matrix_world=arm.matrix_world@b.matrix@arm.data.bones[bone].matrix_local.inverted()@T
for q in ('HandHour','HandMinute'): pass
for m in bpy.data.materials:
    if m.name.startswith('M_Mine') and m.use_nodes:
        T=m.node_tree; b=next((n for n in T.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if b and b.inputs['Base Color'].links: l=b.inputs['Base Color'].links[0].from_socket; c=T.nodes.new('ShaderNodeVertexColor'); x=T.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs[0].default_value=1; T.links.new(l,x.inputs[6]); T.links.new(c.outputs[0],x.inputs[7]); T.links.new(x.outputs[2],b.inputs['Base Color'])
w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.05,.06,.065,1)
def lt(p,t,e,s,c): L=bpy.data.lights.new('l','AREA'); L.energy=e; L.size=s; L.color=c; o=bpy.data.objects.new('l',L); S.collection.objects.link(o); o.location=p; o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler()
lt((-.5,-.1,.75),(0,.4,-.2),9,.35,(1,.9,.78)); lt((.9,.3,.35),(0,.4,-.2),4,.3,(.7,.85,1)); lt((.1,1.3,.3),(0,.4,-.2),7,.5,(.8,.9,1))
cam=bpy.data.cameras.new('c'); cam.lens_unit='FOV'; cam.angle=np.radians(78); cam.clip_start=.01; co=bpy.data.objects.new('c',cam); S.collection.objects.link(co); S.camera=co; co.rotation_euler=(np.radians(90),0,0)
S.render.engine='CYCLES'; S.cycles.device='CPU'; S.cycles.samples=SPP; S.cycles.use_denoising=True; S.cycles.max_bounces=4; S.render.use_persistent_data=True; S.render.resolution_x,S.render.resolution_y=W,HH; S.view_settings.view_transform='AgX'
for t in arm.animation_data.nla_tracks: t.mute=True
for sp in specs:
    p=sp.split(':'); c,fr=p[0],int(p[1]); view=p[2] if len(p)>2 else ''; a=[x for x in bpy.data.actions if x.name.split('-')[0].split('_')[0]==c][0]; arm.animation_data.action=a
    try: arm.animation_data.action_slot=a.slots[0]
    except Exception: pass
    S.frame_set(fr); bpy.context.view_layer.update(); nof=c in('IdleEmpty','CheckWatch') or c.startswith('TurnValve'); hide(fl,nof); hide(vl,not c.startswith('TurnValve')); hide(ds,c!='OpenDoor'); hide(cr,not(c=='PickUp'))
    put(fl,'grip_L',FLR); put(wt,'wristtwist_L',WTR); vl.matrix_world=Matrix.Translation(Vector(G.WC))@Matrix.Rotation(np.pi/2,4,'X')@Matrix.Translation((0,0,-.385))
    if c=='TurnValve': th=G.valve(fr/30/1.4)[2]*G.TURN; wh=[o for o in vl.children_recursive if o.name.split('.')[0]=='Wheel'][0]; wh.rotation_mode='QUATERNION'; wh.rotation_quaternion=Matrix.Rotation(-np.radians(th),4,'Z').to_quaternion()
    cr.matrix_world=Matrix.Translation((.09,.52,-.52))@Matrix.Rotation(.3,4,'Z') if fr<22 else Matrix.Translation((9,9,9)); ds.matrix_world=Matrix.Translation((.315,.578,-1.125))@Matrix.Rotation(np.pi,4,'Z')@Matrix.Translation((0,0,0)) 
    if view: L=[float(x) for x in view.split(',')]; co.location=L[:3]; co.rotation_euler=(Vector(L[3:6])-Vector(L[:3])).to_track_quat('-Z','Y').to_euler(); cam.angle=np.radians(L[6])
    else: co.location=(0,0,0); co.rotation_euler=(np.radians(82),0,0); cam.angle=np.radians(78)
    S.render.filepath=f'{OUT}/{c}_{fr:03d}{"v" if view else ""}.png'; bpy.ops.render.render(write_still=True)
