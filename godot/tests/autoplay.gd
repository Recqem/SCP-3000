extends SceneTree
# Headless playthrough driven through the same actions as the touch HUD.
# godot --headless --fixed-fps 60 --script res://tests/autoplay.gd -- <send|erase|truth> [calm] [quiet]
#  calm  : keeps SCP-3000 far away (tests navigation and story flow only)
#  quiet : collects buoy recordings by silent reception instead of sonar
var g
var t=0.0
var log_t=0.0
var ending="send"
var calm=false
var quiet=false
var states={}
var last_state=""
var notes_plan=[]
var errors=0
var aligned=false
func _initialize():
    var args=OS.get_cmdline_user_args()
    if args.size()>0:ending=args[0]
    calm="calm" in args
    quiet="quiet" in args
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene
    if ending=="truth":notes_plan=[0,3,2,1]

func say(s):
    print("[%6.1f] %s"%[t,s])

func seek(target:Vector3,dt,direct=false):
    var p=Vector2(g.craft.position.x,g.craft.position.z)
    var goal=Vector2(target.x,target.z)
    var w=goal if direct else g.route.waypoint(p,goal,dt)
    var leg=Vector3(w.x-p.x,0,w.y-p.y)
    g.yaw=rotate_toward(g.yaw,atan2(-leg.x,-leg.z),dt*1.6)
    var facing=cos(atan2(-leg.x,-leg.z)-g.yaw)
    g.stick=Vector2(0,-clampf(leg.length()/6.,.12,.8)*(maxf(0.,facing-.6)/.4))
    g.dive_axis=clampi(roundi((target.y-g.craft.position.y)*.8),-1,1)

func finish(code):
    if g.perf_n>0:say("game scripts per physics frame (this machine): avg %.2f ms, max %.2f ms over %d frames"%[g.perf_sum/g.perf_n,g.perf_max,g.perf_n])
    say("beast states seen: %s"%str(states.keys()))
    say("clarity=%.2f found=%s endings=%s"%[g.mind.clarity,str(g.found.keys()),str(g.endings_seen.keys())])
    quit(code)

func _process(dt):
    t+=dt
    if g==null or not is_instance_valid(g):return false
    if t>1500:
        say("TIMEOUT mode=%s stage=%d pos=%s"%[g.mode,g.stage,g.craft.position])
        finish(2)
        return true
    if g.beast.state!=last_state:
        last_state=g.beast.state
        states[last_state]=true
        if g.mode in ["game","cabin"]:say("  beast -> %s (%s) d=%.1f"%[g.beast.state,g.beast.tactic,g.beast.position.distance_to(g.craft.position)])
    if g.radio_time>0 and g.radio_age<dt*1.5:say("  radio %s: %s"%[g.radio_msg[0],g.radio_msg[1]])
    match g.mode:
        "intro":
            if t>1:
                say("start")
                g.action("start")
        "comic":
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
                say("helm")
                g.action("helm")
        "memory":
            say("memory %d"%g.stage)
            g.action("resume")
        "note":
            say("note %d: %s"%[g.note_index,g.Story.NOTES[g.note_index].title])
            g.action("resume")
        "paper","lastpaper":
            g.action("back")
        "decision":
            say("decision -> "+ending)
            if ending=="send" and not g.read_paper:g.action("recover")
            else:g.action(ending)
        "won","lost":
            say("END %s [%s]: %s  stage=%d hull=%d o2=%.0f"%[g.mode,g.end_title,g.end_text,g.stage,g.strength,g.oxygen])
            finish(0 if g.mode=="won" and (g.ending==ending) else 1)
            return true
        "game":
            if calm:g.beast.position=Vector3(30,3,20)
            if g.emergency.needs_tool():
                g.stick=Vector2.ZERO
                g.action("cabin")
                return false
            var goal=g.WAY[g.stage]
            var d=g.craft.position.distance_to(goal)
            if g.stage==3 and not notes_plan.is_empty():
                var i=notes_plan[0]
                if g.found.has(i):
                    notes_plan.pop_front()
                    return false
                g.auto_helm=false
                var at=g.ocean.notes[i].position
                # The grotto opens to the east: line up with the mouth first.
                var mouth=g.ocean.GROTTO+Vector3(13,1,0)
                if i!=2 and Vector2(g.craft.position.x-g.ocean.GROTTO.x,g.craft.position.z-g.ocean.GROTTO.z).length()<11.:
                    seek(mouth+Vector3(3,0,0),dt,true)
                elif i==2 and not g.in_grotto() and not aligned:
                    seek(mouth,dt)
                    if Vector2(g.craft.position.x-mouth.x,g.craft.position.z-mouth.z).length()<2.:aligned=true
                else:
                    seek(at,dt,i==2)
            elif g.stage<3 and d<=7.5:
                g.auto_helm=false
                if quiet:
                    g.stick=Vector2.ZERO
                    if g.lamp:g.action("lamp")
                else:
                    g.action("ping")
            else:
                g.stick=Vector2.ZERO
                g.dive_axis=0
                if not g.lamp:g.action("lamp")
                g.auto_helm=true
            log_t-=dt
            if log_t<=0:
                log_t=15
                say("pos=%s v=%.1f goal=%d d=%.1f beast=%s/%s o2=%.0f hull=%d clarity=%.2f water=%.2f"%[g.craft.position.snapped(Vector3.ONE*.1),g.velocity.length(),g.stage,d,g.beast.state,g.beast.tactic,g.oxygen,g.strength,g.mind.clarity,g.emergency.water])
    return false
