extends SceneTree
# Headless playthrough: godot --headless --script res://tests/autoplay.gd -- [ending] [calm]
var g
var t=0.0
var log_t=0.0
var ending="send"
var calm=false
var done=false
var steps=0
func _initialize():
    var args=OS.get_cmdline_user_args()
    if args.size()>0:ending=args[0]
    calm="calm" in args
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene

func say(s):
    print("[%6.1f] %s"%[t,s])

func _process(dt):
    t+=dt
    steps+=1
    if g==null or not is_instance_valid(g):return false
    if t>900:
        say("TIMEOUT mode=%s stage=%d pos=%s"%[g.mode,g.stage,g.craft.position])
        quit(2)
        return true
    match g.mode:
        "intro":
            if t>1:
                say("start")
                g.action("start")
        "cabin":
            if g.emergency.state!="ok":
                if g.emergency.state in ["fire","crack"]:
                    say("repair "+g.emergency.state)
                    g.action("service")
            else:
                say("helm")
                g.action("helm")
        "memory":
            say("memory %d"%g.stage)
            g.action("resume")
        "paper","lastpaper":
            g.action("back")
        "decision":
            say("decision -> "+ending)
            if ending=="send" and not g.read_paper:g.action("recover")
            else:g.action(ending)
        "won","lost":
            say("END %s: %s  stage=%d hull=%d o2=%.0f"%[g.mode,g.end_text,g.stage,g.strength,g.oxygen])
            quit(0 if g.mode=="won" else 1)
            return true
        "game":
            if calm:g.beast.position=Vector3(30,3,20)
            if g.emergency.state!="ok":
                g.action("cabin")
                return false
            var goal=g.WAY[g.stage]
            var d=g.craft.position.distance_to(goal)
            if g.stage<3 and d<=8:
                g.action("ping")
            else:
                g.auto_helm=true
            log_t-=dt
            if log_t<=0:
                log_t=10
                say("pos=%s v=%.1f goal=%d d=%.1f beast=%s/%s o2=%.0f hull=%d"%[g.craft.position.snapped(Vector3.ONE*.1),g.velocity.length(),g.stage,d,g.beast.state,g.beast.tactic,g.oxygen,g.strength])
    return false
