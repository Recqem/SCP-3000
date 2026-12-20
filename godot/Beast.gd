extends Node3D
# SCP-3000 behaviour and animation.
# States (shown to the player in Russian):
#   Сон -> Пробуждение -> Подозрение -> Исследование -> Наблюдение -> Окружение / Преследование
#   -> Взгляд (подготовка к атаке) -> Атака -> Отход -> Возвращение (в глубину) -> Сон,
#   plus Патруль and Засада while it is awake and has lost the bathyscaphe.
# Each Y-909 sample taken from its body (rage) makes it a lighter sleeper, quicker and more aggressive.
var nav=preload("res://Passage.gd").new()
signal hit
signal roar
signal voice(kind)
signal eye_open
var state := "Сон"
var heat := 0.0
var timer := 0.0
var phase := 0.0
var target := Vector3.ZERO
var direction := Vector3.RIGHT
var skin := ShaderMaterial.new()
var mouth_mat := ShaderMaterial.new()
var mouth
var motion=preload("res://Motion.gd").new()
var jaw := 0.0
var strike := false
var arousal=0.0
var drive=0.0
var bend=0.0
var flank=1.0
var momentum=Vector3.ZERO
var beam=Vector3.ZERO
var bump=0.
var touch=0.            # the bathyscaphe rubbing against the body this frame (0..1)
var recall=0.
var last_contact=Vector3.ZERO
var estimate=Vector3.ZERO
var tactic="Сон"
var cooldown := 0.0
var goal=Vector3.ZERO          # where the player is heading (set by the game)
var sheltered=false            # player is in the dock zone or the grotto
var restrain=false             # player is busy inside the cabin during an emergency
var look=Vector2.ZERO          # head yaw / pitch toward what it is watching
var blink=0.0
var blink_clock=3.0
var lids=0.0
var peek_time=0.0       # the sleeping eye opening on the bathyscaphe (seconds left)
var gaze=Vector2.ZERO
var orbit=0.0
var ring=15.5
var patrol_index=0
var ambush_clock=0.0
var call_clock=8.0
var calm_clock=0.0
var fins
var points=[]
var hide_spot=Vector3.ZERO
var yaw_rate=0.0
var stir=0.0           # how close a sleeping creature is to waking (1 = wakes)
var peeked=false       # the eye has opened once in the dark (chapter 3)
var rage=0             # Y-909 samples already taken
var wound=0.0          # glow of a fresh wound while drilling
var drilling=-1
var swallowed=false
var gill_bubbles=[]
var ore=[]             # Vector4: rest-pose position of a Y-909 deposit, w = what is left
var revealed=0.0
const PATROL=[Vector3(29,1,-24),Vector3(10,2,-31),Vector3(-12,1,-30),Vector3(-16,2,-4),Vector3(4,1,-2),Vector3(22,3,-10)]
# The lair: a trench along the northern edge. The head rests facing the old station.
const LAIR=Vector3(4,-4.6,-48)
const LAIR_DIR=Vector3(1,0,0)
const SPAWN=LAIR
const ORE=[Vector4(.61,.07,.128,1.),Vector4(1.06,.07,-.122,1.),Vector4(1.5,.06,.116,1.),Vector4(1.96,.065,-.11,1.),Vector4(2.44,.07,.103,1.)]
const SYNC=["clock","bend","follow_path","spine","gape","joint_angle","sprint","breath","swallow","throat_open","gill"]

func _ready():
    var creature = preload("res://Leviathan.tscn").instantiate()
    add_child(creature)
    creature.add_child(preload("res://Spine.gd").new())
    creature.scale = Vector3.ONE * 8.0
    creature.position.x = 6.4
    skin.shader = preload("res://Skin.gdshader")
    for part in creature.find_children("*","MeshInstance3D",true,false):
        var mat = part.mesh.surface_get_material(0)
        skin.set_shader_parameter("hide_map",mat.albedo_texture)
        skin.set_shader_parameter("bumps",mat.normal_texture)
        skin.set_shader_parameter("rough_map",mat.roughness_texture)
        part.material_override = skin
        part.extra_cull_margin = 46.0
    mouth_mat.shader=preload("res://Mouth.gdshader")
    mouth=preload("res://Mouth.gd").new()
    mouth.build(mouth_mat,2)
    creature.add_child(mouth)
    fins=preload("res://Appendages.gd").new()
    creature.add_child(fins)
    fins.source=nav
    fins.build(skin)
    add_child(motion)
    for s in [1,-1]:
        var b=CPUParticles3D.new()
        b.amount=10
        b.lifetime=2.6
        b.emitting=false
        b.local_coords=false
        b.direction=Vector3.UP
        b.spread=25
        b.initial_velocity_min=.6
        b.initial_velocity_max=1.3
        b.gravity=Vector3(0,.9,0)
        b.emission_shape=CPUParticles3D.EMISSION_SHAPE_SPHERE
        b.emission_sphere_radius=.5
        b.scale_amount_min=.5
        b.scale_amount_max=1.4
        var m=SphereMesh.new()
        m.radius=.05
        m.height=.1
        m.radial_segments=6
        m.rings=3
        var mat=StandardMaterial3D.new()
        mat.albedo_color=Color(.7,.95,1.,.35)
        mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
        mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
        m.material=mat
        b.mesh=m
        b.set_meta("side",s)
        add_child(b)
        b.top_level=true
        gill_bubbles.append(b)
    reset()

func set_quality(level:int):
    mouth.build(mouth_mat,level)
    mouth.visibility_range_end=[45.,70.,90.][level]
    for b in gill_bubbles:b.amount=[5,8,10][level]

func reset():
    recall=0
    last_contact=Vector3.ZERO
    estimate=Vector3.ZERO
    tactic="Сон"
    phase=0
    arousal=0
    bend=0
    drive=0
    flank=1.0
    state = "Сон"
    position = LAIR
    direction = LAIR_DIR
    nav.seed_path(position,direction)
    patrol_index=0
    target = LAIR
    timer = 0.0
    heat = 0.0
    cooldown = 0.0
    strike = false
    jaw = 0.0
    look=Vector2.ZERO
    lids=1.
    blink=0
    ambush_clock=18
    call_clock=8
    calm_clock=0
    stir=0
    peeked=false
    rage=0
    wound=0
    drilling=-1
    yaw_rate=0
    revealed=0
    ore=ORE.duplicate()
    motion.state("sleep",0.)
    points.clear()
    if fins:fins.reset()

func awake()->bool:
    return state not in ["Сон","Пробуждение"]

func sleeping()->bool:
    return state=="Сон"

# ------------------------------------------------------------------ stimuli
func ping(where: Vector3):
    if state=="Сон":
        var d=position.distance_to(where)
        if d<48.:
            stir+=(.32+.2*rage)*(1.-d/60.)
            last_contact=where
            # A pulse right next to the head opens the eye at once.
            if (stir>.45 or d<20.) and not peeked:peek()
        return
    if state=="Пробуждение":
        last_contact=where
        return
    # A close sonar pulse hurts: it recoils instead of striking.
    if state in ["Взгляд","Засада","Преследование","Окружение"] and position.distance_to(where)<9.5:
        recoil()
        return
    if state in ["Атака","Отход"]:
        return
    target = where
    last_contact=where
    estimate=Vector3.ZERO
    recall=12.
    tactic="Эхо"
    heat = minf(1.0,heat+0.63)
    state = "Исследование"
    timer = 11

# The pain of the manipulator drilling into a deposit.
func disturb(amount:float,where:Vector3):
    wound=minf(1.,wound+amount*2.)
    if state=="Сон":
        stir+=amount*(.55+.65*rage)
        last_contact=where
    elif state in ["Патруль","Подозрение","Возвращение","Наблюдение","Засада"]:
        last_contact=where
        recall=12.
        heat=minf(1.,heat+amount*(1.2+rage))

func peek():
    peeked=true
    peek_time=9.
    eye_open.emit()

func recoil():
    state="Отход"
    tactic="Испуг"
    var away=(position-last_contact)
    away.y=0
    target=position+(away.normalized() if away.length()>.1 else -direction)*26+Vector3(0,1.5,0)
    timer=4.5
    cooldown=9
    heat=.2
    lids=0
    motion.action("jaw_close")
    voice.emit("recoil")

func wake_up():
    state="Пробуждение"
    tactic="Пробуждение"
    timer=4.2
    stir=0
    motion.action("wake")
    voice.emit("wake")

# ------------------------------------------------------------------ Y-909 deposits
func ore_local(i:int)->Vector3:
    var o:Vector4=ore[i]
    return Vector3(o.x,o.y,o.z)

# World position of a deposit on the moving body (same maths as the skin shader).
func ore_world(i:int)->Vector3:
    var model=get_child(0)
    var o:Vector4=ore[i]
    if nav.posed.size()<40:return model.to_global(Vector3(o.x,o.y,o.z))
    var u=maxf(0.,o.x+.62)
    var wave=phase*1.9-u*2.4
    var amp=.032+.1*u
    var track=clampf((o.x+.8)*8.,0.,37.99)
    var k=int(track)
    var center=nav.posed[k].lerp(nav.posed[k+1],track-k)
    var tangent=nav.posed[mini(k+2,39)]-nav.posed[maxi(k-1,0)]
    tangent.y=0
    var axis=tangent.normalized() if tangent.length()>.001 else Vector3.RIGHT
    var side=axis.cross(Vector3.UP)
    var offset=o.z+minf(amp*.46,.083)*sin(wave)*(1.+.32*float(skin.get_shader_parameter("sprint")))
    var y=o.y+.035*u*sin(wave*.6)
    return model.to_global(center+Vector3.UP*y+side*offset)

func ore_left(i:int)->float:
    return ore[i].w

func take_ore(i:int,amount:float):
    var o:Vector4=ore[i]
    o.w=maxf(0.,o.w-amount)
    ore[i]=o

func finish_sample():
    rage+=1
    swallowed=false
    motion.action("throat_expand")

# ------------------------------------------------------------------ animation
func base_clip()->String:
    match state:
        "Сон":return "sleep"
        "Пробуждение","Патруль":return "idle"
        "Наблюдение","Взгляд","Засада":return "watch"
        "Подозрение","Исследование":return "suspicion"
        "Окружение":return "encircle"
        "Преследование","Атака":return "chase"
        _:return "retreat"

func animate(dt: float, mode: float):
    drive=lerpf(drive,mode,1-exp(-dt*3.8))
    var portrait=get_child(0).scale.x>10
    var alert=1.0 if state in ["Взгляд","Атака"] else (.6 if state in ["Окружение","Преследование"] else (.5 if state in ["Исследование","Наблюдение","Подозрение"] else (.06 if state in ["Засада","Сон"] else .14)))
    if portrait:alert=.14+.86*smoothstep(-.5,.7,sin(phase*1.3))
    arousal=lerpf(arousal,alert,1-exp(-dt*2.6))
    phase += dt*(.27+drive*1.84)*(.45 if state=="Сон" else 1.)
    motion.state("idle" if portrait else base_clip())
    motion.advance(dt)
    # Blinks: slow lids, never a sudden flash. Asleep the eyes stay shut.
    blink_clock-=dt
    if blink_clock<=0:
        blink_clock=randf_range(3.5,8.0)
        blink=1.0
    blink=maxf(0.,blink-dt*3.2)
    var shut=maxf(maxf(lids,0. if peek_time>0 else motion.value("lids")),sin(blink*PI))
    if portrait:shut=sin(blink*PI)
    skin.set_shader_parameter("alert",arousal*(1.-.85*shut))
    skin.set_shader_parameter("bend",bend)
    skin.set_shader_parameter("lid",shut)
    skin.set_shader_parameter("gaze",gaze)
    var want=motion.value("jaw")
    if state=="Атака" and not strike:want=maxf(want,.95)
    jaw = move_toward(jaw,want,dt*(5. if state=="Атака" or motion.action_clip=="bite" else 2.2))
    skin.set_shader_parameter("clock",phase)
    skin.set_shader_parameter("gape",jaw)
    skin.set_shader_parameter("sprint",drive)
    skin.set_shader_parameter("breath",.5+.5*sin(phase*.9))
    skin.set_shader_parameter("throat_open",motion.value("throat"))
    skin.set_shader_parameter("gill",motion.value("gill"))
    skin.set_shader_parameter("swallow",motion.value("swallow"))
    wound=maxf(0.,wound-dt*.6)
    skin.set_shader_parameter("wound",wound)
    skin.set_shader_parameter("reveal",revealed)
    skin.set_shader_parameter("drill_spot",float(drilling))
    skin.set_shader_parameter("ore",PackedVector4Array(ore))
    var side := (-direction).cross(Vector3.UP).normalized()
    basis = Basis(-direction,side.cross(-direction),side)
    if fins:fins.animate(dt,phase,drive,jaw)

func sync_mouth():
    for k in SYNC:mouth_mat.set_shader_parameter(k,skin.get_shader_parameter(k))

func watch(sub:Vector3,dt:float,active:bool):
    # Head turns and pupils track what it is attending to; the turn is rate limited.
    var want=Vector2.ZERO
    if active:
        var to=sub-position
        var flat=Vector2(to.x,to.z)
        var ahead=Vector2(direction.x,direction.z).normalized()
        var yaw=ahead.angle_to(flat.normalized()) if flat.length()>.1 else 0.
        want=Vector2(clampf(yaw,-.75,.75),clampf(to.y/maxf(4.,flat.length()),-.35,.35))
        gaze=gaze.lerp(Vector2(clampf((yaw-want.x)*1.5,-1,1),want.y*2.),1-exp(-dt*6))
    else:
        gaze=gaze.lerp(Vector2(.4*sin(phase*.23),0),1-exp(-dt*2))
    var smooth=look.lerp(want,1-exp(-dt*(2.2 if active else .9)))
    look=look+(smooth-look).limit_length(dt*.9)

# ------------------------------------------------------------------ behaviour
func step(dt: float, sub: Vector3, noise: float):
    var distance := position.distance_to(sub)
    timer -= dt
    cooldown -= dt
    call_clock-=dt
    var hurry=1.+.1*rage
    var speed := 3.2
    var p=Vector2(position.x,position.z)
    var sight=nav.clear(p,Vector2(sub.x,sub.z),-2.6)
    var alignment=beam.dot((position-sub).normalized())
    var lit=sight and alignment>.83 and distance<29.
    var sound_level=(noise+.68*bump)*(1. if sight else .56)
    var sensed=lit or (sound_level>.145 and distance<8.+sound_level*31.) or (sight and distance<5.)
    var faint=not sensed and ((sound_level>.06 and distance<14.+sound_level*40.) or (lit and distance<40.))
    noise=maxf(sound_level,.72 if lit else 0.)
    recall=maxf(0.,recall-dt)
    if sensed:
        last_contact=sub
        estimate=estimate.lerp(momentum,1.-exp(-dt*3.6))
        recall=12.
    var safe=sheltered or sub.distance_to(Vector3(0,0,24))<=13.0
    var hold=safe or restrain
    peek_time=maxf(peek_time-dt,0.)
    var rest=1. if state=="Сон" else 0.
    if peek_time>0:rest=.15 if peek_time>1.5 else .8
    lids=move_toward(lids,.62 if state=="Засада" and tactic=="Засада" else rest,dt*.8)
    if state=="Сон":
        # Deep sleep: only light in the eye, noise close by, a touch or the drill wake it.
        tactic="Сон"
        speed=0.
        target=position
        var head_lit=lit and distance<24.
        var wake_gain=0.
        if head_lit:wake_gain+=.06+.05*rage
        if sound_level>.1 and distance<20.:wake_gain+=sound_level*.18*(1.+rage)
        wake_gain+=touch*(.35+.3*rage)
        stir=maxf(0.,stir+(wake_gain-.025)*dt)
        if stir>.45 and not peeked:peek()
        if stir>=1.:wake_up()
    elif state=="Пробуждение":
        speed=0.
        target=position
        if timer<=0:
            state="Подозрение"
            tactic="Подозрение"
            timer=6.
            if last_contact==Vector3.ZERO:last_contact=sub
            if rage>=2 and sight:
                state="Наблюдение"
                timer=12
                orbit=atan2(position.z-sub.z,position.x-sub.x)
    elif state=="Подозрение":
        # Stops, turns toward what it heard, listens.
        tactic="Подозрение"
        speed=1.6
        target=last_contact if last_contact!=Vector3.ZERO else position+direction*3.
        if sensed:heat=minf(1.,heat+dt*(.35+noise*.6)*hurry)
        elif faint:heat=minf(1.,heat+dt*.12)
        else:heat=maxf(0.,heat-dt*.05)
        if heat>.42 or (sensed and distance<14.):
            state="Исследование"
            timer=9
            recall=maxf(recall,8.)
            voice.emit("call")
        elif timer<=0 and last_contact!=Vector3.ZERO and position.distance_to(last_contact)>6.:
            # Nothing more heard: it swims over to check the source of the noise.
            state="Исследование"
            timer=9
            recall=maxf(recall,8.)
        elif timer<=0:
            state="Возвращение" if rage<2 else "Патруль"
            target=LAIR if rage<2 else PATROL[patrol_index]
            calm_clock=0
    elif state=="Взгляд":
        tactic="Подготовка"
        speed=.36
        target=sub
        if not sight or safe or distance>23 or (noise<.12 and distance>7 and timer<1.25):
            state="Отход"
            target=position+Vector3(direction.z,.05,-direction.x)*29
            timer=4
            cooldown=6
            heat=0
            motion.action("jaw_close")
        elif timer<=0:
            state="Атака"
            timer=2.65
            strike=false
            roar.emit()
    elif state=="Отход":
        if tactic!="Испуг":tactic="Отход"
        speed = 8.0
        if strike and not swallowed and timer<4.2:
            swallowed=true
            motion.action("swallow")
            voice.emit("gulp")
        if timer<=0:
            state="Патруль" if rage>=1 else "Возвращение"
            target=PATROL[patrol_index] if rage>=1 else LAIR
            calm_clock=0
            # Sated for a while after a strike: the next approach comes later.
            timer=14.-4.*minf(rage,2.)
    elif state=="Атака":
        speed = lerpf(5,15,smoothstep(0,.52,2.65-timer))
        tactic="Бросок"
        if timer>0.75 and sensed:
            target=last_contact+estimate*clampf(distance/18.,0.,.57)
        if sight and distance<3.6 and not strike and not safe:
            strike=true
            motion.action("bite")
            hit.emit()
        if timer<=0 or strike or safe:
            if not strike:motion.action("jaw_close")
            state="Отход"
            target=position+direction*24+Vector3(direction.z,0,-direction.x)*25
            timer=5
            cooldown=8
            heat=0
    elif state=="Засада":
        if tactic=="Выход на засаду":
            speed=5.
            target=hide_spot
            if position.distance_to(hide_spot)<2.5:tactic="Засада"
        else:
            speed=0.
            target=position
        ambush_clock-=dt
        if sight and distance<12. and not hold:
            state="Взгляд"
            timer=2.0
            strike=false
            motion.action("windup")
            voice.emit("wake")
        elif sensed and distance>12.:
            state="Исследование"
            timer=6
            voice.emit("wake")
        elif ambush_clock<=0:
            state="Патруль"
            ambush_clock=24
    elif state=="Наблюдение":
        # Keeps its distance, circling, eyes on the light.
        tactic="Наблюдение"
        speed=2.3*hurry
        orbit+=dt*.11*flank
        target=sub+Vector3(cos(orbit),0,sin(orbit))*15.5+Vector3(0,1.2,0)
        if sensed:heat=minf(1.,heat+noise*dt*.22*hurry+(dt*.06 if lit else 0.))
        else:heat=maxf(0.,heat-dt*.05)
        if call_clock<=0:
            call_clock=randf_range(10,15)
            voice.emit("call")
        if heat>.62-.08*rage and not hold:
            if rage>=1:
                state="Окружение"
                ring=15.
                timer=14
                motion.action("throat_expand")
            else:
                state="Преследование"
                timer=14
        elif recall<=0. or timer<=0:
            state="Исследование"
            timer=6
    elif state=="Окружение":
        # Circles the bathyscaphe and tightens the ring.
        tactic="Окружение"
        speed=4.6*hurry
        ring=maxf(9.,ring-dt*.55)
        orbit+=dt*(4.6/maxf(ring,1.))*.85*flank
        target=sub+Vector3(cos(orbit),0,sin(orbit))*ring+Vector3(0,.6,0)
        if call_clock<=0:
            call_clock=randf_range(7,11)
            voice.emit("call")
        if hold:
            state="Наблюдение"
            timer=18
        elif sight and ring<=10.5 and cooldown<=0:
            state="Взгляд"
            timer=2.25
            strike=false
            target=sub
            motion.action("windup")
        elif recall<=0. or timer<=0:
            state="Исследование"
            timer=6
    elif state=="Преследование":
        tactic="Преследование"
        speed=7.2*hurry
        target=last_contact+estimate*clampf(distance/9.,.3,1.8)
        if call_clock<=0:
            call_clock=randf_range(8,12)
            voice.emit("call")
        if hold:
            state="Наблюдение"
            timer=18
        elif sight and distance<11. and cooldown<=0:
            state="Взгляд"
            timer=2.25
            flank=-flank
            strike=false
            target=sub
            motion.action("windup")
        elif recall<=0. or timer<=0:
            state="Исследование"
            timer=6
    elif state=="Возвращение":
        # Back to the trench to sleep; it sinks as it goes.
        tactic="В глубину"
        speed=3.*hurry
        target=LAIR
        if (sensed and timer<=0) or (faint and timer<-6.):
            state="Подозрение"
            timer=5.
            motion.action("turn_head")
        elif position.distance_to(LAIR)<3.:
            # Lie down along the trench: swim on a little so the body straightens, then sleep.
            target=LAIR+LAIR_DIR*4.
            if Vector2(direction.x,direction.z).dot(Vector2(LAIR_DIR.x,LAIR_DIR.z))>.92:
                state="Сон"
                stir=.15*rage
                heat=0
    else:
        # Патруль / Исследование
        if sensed and not (state=="Патруль" and timer>0):
            if state=="Патруль" and distance>14. and heat<.35:
                state="Наблюдение"
                timer=20
                orbit=atan2(position.z-sub.z,position.x-sub.x)
            else:
                state="Исследование"
                timer=6
            heat=minf(1,heat+noise*dt*.34*hurry)
        else:
            heat=maxf(0,heat-dt*.052)
            if state=="Патруль" and faint and calm_clock>4.:
                state="Подозрение"
                last_contact=sub
                timer=5.
                motion.action("turn_head")
        if state=="Исследование":
            speed=4.7*hurry
            var bearing=(last_contact-position).normalized()
            var side=Vector3(-bearing.z,.0,bearing.x)*flank
            if sensed:
                var lead=estimate*clampf(distance/11.,.2,1.65)
                target=last_contact+lead
                tactic="Перехват"
                if distance>12:
                    tactic="Обход"
                    target+=side*smoothstep(12.,23.,distance)*7.6
                    if heat>.6 and not hold:
                        state="Окружение" if rage>=1 else "Преследование"
                        ring=15.
                        timer=14
                elif lit and heat<.5:
                    speed=1.45
                    tactic="Наблюдение"
            elif recall>0.:
                # Remembers where it last felt the bathyscaphe and checks around it.
                tactic="Проверка следа"
                target=last_contact+estimate.limit_length(4.)*minf(1.5,12.-recall)
                if position.distance_to(target)<6. or recall<5.:
                    tactic="Круговой поиск"
                    target=last_contact+Vector3(cos(phase*.8),.12,sin(phase*.8))*8.5
            else:
                state="Патруль"
                tactic="Дозор"
                timer=-18
                calm_clock=0
        if state=="Патруль":
            tactic="Дозор"
            speed=2.6
            ambush_clock-=dt
            calm_clock+=dt
            if position.distance_to(target)<5 or timer < -40:
                patrol_index=(patrol_index+1)%PATROL.size()
                target=PATROL[patrol_index]
                timer=0
            # Sometimes it goes ahead of the player and waits by the next goal.
            if rage>=2 and ambush_clock<=0 and goal!=Vector3.ZERO and goal.distance_to(Vector3(0,0,24))>14 and distance>26:
                ambush_clock=30
                var spot=goal+Vector3(cos(phase*3.),0,sin(phase*3.))*9.5
                spot.y=.7
                if nav.clear(Vector2(spot.x,spot.z),Vector2(spot.x,spot.z),.5) and nav.box.has_point(Vector2(spot.x,spot.z)):
                    state="Засада"
                    tactic="Выход на засаду"
                    hide_spot=spot
                    target=spot
                    ambush_clock=32
            # With nothing to hunt it goes back down to sleep, later each time it has been wounded.
            if state=="Патруль" and calm_clock>22.+14.*rage:
                state="Возвращение"
                target=LAIR
        if state in ["Патруль","Исследование"] and sight and cooldown<=0 and not hold and (distance<5 or (heat>0.45 and distance<17 and sensed)):
            state="Взгляд"
            timer=2.25
            flank=-flank
            strike=false
            target=sub
            motion.action("windup")
    touch=0.
    # Never plough through the bathyscaphe unless it is striking.
    if state not in ["Атака","Сон","Пробуждение"] and distance<7.5:
        var away=position-sub
        away.y=0
        target=position+away.normalized()*10.
        speed=maxf(speed,2.)
    watch(sub,dt,state in ["Наблюдение","Взгляд","Атака","Преследование","Окружение","Подозрение"] or (state=="Исследование" and sensed) or (state=="Засада" and distance<25) or (state=="Пробуждение" and timer<2.5))
    move(dt,speed,p)
    animate(dt,clampf(speed/15.0,0,1))
    var head_turn=Vector2(motion.value("head_yaw")*flank,motion.value("head_pitch"))
    nav.pose(get_child(0),position,skin,look+head_turn,motion.value("coil"))
    sync_mouth()
    gills()
    points.clear()

func move(dt:float,speed:float,p:Vector2):
    var low=-4.6 if state in ["Сон","Пробуждение","Возвращение"] else .45
    var aim=nav.waypoint(p,Vector2(target.x,target.z),dt)
    var want=Vector3(aim.x,clampf(target.y,low,5),aim.y)-position
    want.y=clampf(want.y,-maxf(0.6,want.length()*0.32),maxf(0.6,want.length()*0.32))
    if want.length()>0.1 and speed>0.:
        var old=direction
        var yaw=atan2(direction.z,direction.x)
        # Smooth turning: angular speed eases in and out, and is capped by a turning radius
        # (about 4.5 m) so the long body never folds over itself.
        var limit=minf(2.25 if state in ["Взгляд","Атака"] else .88,maxf(.3,speed/4.5))
        var wish=clampf(angle_difference(yaw,atan2(want.z,want.x))*1.6,-limit,limit)
        yaw_rate=move_toward(yaw_rate,wish,dt*(2.4 if state=="Атака" else 1.1))
        yaw+=yaw_rate*dt
        var pitch=move_toward(direction.y,clampf(want.normalized().y,-.4,.4),dt*.6)
        direction=Vector3(cos(yaw)*sqrt(1-pitch*pitch),pitch,sin(yaw)*sqrt(1-pitch*pitch))
        bend=lerpf(bend,clampf(old.cross(direction).y/maxf(.001,dt),-1,1),1-exp(-dt*2))
    else:
        yaw_rate=move_toward(yaw_rate,0.,dt*1.5)
        bend=lerpf(bend,0.,1-exp(-dt*2))
    if state!="Атака":speed=minf(speed,maxf(.48 if speed>0. else 0.,p.distance_to(aim)*.54))
    var motion2=Vector2(direction.x,direction.z)
    var next=p+motion2*minf(speed*dt,p.distance_to(aim))
    if speed>0. and (nav.box.has_point(next) or state in ["Возвращение"]) and nav.clear(p,next) and motion2.dot(aim-p)>0:
        position=Vector3(next.x,clampf(position.y+direction.y*speed*dt,low,5),next.y)
    elif speed>0.:
        nav.wait_time=0
    elif state in ["Сон","Пробуждение"] and position.y>low+.05 and state=="Сон":
        position.y=move_toward(position.y,low,dt*.4)

func gills():
    var open=motion.value("gill")
    if nav.posed.size()<40:return
    var model=get_child(0)
    for b in gill_bubbles:
        var s=float(b.get_meta("side"))
        var center=nav.posed[7]
        var along=(nav.posed[8]-nav.posed[6]).normalized()
        var lateral=along.cross(Vector3.UP).normalized()
        b.global_position=model.to_global(center+lateral*.16*s+Vector3.UP*.04)
        b.emitting=open>.6 and visible

# World-space spheres along the spine for collisions with the bathyscaphe.
func body_points():
    if points.is_empty() and nav.posed.size()==40:
        var model=get_child(0)
        for i in range(0,40,2):
            var r=1.7 if i<8 else lerpf(1.15,.45,float(i-8)/32.)
            points.append([model.to_global(nav.posed[i]),r])
    return points

func eyes(pass_mat):
    var model=get_child(0)
    var shut=maxf(maxf(lids,0. if peek_time>0 else motion.value("lids")),sin(blink*PI))
    if model.scale.x>10:shut=sin(blink*PI)
    var wave=phase*1.9-0.384
    var p=Vector3(-.46,.151+.0056*sin(wave*.6),.048*sin(wave)*(1.0+.32*float(skin.get_shader_parameter("sprint"))))
    if model.scale.x<10 and nav.posed.size()==40:
        var along=(nav.posed[4]-nav.posed[2]).normalized()
        var lateral=along.cross(Vector3.UP).normalized()
        var middle=nav.posed[2].lerp(nav.posed[3],.72)+Vector3.UP*p.y+lateral*p.z*.46
        pass_mat.set_shader_parameter("eye_a",model.to_global(middle+lateral*.141))
        pass_mat.set_shader_parameter("eye_b",model.to_global(middle-lateral*.144))
        pass_mat.set_shader_parameter("pulse",(.1+1.13*smoothstep(.18,1.,maxf(arousal,.75 if peek_time>0 else 0.)))*(1.-.92*shut))
        pass_mat.set_shader_parameter("eye_size",.752)
        return
    pass_mat.set_shader_parameter("eye_a",model.to_global(p+Vector3(0,0,.141)))
    pass_mat.set_shader_parameter("eye_b",model.to_global(p-Vector3(0,0,.144)))
    pass_mat.set_shader_parameter("pulse",(.28+.94*arousal if model.scale.x<10 else .4+arousal)*(1.-.8*shut))
    pass_mat.set_shader_parameter("eye_size",model.scale.x*.094)
