"""quick clay previews"""
import sys,time,numpy as np,bpy
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def add(v,f,name,col=(.5,.5,.5),rough=.45,smooth=True,mat=None):
    m=bpy.data.meshes.new(name); m.vertices.add(len(v)); m.vertices.foreach_set('co',np.asarray(v,np.float32).ravel())
    f=np.asarray(f,np.int32); m.loops.add(f.size); m.loops.foreach_set('vertex_index',f.ravel()); m.polygons.add(len(f)); m.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype=np.int32))
    m.update(calc_edges=True); m.validate()
    if smooth: m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),bool))
    o=bpy.data.objects.new(name,m); bpy.context.scene.collection.objects.link(o)
    if mat is None:
        mat=bpy.data.materials.new(name); mat.use_nodes=True; b=mat.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough
    m.materials.append(mat); return o
def light(rig='studio',bg=.04):
    S=bpy.context.scene; w=bpy.data.worlds.new('w'); S.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(bg,bg*1.1,bg*1.25,1)
    from mathutils import Vector
    for p,e,s,c in (((2.2,2.6,2.6),130,1.2,(1,.94,.85)),((-2.8,1.2,1.6),50,2,(.7,.85,1)),((-.6,-3,2.4),110,1,(.75,.9,1)),((1.5,-2.4,1.4),45,1,(1,.85,.7))):
        l=bpy.data.lights.new('l','AREA'); l.energy=e; l.size=s; l.color=c; o=bpy.data.objects.new('l',l); o.location=p; o.rotation_euler=(Vector((0,.1,.45))-Vector(p)).to_track_quat('-Z','Y').to_euler(); S.collection.objects.link(o)
def shoot(path,loc,tgt,lens=60,res=(900,700),spp=24):
    from mathutils import Vector
    S=bpy.context.scene; c=bpy.data.cameras.new('c'); c.lens=lens; c.clip_start=.01; o=bpy.data.objects.new('c',c); S.collection.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); S.camera=o
    S.render.engine='CYCLES'; S.cycles.device='CPU'; S.cycles.samples=spp; S.cycles.use_denoising=True; S.cycles.max_bounces=4; S.render.use_persistent_data=True
    S.render.resolution_x,S.render.resolution_y=res; S.view_settings.view_transform='AgX'; S.render.filepath=path; bpy.ops.render.render(write_still=True)
def sheet(paths,out,cols=2):
    from PIL import Image
    I=[Image.open(p).convert('RGB') for p in paths]; w,h=I[0].size; r=-(-len(I)//cols); o=Image.new('RGB',(w*cols,h*r))
    for i,m in enumerate(I): o.paste(m,(i%cols*w,i//cols*h))
    o.save(out)
