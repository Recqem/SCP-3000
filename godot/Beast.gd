extends Node3D
var nav=preload("res://Passage.gd").new()
signal hit
signal roar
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
    position = Vector3(20,1,-1)
    nav.seed_path(position)
    target = Vector3(29,1,-24)
    direction = Vector3.RIGHT
    timer = 0.0
    heat = 0.0
    cooldown = 0.0
    strike = false
    jaw = 0.0

func ping(where: Vector3):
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

func animate(dt: float, mode: float):
    drive=lerpf(drive,mode,1-exp(-dt*3.8))
    var alert=1.0 if state in ["Взгляд","Атака"] else (.52 if state=="Поиск" else .12)
    if get_child(0).scale.x>10:alert=.14+.86*smoothstep(-.5,.7,sin(phase*1.3))
    arousal=lerpf(arousal,alert,1-exp(-dt*2.6))
    phase += dt*(.27+drive*1.84)
    skin.set_shader_parameter("alert",arousal)
    skin.set_shader_parameter("bend",bend)
    jaw = move_toward(jaw,1.0 if state=="Атака" else (.38 if state=="Взгляд" else .10+.074*sin(phase*1.5)),dt*(4.5 if strike else 1.85))
    skin.set_shader_parameter("clock",phase)
    skin.set_shader_parameter("gape",jaw)
    skin.set_shader_parameter("sprint",drive)
    var side := (-direction).cross(Vector3.UP).normalized()
    basis = Basis(-direction,side.cross(-direction),side)

func step(dt: float, sub: Vector3, noise: float):
    var distance := position.distance_to(sub)
    timer -= dt
    cooldown -= dt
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
    var safe=sub.distance_to(Vector3(0,0,24))<=13.0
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
        tactic="Отход"
        speed = 8.0
        if timer<=0:
            state="Патруль"
            target=position+Vector3(25,0,-30)
    elif state=="Атака":
        speed = lerpf(5,15,smoothstep(0,.52,2.65-timer))
        tactic="Бросок"
        if timer>0.75 and sensed:
            target=last_contact+estimate*clampf(distance/18.,0.,.57)
        if sight and distance<3.6 and not strike and sub.distance_to(Vector3(0,0,24))>13.0:
            strike=true
            hit.emit()
        if timer<=0 or strike or sub.distance_to(Vector3(0,0,24))<=13.0:
            state="Отход"
            target=position+direction*24+Vector3(direction.z,0,-direction.x)*25
            timer=5
            cooldown=8
            heat=0
    else:
        if sensed:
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
        if state=="Патруль":tactic="Дозор"
        if state=="Патруль" and (position.distance_to(target)<5 or timer < -17):
            target=Vector3(34*sin(phase),sin(phase*0.4)*3,-16+31*cos(phase*0.66))
            timer=0
        if sight and cooldown<=0 and sub.distance_to(Vector3(0,0,24))>13.0 and (distance<5 or (heat>0.45 and distance<17 and sensed)):
            state="Взгляд"
            timer=2.25
            flank=-flank
            strike=false
            target=sub
    var aim=nav.waypoint(p,Vector2(target.x,target.z),dt)
    var want=Vector3(aim.x,clampf(target.y,.45,5),aim.y)-position
    want.y=clampf(want.y,-maxf(0.6,want.length()*0.32),maxf(0.6,want.length()*0.32))
    if want.length()>0.1:
        var old=direction
        var yaw=atan2(direction.z,direction.x)
        var rate=2.25 if state in ["Взгляд","Атака"] else .88
        yaw=rotate_toward(yaw,atan2(want.z,want.x),rate*dt)
        var pitch=move_toward(direction.y,clampf(want.normalized().y,-.4,.4),dt*.6)
        direction=Vector3(cos(yaw)*sqrt(1-pitch*pitch),pitch,sin(yaw)*sqrt(1-pitch*pitch))
        bend=lerpf(bend,clampf(old.cross(direction).y/maxf(.001,dt),-1,1),1-exp(-dt*2))
    if state!="Атака":speed=minf(speed,maxf(.48,p.distance_to(aim)*.54))
    var motion=Vector2(direction.x,direction.z)
    var next=p+motion*minf(speed*dt,p.distance_to(aim))
    if nav.box.has_point(next) and nav.clear(p,next) and motion.dot(aim-p)>0:
        position=Vector3(next.x,clampf(position.y+direction.y*speed*dt,.45,5),next.y)
    else:
        nav.wait_time=0
    
    animate(dt,clampf(speed/15.0,0,1))
    nav.pose(get_child(0),position,skin)

func eyes(pass_mat):
    var model=get_child(0)
    var wave=phase*1.9-0.384
    var p=Vector3(-.46,.151+.0056*sin(wave*.6),.048*sin(wave)*(1.0+.32*float(skin.get_shader_parameter("sprint"))))
    if model.scale.x<10 and nav.spine.size()==40:
        var along=(nav.spine[4]-nav.spine[2]).normalized()
        var lateral=along.cross(Vector3.UP).normalized()
        var middle=nav.spine[2].lerp(nav.spine[3],.72)+Vector3.UP*p.y+lateral*p.z*.46
        pass_mat.set_shader_parameter("eye_a",model.to_global(middle+lateral*.141))
        pass_mat.set_shader_parameter("eye_b",model.to_global(middle-lateral*.144))
        pass_mat.set_shader_parameter("pulse",.1+1.13*smoothstep(.18,1.,arousal))
        pass_mat.set_shader_parameter("eye_size",.752)
        return
    pass_mat.set_shader_parameter("eye_a",model.to_global(p+Vector3(0,0,.141)))
    pass_mat.set_shader_parameter("eye_b",model.to_global(p-Vector3(0,0,.144)))
    pass_mat.set_shader_parameter("pulse",.28+.94*arousal if model.scale.x<10 else .4+arousal)
    pass_mat.set_shader_parameter("eye_size",model.scale.x*.094)
