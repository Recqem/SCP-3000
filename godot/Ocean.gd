extends Node3D
var materials := {}
var rng := RandomNumberGenerator.new()
var steel := Color("36515a")
var paint := Color("c08b49")
var rubber := Color("142c34")
var ice := Color("8ef6f1")
var hazard := Color("ffac60")
var blockers := []
var lamps := []
var debris: CPUParticles3D
var bubble: CPUParticles3D

func material(color: Color, glow=false):
    var key=color.to_html()+str(glow)
    if materials.has(key):
        return materials[key]
    var mat=StandardMaterial3D.new()
    mat.albedo_color=color
    mat.metallic=0.36
    mat.roughness=0.35
    if glow:
        mat.emission_enabled=true
        mat.emission=color
        mat.emission_energy_multiplier=1.28
    materials[key]=mat
    return mat

func mesh(parent,shape,at:Vector3,mat):
    var m=MeshInstance3D.new()
    m.mesh=shape
    m.material_override=mat
    parent.add_child(m)
    m.position=at
    return m

func box(parent,at:Vector3,dims:Vector3,color:Color,glow=false):
    var shape=BoxMesh.new()
    shape.size=dims
    return mesh(parent,shape,at,material(color,glow))

func tube(parent,at:Vector3,r:float,h:float,color:Color,glow=false):
    var shape=CylinderMesh.new()
    shape.top_radius=r
    shape.bottom_radius=r
    shape.height=h
    shape.radial_segments=16
    return mesh(parent,shape,at,material(color,glow))

func light(parent,at,color,radius,power):
    var lamp=OmniLight3D.new()
    lamp.light_color=color
    lamp.omni_range=radius
    lamp.light_energy=power
    parent.add_child(lamp)
    lamp.position=at
    return lamp

func group(at):
    var g=Node3D.new()
    add_child(g)
    g.position=at
    return g

func build(points):
    rng.seed=8472
    var env=Environment.new()
    env.background_mode=Environment.BG_COLOR
    env.background_color=Color("072932")
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color("51898c")
    env.ambient_light_energy=0.28
    env.fog_enabled=false
    var sky=Sky.new()
    var water=ProceduralSkyMaterial.new()
    water.sky_top_color=Color("315b68")
    water.sky_horizon_color=Color("0a262a")
    water.ground_bottom_color=Color("071315")
    sky.sky_material=water
    env.sky=sky
    env.reflected_light_source=Environment.REFLECTION_SOURCE_SKY
    var world=WorldEnvironment.new()
    world.environment=env
    add_child(world)
    var sun=DirectionalLight3D.new()
    sun.name="Daylight"
    sun.rotation_degrees=Vector3(-61,-28,0)
    sun.light_color=Color("79cbd1")
    sun.light_energy=0.25
    sun.shadow_enabled=true
    sun.shadow_bias=.052
    sun.shadow_normal_bias=.72
    sun.shadow_blur=1.35
    sun.light_energy=.41
    sun.directional_shadow_mode=DirectionalLight3D.SHADOW_ORTHOGONAL
    sun.directional_shadow_max_distance=26
    add_child(sun)
    rust(material(steel),preload("res://maps/061.webp"),.26)
    rust(material(paint),preload("res://maps/058.webp"),.39)
    platform(Vector3(-11,0,8))
    platform(Vector3(13,0,-16))
    platform(Vector3(-24,0,-42))
    rocks()
    floor_mesh()
    for i in range(3):
        buoy(points[i],i)
    station(Vector3(0,-1,35))
    wreck(Vector3(8,-5,-12))
    wreck(Vector3(-24,-5,-40))
    station(Vector3(34,-2,-44))
    debris=particles(710,0.014,Color("85b1ac"),false)
    bubble=particles(64,0.047,Color("91cbd2"),true)

func particles(num,r,col,is_bubble):
    var p=CPUParticles3D.new()
    p.amount=num
    p.lifetime=6 if is_bubble else 3.5
    p.preprocess=4
    p.local_coords=false
    p.emission_shape=CPUParticles3D.EMISSION_SHAPE_BOX
    p.emission_box_extents=Vector3(0.4,0.16,0.35) if is_bubble else Vector3(10,6,12)
    p.direction=Vector3.UP if is_bubble else Vector3(0.6,-0.5,0.2)
    p.gravity=Vector3(0.02,0.2 if is_bubble else 0,0.02)
    p.initial_velocity_min=0.7 if is_bubble else 0.04
    p.initial_velocity_max=1.2 if is_bubble else 0.15
    p.scale_amount_min=0.35
    p.scale_amount_max=1.4
    var ball=SphereMesh.new()
    ball.radius=r
    ball.height=r*2
    ball.radial_segments=5
    ball.rings=2
    ball.material=material(col)
    p.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    p.mesh=ball
    add_child(p)
    return p

func floor_mesh():
    var st=SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    var noise=FastNoiseLite.new()
    noise.frequency=0.063
    for z in range(81):
        for x in range(81):
            var u=x*2-80
            var v=z*2-94
            st.add_vertex(Vector3(u,-7+noise.get_noise_2d(u,v)*2,v))
            if x<80 and z<80:
                var j=z*81+x
                for k in [0,1,81,1,82,81]:
                    st.add_index(j+k)
    st.generate_normals()
    var mat=ShaderMaterial.new()
    mat.shader=preload("res://Seafloor.gdshader")
    mat.set_shader_parameter("beds",ImageTexture.create_from_image(beds))
    mat.set_shader_parameter("sediment",preload("res://maps/057.webp"))
    mesh(self,st.commit(),Vector3.ZERO,mat)

var kelp=ShaderMaterial.new()
var beds=Image.create(512,512,false,Image.FORMAT_L8)
func stain(at,r):
    var c=Vector2(at.x+80,at.z+94)*3.2
    var width=r*4.5
    for x in range(maxi(0,int(c.x-width)),mini(512,ceili(c.x+width))):
        for y in range(maxi(0,int(c.y-width)),mini(512,ceili(c.y+width))):
            var k=smoothstep(.26,1.,c.distance_to(Vector2(x,y))/width)
            var f=minf(beds.get_pixel(x,y).r,.29+.71*k)
            beds.set_pixel(x,y,Color(f,f,f))

func rocks():
    beds.fill(Color.WHITE)
    var stone=SphereMesh.new()
    stone.radial_segments=7
    stone.rings=4
    stone.radius=1
    stone.height=2
    var rockmat=ShaderMaterial.new()
    rockmat.shader=preload("res://Basalt.gdshader")
    rockmat.set_shader_parameter("basalt",preload("res://maps/060.webp"))
    rockmat.set_shader_parameter("silt",preload("res://maps/057.webp"))
    var transforms=[]
    for i in range(460):
        var edge=i<120
        var at=Vector3(rng.randf_range(-58,58),-6.7,rng.randf_range(-66,43))
        if edge:
            if i<60: at.x=signf(at.x)*rng.randf_range(46,58)
            else: at.z=41 if i%2==0 else -66
        var r=rng.randf_range(4.5,9) if edge else rng.randf_range(0.3,2.35)
        stain(at,r)
        var ht=r*rng.randf_range(0.5,1.8)
        if not edge:ht=minf(ht,2.85)
        var rot=Basis.from_euler(Vector3(rng.randf_range(-0.26,0.26),rng.randf()*6.28,0.2))
        transforms.append(Transform3D(rot.scaled_local(Vector3(r,ht,r*0.86)),at))
    batch(stone,rockmat,transforms)
    var leaves=[]
    for i in range(170):
        var base=Vector3(rng.randf_range(-40,40),-7.5,rng.randf_range(-57,36))
        stain(base,.83)
        for k in range(8):
            var h=rng.randf_range(1.8,4.6)
            var b=Basis.from_euler(Vector3(rng.randf_range(-0.4,0.4),rng.randf()*6.28,rng.randf_range(-0.38,0.38)))
            leaves.append(Transform3D(b.scaled_local(Vector3(.22,h,.22)),base))
    var st=SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    for j in 11:
        var t=j/10.
        for side in [-1.,1.]:
            var w=(.105+.65*pow(maxf(0,sin(PI*t)),.76))*(1.-.44*t)
            st.set_uv(Vector2(.5+.5*side,t))
            st.add_vertex(Vector3(w*side+.38*sin(t*6.),t,.33*side*sin(t*8.)))
        if j<10:
            for k in [0,2,1,1,2,3]:st.add_index(2*j+k)
    st.generate_normals()
    kelp.shader=preload("res://Kelp.gdshader")
    kelp.set_shader_parameter("tissue",preload("res://maps/060.webp"))
    batch(st.commit(),kelp,leaves)

func batch(shape,mat,transforms):
    var mm=MultiMesh.new()
    mm.transform_format=MultiMesh.TRANSFORM_3D
    mm.mesh=shape
    mm.instance_count=transforms.size()
    for i in transforms.size():
        mm.set_instance_transform(i,transforms[i])
    var node=MultiMeshInstance3D.new()
    node.multimesh=mm
    node.material_override=mat
    add_child(node)

func buoy(at,index):
    var p=group(at)
    tube(p,Vector3(0,-4,0),0.09,8,steel)
    tube(p,Vector3.ZERO,0.64,1.64,paint)
    for y in [-0.79,0.79]:
        tube(p,Vector3(0,y,0),0.72,0.2,rubber)
    for j in range(index+1):
        tube(p,Vector3(0,0.35-0.25*j,0),0.66,0.09,ice,true)
    tube(p,Vector3(0,1.18,0),0.06,0.72,steel)
    tube(p,Vector3(0,1.58,0),0.15,0.27,hazard,true)
    lamps.append(light(p,Vector3(0,1.85,0),hazard,6,4))
    blockers.append([at,1.65])

func station(at):
    var p=group(at)
    blockers.append([at,7.0])
    for x in [-4,4]:
        tube(p,Vector3(x,-1.3,0),2.75,7.2,steel)
        for y in [-4.8,-2,1.7,2.4]:
            tube(p,Vector3(x,y,0),2.88,0.26,rubber)
        for j in range(12):
            var a=TAU*j/12
            box(p,Vector3(x+2.72*sin(a),0.33,2.72*cos(a)),Vector3(0.93,0.59,0.1),ice,true).rotation.y=a
        for z in [-1.8,1.8]:
            tube(p,Vector3(x,-6,z),0.44,5,paint)
    box(p,Vector3.ZERO,Vector3(7,2.5,2.7),paint)
    for y in [-1,1]:
        box(p,Vector3(0,y,-1.39),Vector3(4,0.1,0.12),hazard,true)
    tube(p,Vector3(4,4,0),0.12,5,steel)
    tube(p,Vector3(4,6.6,0),0.2,0.35,hazard,true)
    light(p,Vector3(0,1,-4),ice,10,4)

func wreck(at):
    var p=group(at)
    p.rotation_degrees=Vector3(15,35,-68)
    tube(p,Vector3.ZERO,1.63,8,steel)
    for y in [-4,-3,0,2,3.9]:
        tube(p,Vector3(0,y,0),1.75,0.2,paint)
    for i in range(18):
        var a=Vector3(rng.randf_range(-6,6),-6,rng.randf_range(-6,6))+Vector3(at.x,0,at.z)
        box(self,a,Vector3(0.42,0.27,rng.randf_range(1,4)),steel).rotation=Vector3(rng.randf(),rng.randf()*6,0.2)
    blockers.append([at,3.0])

func submarine(parent):
    var pod=Node3D.new()
    parent.add_child(pod)
    var hull=SphereMesh.new()
    hull.radial_segments=20
    hull.rings=12
    mesh(pod,hull,Vector3.ZERO,material(paint)).scale=Vector3(2.45,2.16,5.1)
    for z in [-1.25,0,1.25]:
        var ring=tube(pod,Vector3(0,0,z),1.12 if z==0 else 1.03,0.13,rubber)
        ring.rotation.x=PI/2
    box(pod,Vector3(0,0.84,0),Vector3(1.1,0.74,1.55),steel)
    box(pod,Vector3(0,1,-0.81),Vector3(0.97,0.28,0.09),ice,true)
    for x in [-1.18,1.18]:
        tube(pod,Vector3(x,0,0.5),0.32,1.86,steel).rotation.x=PI/2
        tube(pod,Vector3(x,0,-0.5),0.26,0.16,ice,true).rotation.x=PI/2
    return pod

var water_pass = ShaderMaterial.new()

func attach_water(camera):
    var screen = QuadMesh.new()
    screen.size = Vector2(2,2)
    water_pass.shader = preload("res://Water.gdshader")
    water_pass.render_priority = 100
    var clouds = FastNoiseLite.new()
    clouds.seed = 239
    clouds.frequency = 0.021
    clouds.fractal_octaves = 4
    var field = NoiseTexture2D.new()
    field.width = 256
    field.height = 256
    field.seamless = true
    field.noise = clouds
    water_pass.set_shader_parameter("haze",field)
    var pass_mesh = mesh(camera,screen,Vector3(0,0,-1),water_pass)
    pass_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    pass_mesh.extra_cull_margin = 120.0

func update_water(spot,view,low,t):
    water_pass.set_shader_parameter("source_pos",spot.global_position)
    water_pass.set_shader_parameter("axis",-spot.global_basis.z)
    water_pass.set_shader_parameter("illuminated",spot.visible and view!=1)
    water_pass.set_shader_parameter("chase",view==2)
    water_pass.set_shader_parameter("economy",low)
    water_pass.set_shader_parameter("seconds",t)

var lamps_work=[]
func girder(a:Vector3,b:Vector3,w:float,metal:Color):
    var beam=box(self,(a+b)*.5,Vector3(w,w,a.distance_to(b)),metal)
    beam.look_at(b,Vector3.RIGHT if absf((a-b).normalized().y)>.98 else Vector3.UP)

var towers=[]
func platform(base):
    towers.append(base)
    for s in [-1,1]:
        var foot=base+Vector3(s*4,-9,0)
        girder(foot,foot+Vector3.UP*19,.74,steel)
        for y in [-4,1,6]:
            girder(base+Vector3(s*4,y,0),base+Vector3(-s*4,y+5,.14),.27,steel)
        for y in [-4,1,6,9]:
            box(self,base+Vector3(4*s,y,0),Vector3(1,.46,1),paint)
    for y in [1,6,9]:
        box(self,base+Vector3(0,y,0),Vector3(9,.4,1.18),steel)
    var last=base+Vector3(-4,8,.86)
    for i in range(1,10):
        var p=base+Vector3(-4+8*i/9.0,8-3.2*sin(PI*i/9),.86)
        girder(last,p,.078,rubber)
        last=p
    box(self,base+Vector3(0,5.54,.7),Vector3(1.2,.55,.82),paint)
    box(self,base+Vector3(0,5.24,.7),Vector3(.96,.09,.55),hazard,true)
    var spot=SpotLight3D.new()
    add_child(spot)
    spot.position=base+Vector3(0,5.1,.7)
    spot.look_at(base+Vector3(0,-6,4))
    spot.spot_angle=31
    spot.spot_range=17
    spot.light_color=Color("80e6df")
    spot.shadow_bias=.04
    spot.shadow_normal_bias=.56
    spot.light_energy=26
    lamps_work.append(spot)

func rust(mat,tex,scale_uv):
    mat.albedo_color=Color.WHITE
    mat.albedo_texture=tex
    mat.uv1_triplanar=true
    mat.uv1_scale=Vector3.ONE*scale_uv
    mat.metallic=.24
    mat.roughness=.73
    return mat
