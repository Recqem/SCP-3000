extends SceneTree
# Writes the SCP-3000 animation clips to res://anim/serpent_motion.tres so they can be opened,
# previewed and edited in the Godot editor. Run: godot --headless --script res://tools/make_anims.gd
func _initialize():
    var lib=load("res://Motion.gd").build_library()
    var err=ResourceSaver.save(lib,"res://anim/serpent_motion.tres")
    print("saved anim/serpent_motion.tres: ",error_string(err)," clips=",lib.get_animation_list())
    quit()
