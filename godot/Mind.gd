extends RefCounted
# D-714's clarity. Proximity to SCP-3000, its gaze, darkness and danger erode it;
# light, distance, shelter and recovered memories restore it. Low clarity brings
# quiet hallucinations: phantom eyes in the haze, false sonar echoes, whispers and
# gaps in what the HUD and the logs remember. Nothing jumps at the player.
var clarity=1.0
var ghost_clock=20.0
var ghost=0.0            # 0..1 visibility of the phantom eyes
var ghost_phase=0.0      # 0 idle, 1 fading in, 2 holding, 3 fading out
var ghost_hold=0.0
var ghost_at=Vector3.ZERO
var whisper_clock=25.0
var blip_clock=12.0
var false_echo=Vector3.ZERO
var false_echo_time=0.0
var noted={}
var rng=RandomNumberGenerator.new()

func reset():
    clarity=1.0
    ghost=0
    ghost_phase=0
    ghost_clock=20
    whisper_clock=25
    blip_clock=12
    false_echo_time=0
    noted.clear()

func restore(amount:float):
    clarity=minf(1.,clarity+amount)

func unease()->float:
    return clampf(1.-clarity,0.,1.)

func update(g,dt:float):
    var d=g.beast.position.distance_to(g.craft.position)
    var near=1.-smoothstep(6.,22.,d)
    var aware=g.beast.state not in ["Патруль","Засада","Сон","Возвращение"]
    var loss=near*(.005 if aware else .002)
    if g.beast.state=="Взгляд":loss+=.012
    if g.beast.state=="Наблюдение" and d<22.:loss+=.004
    if not g.lamp:loss+=.0012
    if g.emergency.state!="ok" or g.emergency.open_leaks()>0:loss+=.003
    if g.emergency.water>.3:loss+=.004
    var gain=0.
    if d>22.:gain+=.002
    if d>34.:gain+=.0035
    if g.craft.position.distance_to(g.DOCK)<13.:gain+=.03
    if g.in_grotto():gain+=.012
    clarity=clampf(clarity+(gain-loss)*dt,0.,1.)
    if clarity<.4 and not noted.has("low"):
        noted["low"]=true
        g.think("clarity_low")
        g.radio("self")
    phantoms(g,dt)

func phantoms(g,dt:float):
    var u=unease()
    false_echo_time-=dt
    # Phantom eyes: appear off to the side, deep in the haze, then dissolve.
    if ghost_phase==0:
        if u>.35:ghost_clock-=dt*(.5+u)
        if ghost_clock<=0:
            ghost_clock=rng.randf_range(16,30)
            var view=-g.cam.global_basis.z
            view.y=0
            view=view.normalized() if view.length()>.1 else Vector3.FORWARD
            var side=view.rotated(Vector3.UP,rng.randf_range(.7,1.2)*(1. if rng.randf()<.5 else -1.))
            ghost_at=g.craft.position+side*rng.randf_range(22,30)+Vector3(0,rng.randf_range(-2,3),0)
            ghost_phase=1
            ghost_hold=rng.randf_range(2.5,4.)
    elif ghost_phase==1:
        ghost=minf(1.,ghost+dt/3.2)
        if ghost>=1.:ghost_phase=2
    elif ghost_phase==2:
        ghost_hold-=dt
        var to=(ghost_at-g.cam.global_position).normalized()
        if to.dot(-g.cam.global_basis.z)>.97:
            ghost_hold=minf(ghost_hold,.4)
            if not noted.has("ghost"):
                noted["ghost"]=true
                g.think("ghost_seen")
        if ghost_hold<=0:ghost_phase=3
    else:
        ghost=maxf(0.,ghost-dt/2.4)
        if ghost<=0:ghost_phase=0
    # False contacts on the radar.
    if u>.5:
        blip_clock-=dt
        if blip_clock<=0:
            blip_clock=rng.randf_range(9,18)
            false_echo=g.craft.position+Vector3(rng.randf_range(-20,20),0,rng.randf_range(-20,20))
            false_echo_time=4.
    # Whispers, very soft.
    if u>.55:
        whisper_clock-=dt
        if whisper_clock<=0:
            whisper_clock=rng.randf_range(18,32)
            g.sounds.whisper(g,u)

func apply(pass_mat:ShaderMaterial):
    pass_mat.set_shader_parameter("unease",unease())
    var lateral=Vector3(.6,0,0)
    pass_mat.set_shader_parameter("ghost_a",ghost_at+lateral)
    pass_mat.set_shader_parameter("ghost_b",ghost_at-lateral)
    pass_mat.set_shader_parameter("ghost_pulse",ghost*.8)

# Memory gaps: letters drop out of remembered text as clarity falls. Changes slowly.
func garble(text:String,seed_shift:int=0)->String:
    var u=unease()
    if u<.45:return text
    var amount=(u-.45)*.9
    var slot=int(Time.get_ticks_msec()/2600)
    var out=""
    for i in text.length():
        var ch=text[i]
        var h=hash(str(i+seed_shift*131+slot*7))%1000/1000.
        out+="▒" if ch!=" " and h<amount else ch
    return out
