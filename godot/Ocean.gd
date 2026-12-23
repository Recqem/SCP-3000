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

var outdoor=true
var rust_shader=preload("res://Rust.gdshader")
func material(color: Color, glow=false):
    var key=color.to_html()+str(glow)+("o" if outdoor and not glow else "")
    if materials.has(key):
        return materials[key]
    if outdoor and not glow:
        var hull=ShaderMaterial.new()
        hull.shader=rust_shader
        hull.set_shader_parameter("rust_map",preload("res://maps/061.webp"))
        hull.set_shader_parameter("paint_map",preload("res://maps/058.webp"))
        hull.set_shader_parameter("tint",Color(color.r*1.25,color.g*1.25,color.b*1.25))
        hull.set_shader_parameter("wear",.42 if color==paint else (.25 if color==rubber else .58))
        hull.set_shader_parameter("growth",.4 if color==rubber else 1.0)
        materials[key]=hull
        return hull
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
    env.tonemap_mode=Environment.TONE_MAPPER_FILMIC
    env.tonemap_white=6.0
    env.glow_enabled=true
    env.glow_intensity=.62
    env.glow_bloom=.06
    env.glow_hdr_threshold=.92
    env.glow_blend_mode=Environment.GLOW_BLEND_MODE_SOFTLIGHT
    env.adjustment_enabled=true
    env.adjustment_contrast=1.08
    env.adjustment_saturation=.92
    environment=env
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
    outdoor=false
    rust(material(steel),preload("res://maps/061.webp"),.26)
    rust(material(paint),preload("res://maps/058.webp"),.39)
    outdoor=true
    terrain.frequency=0.063
    detail.seed=91
    detail.frequency=0.21
    detail.fractal_type=FastNoiseLite.FRACTAL_RIDGED
    detail.fractal_octaves=3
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
    sunken_ship(Vector3(26,0,12),.38)
    grotto(GROTTO)
    for v in [Vector3(-6,0,-28),Vector3(18,0,-4),Vector3(-20,0,16)]:
        vent(v)
    for i in NOTE_SPOTS.size():
        capsule(NOTE_SPOTS[i],i)
    debris=particles(710,0.014,Color("85b1ac"),false)
    bubble=particles(64,0.047,Color("91cbd2"),true)
    plankton=glow_particles()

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
    var n=101
    for z in range(n):
        for x in range(n):
            var u=x*1.6-80
            var v=z*1.6-94
            st.set_uv(Vector2(u,v)*.1)
            st.add_vertex(Vector3(u,floor_height(u,v),v))
            if x<n-1 and z<n-1:
                var j=z*n+x
                for k in [0,1,n,1,n+1,n]:
                    st.add_index(j+k)
    st.generate_normals()
    var mat=ShaderMaterial.new()
    mat.shader=preload("res://Seafloor.gdshader")
    mat.set_shader_parameter("beds",ImageTexture.create_from_image(beds))
    mat.set_shader_parameter("sediment",preload("res://maps/057.webp"))
    floor_mat=mat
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
        at.y=floor_height(at.x,at.z)+.3
        if Vector2(at.x-GROTTO.x,at.z-GROTTO.z).length()<9.5 and not edge:continue
        stain(at,r)
        var ht=r*rng.randf_range(0.5,1.8)
        if not edge:ht=minf(ht,2.85)
        var rot=Basis.from_euler(Vector3(rng.randf_range(-0.26,0.26),rng.randf()*6.28,0.2))
        transforms.append(Transform3D(rot.scaled_local(Vector3(r,ht,r*0.86)),at))
    batch(stone,rockmat,transforms,70.)
    rock_mesh=stone
    rock_mat=rockmat
    var leaves=[]
    for i in range(170):
        var base=Vector3(rng.randf_range(-40,40),-7.5,rng.randf_range(-57,36))
        base.y=floor_height(base.x,base.z)-.4
        if Vector2(base.x-GROTTO.x,base.z-GROTTO.z).length()<7.:continue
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
    batch(st.commit(),kelp,leaves,48.)

# Instances are split into 20 m cells: each cell is frustum culled and hidden beyond its range.
var chunks=[]
func batch(shape,mat,transforms,reach=60.):
    var cells={}
    for t in transforms:
        var key=Vector2i(floori(t.origin.x/20.),floori(t.origin.z/20.))
        if not cells.has(key):cells[key]=[]
        cells[key].append(t)
    for key in cells:
        var list=cells[key]
        var mm=MultiMesh.new()
        mm.transform_format=MultiMesh.TRANSFORM_3D
        mm.mesh=shape
        mm.instance_count=list.size()
        for i in list.size():
            mm.set_instance_transform(i,list[i])
        var node=MultiMeshInstance3D.new()
        node.multimesh=mm
        node.material_override=mat
        node.visibility_range_end=reach
        node.set_meta("reach",reach)
        add_child(node)
        chunks.append(node)

func set_detail(level):
    # level 0 low, 1 medium, 2 high
    for node in chunks:
        node.visibility_range_end=node.get_meta("reach")*[.6,.8,1.][level]
        node.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_ON if level==2 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    plankton.amount=[40,90,150][level]
    for v in vents:v.amount=[14,24,36][level]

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

# ---------------------------------------------------------------- terrain and new places
const GROTTO=Vector3(-31,-2,-10)
var environment:Environment
var terrain=FastNoiseLite.new()
var detail=FastNoiseLite.new()
var floor_mat:ShaderMaterial
var rock_mesh
var rock_mat
var plankton:CPUParticles3D
var vents=[]
var spheres=[]      # [centre, radius]: solid rock for the bathyscaphe
var boxes=[]        # [Transform3D, half extents]: hull plates and superstructures
var zones=[]        # [Vector2, radius]: horizontal no-go areas for the creature and autopilot
var notes={}        # id -> capsule node
var seeps=[]

func floor_height(x:float,z:float)->float:
    var h=-7.0+terrain.get_noise_2d(x,z)*2.0
    h+=.45*detail.get_noise_2d(x,z)
    # The basin rises into walls outside the working area.
    h+=9.*smoothstep(46.,66.,absf(x))+9.*smoothstep(-64.,-84.,z)+7.*smoothstep(42.,62.,z)
    # A shallow scour around the grotto mouth.
    h-=1.2*exp(-Vector2(x-GROTTO.x-6.,z-GROTTO.z).length_squared()/40.)
    return h

func hull_shell(length:float,beam:float,depth:float,bow:bool)->ArrayMesh:
    var st=SurfaceTool.new()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    var rows=12
    var cols=10
    for i in rows+1:
        var s=float(i)/rows
        var z=-length*.5+length*s
        var k=s if bow else 1.-s
        var taper=pow(maxf(0.,1.-pow(k,2.2)),.55) if bow else pow(maxf(0.,1.-pow(1.-s,8.)),.5)
        if not bow:taper=minf(taper,pow(maxf(0.,1.-pow(s,7.)),.5))
        for j in cols+1:
            var a=lerpf(-PI*.5,PI*.5,float(j)/cols)
            var x=sin(a)*beam*.5*maxf(.05,taper)
            var y=-depth*pow(cos(a),.6)*(.35+.65*maxf(.05,taper))
            st.set_uv(Vector2(z*.2,a))
            st.add_vertex(Vector3(x,y,z))
    for i in rows:
        for j in cols:
            var a=i*(cols+1)+j
            for idx in [a,a+1,a+cols+1,a+1,a+cols+2,a+cols+1]:
                st.add_index(idx)
    st.generate_normals()
    var arrays=st.commit_to_arrays()
    var inner=arrays.duplicate(true)
    var normals:PackedVector3Array=inner[Mesh.ARRAY_NORMAL]
    for i in normals.size():normals[i]=-normals[i]
    inner[Mesh.ARRAY_NORMAL]=normals
    var index:PackedInt32Array=inner[Mesh.ARRAY_INDEX]
    for i in range(0,index.size(),3):
        var t=index[i]
        index[i]=index[i+1]
        index[i+1]=t
    inner[Mesh.ARRAY_INDEX]=index
    inner[Mesh.ARRAY_TANGENT]=null
    arrays[Mesh.ARRAY_TANGENT]=null
    var m=ArrayMesh.new()
    m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
    m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,inner)
    return m

func solid_box(node:Node3D,center:Vector3,half:Vector3):
    boxes.append([node.global_transform*Transform3D(Basis.IDENTITY,center),half])

# Research vessel "Тикси", broken in two on the slope.
var ship_note=Vector3.ZERO
func sunken_ship(at:Vector3,yaw:float):
    var depth=4.4
    var beam=6.4
    at.y=floor_height(at.x,at.z)+depth-1.1
    var stern=group(at)
    stern.rotation=Vector3(.04,yaw,.21)
    var bow=group(at+Basis(Vector3.UP,yaw)*Vector3(-.8,-.5,9.3))
    bow.rotation=Vector3(-.13,yaw+.3,-.34)
    var hull_m=material(steel)
    for part in [[stern,14.,false],[bow,9.,true]]:
        var node:Node3D=part[0]
        var length:float=part[1]
        var shell=mesh(node,hull_shell(length,beam,depth,part[2]),Vector3.ZERO,hull_m)
        shell.material_override=hull_m
        # Deck plates with a torn cargo hatch.
        for z in range(int(-length*.5)+1,int(length*.5)):
            if part[2] and z>length*.5-2:continue
            if absi(z)==1 and not part[2]:continue
            box(node,Vector3(0,-.06,z+.5),Vector3(beam*(.92 if part[2] else .96),.16,.92),steel).rotation.z=.02*sin(z*3.)
        for s in [-1,1]:
            for z in range(int(-length*.5)+1,int(length*.5),2):
                box(node,Vector3(s*beam*.45,.55,z),Vector3(.06,1.1,.06),rubber)
            box(node,Vector3(s*beam*.45,1.08,0),Vector3(.07,.07,length*.82),rubber)
        # Waterline stripe and portholes
        for s in [-1,1]:
            box(node,Vector3(s*beam*.49,-.9,0),Vector3(.05,.22,length*.8),paint)
        solid_box(node,Vector3(0,-depth*.5,0),Vector3(beam*.5,depth*.5+.2,length*.5))
    # Superstructure, funnel, crane and fallen mast on the stern part.
    box(stern,Vector3(0,1.6,-3.2),Vector3(4.6,3.2,4.2),paint)
    box(stern,Vector3(0,3.35,-3.0),Vector3(4.9,.25,4.6),steel)
    for x in [-1.6,-.55,.55,1.6]:
        box(stern,Vector3(x,2.3,-1.08),Vector3(.62,.5,.08),Color("050b0d"))
    tube(stern,Vector3(0,4.4,-4.4),.62,2.2,paint)
    tube(stern,Vector3(0,5.55,-4.4),.66,.18,steel)
    solid_box(stern,Vector3(0,1.6,-3.2),Vector3(2.4,1.7,2.2))
    solid_box(stern,Vector3(0,4.4,-4.4),Vector3(.7,1.15,.7))
    var crane=tube(stern,Vector3(1.2,2.6,4.),.16,5.,steel)
    crane.rotation=Vector3(.9,0,.35)
    var mast=tube(bow,Vector3(0,2.2,-1.),.17,8.,steel)
    mast.rotation=Vector3(-.95,0,.2)
    for k in 3:
        var cable=tube(bow,Vector3(.3*k-.3,1.1,1.5+k),.03,3.2+k,rubber)
        cable.rotation=Vector3(.5+.2*k,0,.1*k)
    # Name board
    var name_plate=Label3D.new()
    name_plate.text="ТИКСИ"
    name_plate.font_size=64
    name_plate.pixel_size=.012
    name_plate.modulate=Color("b98b5c")
    name_plate.outline_size=0
    bow.add_child(name_plate)
    name_plate.position=Vector3(beam*.5+.05,-.6,2.2)
    name_plate.rotation.y=PI*.5
    # Navigation: the creature and the autopilot keep clear of the whole wreck.
    for k in range(-3,4):
        var c=at+Basis(Vector3.UP,yaw)*Vector3(0,0,k*3.4)
        zones.append([Vector2(c.x,c.z),5.2])
    ship_note=stern.to_global(Vector3(-beam*.25,6.,-8.8))
    NOTE_SPOTS[1]=ship_note

# A boulder dome open to the east. Too narrow for the creature: a refuge.
func grotto(c:Vector3):
    var transforms=[]
    var g=RandomNumberGenerator.new()
    g.seed=3000
    for ring in [[-25.,13],[0.,14],[28.,12],[55.,8],[80.,3]]:
        var phi=deg_to_rad(ring[0])
        var count:int=ring[1]
        for i in count:
            var th=TAU*i/count+(.2 if int(ring[0])%2==0 else 0.)
            if ring[0]<70. and absf(wrapf(th,-PI,PI))<.62:continue
            var r=8.2
            var at=c+Vector3(cos(phi)*cos(th)*r,sin(phi)*r,cos(phi)*sin(th)*r)
            var size=g.randf_range(2.6,3.4)
            spheres.append([at,size*.9])
            var b=Basis.from_euler(Vector3(g.randf()*3,g.randf()*6,g.randf()*3))
            transforms.append(Transform3D(b.scaled_local(Vector3(size,size*.85,size*.95)),at))
    var mm=MultiMesh.new()
    mm.transform_format=MultiMesh.TRANSFORM_3D
    mm.mesh=rock_mesh
    mm.instance_count=transforms.size()
    for i in transforms.size():mm.set_instance_transform(i,transforms[i])
    var node=MultiMeshInstance3D.new()
    node.multimesh=mm
    var lit=rock_mat.duplicate()
    lit.set_shader_parameter("glow",1.0)
    node.material_override=lit
    node.visibility_range_end=90
    add_child(node)
    var inner=light(self,c+Vector3(-2,1.5,0),Color("3cf0c8"),9,1.1)
    inner.name="GrottoGlow"
    zones.append([Vector2(c.x,c.z),11.])

func vent(at:Vector3):
    at.y=floor_height(at.x,at.z)
    var chimney=MultiMeshInstance3D.new()
    var mm=MultiMesh.new()
    mm.transform_format=MultiMesh.TRANSFORM_3D
    mm.mesh=rock_mesh
    mm.instance_count=4
    for i in 4:
        var s=1.3-i*.25
        mm.set_instance_transform(i,Transform3D(Basis.from_euler(Vector3(0,i,0)).scaled(Vector3(s,.9,s)),at+Vector3(.1*i,.2+i*1.,0)))
    chimney.multimesh=mm
    chimney.material_override=rock_mat
    add_child(chimney)
    var p=CPUParticles3D.new()
    var ball=SphereMesh.new()
    ball.radius=.05
    ball.height=.1
    ball.radial_segments=6
    ball.rings=3
    var mat=StandardMaterial3D.new()
    mat.albedo_color=Color(.75,.95,1.,.55)
    mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
    mat.metallic_specular=1.
    mat.roughness=.05
    mat.rim_enabled=true
    mat.rim=.8
    ball.material=mat
    p.mesh=ball
    p.amount=24
    p.lifetime=9
    p.preprocess=9
    p.direction=Vector3.UP
    p.spread=6
    p.gravity=Vector3(.08,.25,.03)
    p.initial_velocity_min=.6
    p.initial_velocity_max=1.1
    p.scale_amount_min=.4
    p.scale_amount_max=1.5
    p.emission_shape=CPUParticles3D.EMISSION_SHAPE_SPHERE
    p.emission_sphere_radius=.35
    p.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    p.visibility_range_end=60
    add_child(p)
    p.position=at+Vector3(.3,4.,0)
    vents.append(p)
    seeps.append(p.position)
    spheres.append([at+Vector3(0,1.5,0),1.5])

# Waterproof canisters with a blinking beacon: notes left by earlier dives.
var NOTE_SPOTS=[Vector3(13,3,-12.4),Vector3.ZERO,GROTTO+Vector3(-2.6,.6,0),Vector3(27,2,-38)]
func capsule(at:Vector3,index:int):
    var p=group(at)
    tube(p,Vector3.ZERO,.18,.62,Color("d8a13a")).rotation.z=PI*.5
    for x in [-.31,.31]:
        tube(p,Vector3(x,0,0),.2,.07,rubber).rotation.z=PI*.5
    var beacon=tube(p,Vector3(0,.22,0),.05,.08,hazard,true)
    var lamp=light(p,Vector3(0,.5,0),hazard,4.5,1.6)
    p.set_meta("beacon",lamp)
    p.set_meta("bulb",beacon)
    notes[index]=p

func glow_particles()->CPUParticles3D:
    var p=CPUParticles3D.new()
    var quad=QuadMesh.new()
    quad.size=Vector2(.045,.045)
    var mat=StandardMaterial3D.new()
    mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
    mat.billboard_mode=BaseMaterial3D.BILLBOARD_PARTICLES
    mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
    mat.blend_mode=BaseMaterial3D.BLEND_MODE_ADD
    mat.albedo_color=Color(.25,1.,.85,.55)
    mat.vertex_color_use_as_albedo=true
    quad.material=mat
    p.mesh=quad
    p.amount=150
    p.lifetime=5
    p.preprocess=5
    p.local_coords=false
    p.emission_shape=CPUParticles3D.EMISSION_SHAPE_BOX
    p.emission_box_extents=Vector3(9,5,9)
    p.direction=Vector3(.2,1,.1)
    p.spread=180
    p.gravity=Vector3.ZERO
    p.initial_velocity_min=.02
    p.initial_velocity_max=.12
    p.scale_amount_min=.4
    p.scale_amount_max=1.3
    var fade=Gradient.new()
    fade.set_color(0,Color(1,1,1,0))
    fade.set_color(1,Color(1,1,1,0))
    fade.add_point(.5,Color(1,1,1,1))
    p.color_ramp=fade
    p.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(p)
    return p
