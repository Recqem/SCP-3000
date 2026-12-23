"""Beauty renders straight from the exported GLB (so they show exactly what ships). usage: glb out_prefix clip frame view[,view]"""
import sys,numpy as np,bpy,bl,prev
from mathutils import Vector
glb,out,clip,fr,views=sys.argv[1:6]; res=(1400,1050); bl.reset(); bpy.ops.import_scene.gltf(filepath=glb); S=bpy.context.scene; S.render.fps=30
arm=[o for o in S.objects if o.type=='ARMATURE'][0]
for o in S.objects:
    if '_LOD' in o.name and not o.name.endswith('LOD0'): o.hide_render=True
    if o.type=='MESH' and o.name.startswith('Icosphere'): o.hide_render=True
for t in arm.animation_data.nla_tracks: t.mute=True
arm.animation_data.action=bpy.data.actions[[a.name for a in bpy.data.actions if a.name.startswith(clip)][0]]
try: arm.animation_data.action_slot=arm.animation_data.action.slots[0]
except Exception: pass
S.frame_set(int(fr)); bpy.context.view_layer.update()
bpy.ops.mesh.primitive_plane_add(size=30); g=bpy.context.object; m=bpy.data.materials.new('floor'); m.use_nodes=True; T=m.node_tree; b=T.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.035,.035,.038,1); n=T.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=3; n.inputs['Detail'].default_value=8; r=T.nodes.new('ShaderNodeMapRange'); r.inputs[3].default_value=.12; r.inputs[4].default_value=.75; T.links.new(n.outputs[0],r.inputs[0]); T.links.new(r.outputs[0],b.inputs['Roughness']); bp=T.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.25; T.links.new(n.outputs[0],bp.inputs['Height']); T.links.new(bp.outputs[0],b.inputs['Normal']); g.data.materials.append(m)
prev.light(bg=.035); h=arm.matrix_world@arm.pose.bones['head'].head; hx=arm.matrix_world@arm.pose.bones['head'].tail; c=(h+hx)/2+Vector((0,.02,.0))
V=dict(front=((.0,3.1,.75),(0,0,.42),62),side=((3.3,.06,.62),(0,.06,.43),62),back=((-1.0,-2.7,1.35),(0,-.05,.45),60),persp=((2.0,2.3,.8),(0,.05,.42),62),head=(tuple(c+Vector((.50,.78,.14))),tuple(c),75),scream=((1.7,2.2,.55),(0,.12,.52),62))
for v in views.split(','): prev.shoot(f'{out}{v}.png',*V[v],res,40)
