extends MultiMeshInstance3D
var centers=[Vector3(0,1,13),Vector3(5,0,-9),Vector3(20,2,-30),Vector3(-14,1,-40),Vector3(-8,2,-19)]
var slots=[]
var flight=[]
var panic=0.0
func _ready():
    var st=SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    var rings=[]
    for r in [Vector3(-.39,.09,.014),Vector3(-.24,.019,.016),Vector3(-.08,.088,.052),Vector3(.115,.11,.065),Vector3(.24,.066,.046),Vector3(.316,.002,.002)]:
        var ring=[]
        for j in 8:
            var a=j*PI/4
            ring.append(Vector3(r.x,r.y*cos(a),r.z*sin(a)))
        rings.append(ring)
    for i in 5:
        for j in 8:
            var k=(j+1)%8
            for v in [rings[i][j],rings[i+1][j],rings[i][k],rings[i][k],rings[i+1][j],rings[i+1][k]]:
                st.add_vertex(v)
    for v in [Vector3(-.13,.07,0),Vector3(-.09,.16,0),Vector3(.09,.10,0),Vector3(-.08,-.07,0),Vector3(-.13,-.13,0),Vector3(.04,-.08,0)]:
        st.add_vertex(v)
    st.generate_normals()
    var mm=MultiMesh.new()
    mm.transform_format=MultiMesh.TRANSFORM_3D
    mm.mesh=st.commit()
    mm.instance_count=90
    multimesh=mm
    material_override=ShaderMaterial.new()
    material_override.shader=preload("res://Fish.gdshader")
    cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    var rng=RandomNumberGenerator.new()
    rng.seed=474
    for i in 90:
        slots.append(Vector3(rng.randf_range(-2.8,2.8),rng.randf_range(-1,1),rng.randf_range(-1.8,1.8)))
        flight.append(Vector3.ZERO)
    custom_aabb=AABB(Vector3(-50,-13,-69),Vector3(100,36,105))
    visible=false

func swim(t,dt,sub,beast,low):
    visible=true
    panic=maxf(0,panic-dt)
    multimesh.visible_instance_count=40 if low else 90
    material_override.set_shader_parameter("clock",t)
    for i in multimesh.visible_instance_count:
        var j=i%5
        var a=t*.31+j*2.32+i*.004
        var h=Vector3(cos(a),.09*cos(t+i),-sin(a)).normalized()
        var base=centers[j]+Vector3(5*sin(a),.4*sin(t+i),5*cos(a))+slots[i]
        var away=base-sub
        if base.distance_squared_to(beast)<away.length_squared():away=base-beast
        var scare=1.0-smoothstep(1.8,7.5,away.length())
        var flee=(away.normalized()*4.5+slots[i]*.67)*scare
        if base.distance_to(sub)<19:flee+=slots[i]*panic
        var previous=flight[i]
        flight[i]=previous.lerp(flee,1-exp(-dt*(3.2 if flee.length()>.5 else .9)))
        var forward=(h*1.55+(flight[i]-previous)/maxf(dt,.001)).normalized()
        var side=forward.cross(Vector3.UP).normalized()
        var b=Basis(forward,side.cross(forward),side).scaled(Vector3.ONE*(.68+.43*absf(sin(i*5.2))))
        multimesh.set_instance_transform(i,Transform3D(b,base+flight[i]))
