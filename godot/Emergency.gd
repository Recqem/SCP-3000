extends Node3D
# Cabin emergencies: console fire -> crack weld, hull leaks, flooding and the bilge pump.
var state="ok"          # console chain: ok, fire, spray, crack, weld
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
# Leaks and flooding
const LEAK_SPOTS=[
    [Vector3(-2.06,.35,.3),Vector3.RIGHT],
    [Vector3(2.06,-.1,.62),Vector3.LEFT],
    [Vector3(0,1.27,1.2),Vector3.DOWN],
    [Vector3(2.06,.4,3.55),Vector3.LEFT],
    [Vector3(-2.06,-.3,3.3),Vector3.RIGHT],
    [Vector3(-.5,1.27,3.),Vector3.DOWN]]
var leaks=[]            # {spot:int, jet:CPUParticles3D, scar:MeshInstance3D}
var water=0.
var pump=false
var sealing=-1          # index into leaks while welding a breach
var surface
var surface_mat=ShaderMaterial.new()
var hiss=AudioStreamPlayer.new()
var slosh=AudioStreamPlayer.new()
var motor=AudioStreamPlayer.new()
var rng=RandomNumberGenerator.new()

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

func loop(player,key,db):
    add_child(player)
    player.stream=load("res://sound/"+key+".wav").duplicate()
    player.stream.loop_mode=AudioStreamWAV.LOOP_FORWARD
    player.stream.loop_end=int(player.stream.get_length()*player.stream.mix_rate)
    player.volume_db=db
    player.bus="Cabin"

func build(room):
    c=room
    c.add_child(self)
    add_child(fx)
    fx.volume_db=-10
    fx.bus="Cabin"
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
    # Flood water surface
    var sheet=QuadMesh.new()
    sheet.size=Vector2(4.2,7.6)
    sheet.subdivide_width=8
    sheet.subdivide_depth=14
    sheet.orientation=PlaneMesh.FACE_Y
    surface_mat.shader=preload("res://WaterInside.gdshader")
    surface=o.mesh(self,sheet,Vector3(0,-1.3,1.24),surface_mat)
    surface.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    loop(hiss,"leak",-80)
    loop(slosh,"flood",-80)
    loop(motor,"pump",-80)
    o.outdoor=true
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
    for l in leaks:
        l.jet.queue_free()
        l.scar.queue_free()
    leaks.clear()
    water=0.
    pump=false
    sealing=-1
    surface.visible=false
    for p in [hiss,slosh,motor]:p.stop()

func ignite(drill=false):
    if state!="ok":return
    var keep=leaks.size()
    if keep==0:reset()
    state="fire"
    training=drill
    progress=0
    split.visible=true
    for f in flames:f.visible=true
    fire.set_shader_parameter("power",1.)

# A breach in the pressure hull: a jet of water at one of the welded seams.
func breach():
    var free=[]
    for i in LEAK_SPOTS.size():
        var used=false
        for l in leaks:used=used or l.spot==i
        if not used:free.append(i)
    if free.is_empty():return
    var spot:int=free[rng.randi()%free.size()]
    var at:Vector3=LEAK_SPOTS[spot][0]
    var inward:Vector3=LEAK_SPOTS[spot][1]
    var jet=CPUParticles3D.new()
    var puff=QuadMesh.new()
    puff.size=Vector2(.13,.13)
    var vapour=ShaderMaterial.new()
    vapour.shader=preload("res://Mist.gdshader")
    puff.material=vapour
    jet.mesh=puff
    jet.amount=60
    jet.lifetime=.55
    jet.direction=inward
    jet.spread=9
    jet.gravity=Vector3(0,-4.5,0)
    jet.initial_velocity_min=3.2
    jet.initial_velocity_max=4.6
    jet.scale_amount_min=.5
    jet.scale_amount_max=1.6
    jet.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    add_child(jet)
    jet.position=at
    var scar=c.box(at.x,at.y,at.z,.03 if absf(inward.x)>.5 else .34,.03 if absf(inward.y)>.5 else .26,.34 if absf(inward.y)>.5 else .03,Color("120806"))
    scar.position=at-inward*.005
    leaks.append({"spot":spot,"jet":jet,"scar":scar})
    surface.visible=true

func open_leaks()->int:
    return leaks.size()

func busy()->bool:
    return state in ["spray","weld"] or sealing>=0

# Something still needs a tool: fire, crack or an open breach.
func needs_tool()->bool:
    return state in ["fire","crack"] or (leaks.size()>0 and sealing<0)

func aim():
    c.camera.position=Vector3(.25,.16,.43)
    c.heading=-.22
    c.tilt=-.21
    c.pace=Vector2.ZERO
    c.camera.rotation=Vector3(c.tilt,c.heading,0)

func aim_at(point:Vector3,inward:Vector3):
    var stand=Vector2(point.x+inward.x*1.05,point.z+inward.z*1.05)
    if absf(inward.y)>.5:stand=Vector2(point.x,point.z+.55)
    stand.x=clampf(stand.x,-1.3,1.3)
    if c.allowed(stand):
        c.camera.position=Vector3(stand.x,.16,stand.y)
    var to=point-c.camera.position
    c.heading=atan2(-to.x,-to.z)
    c.tilt=clampf(atan2(to.y,Vector2(to.x,to.z).length()),-1.2,1.2)
    c.pace=Vector2.ZERO
    c.camera.rotation=Vector3(c.tilt,c.heading,0)

func nearest_leak()->int:
    var best=-1
    var d=INF
    for i in leaks.size():
        var e=c.camera.position.distance_to(LEAK_SPOTS[leaks[i].spot][0])
        if e<d:
            d=e
            best=i
    return best

func use_tool(g):
    if busy():return
    g.hud.release_all()
    progress=0
    if state in ["fire","crack"]:
        aim()
        state="spray" if state=="fire" else "weld"
    elif leaks.size()>0:
        sealing=nearest_leak()
        var spot=LEAK_SPOTS[leaks[sealing].spot]
        aim_at(spot[0],spot[1])
    else:
        return
    foam.emitting=state=="spray"
    sparks.emitting=state=="weld" or sealing>=0
    gun.visible=foam.emitting
    tip.visible=sparks.emitting
    seam.visible=state=="weld"
    fx.stream=load("res://sound/"+("spray" if state=="spray" else "weld")+".wav")
    if not g.mute:fx.play()
    update(g,0)

func toggle_pump(g):
    pump=not pump
    g.note("Помпа включена. Вода откачивается." if pump else "Помпа выключена.",3)

func update(g,dt):
    time+=dt
    flood(g,dt)
    if state=="ok" and sealing<0:return
    if state=="fire" or state=="spray":
        var power=1.-progress
        lamp.light_color=Color("ff6117")
        lamp.light_energy=(2.4+.43*sin(time*12)+.23*sin(time*22))*power
        fire.set_shader_parameter("power",power)
        for i in flames.size():
            var h=power*(.85+.17*sin(time*10+i*2))
            flames[i].scale.y=maxf(.001,h)
            flames[i].position.y=core.y+h*.39
    if state not in ["spray","weld"] and sealing<0:return
    progress=minf(1,progress+dt/2.2)
    if state=="spray":
        foam.position=Vector3(.71+.095*sin(time*9),-.18,-.22)
        foam.direction=(core+Vector3(.18*sin(time*8),.09,0)-foam.position).normalized()
        gun.position=foam.position-foam.direction*.22
        gun.basis=Basis(Quaternion(Vector3.UP,foam.direction))
    elif sealing>=0:
        var spot=LEAK_SPOTS[leaks[sealing].spot]
        var at:Vector3=spot[0]+spot[1]*.04
        var side=spot[1].cross(Vector3.UP if absf(spot[1].y)<.5 else Vector3.RIGHT)
        at+=side*(.15-.3*progress)
        var shaft=(c.camera.position+Vector3(.15,-.25,0)-at).normalized()
        tip.position=at+shaft*.235
        tip.basis=Basis(Quaternion(Vector3.UP,shaft))
        sparks.position=at
        sparks.direction=spot[1]
        leaks[sealing].jet.amount=maxi(4,int(60*(1.-progress)))
        lamp.position=at+spot[1]*.2
        lamp.light_color=Color("77caff")
        lamp.light_energy=2.2+.28*sin(time*9)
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
        if sealing>=0:
            var l=leaks[sealing]
            l.jet.queue_free()
            l.scar.scale=Vector3.ONE*.7
            l.scar.material_override=c.o.material(Color("a1b9bb"))
            leaks.remove_at(sealing)
            sealing=-1
            g.note("Течь заварена." if leaks.is_empty() else "Течь заварена. Осталось: %d."%leaks.size(),3)
        elif state=="spray":
            state="crack"
        else:
            state="ok"
            split.visible=false
            if not training:g.strength=mini(3,g.strength+1)
            training=false
            g.note("Шов герметичен. Можно продолжать рейс.",4)
        progress=0

func flood(g,dt):
    var inflow=.0105*leaks.size()
    if sealing>=0:inflow-=.0105*progress
    var outflow=.021 if pump and water>0 else 0.
    water=clampf(water+(inflow-outflow)*dt,0.,1.)
    surface.visible=water>.004
    surface.position.y=-1.3+water*1.32
    surface_mat.set_shader_parameter("clock",time)
    surface_mat.set_shader_parameter("agitation",.25+.6*minf(1.,leaks.size()*.5)+(.3 if pump else 0.))
    var inside=g.mode=="cabin"
    var quiet=g.mute or g.mode in ["pause","memory","paper","lastpaper","note","settings"]
    play_level(hiss,-14+3*leaks.size() if leaks.size()>0 else -80,quiet,inside)
    play_level(slosh,-30+22*water if water>.02 else -80,quiet,inside)
    play_level(motor,-15 if pump and water>0 else -80,quiet,inside)
    if pump and water<=0:
        pump=false
        g.note("Помпа остановлена: отсек сухой.",3)

func play_level(player,db,quiet,inside):
    var target=db if inside else db-14
    if db<=-79 or quiet:
        if player.playing:player.stop()
        return
    player.volume_db=lerpf(player.volume_db,target,.1) if player.playing else target
    if not player.playing:player.play()
