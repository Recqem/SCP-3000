extends SceneTree
# Renders reference screenshots of key situations (run under a real renderer, e.g. xvfb-run).
# godot --rendering-driver opengl3 --script res://tests/shots.gd -- <out_dir> [quality]
var g
var out="user://shots"
var frame=0
var shot=0
var plan=[]
var wait=0
func _initialize():
    var args=OS.get_cmdline_user_args()
    if args.size()>0:out=args[0]
    DirAccess.make_dir_recursive_absolute(out)
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene
    var q=int(args[1]) if args.size()>1 else 2
    plan=[
        ["intro",func():pass],
        ["prologue_art1",func():g.start();g.settings.quality=q;g.settings.apply(g);g.comic_time=3.],
        ["prologue_art2",func():g.comic_index=1;g.comic_time=3.],
        ["cabin",func():g.mode="cabin";g.comic_index=99],
        ["helm_seat",func():g.launched=true;g.sit()],
        ["helm_monitor_arm",func():g.monitor_view=1;g.arm.out=true],
        ["game_dock",func():g.set_view_mode("game");g.mode="game";g.arm.out=false;g.yaw=PI],
        ["station_old",func():g.craft.position=Vector3(24,1.5,-30);g.yaw=atan2(-(34-24),-(-44+30));g.pitch=-.1],
        ["eye_art",func():g.play_comic(g.Story.EYE_PAGES,"game");g.comic_time=4.],
        ["scan_hud",func():g.mode="game";g.objective="scan";g.eye_seen=true;g.chapter=3;g.craft.position=g.beast.position+Vector3(10,4,6);var to=g.beast.position-g.craft.position;g.yaw=atan2(-to.x,-to.z);g.pitch=-.3;g.scan_touch=true;g.lamp=false],
        ["extract_hud",func():g.scan_touch=false;g.shown["extract"]=true;g.objective="extract";g.chapter=4;g.beast.revealed=1.;var o=g.beast.ore_world(0);g.craft.position=o+Vector3(0,2.2,3.);var to=o-g.craft.position;g.yaw=atan2(-to.x,-to.z);g.pitch=-.5;g.lamp=true;g.arm.out=true;g.arm.ext=1.;g.drill_touch=true],
        ["beast_jaw",func():g.drill_touch=false;g.beast.position=Vector3(0,1.5,-14);g.beast.direction=Vector3(1,0,.2).normalized();g.beast.nav.seed_path(g.beast.position,g.beast.direction);g.beast.state="Взгляд";g.beast.motion.action("jaw_open");g.craft.position=Vector3(9,2.,-10);g.yaw=atan2(9,4);g.pitch=-.05;g.view=0],
        ["beast_external",func():g.view=2],
        ["fire_cabin",func():g.view=0;g.beast.reset();g.damage();g.inside(true)],
        ["fire_art",func():g.play_comic(g.Story.FIRE_PAGES,"cabin");g.comic_time=4.],
        ["memory_art",func():g.play_comic(g.Story.MEMORY_PAGES,"cabin");g.comic_time=4.],
        ["radio",func():g.emergency.reset();g.mode="game";g.inside(false);g.radio_line(g.Story.RADIO["second_sample"]);g.radio_age=3.],
        ["settings",func():g.mode="pause";g.action("settings")],
        ["decision",func():g.mode="decision";g.samples=3;g.station_found=true;g.found={0:true,3:true};g.records={0:true,1:true}],
        ["ending_truth",func():g.finish(true,g.Story.ENDINGS.truth.text,"truth");g.comic_time=4.],
        ["ending_return",func():g.finish(true,g.Story.ENDINGS["return"].text,"return");g.comic_time=4.],
        ["oblivion",func():g.finish(false,g.Story.ENDINGS.oblivion.text,"oblivion");g.comic_time=4.]]

func _process(dt):
    frame+=1
    if frame<20:return false
    if wait>0:
        wait-=1
        return false
    if shot>0:
        var img=root.get_viewport().get_texture().get_image()
        img.save_png(out+"/%02d_%s.png"%[shot,plan[shot-1][0]])
    if shot>=plan.size():
        quit()
        return true
    plan[shot][1].call()
    shot+=1
    wait=40
    return false
