extends SceneTree
# Headless playthrough of «Ты здесь уже был», driven through the same actions as the touch HUD.
# godot --headless --fixed-fps 60 --script res://tests/autoplay.gd -- <return|destroy|truth|truth_cut|oblivion> [calm] [helm]
#  calm : keeps SCP-3000 asleep (tests story flow, navigation and the manipulator only)
#  helm : drives from the console seat (helm mode with the external camera monitor) instead of the outside view
# truth collects the buoy records and notes first (evidence >= 4); truth_cut skips them.
# oblivion drains clarity on purpose and expects the memory-loss ending.
var g
var t=0.0
var log_t=0.0
var ending="return"
var calm=false
var helm=false
var states={}
var last_state=""
var chapters={}
var plan=[]
var hits=0
var arm_seen=false
var retreat=false
func _initialize():
    var args=OS.get_cmdline_user_args()
    if args.size()>0:ending=args[0]
    calm="calm" in args
    helm="helm" in args
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene
    g.beast.hit.connect(func(): hits+=1)
    # Evidence for the full truth: three buoy records and two capsules (station adds one more).
    if ending=="truth":plan=[["buoy",0],["buoy",1],["buoy",2],["note",3],["note",0]]

func say(s):
    print("[%6.1f] %s"%[t,s])

func seek(target:Vector3,dt,direct=false):
    var p=Vector2(g.craft.position.x,g.craft.position.z)
    var goal=Vector2(target.x,target.z)
    var w=goal if direct else g.route.waypoint(p,goal,dt)
    var leg=Vector3(w.x-p.x,0,w.y-p.y)
    g.yaw=rotate_toward(g.yaw,atan2(-leg.x,-leg.z),dt*1.6)
    var facing=cos(atan2(-leg.x,-leg.z)-g.yaw)
    g.stick=Vector2(0,-clampf(leg.length()/6.,.1,.8)*(maxf(0.,facing-.6)/.4))
    g.dive_axis=clampi(roundi((target.y-g.craft.position.y)*.8),-1,1)
    # Close to the creature: creep, the motor is loud.
    if g.nearest_body()<14.:g.stick*=.3

func finish(code):
    if g.perf_n>0:say("game scripts per physics frame (this machine): avg %.2f ms, max %.2f ms over %d frames"%[g.perf_sum/g.perf_n,g.perf_max,g.perf_n])
    say("beast states seen: %s"%str(states.keys()))
    say("chapters: %s  samples=%d evidence=%d strikes=%d clarity=%.2f endings=%s"%[str(chapters.keys()),g.samples,g.evidence(),hits,g.mind.clarity,str(g.endings_seen.keys())])
    quit(code)

# Stand-off point next to a Y-909 deposit: outside the body, on the deposit's side.
func ore_spot(i:int)->Vector3:
    var at:Vector3=g.beast.ore_world(i)
    var best=null
    var reach=INF
    for seg in g.beast.body_points():
        var d=seg[0].distance_to(at)
        if d<reach:
            reach=d
            best=seg[0]
    var out=at-best
    out.y=0
    out=out.normalized() if out.length()>.05 else Vector3.RIGHT
    return at+out*3.4+Vector3(0,.3,0)

func _process(dt):
    t+=dt
    if g==null or not is_instance_valid(g):return false
    if t>2400:
        say("TIMEOUT mode=%s objective=%s pos=%s"%[g.mode,g.objective,g.craft.position])
        finish(2)
        return true
    chapters[g.chapter]=true
    if calm:
        g.beast.stir=0.
        g.beast.wound=0.
        if g.beast.state!="Сон" and g.beast.state!="Пробуждение":g.beast.reset()
    if g.beast.state=="Сон" and g.mode in ["game","helm"] and int(t*2)!=int((t-dt)*2) and g.beast.stir>.05:
        say("    stir=%.2f touch=%.1f lamp=%s v=%.1f gap=%.1f body=%.1f"%[g.beast.stir,g.beast.touch,g.lamp,g.velocity.length(),g.beast.position.distance_to(g.craft.position),g.nearest_body()])
    if g.beast.state!=last_state:
        last_state=g.beast.state
        states[last_state]=true
        if g.mode in ["game","cabin","helm"]:say("  beast -> %s (%s) d=%.1f"%[g.beast.state,g.beast.tactic,g.beast.position.distance_to(g.craft.position)])
    if g.radio_time>0 and g.radio_age<dt*1.5:say("  radio %s: %s"%[g.radio_msg[0],g.radio_msg[1]])
    if ending=="oblivion" and g.mode in ["game","helm"]:g.mind.clarity-=dt*.02
    match g.mode:
        "intro":
            if t>1:
                say("start")
                g.action("start")
        "comic":
            var page=g.comic_pages[g.comic_index]
            if g.comic_time<.05:say("comic: %s"%str(page.get("title",page.get("lines",[""])[0])))
            g.comic_time+=2.
            g.action("next")
        "cabin":
            var e=g.emergency
            if e.busy():return false
            if e.water>.05 and not e.pump:
                say("pump on")
                g.action("pump")
            if e.needs_tool():
                say("repair: state=%s leaks=%d water=%.2f"%[e.state,e.open_leaks(),e.water])
                g.action("service")
            elif g.can_leave_cabin():
                if helm:
                    say("sit at the console")
                    g.action("sit")
                else:
                    say("helm")
                    g.action("helm")
        "memory":
            say("memory record %d"%g.record_index)
            g.action("resume")
        "note":
            say("note %d: %s"%[g.note_index,g.Story.NOTES[g.note_index].title])
            g.action("resume")
        "paper","lastpaper":
            g.action("back")
        "decision":
            say("decision -> %s (evidence %d)"%[ending,g.evidence()])
            g.action("truth" if ending=="truth_cut" else ending)
        "won","lost":
            say("END %s [%s]: %s  hull=%d o2=%.0f"%[g.mode,g.end_title,g.end_text,g.strength,g.oxygen])
            var ok=g.ending==ending
            if ending=="oblivion":ok=ok and g.mode=="lost"
            else:ok=ok and g.mode=="won" and g.samples==3
            say("chapters ok: %s"%str(chapters.size()==6))
            finish(0 if ok else 1)
            return true
        "game","helm":
            if g.emergency.needs_tool():
                g.stick=Vector2.ZERO
                g.auto_helm=false
                if g.mode=="helm":g.action("stand")
                else:g.action("cabin")
                return false
            drive(dt)
    return false

func drive(dt):
    g.scan_touch=false
    g.drill_touch=false
    var goal:Vector3=g.target()
    var d=g.craft.position.distance_to(goal)
    log_t-=dt
    if log_t<=0:
        log_t=15
        if g.objective=="extract" and g.nearest_ore()>=0:say("  ore %d at %s spot %s"%[g.nearest_ore(),g.beast.ore_world(g.nearest_ore()).snapped(Vector3.ONE*.1),ore_spot(g.nearest_ore()).snapped(Vector3.ONE*.1)])
        say("pos=%s obj=%s d=%.1f beast=%s/%s o2=%.0f hull=%d energy=%.0f clarity=%.2f fill=%.2f samples=%d"%[g.craft.position.snapped(Vector3.ONE*.1),g.objective,d,g.beast.state,g.beast.tactic,g.oxygen,g.strength,g.energy,g.mind.clarity,g.fill,g.samples])
    # Evidence trips (truth ending) once the three samples are aboard.
    if g.objective=="return" and not plan.is_empty():
        var step=plan[0]
        if step[0]=="buoy" and g.records.has(step[1]) or step[0]=="note" and g.found.has(step[1]):
            plan.pop_front()
            return
        g.auto_helm=false
        var at:Vector3=g.WAY[step[1]] if step[0]=="buoy" else g.ocean.notes[step[1]].position
        if step[0]=="buoy" and g.craft.position.distance_to(at)<7.:
            g.stick=Vector2.ZERO
            g.action("ping")
        else:
            seek(at,dt)
        return
    match g.objective:
        "station","find","return","choose":
            g.stick=Vector2.ZERO
            g.dive_axis=0
            if not g.lamp and not g.power_out:g.action("lamp")
            if not g.auto_helm:
                if d<5.5 and g.objective=="find":
                    # Hover in the dark next to the head: the eye opens.
                    if g.lamp:g.action("lamp")
                    seek(g.beast.position+Vector3(0,3,0),dt)
                else:
                    g.auto_helm=true
        "scan":
            if g.lamp:g.action("lamp")
            var gap=minf(g.beast.position.distance_to(g.craft.position),g.nearest_body())
            if gap>14.:
                g.auto_helm=false
                seek(g.beast.position+Vector3(0,2,0),dt)
            else:
                g.auto_helm=false
                g.stick=Vector2.ZERO
                g.dive_axis=0
                g.scan_touch=true
        "extract":
            # Hide at the dock while it hunts; come back once it sleeps again.
            if retreat or (g.beast.awake() and g.beast.state in ["Исследование","Взгляд","Атака","Преследование","Окружение"] and g.samples>=1):
                if not retreat:say("retreat to the dock until it sleeps")
                retreat=g.beast.state!="Сон"
                if not retreat:
                    say("it sleeps: back to work")
                    return
                if g.arm.out:g.action("arm")
                if g.craft.position.distance_to(g.DOCK)>5.:
                    g.auto_helm=false
                    seek(g.DOCK,dt)
                else:
                    g.stick=Vector2.ZERO
                return
            g.auto_helm=false
            var i=g.nearest_ore()
            if i<0:return
            var spot=ore_spot(i)
            var near=g.beast.ore_world(i).distance_to(g.craft.position)
            if near>3.8:
                # Cross over the body high above the dorsal crest, then sink beside the deposit.
                var flat=Vector2(spot.x-g.craft.position.x,spot.z-g.craft.position.z).length()
                var cruise=Vector3(spot.x,spot.y if flat<2.5 else maxf(spot.y,2.5),spot.z)
                seek(cruise,dt,flat<8.)
                if flat<2.5:g.stick=Vector2.ZERO
            else:
                g.stick=Vector2.ZERO
                g.dive_axis=0
                var to=g.beast.ore_world(i)-g.craft.position
                g.yaw=rotate_toward(g.yaw,atan2(-to.x,-to.z),dt*1.2)
            if near<6. and not g.arm.out:
                say("manipulator out")
                g.action("arm")
            if g.arm.deployed():arm_seen=true
            if near<4.1 and g.arm.deployed():g.drill_touch=true
