extends SceneTree
# Screenshots of the model viewer: whole creature, head with fins/barbels, skeleton overlay.
var v
var f=0
var out
func _initialize():
    out=OS.get_cmdline_user_args()[0]
    v=load("res://Viewer.tscn").instantiate()
    root.add_child(v)
    current_scene=v
func _process(dt):
    f+=1
    if f==30:root.get_viewport().get_texture().get_image().save_png(out+"/v1_whole.png")
    if f==31:v.action(1)
    if f==60:root.get_viewport().get_texture().get_image().save_png(out+"/v2_head.png")
    if f==61:
        v.orbit(Vector2(260,40))
    if f==90:root.get_viewport().get_texture().get_image().save_png(out+"/v3_head_side.png")
    if f==91:
        v.action(0)
        v.diagram.visible=true
    if f==120:
        root.get_viewport().get_texture().get_image().save_png(out+"/v4_rig.png")
        v.diagram.visible=false
        v.action(1)
        v.get_node("Pivot").rotation=Vector3(.12,PI*.5-.35,0)
        v.gulp=.35
    if f==150:
        root.get_viewport().get_texture().get_image().save_png(out+"/v5_mouth_gulp.png")
        quit()
    return false
