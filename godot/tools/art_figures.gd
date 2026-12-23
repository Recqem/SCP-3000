extends SceneTree
# Stages the four story scenes with people (cell, order, boarding, memory loss) as simple
# lit sets with human figures of realistic proportions (1.78 m), and saves raw frames.
# tools/paint_arts.py then paints over them. Original compositions; no third-party characters.
# xvfb-run godot --rendering-driver opengl3 --resolution 1280x720 --script res://tools/art_figures.gd -- <out_dir>
var out="user://art_raw"
var frame=0
var shot=0
var stage:Node3D
var cam:Camera3D
var scenes=["01_cell","02_order","03_boarding","09_memory"]
var meta={}

func _initialize():
    var args=OS.get_cmdline_user_args()
    if args.size()>0:out=args[0]
    DirAccess.make_dir_recursive_absolute(out)

func mat(c:Color,rough=.85,metal=0.,emit=Color.BLACK,energy=0.)->StandardMaterial3D:
    var m=StandardMaterial3D.new()
    m.albedo_color=c
    m.roughness=rough
    m.metallic=metal
    if energy>0.:
        m.emission_enabled=true
        m.emission=emit
        m.emission_energy_multiplier=energy
    return m

func grit(c:Color,scale=2.)->StandardMaterial3D:
    # Concrete / painted steel: noise albedo so light has something to bite.
    var m=mat(c)
    var n=FastNoiseLite.new()
    n.frequency=.04
    n.fractal_octaves=5
    var t=NoiseTexture2D.new()
    t.width=256
    t.height=256
    t.seamless=true
    t.noise=n
    t.color_ramp=Gradient.new()
    t.color_ramp.set_color(0,c.darkened(.55))
    t.color_ramp.set_color(1,c.lightened(.15))
    m.albedo_texture=t
    m.uv1_scale=Vector3(scale,scale,scale)
    m.uv1_triplanar=true
    return m

func box(parent,at:Vector3,size:Vector3,m,rot=Vector3.ZERO)->MeshInstance3D:
    var mi=MeshInstance3D.new()
    var b=BoxMesh.new()
    b.size=size
    mi.mesh=b
    mi.material_override=m
    parent.add_child(mi)
    mi.position=at
    mi.rotation=rot
    return mi

func ball(parent,at:Vector3,r:float,m,scale=Vector3.ONE)->MeshInstance3D:
    var mi=MeshInstance3D.new()
    var s=SphereMesh.new()
    s.radius=r
    s.height=r*2
    s.radial_segments=24
    s.rings=12
    mi.mesh=s
    mi.material_override=m
    parent.add_child(mi)
    mi.position=at
    mi.scale=scale
    return mi

# A capsule between two points (a limb segment).
func limb(parent,a:Vector3,b:Vector3,r:float,m,flat=1.)->MeshInstance3D:
    var mi=MeshInstance3D.new()
    var c=CapsuleMesh.new()
    c.radius=r
    c.height=maxf(a.distance_to(b)+r*2,r*2.01)
    c.radial_segments=16
    c.rings=6
    mi.mesh=c
    mi.material_override=m
    parent.add_child(mi)
    var up=(b-a).normalized()
    var side=up.cross(Vector3.FORWARD if absf(up.dot(Vector3.FORWARD))<.9 else Vector3.RIGHT).normalized()
    mi.transform=Transform3D(Basis(side*flat,up,side.cross(up)),(a+b)*.5)
    return mi

# A human figure from joint positions (metres, world space). Keys: head, neck, chest, pelvis,
# shoulder_l/r, elbow_l/r, hand_l/r, hip_l/r, knee_l/r, foot_l/r. cloth / skin materials.
func person(parent,j:Dictionary,cloth,skin,hair=null):
    var root=Node3D.new()
    parent.add_child(root)
    ball(root,j.head,.108,skin,Vector3(.86,1.,.95))
    if hair!=null:ball(root,j.head+Vector3(0,.035,0)+(j.head-j.neck).normalized()*.0,.11,hair,Vector3(.9,.82,1.))
    limb(root,j.neck,j.head-(j.head-j.neck).normalized()*.08,.05,skin)
    limb(root,j.chest,j.pelvis,.15,cloth,1.25)
    limb(root,j.shoulder_l,j.shoulder_r,.07,cloth)
    limb(root,j.chest+Vector3(0,.05,0),j.neck,.07,cloth)
    for s in ["_l","_r"]:
        limb(root,j["shoulder"+s],j["elbow"+s],.052,cloth)
        limb(root,j["elbow"+s],j["hand"+s]-(j["hand"+s]-j["elbow"+s]).normalized()*.07,.044,cloth)
        ball(root,j["hand"+s],.048,skin,Vector3(.8,1.,.55))
        limb(root,j["hip"+s],j["knee"+s],.075,cloth)
        limb(root,j["knee"+s],j["foot"+s],.058,cloth)
        box(root,j["foot"+s]+Vector3(0,-.03,0),Vector3(.1,.07,.26),mat(Color("0b0b0c")),Vector3(0,atan2(j["knee"+s].x-j["hip"+s].x,j["knee"+s].z-j["hip"+s].z),0))
    return root

# Joint sets. A standing pose at the origin facing -z, then variants.
func standing(at:Vector3,yaw:float,arms="down")->Dictionary:
    var j={"head":Vector3(0,1.66,0),"neck":Vector3(0,1.5,0),"chest":Vector3(0,1.3,0),"pelvis":Vector3(0,.98,0),
        "shoulder_l":Vector3(-.2,1.42,0),"shoulder_r":Vector3(.2,1.42,0),
        "elbow_l":Vector3(-.24,1.13,.02),"elbow_r":Vector3(.24,1.13,.02),
        "hand_l":Vector3(-.25,.86,.01),"hand_r":Vector3(.25,.86,.01),
        "hip_l":Vector3(-.1,.94,0),"hip_r":Vector3(.1,.94,0),"knee_l":Vector3(-.11,.5,-.02),"knee_r":Vector3(.11,.5,-.02),
        "foot_l":Vector3(-.12,.08,0),"foot_r":Vector3(.12,.08,0)}
    if arms=="paper":
        j.elbow_r=Vector3(.25,1.12,-.15)
        j.hand_r=Vector3(.15,1.22,-.38)
        j.elbow_l=Vector3(-.25,1.12,-.15)
        j.hand_l=Vector3(-.12,1.2,-.38)
    elif arms=="hang":
        j.head=Vector3(0,1.62,-.07)
    return place(j,at,yaw)

func sitting_bowed(at:Vector3,yaw:float)->Dictionary:
    # Sitting on the edge of a cot, elbows on knees, head hanging.
    var j={"head":Vector3(0,1.02,-.36),"neck":Vector3(0,1.08,-.22),"chest":Vector3(0,.98,-.1),"pelvis":Vector3(0,.6,.08),
        "shoulder_l":Vector3(-.19,1.04,-.16),"shoulder_r":Vector3(.19,1.04,-.16),
        "elbow_l":Vector3(-.17,.78,-.36),"elbow_r":Vector3(.17,.78,-.36),
        "hand_l":Vector3(-.05,.84,-.55),"hand_r":Vector3(.06,.82,-.55),
        "hip_l":Vector3(-.1,.56,.04),"hip_r":Vector3(.1,.56,.04),"knee_l":Vector3(-.13,.55,-.4),"knee_r":Vector3(.13,.55,-.4),
        "foot_l":Vector3(-.15,.08,-.36),"foot_r":Vector3(.15,.08,-.42)}
    return place(j,at,yaw)

func climbing(at:Vector3,yaw:float)->Dictionary:
    # On a ladder: one hand high on a rung, one foot raised.
    var j={"head":Vector3(0,1.66,.05),"neck":Vector3(0,1.5,.07),"chest":Vector3(0,1.3,.08),"pelvis":Vector3(0,.98,.12),
        "shoulder_l":Vector3(-.2,1.42,.07),"shoulder_r":Vector3(.2,1.42,.07),
        "elbow_l":Vector3(-.26,1.68,-.06),"elbow_r":Vector3(.25,1.25,-.14),
        "hand_l":Vector3(-.2,1.94,-.17),"hand_r":Vector3(.2,1.45,-.2),
        "hip_l":Vector3(-.1,.94,.1),"hip_r":Vector3(.1,.94,.1),"knee_l":Vector3(-.12,.82,-.25),"knee_r":Vector3(.11,.5,.02),
        "foot_l":Vector3(-.12,.5,-.14),"foot_r":Vector3(.12,.1,-.1)}
    return place(j,at,yaw)

func seated_holding_head(at:Vector3,yaw:float)->Dictionary:
    var j={"head":Vector3(0,1.27,-.1),"neck":Vector3(0,1.17,-.04),"chest":Vector3(0,.98,0),"pelvis":Vector3(0,.58,.06),
        "shoulder_l":Vector3(-.2,1.1,-.02),"shoulder_r":Vector3(.2,1.1,-.02),
        "elbow_l":Vector3(-.3,1.08,-.32),"elbow_r":Vector3(.3,1.08,-.3),
        "hand_l":Vector3(-.12,1.3,-.16),"hand_r":Vector3(.12,1.31,-.14),
        "hip_l":Vector3(-.1,.55,.02),"hip_r":Vector3(.1,.55,.02),"knee_l":Vector3(-.12,.56,-.42),"knee_r":Vector3(.12,.56,-.42),
        "foot_l":Vector3(-.13,.08,-.46),"foot_r":Vector3(.13,.08,-.44)}
    return place(j,at,yaw)

func place(j:Dictionary,at:Vector3,yaw:float)->Dictionary:
    var r={}
    for k in j:r[k]=at+j[k].rotated(Vector3.UP,yaw)
    return r

func world(ambient:Color,fog:Color,density:float)->void:
    var we=WorldEnvironment.new()
    var e=Environment.new()
    e.background_mode=Environment.BG_COLOR
    e.background_color=Color(0,0,0)
    e.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    e.ambient_light_color=ambient
    e.ambient_light_energy=1.
    e.fog_enabled=true
    e.fog_light_color=fog
    e.fog_density=density
    e.tonemap_mode=Environment.TONE_MAPPER_FILMIC
    e.glow_enabled=true
    e.glow_intensity=.8
    e.glow_bloom=.12
    we.environment=e
    stage.add_child(we)

func light_spot(at:Vector3,look:Vector3,c:Color,energy:float,angle:float,rng:float,shadow=true)->SpotLight3D:
    var l=SpotLight3D.new()
    stage.add_child(l)
    l.position=at
    l.look_at(look,Vector3.UP if absf((look-at).normalized().y)<.95 else Vector3.FORWARD)
    l.light_color=c
    l.light_energy=energy
    l.spot_angle=angle
    l.spot_range=rng
    l.shadow_enabled=shadow
    l.spot_attenuation=.8
    return l

func light_omni(at:Vector3,c:Color,energy:float,rng:float,shadow=false)->OmniLight3D:
    var l=OmniLight3D.new()
    stage.add_child(l)
    l.position=at
    l.light_color=c
    l.light_energy=energy
    l.omni_range=rng
    l.shadow_enabled=shadow
    return l

func camera(at:Vector3,look:Vector3,fov:float):
    cam=Camera3D.new()
    stage.add_child(cam)
    cam.position=at
    cam.look_at(look)
    cam.fov=fov
    cam.current=true

func build(id:String):
    if stage:stage.queue_free()
    stage=Node3D.new()
    root.add_child(stage)
    var jumpsuit=mat(Color("8a4a24"),.9)
    var skin=mat(Color("b89a86"),.6)
    var hair=mat(Color("121010"),.9)
    match id:
        "01_cell":
            world(Color("121c26"),Color("0a141c"),.06)
            var concrete=grit(Color("4c5458"),1.5)
            box(stage,Vector3(0,-.05,0),Vector3(3.2,.1,4.2),concrete)
            box(stage,Vector3(0,2.75,0),Vector3(3.2,.1,4.2),concrete)
            box(stage,Vector3(-1.6,1.35,0),Vector3(.1,2.8,4.2),concrete)
            box(stage,Vector3(1.6,1.35,0),Vector3(.1,2.8,4.2),concrete)
            box(stage,Vector3(0,1.35,-2.1),Vector3(3.2,2.8,.1),concrete)
            # Door with a narrow window: cold corridor light comes through it.
            var steel=grit(Color("3a4144"),3.)
            box(stage,Vector3(.65,1.05,2.08),Vector3(1.,2.1,.08),steel)
            box(stage,Vector3(-.5,1.35,2.1),Vector3(1.3,2.8,.1),concrete)
            box(stage,Vector3(1.4,1.35,2.1),Vector3(.5,2.8,.1),concrete)
            box(stage,Vector3(.65,2.45,2.1),Vector3(1.,.7,.1),concrete)
            box(stage,Vector3(.65,1.62,2.12),Vector3(.32,.12,.02),mat(Color("9fc7e6"),.5,0.,Color("9fc7e6"),3.))
            light_spot(Vector3(.65,1.62,1.98),Vector3(-.9,.7,-.3),Color("8fb8e0"),7.,16.,7.)
            light_spot(Vector3(.65,1.62,1.98),Vector3(-.4,0,-.6),Color("5f86aa"),2.5,35.,7.,false)
            # Cot and a thin mattress against the left wall.
            box(stage,Vector3(-1.1,.42,-.4),Vector3(.8,.06,2.),steel)
            box(stage,Vector3(-1.1,.5,-.4),Vector3(.74,.1,1.9),grit(Color("4a4a44"),2.))
            for z in [-1.35,.55]:for x in [-1.45,-.75]:box(stage,Vector3(x,.2,z),Vector3(.05,.42,.05),steel)
            # Scratches on the wall above the cot: six tallies.
            for k in 6:box(stage,Vector3(-1.54,1.45,-1.1+k*.07),Vector3(.02,.32,.012),mat(Color("c2c6c2"),.9),Vector3(0,0,.05*(k%2)))
            # Red night bulb in a cage above the door.
            ball(stage,Vector3(.65,2.55,1.95),.05,mat(Color("ff2a12"),.5,0.,Color("ff2a12"),6.))
            light_omni(Vector3(.65,2.45,1.85),Color("ff3018"),.45,4.5,true)
            person(stage,sitting_bowed(Vector3(-.82,0,-.15),PI*.5+.35),jumpsuit,skin,hair)
            camera(Vector3(.95,1.35,1.75),Vector3(-.9,.8,-.5),52)
        "02_order":
            world(Color("080b0e"),Color("0b0f12"),.09)
            var floor_m=grit(Color("2c3236"),2.)
            box(stage,Vector3(0,-.05,0),Vector3(10,.1,10),floor_m)
            box(stage,Vector3(0,1.6,-2.6),Vector3(10,3.2,.1),grit(Color("33393c"),1.2))
            # Table under one hanging lamp; the order lies on it.
            var wood=grit(Color("3b3028"),3.)
            box(stage,Vector3(0,.76,-.6),Vector3(1.6,.05,.9),wood)
            for x in [-.72,.72]:for z in [-.98,-.22]:box(stage,Vector3(x,.37,z),Vector3(.05,.74,.05),wood)
            box(stage,Vector3(.15,.79,-.5),Vector3(.24,.004,.32),mat(Color("e9e1cc"),.8,0.,Color("e9e1cc"),.25),Vector3(0,.2,0))
            box(stage,Vector3(-.3,.79,-.75),Vector3(.24,.004,.32),mat(Color("c9c1ac"),.8),Vector3(0,-.15,0))
            ball(stage,Vector3(0,2.05,-.6),.05,mat(Color("ffe2b8"),.4,0.,Color("ffe2b8"),3.))
            limb(stage,Vector3(0,2.1,-.6),Vector3(0,3.2,-.6),.006,mat(Color("111111")))
            light_spot(Vector3(0,2.0,-.6),Vector3(0,0,-.6),Color("ffdcb0"),14.,48.,4.)
            # The officer in a long dark coat stands beyond the light, the D-class faces him.
            var coat=mat(Color("141719"),.7)
            person(stage,standing(Vector3(0,0,-1.55),0.,"paper"),coat,skin,hair)
            person(stage,standing(Vector3(.05,0,.5),PI,"hang"),jumpsuit,skin,hair)
            light_omni(Vector3(-2.5,2.6,-2.2),Color("2a5a7a"),2.,5.)
            light_omni(Vector3(2.2,.4,1.2),Color("ff2a12"),.18,2.5)
            camera(Vector3(.75,1.62,1.85),Vector3(-.1,1.25,-1.2),50)
        "03_boarding":
            world(Color("070b10"),Color("0b131a"),.05)
            var deck=grit(Color("2f3538"),4.)
            for side in [-1,1]:box(stage,Vector3(side*3.4,-.05,0),Vector3(3.,.1,12),deck)
            # Moon pool: black water between the decks.
            var water=mat(Color("020507"),.05,.6)
            box(stage,Vector3(0,-.6,0),Vector3(4,.02,12),water)
            # The bathyscaphe: orange sphere hull with a hatch on top, hanging from a crane.
            var paint=grit(Color("b2561e"),1.5)
            ball(stage,Vector3(0,.35,0),1.15,paint)
            limb(stage,Vector3(-1.25,-.1,0),Vector3(1.25,-.1,0),.22,grit(Color("2a2e30"),2.))
            var ring=MeshInstance3D.new()
            var tor=TorusMesh.new()
            tor.inner_radius=.28
            tor.outer_radius=.38
            ring.mesh=tor
            ring.material_override=mat(Color("4b5052"),.4,.8)
            stage.add_child(ring)
            ring.position=Vector3(0,1.5,0)
            box(stage,Vector3(0,1.53,0),Vector3(.5,.02,.5),mat(Color("020202")))
            ball(stage,Vector3(.75,.5,-.85),.18,mat(Color("ffd39a"),.2,0.,Color("ffd39a"),2.))
            for k in 2:limb(stage,Vector3((k-.5)*.6,1.45,0),Vector3((k-.5)*.25,4.5,0),.025,mat(Color("2a2a2a"),.5,.8))
            box(stage,Vector3(0,4.6,0),Vector3(8,.35,.35),grit(Color("3a3f42"),3.))
            # Ladder from the deck to the hatch, the D-class halfway up.
            var rail=mat(Color("6a6f70"),.4,.8)
            limb(stage,Vector3(-.2,1.55,.38),Vector3(-.2,-.05,1.65),.02,rail)
            limb(stage,Vector3(.2,1.55,.38),Vector3(.2,-.05,1.65),.02,rail)
            for k in 6:
                var p=Vector3(0,1.55,.38).lerp(Vector3(0,-.05,1.65),(k+.5)/6.)
                limb(stage,p+Vector3(-.2,0,0),p+Vector3(.2,0,0),.015,rail)
            person(stage,climbing(Vector3(0,.25,1.62),0.),jumpsuit,skin,hair)
            # Red emergency lamps along the walls, cold work light from above.
            for z in [-4,0,4]:
                ball(stage,Vector3(-4.8,2.2,z),.08,mat(Color("ff2410"),.4,0.,Color("ff2410"),6.))
                light_omni(Vector3(-4.6,2.2,z),Color("ff2a12"),1.6,6.)
            light_spot(Vector3(2.5,5.5,3),Vector3(0,.5,.5),Color("a9cbe8"),12.,30.,12.)
            box(stage,Vector3(-5,2.5,0),Vector3(.1,5,12),grit(Color("262b2e"),2.))
            camera(Vector3(2.6,1.9,4.4),Vector3(-.2,1.,.6),50)
        "09_memory":
            world(Color("06090b"),Color("081015"),.05)
            var hull=grit(Color("50402e"),2.)
            box(stage,Vector3(0,-.05,0),Vector3(4,.1,4),grit(Color("2a2622"),3.))
            box(stage,Vector3(0,1.2,-1.05),Vector3(2.6,2.4,.1),hull)
            # Console: dead gauges, one flickering screen, a porthole of black water.
            box(stage,Vector3(0,.82,-.8),Vector3(1.8,.12,.5),grit(Color("2f3336"),3.),Vector3(.25,0,0))
            for k in 3:
                ball(stage,Vector3(-.6+k*.25,1.25,-.98),.09,mat(Color("d8d2bc"),.5,0.,Color("cfe6dc"),.35),Vector3(1,1,.2))
            box(stage,Vector3(.45,1.3,-.98),Vector3(.55,.4,.03),mat(Color("1a5a4c"),.3,0.,Color("3cffc0"),1.6))
            ball(stage,Vector3(-.1,1.85,-.99),.28,mat(Color("020405"),.05,.5),Vector3(1,1,.15))
            light_omni(Vector3(.45,1.3,-.7),Color("40ffc8"),1.2,3.,true)
            light_omni(Vector3(-1.,2.2,.6),Color("ff2a12"),.9,4.)
            light_spot(Vector3(.8,2.4,1.2),Vector3(0,1.,-.3),Color("8fb3d4"),4.,25.,5.)
            box(stage,Vector3(0,.45,.1),Vector3(.5,.06,.45),grit(Color("222222"),3.))
            person(stage,seated_holding_head(Vector3(0,0,.1),0.),jumpsuit,skin,hair)
            camera(Vector3(-.95,1.45,1.25),Vector3(.05,1.1,-.35),55)

func _process(_dt):
    frame+=1
    if frame==1:
        build(scenes[0])
        return false
    if frame%40==0:
        var img=root.get_viewport().get_texture().get_image()
        img.save_png(out+"/%s.png"%scenes[shot])
        print("saved ",scenes[shot])
        shot+=1
        if shot>=scenes.size():
            quit()
            return true
        build(scenes[shot])
    return false
