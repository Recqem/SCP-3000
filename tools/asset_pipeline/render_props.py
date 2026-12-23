"""Studio renders of prop GLBs. usage: OUTDIR SIZE SPP glb[:az:el[:pose]] ...   pose: Node=axisdeg,... (glTF axis from extras)"""
import sys,os,numpy as np,bpy,bl,prev
from mathutils import Vector,Quaternion
out,size,spp=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
for spec in sys.argv[4:]:
    p=spec.split(':'); glb=p[0]; az=float(p[1]) if len(p)>1 and p[1] else 32; el=float(p[2]) if len(p)>2 and p[2] else 18; pose=dict(x.split('=') for x in p[3].split(',')) if len(p)>3 and p[3] else {}; tag=p[4] if len(p)>4 else ''
    bl.reset(); bpy.ops.import_scene.gltf(filepath=glb); S=bpy.context.scene; P=[]
    for o in S.objects:
        if o.type!='MESH': continue
        if not o.name.endswith('_LOD0'): o.hide_render=True
    for k,d in pose.items(): o=bpy.data.objects[k]; a=o['axis']; o.rotation_mode='QUATERNION'; o.rotation_quaternion=o.rotation_quaternion@Quaternion((a[0],-a[2],a[1]),np.radians(float(d)))
    bpy.context.view_layer.update()
    for o in S.objects:
        if o.type=='MESH' and not o.hide_render: P+= [o.matrix_world@v.co for v in o.data.vertices]
    # vertex-colour AO multiplies albedo in Godot; reproduce it
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        T=m.node_tree; b=next((n for n in T.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if not b or not b.inputs['Base Color'].links: continue
        l=b.inputs['Base Color'].links[0].from_socket
        if any(n.type=='VERTEX_COLOR' for n in T.nodes): continue
        c=T.nodes.new('ShaderNodeVertexColor'); x=T.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs[0].default_value=1; T.links.new(l,x.inputs[6]); T.links.new(c.outputs[0],x.inputs[7]); T.links.new(x.outputs[2],b.inputs['Base Color'])
    P=np.array(P); lo,hi=P.min(0),P.max(0); c=(lo+hi)/2
    if lo[2]>-.02 and lo[2]<.05:
        bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,lo[2]-.001)); g=bpy.context.object; m=bpy.data.materials.new('f'); m.use_nodes=True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.05,.05,.053,1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.6; g.data.materials.append(m)
    r=np.percentile(np.linalg.norm(P-c,axis=1),99.5); a,e=np.radians(az),np.radians(el); d=np.array([np.sin(a)*np.cos(e),np.cos(a)*np.cos(e),np.sin(e)]); D=r*3.6; lens=55
    sc=max(r,.02)
    for nm,q,pw,sz,col in (('k',(-1.6,1.9,2.2),130,1.2,(1,.93,.82)),('f',(2.3,1.0,.9),45,2.,(.7,.85,1)),('r',(.6,-2.4,2.),120,1.,(.75,.88,1))):
        L=bpy.data.lights.new(nm,'AREA'); L.energy=pw*sc*sc; L.size=sz*sc; L.color=col; o=bpy.data.objects.new(nm,L); S.collection.objects.link(o)
        t=np.radians(az-30); R=np.array([[np.cos(t),np.sin(t),0],[-np.sin(t),np.cos(t),0],[0,0,1]]); q=np.array(q)*[1,1,1]; o.location=c+(R@q)*sc*1.35; o.rotation_euler=(Vector(c)-o.location).to_track_quat('-Z','Y').to_euler()
    w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.09,.095,.10,1); w.node_tree.nodes['Background'].inputs[1].default_value=1
    prev.shoot(f'{out}/{os.path.basename(glb)[:-4]}{tag}.png',tuple(c+d*D),tuple(c),lens,(size,size),spp)
