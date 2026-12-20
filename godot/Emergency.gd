extends Node3D
var state="ok"
var progress=0.
var time=0.
var fire=ShaderMaterial.new()
var flames=[]
var lamp
var foam
var sparks
var tip
var gun
var seam
var split
var c
var training=false
var elapsed=0.
var core=Vector3(.63,-.29,-1.08)
var fx=AudioStreamPlayer.new()

func particles(color,size,amount,gravity):
    var p=CPUParticles3D.new()
    var sphere=SphereMesh.new()
    sphere.radius=size
    sphere.height=size*2
    sphere.radial_segments=6
    sphere.rings=3
    sphere.material=c.o.material(color,true)
    p.mesh=sphere
    p.amount=amount
    p.emitting=false
    p.lifetime=.39
    p.direction=Vector3.FORWARD
    p.gravity=gravity
    p.initial_velocity_min=1.9
    p.initial_velocity_max=3.1
    p.spread=12
    p.scale_amount_min=.35
    p.scale_amount_max=1.2
    p.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(p)
    return p

func build(room):
    c=room
    c.add_child(self)
    add_child(fx)
    fx.volume_db=-10
    var o=c.o
    for s in [-1,1]:
        var x=1.66*s
        o.tube(self,Vector3(x,-.45,.12),.122,.59,Color("d3301f"))
        o.tube(self,Vector3(x,-.45,.12),.125,.14,c.cream)
        o.tube(self,Vector3(x,-.105,.12),.055,.12,c.brass)
        c.box(x,-.048,.12,.24,.04,.055,c.black)
        c.box(x-.14*s,-.31,.12,.035,.52,.042,c.black)
    c.box(1.48,-.8,-.98,.39,.36,.42,Color("da9535"))
    for i in 5:c.box(1.48,-.9+i*.04,-.755,.26,.018,.045,c.black)
    c.box(1.48,-.597,-.98,.21,.05,.06,c.black)
    c.box(.63,-.32,-1.139,.76,.25,.045,c.steel)
    split=c.box(.63,-.31,-1.109,.68,.028,.021,Color("200c08"))
    seam=c.box(.63,-.31,-1.084,.68,.036,.024,Color("a1b9bb"))
    lamp=o.light(self,core+Vector3(0,.28,.31),Color("ff6117"),3.1,0)
    fire.shader=preload("res://Flame.gdshader")
    for i in 3:
        var quad=QuadMesh.new()
        quad.size=Vector2(.68,.91)
        var f=o.mesh(self,quad,core+Vector3((i-1)*.14,.39,.04*i),fire)
        f.rotation.y=(i-1)*.63
        f.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        flames.append(f)
    foam=particles(Color("a0bcc7"),.033,108,Vector3(0,-1.35,0))
    var puff=QuadMesh.new()
    puff.size=Vector2(.175,.155)
    var vapour=ShaderMaterial.new()
    vapour.shader=preload("res://Mist.gdshader")
    puff.material=vapour
    foam.mesh=puff
    foam.spread=10
    foam.lifetime=.365
    sparks=particles(Color("ff942c"),.009,74,Vector3(0,-7,0))
    sparks.spread=72
    sparks.direction=Vector3(.0,.55,.6)
    tip=o.tube(self,Vector3.ZERO,.024,.47,c.brass)
    gun=o.tube(self,Vector3.ZERO,.046,.44,c.black)
    reset()

func reset():
    state="ok"
    training=false
    progress=0
    elapsed=0
    fx.stop()
    seam.visible=false
    split.visible=false
    tip.visible=false
    gun.visible=false
    for f in flames:f.visible=false
    foam.emitting=false
    sparks.emitting=false
    lamp.light_energy=0

func ignite(drill=false):
    if state!="ok":return
    reset()
    state="fire"
    training=drill
    split.visible=true
    for f in flames:f.visible=true
    fire.set_shader_parameter("power",1.)

func aim():
    c.camera.position=Vector3(.25,.16,.43)
    c.heading=-.22
    c.tilt=-.21
    c.pace=Vector2.ZERO
    c.camera.rotation=Vector3(c.tilt,c.heading,0)

func use_tool(g):
    if state not in ["fire","crack"]:return
    g.hud.release_all()
    aim()
    progress=0
    state="spray" if state=="fire" else "weld"
    foam.emitting=state=="spray"
    sparks.emitting=state=="weld"
    gun.visible=foam.emitting
    tip.visible=sparks.emitting
    seam.visible=tip.visible
    fx.stream=load("res://sound/"+state+".wav")
    if not g.mute:fx.play()
    update(g,0)

func update(g,dt):
    time+=dt
    if state=="ok":return
    if state=="fire" or state=="spray":
        var power=1.-progress
        lamp.light_color=Color("ff6117")
        lamp.light_energy=(2.4+.43*sin(time*12)+.23*sin(time*22))*power
        fire.set_shader_parameter("power",power)
        for i in flames.size():
            var h=power*(.85+.17*sin(time*10+i*2))
            flames[i].scale.y=maxf(.001,h)
            flames[i].position.y=core.y+h*.39
    if state not in ["spray","weld"]:return
    progress=minf(1,progress+dt/2.2)
    if state=="spray":
        foam.position=Vector3(.71+.095*sin(time*9),-.18,-.22)
        foam.direction=(core+Vector3(.18*sin(time*8),.09,0)-foam.position).normalized()
        gun.position=foam.position-foam.direction*.22
        gun.basis=Basis(Quaternion(Vector3.UP,foam.direction))
    else:
        var at=Vector3(.29+.68*progress,-.31,-1.05)
        var shaft=Vector3(.42,-.28,.85).normalized()
        tip.position=at+shaft*.235
        tip.basis=Basis(Quaternion(Vector3.UP,shaft))
        sparks.position=at
        seam.scale.x=maxf(.001,progress)
        seam.position.x=.29+.34*progress
        lamp.position=at+Vector3(0,.06,.15)
        lamp.light_color=Color("77caff")
        lamp.light_energy=2.2+.28*sin(time*9)
    if progress>=1:
        lamp.light_energy=0
        lamp.position=core+Vector3(0,.28,.31)
        fx.stop()
        foam.emitting=false
        sparks.emitting=false
        tip.visible=false
        gun.visible=false
        for f in flames:f.visible=false
        if state=="spray":
            state="crack"
        else:
            state="ok"
            split.visible=false
            if not training:g.strength=mini(3,g.strength+1)
            training=false
            g.note("Шов герметичен. Можно продолжать рейс.",4)
        progress=0
