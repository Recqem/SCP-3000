extends Node3D

var mode := 0
var zoom := 1.0
var fingers := {}
var tabs: Array[Button] = []
@onready var model: Node3D = $Pivot/Leviathan

func _ready() -> void:
    setup_rig()
    setup_mouth()
    var back := Button.new()
    back.text = "‹  В меню"
    back.position = Vector2(24,24)
    back.custom_minimum_size = Vector2(170,66)
    back.add_theme_font_size_override("font_size",26)
    back.pressed.connect(func(): get_tree().change_scene_to_file("res://Dive.tscn"))
    $UI.add_child(back)
    var bar := HBoxContainer.new()
    $UI.add_child(bar)
    bar.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
    bar.grow_horizontal = Control.GROW_DIRECTION_BOTH
    bar.grow_vertical = Control.GROW_DIRECTION_BEGIN
    bar.position.y -= 24
    bar.add_theme_constant_override("separation", 12)
    for title in ["Целиком", "Голова", "Тело", "−", "+", "Сброс"]:
        var button := Button.new()
        button.text = title
        button.custom_minimum_size = Vector2(82 if title.length() == 1 else 164, 78)
        button.add_theme_font_size_override("font_size", 30)
        button.focus_mode = Control.FOCUS_NONE
        button.toggle_mode = tabs.size() < 3
        button.pressed.connect(action.bind(tabs.size()))
        tabs.append(button)
        bar.add_child(button)
    get_viewport().size_changed.connect(fit_view)
    action(0)

func action(index: int) -> void:
    if index == 3 or index == 4:
        magnify(0.8 if index == 3 else 1.25)
        return
    if index < 3:
        mode = index
    for i in range(3):
        tabs[i].set_pressed_no_signal(mode == i)
    model.get_node("Head").visible = mode != 2
    model.get_node("Body").visible = mode != 1
    model.position = -[Vector3(1.48,0.05,0), Vector3(-0.217,0.04,0), Vector3(2.077,0.08,0)][mode]
    $Pivot.rotation = Vector3(0.09, 0.55 if mode == 1 else 0.0, 0.0)
    zoom = 1.0
    fit_view()

func fit_view() -> void:
    var screen := get_viewport().get_visible_rect().size
    var span: float = [5.12, 1.56, 3.84][mode]
    $Camera.size = maxf(1.22, span * screen.y / maxf(screen.x, 1.0)) / zoom
    $Camera.position.y = -0.06 * $Camera.size

func magnify(factor: float) -> void:
    zoom = clampf(zoom * factor, 0.55, 5.0)
    fit_view()

func orbit(delta: Vector2) -> void:
    $Pivot.rotation.y += delta.x * 0.007
    $Pivot.rotation.x = clampf($Pivot.rotation.x + delta.y * 0.007, -1.57, 1.57)

func spacing() -> float:
    var points := fingers.values()
    return points[0].distance_to(points[1])

func _input(event: InputEvent) -> void:
    if event is InputEventScreenTouch and not event.pressed:
        fingers.erase(event.index)

func _unhandled_input(event: InputEvent) -> void:
    if event is InputEventScreenTouch and event.pressed:
        fingers[event.index] = event.position
    elif event is InputEventScreenDrag and fingers.has(event.index):
        var old := spacing() if fingers.size() == 2 else 0.0
        fingers[event.index] = event.position
        if old > 1.0:
            magnify(spacing() / old)
        elif fingers.size() == 1:
            orbit(event.relative)
    elif event is InputEventMouseMotion and fingers.is_empty() and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
        orbit(event.relative)
    elif event is InputEventMouseButton and event.pressed:
        if event.button_index == MOUSE_BUTTON_WHEEL_UP:
            magnify(1.12)
        elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
            magnify(1.0 / 1.12)

var diagram=Control.new()
var rig=preload("res://Spine.gd").new()
var fins=preload("res://Appendages.gd").new()
func setup_rig():
    model.add_child(rig)
    model.add_child(fins)
    fins.build(null)
    $UI.add_child(diagram)
    diagram.mouse_filter=Control.MOUSE_FILTER_IGNORE
    diagram.visible=false
    diagram.draw.connect(draw_rig)
    var toggle=Button.new()
    toggle.position=Vector2(998,24)
    toggle.custom_minimum_size=Vector2(254,66)
    toggle.add_theme_font_size_override("font_size",25)
    toggle.toggle_mode=true
    toggle.text="Скелет  /  %d"%rig.get_bone_count()
    toggle.toggled.connect(func(on):diagram.visible=on)
    $UI.add_child(toggle)

# Mouth interior (palate, tongue, teeth rows, gullet) in the model's rest pose, with a
# button that plays the swallow and throat animation of the game.
var mouth_mat=ShaderMaterial.new()
var gulp=-1.0
var skins=[]
func setup_mouth():
    # The game's skin shader in the rest pose: wet mucosa inside the mouth, ivory teeth, gills.
    for part in model.find_children("*","MeshInstance3D",true,false):
        if part.mesh==null or not (part.mesh.surface_get_material(0) is BaseMaterial3D):continue
        var src:BaseMaterial3D=part.mesh.surface_get_material(0)
        if src.albedo_texture==null:continue
        var skin=ShaderMaterial.new()
        skin.shader=preload("res://Skin.gdshader")
        skin.set_shader_parameter("hide_map",src.albedo_texture)
        skin.set_shader_parameter("bumps",src.normal_texture)
        skin.set_shader_parameter("rough_map",src.roughness_texture)
        skin.set_shader_parameter("gape",.879)
        skin.set_shader_parameter("follow_path",false)
        part.material_override=skin
        skins.append(skin)
    mouth_mat.shader=preload("res://Mouth.gdshader")
    mouth_mat.set_shader_parameter("gape",.879)
    mouth_mat.set_shader_parameter("follow_path",false)
    var mouth=preload("res://Mouth.gd").new()
    mouth.build(mouth_mat,2)
    model.add_child(mouth)
    var button=Button.new()
    button.text="Глоток"
    button.position=Vector2(998,100)
    button.custom_minimum_size=Vector2(254,66)
    button.add_theme_font_size_override("font_size",25)
    button.pressed.connect(func():gulp=0.)
    $UI.add_child(button)

var clock=0.0
func _process(dt):
    clock+=dt
    fins.animate(dt,clock,0.,.1)
    for m in skins+[mouth_mat]:
        m.set_shader_parameter("clock",clock)
        m.set_shader_parameter("breath",.5+.5*sin(clock*.9))
    if gulp>=0.:
        gulp+=dt/2.6
        for m in skins+[mouth_mat]:
            m.set_shader_parameter("swallow",clampf(gulp,0.,1.))
            m.set_shader_parameter("throat_open",sin(clampf(gulp,0.,1.)*PI)*.8)
        if gulp>=1.2:
            gulp=-1.
            for m in skins+[mouth_mat]:m.set_shader_parameter("swallow",0.)
    if diagram.visible:diagram.queue_redraw()

func draw_rig():
    var last=Vector2.ZERO
    for i in 40:
        var p=$Camera.unproject_position(model.to_global(rig.get_bone_global_pose(i).origin))
        if i>0 and (mode==0 or (mode==1 and i<=9) or (mode==2 and i>=10)):
            diagram.draw_line(last,p,Color("85ffe4"),3.,true)
            diagram.draw_circle(last,5,Color("103947"))
            diagram.draw_circle(last,3,Color("baffef"))
        last=p
    if mode!=2:
        var hinge=$Camera.unproject_position(model.to_global(rig.get_bone_global_pose(40).origin))
        var end=$Camera.unproject_position(model.to_global(Vector3(-.69,-.18,0)))
        diagram.draw_line(hinge,end,Color("ffb658"),5.,true)
        diagram.draw_circle(hinge,7,Color("ffcb6f"))
        for i in range(41,rig.get_bone_count()):
            var at=$Camera.unproject_position(model.to_global(rig.get_bone_global_pose(i).origin))
            diagram.draw_circle(at,6,Color("7dffb0") if i<43 else Color("9ad0ff"))
