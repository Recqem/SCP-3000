extends Node3D
var camera=Camera3D.new()
var o
var bulb
var paper
var display
var needles=[]
var clock=0.0
var steel=Color("36515a")
var black=Color("171412")
var red=Color("8a2616")
var brass=Color("a47139")
var cream=Color("edd399")

func box(x,y,z,w,h,d,c,glow=false):
    return o.box(self,Vector3(x,y,z),Vector3(w,h,d),c,glow)

func disc(x,y,z,r,h,c):
    var m=o.tube(self,Vector3(x,y,z),r,h,c)
    m.rotation.x=PI*.5
    return m

func sign_text(msg,x,y,z,size,color):
    var l=Label3D.new()
    l.text=msg
    l.font_size=48
    l.pixel_size=size/48.
    l.outline_size=0
    l.modulate=color
    add_child(l)
    l.position=Vector3(x,y,z)
    return l

func build(world):
    o=world
    o.outdoor=false
    position=Vector3(0,300,0)
    add_child(camera)
    camera.fov=70
    camera.far=9
    camera.near=.03
    box(0,0,-2.45,4.9,3,.15,steel)
    for s in [-1,1]:
        box(0,s*1.35,1.24,4.6,.13,7.8,steel)
        box(s*2.14,0,1.24,.14,3,7.8,steel)
        for i in 4:
            disc(s*1.91,.75-i*.46,-1.12,.088,2.52,steel if i%2 else brass)
        for i in 3:
            var z=-2.18+i*.8
            box(s*1.78,0,z,.12,2.7,.13,black)
            box(s*1.46,.97,z,.16,1.03,.15,steel).rotation.z=s*.79
            for y in [-.79,0,.76]:
                disc(s*1.78,y,z+.075,.04,.04,brass)
    for y in [-.9,.97]:
        box(0,y,-2.31,4.2,.086,.12,black)
    box(0,1.035,-1.68,1.16,.13,.28,black)
    box(0,.959,-1.68,.98,.04,.18,Color("ffb963"),true)
    for j in 9:
        box(-.48+.12*j,.95,-1.68,.018,.077,.24,black)
    bulb=o.light(self,Vector3(-.27,.72,-1.27),Color("ffad70"),3.7,3.6)
    o.light(self,Vector3(1,.03,-1.38),Color("5bbaba"),1.68,1.45)
    # Sealed inspection hatch and hand wheel
    for ring in [[.62,-2.27,black],[.565,-2.20,brass],[.51,-2.14,steel],[.37,-2.07,black],[.34,-2.01,steel]]:
        disc(-.48,.16,ring[1],ring[0],.09,ring[2])
    for i in 12:
        var a=TAU*i/12.
        disc(-.48+.535*cos(a),.16+.535*sin(a),-2.135,.027,.05,black)
    var wheel=TorusMesh.new()
    wheel.inner_radius=.206
    wheel.outer_radius=.244
    o.mesh(self,wheel,Vector3(-.48,.16,-1.87),o.material(red)).rotation.x=PI/2
    for i in 3:
        box(-.48,.16,-1.87,.445,.032,.034,red).rotation.z=i*PI/3
    disc(-.48,.16,-1.865,.065,.15,brass)
    sign_text("БТ–07   /   D-714",-.48,.865,-2.25,.091,cream)
    # Monitor and dial bank
    box(.89,.18,-2.15,1.26,1.07,.36,black)
    box(.89,.18,-1.94,1.15,.96,.07,steel)
    var screen=QuadMesh.new()
    screen.size=Vector2(1.02,.8)
    display=ShaderMaterial.new()
    display.shader=preload("res://Scope.gdshader")
    o.mesh(self,screen,Vector3(.89,.18,-1.89),display)
    sign_text("ГИДРОФОН   03",.89,.795,-2.16,.073,cream)
    for i in 3:
        var y=.57-i*.395
        disc(-1.415,y,-2.18,.184,.32,black)
        disc(-1.415,y,-2,.154,.036,cream)
        for j in 9:
            var a=-.5+j*.512
            box(-1.415+.124*cos(a),y+.124*sin(a),-1.975,.031,.008,.008,black).rotation.z=a
        var ptr=Node3D.new()
        add_child(ptr)
        ptr.position=Vector3(-1.415,y,-1.962)
        o.box(ptr,Vector3(.055,0,0),Vector3(.122,.014,.012),red)
        needles.append(ptr)
        sign_text(["O₂","м","м/с"][i],-1.415,y-.071,-1.958,.055,black)
    box(0,-.88,-1.72,3.24,.84,.89,steel)
    box(0,-.576,-1.26,2.61,.43,.12,black)
    for i in 8:
        box(.22+i*.112,-.504,-1.18,.065,.049,.042,Color("83cc92") if i<5 else Color("e56935"),true)
        box(.22+i*.112,-.607,-1.17,.044,.081,.067,steel).rotation.x=.4
    paper=box(-.54,-.513,-1.146,.48,.335,.014,cream)
    paper.material_override=o.material(cream).duplicate()
    paper.material_override.emission_enabled=true
    paper.material_override.emission=Color("755733")
    sign_text("D-714",-.54,-.429,-1.129,.058,black)
    for i in 5:
        box(-.55,-.49-i*.031,-1.133,.335-.035*(i%3),.008,.007,black)
    box(-.54,-.344,-1.126,.17,.05,.017,brass)
    aft()
    controls()
    extras()
    o.outdoor=false
    reset_walk()
    visible=false

func refresh(g,dt):
    clock+=dt
    if seated:
        focus=null
        camera.position=SEAT+Vector3(0,.006*sin(clock*1.7),0)+Vector3(g.hydro.roll*.05,0,0)
        camera.rotation=Vector3(-.06+g.hydro.trim*.3,-.33,g.hydro.roll*.35)
    else:
        walk(g,dt)
        sense()
    lamp_lever.rotation.x=-.55 if g.lamp else .55
    pump_wheel.rotation.z+=dt*(4. if g.emergency.pump else 0.)
    sonar_cap.material_override=o.material(Color("ff4a2a") if g.sonar<=0 else Color("5a1a10"),g.sonar<=0)
    radio_lamp.visible=g.radio_time>0 and int(clock*4)%2==0
    var damage=(3-g.strength)/2.0
    bulb.light_color=Color("ffad70").lerp(Color("ff3614"),damage)
    bulb.light_energy=2.45+.08*sin(clock*5)+damage*.95*sin(clock*4)
    needles[0].rotation.z=3.55-3.95*g.oxygen/g.OXYGEN_MAX
    gauges[0].rotation.z=3.55-3.95*g.energy/100.
    gauges[1].rotation.z=3.55-3.95*clampf((g.pressure-80.)/20.,0.,1.)-.06*sin(clock*9.)*g.stress
    arm_lever.rotation.x=-.6 if g.arm.out else .6
    for i in 3:
        var level=1. if i<g.samples else (g.fill if i==g.samples and g.drill_index>=0 else 0.)
        canisters[i].scale.y=maxf(.02,level)
        canisters[i].position.y=-.16+.16*maxf(.02,level)
        canister_glow[i].light_energy=.55*level*(1.+.15*sin(clock*3.+i))
    needles[1].rotation.z=1.45+g.craft.position.y*.19
    needles[2].rotation.z=3.55-g.velocity.length()*.54
    var e=g.craft.to_local(g.echo)
    display.set_shader_parameter("echo",Vector2(e.x,e.z)/40 if g.echo_time>0 else Vector2(3,3))
    display.set_shader_parameter("damage",damage)

const FILM=[preload("res://maps/log_a.webp"),preload("res://maps/log_b.webp"),preload("res://maps/log_c.webp")]
var film_index=0
var archive=ShaderMaterial.new()
var lantern=SpotLight3D.new()
var boots=AudioStreamPlayer.new()
var pace=Vector2.ZERO
var stride=0.
var heading=0.
var tilt=0.
var work_light
var blocks=[
    Rect2(-2.,-2.5,4.,1.73),
    Rect2(-2.,.74,1.09,1.84),
    Rect2(.96,1.33,1.03,1.98),
    Rect2(-2.,3.65,1.22,1.6),
    Rect2(.86,3.86,1.14,1.44)
]

func aft():
    add_child(boots)
    boots.stream=preload("res://sound/step.wav")
    boots.volume_db=-9
    var blue=Color("233c40")
    var trim=Color("68736e")
    var amber=Color("e69439")
    var ice=Color("47aaa4")
    box(0,0,5.03,4.45,2.8,.14,steel)
    for s in [-1,1]:
        for j in 3:
            var z=.49+j*1.78
            box(1.88*s,0,z,.18,2.58,.13,blue)
            box(1.59*s,1.,z,.14,.89,.13,trim).rotation.z=s*.775
            box(0,1.23,z,3.0,.10,.14,black)
        disc(1.96*s,.74,2.53,.059,4.81,brass)
        disc(1.96*s,.55,2.53,.071,4.81,blue)
        box(s*.66,-1.269,1.82,.042,.022,6.05,amber)
        for i in 6:
            box(s*.66,-1.25,-.84+i*1.08,.047,.024,.34,ice,true)
        box(s*1.53,-.33,4.5,.62,1.88,.79,blue)
        for j in 5:
            box(s*1.53,.39-j*.083,4.09,.45,.043,.025,black)
        box(s*1.52,-.42,4.075,.34,.046,.04,brass)
    for i in 19:
        box(0,-1.247,-1.+i*.32,1.21,.053,.295,blue if i%2 else black)
    # Latches and safety rails
    for side in [-1,1]:
        disc(1.735*side,-.16,2.35,.033,3.82,brass)
        for z in [.53,2.32,4.14]:
            box(side*1.86,-.16,z,.27,.063,.062,trim)
    for i in 5:
        box(-1.266,-.62-.08*i,1.66,.043,.036,.97,black)
    for s in [-1,1]:
        var plate=box(1.51*s,.84,4.52,.7,.24,.03,black)
        sign_text("O₂   /   02" if s==1 else "БТ   /   07",1.51*s,.84,4.487,.088,cream).rotation.y=PI
    # Port battery cabinet and starboard pressure tanks
    box(-1.68,-.34,1.66,.76,1.88,1.24,steel)
    for i in 3:
        box(-1.28,.07,1.23+i*.42,.062,.76,.365,blue)
        box(-1.238,.22,1.23+i*.42,.023,.061,.21,ice if i<2 else amber,true)
        box(-1.225,-.09,1.23+i*.42,.06,.195,.056,black)
    for i in 3:
        var z=1.86+i*.53
        o.tube(self,Vector3(1.57,-.43,z),.216,1.58,trim)
        for h in [-.97,.23]:
            o.tube(self,Vector3(1.57,h,z),.227,.1,blue)
        o.tube(self,Vector3(1.57,.428,z),.074,.15,brass)
        o.tube(self,Vector3(1.57,.51,z),.128,.048,red)
    box(0,1.12,2.41,1.57,.14,.36,blue)
    box(0,1.036,2.41,1.4,.045,.21,ice,true)
    work_light=o.light(self,Vector3(.03,.82,2.41),Color("82ded6"),4.55,3.4)
    box(0,.07,4.77,2.32,1.56,.32,black)
    box(0,.07,4.59,2.19,1.32,.07,trim)
    var plane=QuadMesh.new()
    plane.size=Vector2(2.08,1.17)
    archive.shader=preload("res://Archive.gdshader")
    switch_frame(0)
    o.mesh(self,plane,Vector3(0,.07,4.54),archive).rotation.y=PI
    sign_text("АРХИВ   /   3000",0,.93,4.62,.105,cream).rotation.y=PI
    o.light(self,Vector3(0,.13,4.26),Color("36d7b3"),1.94,1.65)
    camera.add_child(lantern)
    lantern.light_color=Color("ffe8c1")
    lantern.light_energy=2.28
    lantern.spot_range=5.6
    lantern.spot_angle=33
    lantern.spot_attenuation=1.8
    lantern.visible=false

func switch_frame(n):
    film_index=n%FILM.size()
    archive.set_shader_parameter("capture_map",FILM[film_index])

func reset_walk():
    clock=0
    seated=false
    camera.position=Vector3(0,.16,.55)
    heading=0
    tilt=-.13
    pace=Vector2.ZERO
    stride=0
    lantern.visible=false
    switch_frame(0)
    camera.rotation=Vector3(tilt,heading,0)

func look_around(delta):
    heading=wrapf(heading-delta.x*.005,-PI,PI)
    tilt=clampf(tilt-delta.y*.0046,-1.27,1.25)

func allowed(p):
    if absf(p.x)>1.38 or p.y<-.74 or p.y>4.08:return false
    for b in blocks:
        if b.has_point(p):return false
    return true

func walk(g,dt):
    var axes=g.stick+Vector2(float(Input.is_key_pressed(KEY_D))-float(Input.is_key_pressed(KEY_A)),float(Input.is_key_pressed(KEY_S))-float(Input.is_key_pressed(KEY_W)))
    var desired=axes.limit_length().rotated(-heading)*1.84*(1.-.5*g.emergency.water)
    pace=pace.move_toward(desired,dt*9.)
    var flat=Vector2(camera.position.x,camera.position.z)
    var start=flat
    var steps=maxi(1,ceili(dt*20))
    for i in steps:
        var delta=pace*dt/steps
        if allowed(flat+Vector2(delta.x,0)):flat.x+=delta.x
        else:pace.x=0
        if allowed(flat+Vector2(0,delta.y)):flat.y+=delta.y
        else:pace.y=0
    var cycle=int(stride/PI)
    stride+=start.distance_to(flat)*5.3
    if int(stride/PI)!=cycle and not g.mute:
        boots.pitch_scale=.93 if cycle%2 else 1.04
        boots.play()
    var amount=pace.length()*.5
    camera.position=Vector3(flat.x,.16+.022*sin(stride)*amount+.006*sin(clock*1.8),flat.y)
    camera.rotation=Vector3(tilt,heading,.008*cos(stride*.5)*amount)
    bulb.shadow_enabled=not g.low
    lantern.shadow_enabled=not g.low and lantern.visible
    work_light.light_energy=3.1+.12*sin(clock*3.1)

func facing_screen():
    return camera.position.z>1.7 and -camera.basis.z.z>.51


# ---------------------------------------------------------------- interactive devices
var devices=[]          # [key, label, position]
var focus=null
var lamp_lever
var pump_wheel
var sonar_cap
var radio_lamp

func device(key,label,at):
    devices.append([key,label,at])

func controls():
    # Searchlight switch
    box(-.18,-.47,-1.175,.16,.2,.05,black)
    sign_text("ПРОЖЕКТОР",-.18,-.33,-1.15,.03,cream)
    lamp_lever=Node3D.new()
    add_child(lamp_lever)
    lamp_lever.position=Vector3(-.18,-.47,-1.15)
    o.box(lamp_lever,Vector3(0,.06,0),Vector3(.025,.12,.025),brass)
    o.box(lamp_lever,Vector3(0,.12,0),Vector3(.05,.04,.05),red)
    device("lamp","Прожектор",Vector3(-.18,-.45,-1.15))
    # Sonar push button
    box(.06,-.47,-1.175,.15,.15,.05,black)
    sonar_cap=o.tube(self,Vector3(.06,-.47,-1.13),.045,.05,Color("ff4a2a"),true)
    sonar_cap.rotation.x=PI*.5
    sign_text("СОНАР",.06,-.36,-1.15,.03,cream)
    device("ping","Сонар",Vector3(.06,-.47,-1.13))
    # Radio handset
    box(-1.02,-.46,-1.2,.26,.2,.12,black)
    box(-1.02,-.38,-1.13,.22,.05,.06,Color("2b2622"))
    radio_lamp=box(-.94,-.42,-1.135,.025,.025,.01,Color("7dffb0"),true)
    sign_text("РАЦИЯ",-1.02,-.31,-1.14,.032,cream)
    device("radio","Рация",Vector3(-1.02,-.42,-1.13))
    # Helm
    device("helm","Сесть за пульт",Vector3(0,-.6,-1.25))
    # Hatch wheel
    device("hatch","Люк",Vector3(-.48,.16,-1.87))
    # Bilge pump wheel on the starboard aft locker
    box(1.42,-.25,4.06,.34,.34,.05,black)
    pump_wheel=Node3D.new()
    add_child(pump_wheel)
    pump_wheel.position=Vector3(1.42,-.25,4.02)
    var ring=TorusMesh.new()
    ring.inner_radius=.1
    ring.outer_radius=.125
    o.mesh(pump_wheel,ring,Vector3.ZERO,o.material(red)).rotation.x=PI/2
    for i in 2:o.box(pump_wheel,Vector3.ZERO,Vector3(.22,.02,.02),red).rotation.z=i*PI/2
    var plate=sign_text("ПОМПА",1.42,-.02,4.03,.035,cream)
    plate.rotation.y=PI
    device("pump","Помпа",Vector3(1.42,-.25,4.02))

# The device the pilot is looking at, if any is within reach.
func sense():
    focus=null
    var view=-camera.basis.z
    var best=.9
    for d in devices:
        var to=d[2]-camera.position
        if to.length()>1.85:continue
        var facing=view.dot(to.normalized())
        if facing>best:
            best=facing
            focus=d


# ---------------------------------------------------------------- console, monitor, tanks
const SEAT=Vector3(.42,-.04,-.62)
var seated=false
var gauges=[]
var arm_lever
var canisters=[]
var canister_glow=[]
var feed_tex

func attach_feed(tex):
    feed_tex=tex
    display.set_shader_parameter("feed",tex)

func live_feed(on:bool):
    display.set_shader_parameter("live",on)

func sit():
    seated=true
    pace=Vector2.ZERO
    lantern.visible=false

func stand():
    if seated:
        seated=false
        camera.position=Vector3(0,.16,-.45)
        heading=0
        tilt=-.13
        camera.rotation=Vector3(tilt,heading,0)

func set_samples(n:int):
    for i in canisters.size():
        canisters[i].scale.y=1. if i<n else .02

func extras():
    # Energy and pressure dials beside the monitor.
    for i in 2:
        var y=.5-i*.44
        disc(1.79,y,-2.18,.16,.3,black)
        disc(1.79,y,-2.01,.135,.03,cream)
        for j in 9:
            var a=-.5+j*.512
            box(1.79+.11*cos(a),y+.11*sin(a),-1.99,.028,.007,.007,black).rotation.z=a
        var ptr=Node3D.new()
        add_child(ptr)
        ptr.position=Vector3(1.79,y,-1.985)
        o.box(ptr,Vector3(.05,0,0),Vector3(.11,.013,.011),red)
        gauges.append(ptr)
        sign_text(["ЭНЕРГИЯ","ДАВЛ."][i],1.79,y-.065,-1.98,.042,black)
    # Manipulator lever on the console.
    box(1.24,-.47,-1.175,.16,.2,.05,black)
    sign_text("МАНИПУЛЯТОР",1.24,-.33,-1.15,.028,cream)
    arm_lever=Node3D.new()
    add_child(arm_lever)
    arm_lever.position=Vector3(1.24,-.47,-1.15)
    o.box(arm_lever,Vector3(0,.06,0),Vector3(.025,.12,.025),brass)
    o.box(arm_lever,Vector3(0,.12,0),Vector3(.05,.04,.05),Color("c9962e"))
    device("arm","Манипулятор",Vector3(1.24,-.45,-1.15))
    # Three Y-909 sample tanks on top of the battery cabinet.
    var glass=StandardMaterial3D.new()
    glass.albedo_color=Color(.55,.8,.85,.22)
    glass.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
    glass.roughness=.05
    glass.metallic_specular=.9
    var amber=StandardMaterial3D.new()
    amber.albedo_color=Color("ffb347")
    amber.emission_enabled=true
    amber.emission=Color("ff9a2e")
    amber.emission_energy_multiplier=1.6
    for i in 3:
        var holder=Node3D.new()
        add_child(holder)
        holder.position=Vector3(-1.68,.79,1.3+i*.36)
        o.tube(holder,Vector3(0,-.18,0),.13,.05,steel)
        o.tube(holder,Vector3(0,.19,0),.13,.05,steel)
        var shell=CylinderMesh.new()
        shell.top_radius=.11
        shell.bottom_radius=.11
        shell.height=.34
        shell.radial_segments=14
        o.mesh(holder,shell,Vector3.ZERO,glass)
        var core=CylinderMesh.new()
        core.top_radius=.09
        core.bottom_radius=.09
        core.height=.32
        core.radial_segments=10
        var fillm=o.mesh(holder,core,Vector3(0,-.16,0),amber)
        fillm.scale.y=.02
        canisters.append(fillm)
        var l=o.light(holder,Vector3(.25,0,0),Color("ffad55"),1.3,0.)
        canister_glow.append(l)
    sign_text("Y-909   /   3 × 12 л",-1.29,1.08,1.66,.05,cream).rotation.y=-PI/2
