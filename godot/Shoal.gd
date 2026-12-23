extends MultiMeshInstance3D
var centers=[Vector3(0,1,13),Vector3(5,0,-9),Vector3(20,2,-30),Vector3(-14,1,-40),Vector3(-8,2,-19)]
var slots=[]
var rng=RandomNumberGenerator.new()
var flight=[]
var panic=0.0
var quality=2
var big=MultiMeshInstance3D.new()
var big_path=[]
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
    rng.seed=474
    for i in 90:
        slots.append(Vector3(rng.randf_range(-2.8,2.8),rng.randf_range(-1,1),rng.randf_range(-1.8,1.8)))
        flight.append(Vector3.ZERO)
    custom_aabb=AABB(Vector3(-50,-13,-69),Vector3(100,36,105))
    # A few large, slow deep-water fish cruising alone near the bottom.
    var bm=MultiMesh.new()
    bm.transform_format=MultiMesh.TRANSFORM_3D
    bm.mesh=mm.mesh
    bm.instance_count=8
    big.multimesh=bm
    var dark=ShaderMaterial.new()
    dark.shader=preload("res://Fish.gdshader")
    dark.set_shader_parameter("size",3.)
    dark.set_shader_parameter("belly",Color(.34,.36,.33))
    dark.set_shader_parameter("back",Color(.05,.07,.08))
    big.material_override=dark
    big.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    big.custom_aabb=custom_aabb
    add_child(big)
    big.top_level=true
    for i in 8:
        big_path.append([Vector3(rng.randf_range(-30,30),rng.randf_range(-3.5,-1),rng.randf_range(-48,20)),rng.randf_range(5,11),rng.randf_range(.04,.09),rng.randf()*TAU])
    visible=false

func swim(t,dt,sub,beast,low):
    visible=true
    panic=maxf(0,panic-dt)
    multimesh.visible_instance_count=[40,64,90][quality]
    material_override.set_shader_parameter("clock",t)
    big.material_override.set_shader_parameter("clock",t)
    for i in multimesh.visible_instance_count:
        var j=i%5
        var a=t*.31+j*2.32+i*.004
        var h=Vector3(cos(a),.09*cos(t+i),-sin(a)).normalized()
        # School centres wander slowly so the shoals drift across the site.
        var wander=Vector3(4.*sin(t*.043+j*1.7),.8*sin(t*.07+j),3.*cos(t*.051+j*2.3))
        var base=centers[j]+wander+Vector3(5*sin(a),.4*sin(t+i),5*cos(a))+slots[i]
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

    big.multimesh.visible_instance_count=[3,6,8][quality]
    for i in big.multimesh.visible_instance_count:
        var path=big_path[i]
        var a=path[3]+t*path[2]
        var at=path[0]+Vector3(cos(a)*path[1],.6*sin(a*1.7),sin(a)*path[1]*.7)
        var ahead=Vector3(-sin(a)*path[1],1.02*cos(a*1.7),cos(a)*path[1]*.7).normalized()
        if at.distance_to(beast)<12.:at+=(at-beast).normalized()*(12.-at.distance_to(beast))
        var side=ahead.cross(Vector3.UP).normalized()
        big.multimesh.set_instance_transform(i,Transform3D(Basis(ahead,side.cross(ahead),side).scaled(Vector3.ONE*2.8),at))
