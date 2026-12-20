extends Node3D
# SCP-3000 behaviour. States (shown to the player in Russian):
# Патруль -> Наблюдение -> Поиск -> Преследование -> Взгляд -> Атака -> Отход, plus Засада (ambush).
var nav=preload("res://Passage.gd").new()
signal hit
signal roar
signal voice(kind)
var state := "Патруль"
var heat := 0.0
var timer := 0.0
var phase := 0.0
var target := Vector3.ZERO
var direction := Vector3.LEFT
var skin := ShaderMaterial.new()
var jaw := 0.0
var strike := false
var arousal=0.0
var drive=0.0
var bend=0.0
var flank=1.0
var momentum=Vector3.ZERO
var beam=Vector3.ZERO
var bump=0.
var recall=0.
var last_contact=Vector3.ZERO
var estimate=Vector3.ZERO
var tactic="Дозор"
var cooldown := 0.0
# New senses and animation channels
var goal=Vector3.ZERO          # where the player is heading (set by the game)
var sheltered=false            # player is in the dock zone or the grotto
var restrain=false             # player is busy inside the cabin during an emergency
var look=Vector2.ZERO          # head yaw / pitch toward what it is watching
var blink=0.0
var blink_clock=3.0
var lids=0.0
var gaze=Vector2.ZERO
var orbit=0.0
var patrol_index=0
var ambush_clock=0.0
var call_clock=8.0
var calm_clock=0.0
var fins
var points=[]
var lair=Vector3.ZERO
const PATROL=[Vector3(29,1,-24),Vector3(10,2,-31),Vector3(-12,1,-30),Vector3(-16,2,-4),Vector3(4,1,-2),Vector3(22,3,-10)]
const SPAWN=Vector3(24,1,-8)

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
    fins=preload("res://Appendages.gd").new()
    creature.add_child(fins)
    fins.source=nav
    fins.build(skin)
    reset()

func reset():
    recall=0
    last_contact=Vector3.ZERO
    estimate=Vector3.ZERO
    tactic="Дозор"
    phase=0
    arousal=0
    bend=0
    drive=0
    flank=1.0
    state = "Патруль"
    position = SPAWN
    # Body laid out toward open water in the south-east, away from buoys and the wreck.
    direction = Vector3(-1,0,1).normalized()
    nav.seed_path(position,direction)
    patrol_index=0
    target = PATROL[0]
    timer = 0.0
    heat = 0.0
    cooldown = 0.0
    strike = false
    jaw = 0.0
    look=Vector2.ZERO
    lids=0
    blink=0
    ambush_clock=18
    call_clock=8
    calm_clock=0
    points.clear()
    if fins:fins.reset()

func ping(where: Vector3):
    # A close sonar pulse hurts: it recoils instead of striking.
    if state in ["Взгляд","Засада","Преследование"] and position.distance_to(where)<9.5:
        recoil()
        return
    if state in ["Атака","Отход","Взгляд"]:
        return
    target = where
    last_contact=where
    estimate=Vector3.ZERO
    recall=10.
    tactic="Эхо"
    heat = minf(1.0,heat+0.63)
    state = "Поиск"
    timer = 11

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
    voice.emit("recoil")

func animate(dt: float, mode: float):
    drive=lerpf(drive,mode,1-exp(-dt*3.8))
    var alert=1.0 if state in ["Взгляд","Атака"] else (.52 if state in ["Поиск","Наблюдение","Преследование"] else (.06 if state=="Засада" else .12))
    if get_child(0).scale.x>10:alert=.14+.86*smoothstep(-.5,.7,sin(phase*1.3))
    arousal=lerpf(arousal,alert,1-exp(-dt*2.6))
    phase += dt*(.27+drive*1.84)
    # Blinks: slow lids, never a sudden flash.
    blink_clock-=dt
    if blink_clock<=0:
        blink_clock=randf_range(3.5,8.0)
        blink=1.0
    blink=maxf(0.,blink-dt*3.2)
    var shut=maxf(lids,sin(blink*PI))
    skin.set_shader_parameter("alert",arousal*(1.-.85*shut))
    skin.set_shader_parameter("bend",bend)
    skin.set_shader_parameter("lid",shut)
    skin.set_shader_parameter("gaze",gaze)
    var rest=.10+.074*sin(phase*1.5)
    if state=="Поиск":rest+=.12*maxf(0.,sin(phase*4.1))
    if state=="Преследование":rest=.28
    if state=="Засада":rest=.04+.03*sin(phase*.7)
    jaw = move_toward(jaw,1.0 if state=="Атака" else (.38 if state=="Взгляд" else rest),dt*(4.5 if strike else 1.85))
    skin.set_shader_parameter("clock",phase)
    skin.set_shader_parameter("gape",jaw)
    skin.set_shader_parameter("sprint",drive)
    skin.set_shader_parameter("breath",.5+.5*sin(phase*.9))
    var side := (-direction).cross(Vector3.UP).normalized()
    basis = Basis(-direction,side.cross(-direction),side)
    if fins:fins.animate(dt,phase,drive,jaw)

func watch(sub:Vector3,dt:float,active:bool):
    # Head turns and pupils track what it is attending to.
    var want=Vector2(.25*sin(phase*.37),0.)
    if active:
        var to=sub-position
        var flat=Vector2(to.x,to.z)
        var ahead=Vector2(direction.x,direction.z).normalized()
        var yaw=ahead.angle_to(flat.normalized()) if flat.length()>.1 else 0.
        want=Vector2(clampf(yaw,-.75,.75),clampf(to.y/maxf(4.,flat.length()),-.35,.35))
        gaze=gaze.lerp(Vector2(clampf((yaw-want.x)*1.5,-1,1),want.y*2.),1-exp(-dt*6))
    else:
        gaze=gaze.lerp(Vector2(.4*sin(phase*.23),0),1-exp(-dt*2))
    look=look.lerp(want,1-exp(-dt*(2.6 if active else 1.)))

func step(dt: float, sub: Vector3, noise: float):
    var distance := position.distance_to(sub)
    timer -= dt
    cooldown -= dt
    call_clock-=dt
    var speed := 3.2
    var p=Vector2(position.x,position.z)
    var sight=nav.clear(p,Vector2(sub.x,sub.z),-2.6)
    var alignment=beam.dot((position-sub).normalized())
    var lit=sight and alignment>.83 and distance<29.
    var sound_level=(noise+.68*bump)*(1. if sight else .56)
    var sensed=lit or (sound_level>.145 and distance<8.+sound_level*31.) or (sight and distance<5.)
    noise=maxf(sound_level,.72 if lit else 0.)
    recall=maxf(0.,recall-dt)
    if sensed:
        last_contact=sub
        estimate=estimate.lerp(momentum,1.-exp(-dt*3.6))
        recall=7.
    var safe=sheltered or sub.distance_to(Vector3(0,0,24))<=13.0
    var hold=safe or restrain
    lids=move_toward(lids,.62 if state=="Засада" and tactic=="Засада" else 0.,dt*.8)
    if state=="Взгляд":
        tactic="Взгляд"
        speed=.36
        target=sub
        if not sight or safe or distance>23 or (noise<.12 and distance>7 and timer<1.25):
            state="Отход"
            target=position+Vector3(direction.z,.05,-direction.x)*29
            timer=4
            cooldown=6
            heat=0
        elif timer<=0:
            state="Атака"
            timer=2.65
            strike=false
            roar.emit()
    elif state=="Отход":
        if tactic!="Испуг":tactic="Отход"
        speed = 8.0
        if timer<=0:
            state="Патруль"
            target=PATROL[patrol_index]
    elif state=="Атака":
        speed = lerpf(5,15,smoothstep(0,.52,2.65-timer))
        tactic="Бросок"
        if timer>0.75 and sensed:
            target=last_contact+estimate*clampf(distance/18.,0.,.57)
        if sight and distance<3.6 and not strike and not safe:
            strike=true
            hit.emit()
        if timer<=0 or strike or safe:
            state="Отход"
            target=position+direction*24+Vector3(direction.z,0,-direction.x)*25
            timer=5
            cooldown=8
            heat=0
    elif state=="Засада":
        # Lies low and still near the next buoy. Wakes slowly when something comes close.
        if tactic=="Выход на засаду":
            speed=5.
            target=lair
            if position.distance_to(lair)<2.5:tactic="Засада"
        else:
            speed=0.
            target=position
        ambush_clock-=dt
        if sight and distance<12. and not hold:
            state="Взгляд"
            timer=2.0
            strike=false
            voice.emit("wake")
        elif sensed and distance>12.:
            state="Поиск"
            timer=6
            voice.emit("wake")
        elif ambush_clock<=0:
            state="Патруль"
            ambush_clock=24
    elif state=="Наблюдение":
        # Keeps its distance, circling, eyes on the light.
        tactic="Наблюдение"
        speed=2.3
        orbit+=dt*.11*flank
        var ring=Vector3(cos(orbit),0,sin(orbit))*15.5
        target=sub+ring+Vector3(0,1.2,0)
        if sensed:heat=minf(1.,heat+noise*dt*.22+(dt*.06 if lit else 0.))
        else:heat=maxf(0.,heat-dt*.05)
        if call_clock<=0:
            call_clock=randf_range(10,15)
            voice.emit("call")
        if heat>.62 and not hold:
            state="Преследование"
            timer=14
        elif recall<=0. or timer<=0:
            state="Поиск"
            timer=6
    elif state=="Преследование":
        tactic="Преследование"
        speed=7.2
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
        elif recall<=0. or timer<=0:
            state="Поиск"
            timer=6
    else:
        if sensed:
            if state=="Патруль" and distance>14. and heat<.35:
                state="Наблюдение"
                timer=20
                orbit=atan2(position.z-sub.z,position.x-sub.x)
            else:
                state="Поиск"
                timer=6
            heat=minf(1,heat+noise*dt*.34)
        else:
            heat=maxf(0,heat-dt*.052)
        if state=="Поиск":
            speed=4.7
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
                        state="Преследование"
                        timer=14
                elif lit and heat<.5:
                    speed=1.45
                    tactic="Наблюдение"
            elif recall>0.:
                tactic="Проверка следа"
                target=last_contact+estimate.limit_length(4.)*minf(1.5,7.-recall)
                if position.distance_to(target)<6. or recall<3.:
                    tactic="Круговой поиск"
                    target=last_contact+Vector3(cos(phase),.12,sin(phase))*5.8
            else:
                state="Патруль"
                tactic="Дозор"
                timer=-18
        if state=="Патруль":
            tactic="Дозор"
            speed=2.6
            ambush_clock-=dt
            if position.distance_to(target)<5 or timer < -40:
                patrol_index=(patrol_index+1)%PATROL.size()
                target=PATROL[patrol_index]
                timer=0
            # Sometimes it goes ahead of the player and waits by the next buoy.
            if ambush_clock<=0 and goal!=Vector3.ZERO and goal.distance_to(Vector3(0,0,24))>14 and distance>26:
                ambush_clock=30
                var spot=goal+Vector3(cos(phase*3.),0,sin(phase*3.))*9.5
                spot.y=.7
                if nav.clear(Vector2(spot.x,spot.z),Vector2(spot.x,spot.z),.5) and nav.box.has_point(Vector2(spot.x,spot.z)):
                    state="Засада"
                    tactic="Выход на засаду"
                    lair=spot
                    target=spot
                    ambush_clock=32
        if sight and cooldown<=0 and not hold and (distance<5 or (heat>0.45 and distance<17 and sensed)):
            state="Взгляд"
            timer=2.25
            flank=-flank
            strike=false
            target=sub
    # Never plough through the bathyscaphe unless it is striking.
    if state!="Атака" and distance<7.5:
        var away=position-sub
        away.y=0
        target=position+away.normalized()*10.
        speed=maxf(speed,2.)
    watch(sub,dt,state in ["Наблюдение","Взгляд","Атака","Преследование"] or (state=="Поиск" and sensed) or (state=="Засада" and distance<25))
    var aim=nav.waypoint(p,Vector2(target.x,target.z),dt)
    var want=Vector3(aim.x,clampf(target.y,.45,5),aim.y)-position
    want.y=clampf(want.y,-maxf(0.6,want.length()*0.32),maxf(0.6,want.length()*0.32))
    if want.length()>0.1 and speed>0.:
        var old=direction
        var yaw=atan2(direction.z,direction.x)
        var rate=2.25 if state in ["Взгляд","Атака"] else .88
        yaw=rotate_toward(yaw,atan2(want.z,want.x),rate*dt)
        var pitch=move_toward(direction.y,clampf(want.normalized().y,-.4,.4),dt*.6)
        direction=Vector3(cos(yaw)*sqrt(1-pitch*pitch),pitch,sin(yaw)*sqrt(1-pitch*pitch))
        bend=lerpf(bend,clampf(old.cross(direction).y/maxf(.001,dt),-1,1),1-exp(-dt*2))
    else:
        bend=lerpf(bend,0.,1-exp(-dt*2))
    if state!="Атака":speed=minf(speed,maxf(.48 if speed>0. else 0.,p.distance_to(aim)*.54))
    var motion=Vector2(direction.x,direction.z)
    var next=p+motion*minf(speed*dt,p.distance_to(aim))
    if nav.box.has_point(next) and nav.clear(p,next) and motion.dot(aim-p)>0:
        position=Vector3(next.x,clampf(position.y+direction.y*speed*dt,.45,5),next.y)
    else:
        nav.wait_time=0
    animate(dt,clampf(speed/15.0,0,1))
    nav.pose(get_child(0),position,skin,look)
    points.clear()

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
    var shut=maxf(lids,sin(blink*PI))
    var wave=phase*1.9-0.384
    var p=Vector3(-.46,.151+.0056*sin(wave*.6),.048*sin(wave)*(1.0+.32*float(skin.get_shader_parameter("sprint"))))
    if model.scale.x<10 and nav.posed.size()==40:
        var along=(nav.posed[4]-nav.posed[2]).normalized()
        var lateral=along.cross(Vector3.UP).normalized()
        var middle=nav.posed[2].lerp(nav.posed[3],.72)+Vector3.UP*p.y+lateral*p.z*.46
        pass_mat.set_shader_parameter("eye_a",model.to_global(middle+lateral*.141))
        pass_mat.set_shader_parameter("eye_b",model.to_global(middle-lateral*.144))
        pass_mat.set_shader_parameter("pulse",(.1+1.13*smoothstep(.18,1.,arousal))*(1.-.9*shut))
        pass_mat.set_shader_parameter("eye_size",.752)
        return
    pass_mat.set_shader_parameter("eye_a",model.to_global(p+Vector3(0,0,.141)))
    pass_mat.set_shader_parameter("eye_b",model.to_global(p-Vector3(0,0,.144)))
    pass_mat.set_shader_parameter("pulse",(.28+.94*arousal if model.scale.x<10 else .4+arousal)*(1.-.8*shut))
    pass_mat.set_shader_parameter("eye_size",model.scale.x*.094)
