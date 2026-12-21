class_name Menu
extends CanvasLayer
## Meniul principal, alegerea dificultății și garajul (cumpărare / selectare mașini).
## Mașina selectată stă în „showroom” în lumea 3D, cu camera în orbită.

signal start_race(difficulty: int)
signal start_free_roam
signal preview_car(id: String)

var _root: Control
var _main: VBoxContainer
var _race: VBoxContainer
var _garage: VBoxContainer
var _profile: Label
var _xp_bar: ProgressBar
var _steer_btn: Button
var _touch_btn: Button

var _g_index := 0
var _g_name: Label
var _g_desc: Label
var _g_bars: Array[ProgressBar] = []
var _g_info: Label
var _g_action: Button
var _g_status: Label


func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	_root = Control.new()
	_root.theme = UITheme.make()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	# fundal gradient în stânga ca textul să fie lizibil peste lumea 3D
	var shade := ColorRect.new()
	shade.color = Color(0.02, 0.03, 0.06, 0.55)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(shade)
	shade.set_anchors_and_offsets_preset(Control.PRESET_LEFT_WIDE)
	shade.offset_right = 520

	var margin := MarginContainer.new()
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(margin)
	margin.set_anchors_and_offsets_preset(Control.PRESET_LEFT_WIDE)
	margin.offset_right = 500
	margin.add_theme_constant_override("margin_left", 40)
	margin.add_theme_constant_override("margin_top", 28)
	margin.add_theme_constant_override("margin_bottom", 28)
	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation", 10)
	margin.add_child(stack)

	var title := UITheme.label("HORIZON RACER", 50, UITheme.ACCENT)
	stack.add_child(title)
	stack.add_child(UITheme.label("Festival de curse open-world", 20, Color(1, 1, 1, 0.75)))
	_profile = UITheme.label("", 22, Color(0.6, 1.0, 0.6))
	stack.add_child(_profile)
	_xp_bar = UITheme.bar(1.0, Vector2(420, 10))
	stack.add_child(_xp_bar)
	var spacer := Control.new()
	spacer.custom_minimum_size = Vector2(0, 8)
	stack.add_child(spacer)

	_main = VBoxContainer.new()
	_race = VBoxContainer.new()
	_garage = VBoxContainer.new()
	for p in [_main, _race, _garage]:
		(p as VBoxContainer).add_theme_constant_override("separation", 12)
		stack.add_child(p)
	_build_main()
	_build_race()
	_build_garage()
	GameData.profile_changed.connect(_refresh)
	show_main()


func _build_main() -> void:
	var race := UITheme.button("CURSĂ")
	race.pressed.connect(func() -> void: _show(_race))
	var free := UITheme.button("MOD LIBER")
	free.pressed.connect(func() -> void: start_free_roam.emit())
	var garage := UITheme.button("GARAJ")
	garage.pressed.connect(_open_garage)
	_steer_btn = UITheme.button("", Vector2(0, 58), 20)
	_steer_btn.pressed.connect(_cycle_steer)
	_touch_btn = UITheme.button("", Vector2(0, 58), 20)
	_touch_btn.pressed.connect(_toggle_touch)
	for b in [race, free, garage, _steer_btn, _touch_btn]:
		_main.add_child(b)


func _build_race() -> void:
	_race.add_child(UITheme.label("ALEGE DIFICULTATEA", 26, UITheme.ACCENT))
	_race.add_child(UITheme.label("Circuit • 2 ture • 3 adversari", 18, Color(1, 1, 1, 0.7)))
	for d in 3:
		var mult: float = GameData.DIFFICULTY_REWARD[d]
		var b := UITheme.button("%s   (x%.2f $)" % [GameData.DIFFICULTY_NAMES[d], mult], Vector2(0, 66), 24)
		b.pressed.connect(func() -> void: start_race.emit(d))
		_race.add_child(b)
	var back := UITheme.button("ÎNAPOI", Vector2(0, 58), 22)
	back.pressed.connect(show_main)
	_race.add_child(back)


func _build_garage() -> void:
	var nav := HBoxContainer.new()
	var prev := UITheme.button("<", Vector2(72, 64), 30)
	prev.pressed.connect(func() -> void: _garage_step(-1))
	var next := UITheme.button(">", Vector2(72, 64), 30)
	next.pressed.connect(func() -> void: _garage_step(1))
	_g_name = UITheme.label("", 32)
	_g_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_g_name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	nav.add_child(prev)
	nav.add_child(_g_name)
	nav.add_child(next)
	_garage.add_child(nav)
	_g_desc = UITheme.label("", 18, Color(1, 1, 1, 0.75))
	_g_desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_g_desc.custom_minimum_size = Vector2(420, 0)
	_garage.add_child(_g_desc)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 8)
	for n: String in ["VITEZĂ", "ACCELERAȚIE", "CONTROL"]:
		var l := UITheme.label(n, 18)
		l.custom_minimum_size = Vector2(150, 0)
		grid.add_child(l)
		var b := UITheme.bar(1.0, Vector2(250, 16))
		b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		grid.add_child(b)
		_g_bars.append(b)
	_garage.add_child(grid)
	_g_info = UITheme.label("", 18, Color(1, 1, 1, 0.8))
	_garage.add_child(_g_info)
	_g_action = UITheme.button("", Vector2(0, 68), 26)
	_g_action.pressed.connect(_garage_action)
	_garage.add_child(_g_action)
	_g_status = UITheme.label("", 18, Color(1, 0.5, 0.4))
	_garage.add_child(_g_status)
	var back := UITheme.button("ÎNAPOI", Vector2(0, 58), 22)
	back.pressed.connect(func() -> void:
		preview_car.emit(GameData.selected)
		show_main())
	_garage.add_child(back)


# =========================================================================== navigation
func show_main() -> void:
	visible = true
	_show(_main)


func _show(panel: Control) -> void:
	for p in [_main, _race, _garage]:
		(p as Control).visible = p == panel
	_refresh()


func _open_garage() -> void:
	_g_index = GameData.car_index(GameData.selected)
	_g_status.text = ""
	_show(_garage)
	preview_car.emit(GameData.CARS[_g_index]["id"])


func _garage_step(dir: int) -> void:
	_g_index = posmod(_g_index + dir, GameData.CARS.size())
	_g_status.text = ""
	_refresh()
	preview_car.emit(GameData.CARS[_g_index]["id"])


func _garage_action() -> void:
	var c: Dictionary = GameData.CARS[_g_index]
	var id := String(c["id"])
	if GameData.is_unlocked(id):
		GameData.select_car(id)
		_g_status.text = ""
	else:
		var err := GameData.buy_car(id)
		_g_status.text = err
	_refresh()


func _cycle_steer() -> void:
	GameData.steer_mode = (GameData.steer_mode + 1) % 3
	GameData.save_game()
	_refresh()


func _toggle_touch() -> void:
	GameData.show_touch = not GameData.show_touch
	GameData.save_game()
	_refresh()


func _refresh() -> void:
	var lp := GameData.level_progress()
	_profile.text = "NIVEL %d   •   %s $   •   %d/%d XP" % [GameData.level(), HUD._fmt(GameData.money), lp.x, lp.y]
	_xp_bar.value = float(lp.x) / float(lp.y)
	_steer_btn.text = "DIRECȚIE: %s" % GameData.STEER_MODE_NAMES[GameData.steer_mode]
	_touch_btn.text = "CONTROALE TACTILE: %s" % ("DA" if GameData.show_touch else "NU")
	if _g_name == null:
		return
	var c: Dictionary = GameData.CARS[_g_index]
	var id := String(c["id"])
	_g_name.text = String(c["name"])
	_g_desc.text = String(c["desc"])
	_g_bars[0].value = float(c["max_speed"]) / 300.0
	_g_bars[1].value = float(c["accel"])
	_g_bars[2].value = float(c["handling"])
	var drive_names := {"fwd": "Tracțiune față", "rwd": "Tracțiune spate", "awd": "Tracțiune integrală"}
	_g_info.text = "%d km/h  •  %d kg  •  %s" % [int(c["max_speed"]), int(c["mass"]), drive_names[c["drive"]]]
	if GameData.is_unlocked(id):
		_g_action.text = "SELECTATĂ" if GameData.selected == id else "SELECTEAZĂ"
		_g_action.disabled = GameData.selected == id
	else:
		_g_action.disabled = false
		var lvl := int(c["level"])
		if GameData.level() < lvl:
			_g_action.text = "BLOCATĂ – NIVEL %d" % lvl
		else:
			_g_action.text = "CUMPĂRĂ  %s $" % HUD._fmt(int(c["price"]))
