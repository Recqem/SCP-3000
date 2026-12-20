extends Node3D
const WAY = [Vector3(0,0,-8),Vector3(24,1,-34),Vector3(-16,-1,-43),Vector3(0,0,24)]
const CALLS = ["БУЙ 01","БУЙ 02","БУЙ 03","ПРИЧАЛ"]
const LOGS = [
    "01  /  Ира: «D-714, это твой седьмой спуск. Ты просил меня считать».",
    "02  /  Ира: «После каждого рейса Фонд стирает тебе память. Проверь почерк».",
    "03  /  Твой голос: «Ира, я вспомнил. Пусть весь причал услышит эти записи»."]
var emergency=preload("res://Emergency.gd").new()
var cabin=preload("res://Cabin.gd").new()
var read_paper=false
var ocean=preload("res://Ocean.gd").new()
var beast=preload("res://Beast.gd").new()
var hud=preload("res://Panel.gd").new()
var craft=Node3D.new()
var cam=Camera3D.new()
var torch=SpotLight3D.new()
var diver=preload("res://Diver.gd").new()
var shoal=preload("res://Shoal.gd").new()
var pod
var sound={}
var mode="intro"
var stage=0
var listening=0.
var silent=false
var exposure=1
var remembered=0
var oxygen=240.0
var strength=3
var yaw=0.0
var pitch=0.0
var hydro=preload("res://Current.gd").new()
var velocity=Vector3.ZERO
var lamp=true
var view=0
var elapsed=0.0
var flash=0.0
var sonar=0.0
var invulnerable=0.0
var message=""
var message_time=0.0
var end_text=""
var mute=false
var low=false
var auto_helm=false
var dive_axis=0
var stick=Vector2.ZERO
var echo=Vector3.ZERO
var echo_time=0.0
var last_creak=0.0
var rng=RandomNumberGenerator.new()

func _ready():
    add_child(shoal)
    add_child(ocean)
    ocean.build(WAY)
    add_child(cabin)
    cabin.build(ocean)
    emergency.build(cabin)
    add_child(craft)
    pod=ocean.submarine(craft)
    craft.add_child(cam)
    cam.current=true
    ocean.attach_water(cam)
    cam.near=0.06
    cam.far=115
    cam.fov=69
    craft.add_child(torch)
    torch.spot_angle=38
    torch.spot_range=29
    torch.shadow_bias=.035
    torch.shadow_normal_bias=.51
    torch.shadow_blur=1.4
    torch.light_energy=21
    torch.light_color=Color("defff5")
    torch.shadow_enabled=true
    torch.light_specular=0.5
    torch.spot_attenuation=1.2

    add_child(beast)
    beast.nav.build(ocean)
    beast.hit.connect(damage)
    beast.roar.connect(func(): play("roar"); note("АТАКА  /  Полный ход в сторону!",2.2))
    for key in ["motor","deep","ping","hull","roar","log","crash","radio","rumble","abyss_call","ocean","wake"]:
        var player=AudioStreamPlayer.new()
        player.stream=load("res://sound/"+key+".wav")
        if key in ["motor","deep","ocean","wake"]:
            player.stream.loop_mode=AudioStreamWAV.LOOP_FORWARD
            player.stream.loop_end=int(player.stream.get_length()*player.stream.mix_rate)
        add_child(player)
        sound[key]=player
    sound.radio.volume_db=-10
    sound.crash.volume_db=-10
    sound.hull.volume_db=-9
    sound.roar.volume_db=-15
    sound.ocean.volume_db=-14
    play("ocean")
    sound.abyss_call.volume_db=-9
    sound.rumble.volume_db=-4
    var layer=CanvasLayer.new()
    add_child(layer)
    layer.add_child(hud)
    hud.game=self
    hud.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    add_child(diver)
    ocean.light(self,Vector3(-.6,1.8,192.7),Color("2effbd"),11,4.8)
    for x in [8.2,10.7]:
        ocean.girder(Vector3(x,-12,191),Vector3(x,14,191),.55,ocean.steel)
    ocean.girder(Vector3(6.3,7,190.8),Vector3(12,-1,190.8),.48,ocean.steel)
    craft.position=Vector3(0,0,200)
    lamp=false
    cam.fov=59
    beast.direction=Vector3.LEFT
    beast.get_child(0).scale=Vector3.ONE*26.8
    beast.get_child(0).position.x=21.44
    portrait(0.0)
    update_view()

func portrait(dt):
    diver.drift(elapsed)
    beast.position=Vector3(-9.6+.66*sin(elapsed*.31),-4.2+.24*sin(elapsed*.58),184+.64*sin(elapsed*.37))
    beast.animate(dt,0)
    beast.eyes(ocean.water_pass)
    ocean.update_water(torch,view,low,elapsed)

func play(key):
    if not mute:
        sound[key].play()

func music():
    for k in ["deep","motor","ocean","wake"]:
        if not sound[k].playing:
            play(k)
    sound.ocean.volume_db=-10
    sound.wake.volume_db=-32
    sound.deep.volume_db=-19
    sound.motor.volume_db=-31

func note(s,t=4.0):
    message=s
    message_time=t

func start():
    for player in sound.values():
        player.stream_paused=false
        player.stop()
    diver.visible=false
    beast.get_child(0).scale=Vector3.ONE*8.0
    beast.get_child(0).position.x=6.4
    cam.fov=69
    mode="game"
    stage=0
    listening=0
    remembered=0
    oxygen=240.0
    strength=3
    craft.position=WAY[3]
    yaw=0
    pitch=0
    hydro.reset()
    velocity=Vector3.ZERO
    view=0
    lamp=true
    auto_helm=false
    sonar=0
    flash=0
    elapsed=0
    last_creak=0
    invulnerable=0
    echo_time=0
    hud.release_all()
    beast.reset()
    beast.animate(0,0)
    beast.nav.pose(beast.get_child(0),beast.position,beast.skin)
    shoal.panic=0
    shoal.flight.fill(Vector3.ZERO)
    music()
    update_view()
    read_paper=false
    emergency.reset()
    cabin.reset_walk()
    inside(true)
    note("У буя нажми «Сонар» или выключи свет и замри на 4 секунды.",7)

func update_view():
    craft.rotation.y=yaw
    pod.visible=view==2
    cam.position=Vector3(0,2.5,7.2) if view==2 else Vector3.ZERO
    cam.rotation=Vector3(-0.25 if view==2 else pitch,PI if view==1 else 0.0,0)
    if mode=="game":
        cam.rotation.z=hydro.roll*.62+.006*sin(elapsed*1.2)
        pod.rotation.z=hydro.roll
        pod.rotation.x=velocity.y*.039
    torch.rotation.x=pitch
    torch.position.z=-2.6 if view==2 else -0.2
    torch.visible=lamp
    ocean.update_water(torch,view,low,elapsed)
    beast.eyes(ocean.water_pass)
    ocean.debris.position=craft.position
    ocean.bubble.position=craft.to_global(Vector3(0,-0.4,2.5))
    ocean.bubble.emitting=velocity.length()>0.4

func damage():
    if invulnerable>0 or mode!="game":
        return
    strength-=1
    flash=1
    invulnerable=4
    play("crash")
    if strength<=0:
        finish(false,"Корпус не выдержал. Выключай свет и сбрасывай ход при сближении.")
    else:
        emergency.ignite()
        note("ПОЖАР  /  Открой рубку и потуши огонь на пульте.",6)

func finish(won,why):
    mode="won" if won else "lost"
    end_text=why
    sound.motor.stop()
    sound.wake.stop()
    hud.release_all()
    if won:
        play("log")

func ping():
    if mode!="game" or sonar>0:
        return
    sonar=4
    play("ping")
    echo=beast.position
    echo_time=5
    shoal.panic=1.6
    beast.ping(craft.position)
    if stage<3 and craft.position.distance_to(WAY[stage])<=8:
        collect(false)
    else:
        note("ЭХО  /  Левиафан в %d м   ·   %s в %d м" % [roundi(echo.distance_to(craft.position)),CALLS[stage],roundi(WAY[stage].distance_to(craft.position))],3)

func collect(quiet):
    silent=quiet
    stage+=1
    listening=0
    if quiet:remembered+=1
    if stage==1:play("radio")
    oxygen=minf(240,oxygen+15)
    mode="memory"
    hud.release_all()
    auto_helm=false
    sound.motor.stream_paused=true
    sound.wake.stream_paused=true
    sound.ocean.volume_db=-16
    play("log")

func inside(on):
    hud.release_all()
    cabin.pace=Vector2.ZERO
    mode="cabin" if on else "game"
    cabin.visible=on
    if not on:cabin.boots.stop()
    cam.visible=not on
    if on:
        if emergency.state!="ok":emergency.aim()
        cabin.camera.make_current()
        cabin.refresh(self,0)
    else:
        cam.make_current()
    sound.motor.stream_paused=on or mute
    sound.ocean.volume_db=-16 if on else -10
    sound.wake.stream_paused=on or mute

func action(key):
    if key=="home":
        hud.release_all()
        emergency.reset()
        for s in sound.values():s.stop()
        get_tree().change_scene_to_file("res://Dive.tscn")
        return
    if key=="exposure":
        exposure=(exposure+1)%3
        ocean.water_pass.set_shader_parameter("exposure_gain",[.81,1.,1.26][exposure])
        return
    if mode=="memory":
        if key in ["resume","pause"]:
            mode="game"
            sound.motor.stream_paused=mute
            sound.wake.stream_paused=mute
            note("Возвращайся к причалу. Выбери канал передачи." if stage==3 else "Следующая цель   /   "+CALLS[stage],4)
        return
    if mode=="paper":
        if key in ["back","pause","paper"]:mode="cabin"
        return
    if mode=="cabin":
        if key=="service":
            hud.release_all()
            if emergency.state=="ok":
                emergency.ignite(true)
                emergency.aim()
            else:emergency.use_tool(self)
            return
        if emergency.state in ["spray","weld"]:return
        if key=="torch":
            cabin.lantern.visible=not cabin.lantern.visible
        elif key=="frame":
            cabin.switch_frame(cabin.film_index+1)
        elif key=="paper":
            hud.release_all()
            cabin.pace=Vector2.ZERO
            read_paper=true
            mode="paper"
        elif key in ["helm","pause","cabin"] and emergency.state=="ok":inside(false)
        return
    if mode=="decision":
        if key=="send" and read_paper:
            finish(true,"Ира открывает шлюз. Весь причал слышит твой голос. На этот раз ты помнишь своё имя.")
        elif key=="erase":
            finish(true,"Фонд принял архив. Ты открываешь глаза в БТ-07. На пульте листок с семью чёрточками.")
        elif key=="recover":
            read_paper=true
            mode="lastpaper"
        return
    if mode=="lastpaper":
        if key in ["back","pause","paper"]:mode="decision"
        return
    if key=="cabin" and mode=="game":
        inside(true)
        return
    if key=="quality":
        low=not low
        torch.shadow_enabled=not low
        ocean.find_child("Daylight",true,false).shadow_enabled=not low
        ocean.debris.amount=255 if low else 710
        ocean.bubble.amount=22 if low else 64
        get_viewport().scaling_3d_scale=0.72 if low else 1.0
        return
    if key=="viewer":
        get_tree().change_scene_to_file("res://Viewer.tscn")
        return
    if key=="sound":
        mute=not mute
        for player in sound.values():
            player.stream_paused=mute
        if not mute and mode=="intro" and not sound.ocean.playing:play("ocean")
        if mode=="pause":
            for player in sound.values():player.stream_paused=true
        return
    if key=="start":
        start()
        return
    if key=="pause" and mode in ["game","pause"]:
        mode="game" if mode=="pause" else "pause"
        hud.release_all()
        for player in sound.values():
            player.stream_paused=mute or mode=="pause"
        if mode=="game" and not mute:music()
        return
    if mode!="game":return
    match key:
        "ping": ping()
        "lamp": lamp=not lamp
        "cam":
            view=(view+1)%3
            pitch=0
        "guide": auto_helm=not auto_helm
    update_view()

func _notification(what):
    if what==NOTIFICATION_WM_CLOSE_REQUEST:
        for player in sound.values():player.stop()
    if what==NOTIFICATION_APPLICATION_PAUSED and mode=="cabin":hud.release_all()
    if what==NOTIFICATION_APPLICATION_PAUSED and mode=="game":
        action("pause")

func _physics_process(dt):
    hud.queue_redraw()
    if mode=="cabin":
        if emergency.state not in ["spray","weld"]:cabin.refresh(self,dt)
        emergency.update(self,dt)
    if mode=="intro":
        ocean.lamps[0].light_energy=3.0+2.0*sin(elapsed*3.0)
        elapsed+=dt
        portrait(dt)
        return
    if mode!="game":return
    simulate(dt)

func simulate(dt:float):
    elapsed+=dt
    oxygen-=dt*(1.0+0.16*(3-strength)+(1. if emergency.state=="fire" else 0.))
    if oxygen<=0:
        oxygen=0
        finish(false,"Кислород закончился. За каждую запись даётся ещё 15 секунд.")
        return
    invulnerable-=dt
    message_time-=dt
    sonar=maxf(0,sonar-dt)
    echo_time-=dt
    flash=maxf(0,flash-dt*1.4)
    if elapsed-last_creak>21:
        last_creak=elapsed
        play("hull")
    var input=stick+Vector2(float(Input.is_key_pressed(KEY_D))-float(Input.is_key_pressed(KEY_A)),float(Input.is_key_pressed(KEY_S))-float(Input.is_key_pressed(KEY_W)))
    var depth=dive_axis+int(Input.is_key_pressed(KEY_E))-int(Input.is_key_pressed(KEY_Q))
    if input.length()>0.1:
        auto_helm=false
    var to:Vector3=WAY[stage]-craft.position
    var up=float(depth)
    if auto_helm:
        var bearing=atan2(-to.x,-to.z)
        yaw=rotate_toward(yaw,bearing,dt*1.65)
        input.y=-clampf((to.length()-4.0)/6.0,0,0.78)*maxf(0,cos(bearing-yaw))
        up=clampf(to.y,-1,1)
        if to.length()<5.8:
            auto_helm=false
    craft.rotation.y=yaw
    var aim=(craft.basis*Vector3(input.x,0,input.y)).limit_length()*6.8
    aim.y=up*2.4
    hydro.move(self,dt,aim)
    ocean.kelp.set_shader_parameter("clock",elapsed)
    ocean.kelp.set_shader_parameter("vessel",craft.position)
    var power=velocity.length()/7.0
    sound.motor.volume_db=-35+power*20
    sound.ocean.volume_db=-10+.25*craft.position.y
    sound.wake.volume_db=-35+power*23
    sound.motor.pitch_scale=0.74+power*0.61
    for i in 3:
        ocean.lamps[i].light_energy=0.35 if i<stage else 3+sin(elapsed*4+i)*2
    shoal.swim(elapsed,dt,craft.position,beast.position,low)
    var nearest=null
    var reach=19.
    for i in ocean.lamps_work.size():
        var light=ocean.lamps_work[i]
        light.visible=light.position.distance_to(craft.position)<(21 if low else 36)
        var range_to=light.position.distance_to(craft.position)
        if range_to<reach:
            nearest=light
            reach=range_to
        light.light_energy=25+2*sin(elapsed*3+i)-15*pow(maxf(0,sin(elapsed*1.72+i)),64)
    for work in ocean.lamps_work:
        work.shadow_enabled=not low and work==nearest
    ocean.water_pass.set_shader_parameter("shaft",nearest!=null and not low)
    if nearest!=null:
        ocean.water_pass.set_shader_parameter("lamp_origin",nearest.global_position)
        ocean.water_pass.set_shader_parameter("lamp_axis",-nearest.global_basis.z)
    var before=beast.state
    beast.momentum=velocity
    beast.beam=-torch.global_basis.z if lamp else Vector3.ZERO
    beast.bump=hydro.splash
    beast.step(dt,craft.position,power*.8)
    update_view()
    if before!="Взгляд" and beast.state=="Взгляд":play("abyss_call")
    if before!="Отход" and beast.state=="Отход":play("rumble")
    if flash>0:
        cam.position+=Vector3(rng.randf_range(-0.13,0.13),rng.randf_range(-0.08,0.08),0)*flash
    if mode!="game":return
    if stage<3 and craft.position.distance_to(WAY[stage])<=8 and not lamp and velocity.length()<.65:
        listening+=dt
        if listening>=4:
            collect(true)
            return
    else:listening=0
    if stage==3 and mode=="game" and craft.position.distance_to(WAY[3])<6:
        if emergency.state!="ok":
            if message_time<=0:note("Шлюз заблокирован. Открой рубку и заверши ремонт.",4)
            return
        mode="decision"
        hud.release_all()
        sound.motor.stop()
        sound.wake.stop()
