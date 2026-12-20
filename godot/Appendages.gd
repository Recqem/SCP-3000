extends Node3D
# Pectoral fins and two chin barbels for the creature model (model space, 8 m per unit in game).
var source                   # Passage with the posed spine, or null for the rest pose
var fins=[]
var barbels=[]
var tendril_mesh=ImmediateMesh.new()
var tendril_mat=StandardMaterial3D.new()
var fin_mat=ShaderMaterial.new()
var skin
const SEGMENTS=9
const LINK=.036
const ANCHORS=[Vector3(-.735,-.125,.06),Vector3(-.735,-.125,-.06)]

func build(skin_mat):
    skin=skin_mat
    fin_mat.shader=preload("res://Fin.gdshader")
    var fan=SurfaceTool.new()
    fan.begin(Mesh.PRIMITIVE_TRIANGLES)
    var rays=10
    # Root at the origin; the membrane fans back (+x) and down (-y), cupped slightly outward (+z).
    for i in rays:
        var a0=lerpf(-.25,1.25,float(i)/rays)
        var a1=lerpf(-.25,1.25,float(i+1)/rays)
        var l0=.27*(1.-.4*float(i)/rays)
        var l1=.27*(1.-.4*float(i+1)/rays)
        fan.set_uv(Vector2(float(i)/rays+.05,0.))
        fan.add_vertex(Vector3.ZERO)
        fan.set_uv(Vector2(float(i)/rays,1.))
        fan.add_vertex(Vector3(cos(a0)*l0,-sin(a0)*l0*.85,.09*l0+.03*sin(a0*3.)))
        fan.set_uv(Vector2(float(i+1)/rays,1.))
        fan.add_vertex(Vector3(cos(a1)*l1,-sin(a1)*l1*.85,.09*l1+.03*sin(a1*3.)))
    fan.generate_normals()
    var shape=fan.commit()
    for s in [1,-1]:
        var pivot=Node3D.new()
        add_child(pivot)
        var m=MeshInstance3D.new()
        m.mesh=shape
        m.material_override=fin_mat
        m.scale=Vector3(1,1,s)
        m.extra_cull_margin=8.
        pivot.add_child(m)
        fins.append(pivot)
    tendril_mat.albedo_color=Color("16302a")
    tendril_mat.roughness=.4
    tendril_mat.rim_enabled=true
    tendril_mat.rim=.5
    tendril_mat.emission_enabled=true
    tendril_mat.emission=Color("0b3d33")
    var tendrils=MeshInstance3D.new()
    tendrils.mesh=tendril_mesh
    tendrils.material_override=tendril_mat
    tendrils.extra_cull_margin=16.
    tendrils.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(tendrils)
    reset()

func reset():
    barbels.clear()

# Point on the body axis at model x, following the posed spine when there is one.
func axis_at(x:float)->Array:
    var follow=skin!=null and skin.get_shader_parameter("follow_path")==true
    var spine=source.posed if source and follow and source.posed.size()==40 else PackedVector3Array()
    if spine.size()==40:
        var track=clampf((x+.8)*8.,0.,37.99)
        var k=int(track)
        var c=spine[k].lerp(spine[k+1],fposmod(track,1.))
        var t=spine[mini(k+2,39)]-spine[maxi(k-1,0)]
        t.y=0
        return [c,t.normalized() if t.length()>.001 else Vector3.RIGHT]
    return [Vector3(x,0,0),Vector3.RIGHT]

func place(x:float,offset:Vector3)->Vector3:
    var a=axis_at(x)
    var side=a[1].cross(Vector3.UP)
    return a[0]+Vector3.UP*offset.y+side*offset.z

func animate(dt:float,phase:float,drive:float,jaw:float):
    if fins.is_empty():return
    var alert=float(skin.get_shader_parameter("alert")) if skin else .3
    fin_mat.set_shader_parameter("alert",alert)
    for i in 2:
        var s=1. if i==0 else -1.
        var t:Vector3=axis_at(.31)[1]
        fins[i].position=place(.31,Vector3(0,-.11,.135*s))
        fins[i].basis=Basis(t,Vector3.UP,t.cross(Vector3.UP))
        # Flap slowly; fold back along the flank when it sprints.
        var beat=sin(phase*3.1+i*.5)*(.22+.2*drive)
        fins[i].rotate_object_local(Vector3.RIGHT,(beat+.35)*s)
        fins[i].rotate_object_local(Vector3.UP,-.5*drive*s)
    tendrils(dt,phase,jaw)

func tendrils(dt:float,phase:float,jaw:float):
    var model:Node3D=get_parent()
    var size=model.global_transform.basis.get_scale().x
    tendril_mesh.clear_surfaces()
    var link=LINK*size
    for b in 2:
        var root_local=place(ANCHORS[b].x,Vector3(0,ANCHORS[b].y-.05*jaw,ANCHORS[b].z))
        var root=model.to_global(root_local)
        if barbels.size()<2:
            var chain=[]
            for i in SEGMENTS+1:
                chain.append([root+Vector3.DOWN*link*i,root+Vector3.DOWN*link*i])
            barbels.append(chain)
        var chain=barbels[b]
        chain[0][0]=root
        chain[0][1]=root
        var current=Vector3(.3*sin(phase*.8+b),0.,.2*cos(phase*.6))*size*.02
        for i in range(1,SEGMENTS+1):
            var node=chain[i]
            var vel=(node[0]-node[1])*.9
            node[1]=node[0]
            node[0]+=vel+(Vector3.DOWN*.004*size+current)*dt*dt*60.
        for it in 2:
            for i in range(1,SEGMENTS+1):
                var a=chain[i-1][0]
                var d=chain[i][0]-a
                chain[i][0]=a+d.normalized()*link if d.length()>.0001 else a+Vector3.DOWN*link
        tendril_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
        for i in SEGMENTS:
            var p0=model.to_local(chain[i][0])
            var p1=model.to_local(chain[i+1][0])
            var r0=lerpf(.008,.0015,float(i)/SEGMENTS)
            var r1=lerpf(.008,.0015,float(i+1)/SEGMENTS)
            var t=(p1-p0).normalized()
            var u=t.cross(Vector3.RIGHT if absf(t.x)<.9 else Vector3.UP).normalized()
            var v=t.cross(u)
            for k in 4:
                var a0=TAU*k/4.
                var a1=TAU*(k+1)/4.
                var n0=u*cos(a0)+v*sin(a0)
                var n1=u*cos(a1)+v*sin(a1)
                for q in [[p0,n0,r0],[p1,n0,r1],[p1,n1,r1],[p0,n0,r0],[p1,n1,r1],[p0,n1,r0]]:
                    tendril_mesh.surface_set_normal(q[1])
                    tendril_mesh.surface_add_vertex(q[0]+q[1]*q[2])
        tendril_mesh.surface_end()
