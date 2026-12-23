class_name HUD
extends CanvasLayer
## HUD în joc: vitezometru, tahometru, nitro, minimap, timp, poziție, tur, bani/XP,
## mesaje, skill-uri, pauză și ecranul de rezultate. Conține și controalele tactile.

signal pause_pressed
signal resume_pressed
signal menu_pressed
signal retry_pressed
signal reset_pressed
signal camera_pressed

var world: World
var player: Car
var race: RaceManager
var day_night: DayNight
var mode := "hidden"        # hidden | free | race

var touch: TouchControls
var minimap: Minimap
var _root: Control
var _speedo: Gauge
var _tacho: Gauge
var _nitro_bar: ProgressBar
var _money: Label
var _level: Label
var _xp_bar: ProgressBar
var _race_box: VBoxContainer
var _pos_label: Label
var _lap_label: Label
var _time_label: Label
var _free_box: VBoxContainer
var _clock_label: Label
var _countdown: Label
var _msg: Label
var _skill: Label
var _pause_panel: PanelContainer
var _result_panel: PanelContainer
var _result_title: Label
var _result_body: Label
var _msg_time := 0.0
var _skill_time := 0.0


func _ready() -> void:
	layer = 5
	process_mode = Node.PROCESS_MODE_ALWAYS
	_root = Control.new()
	_root.theme = UITheme.make()
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	touch = TouchControls.new()
	_root.add_child(touch)

	_build_top_left()
	_build_top_center()
	_build_top_right()
	_build_bottom()
	_build_center()
	_build_pause()
	_build_results()
	GameData.profile_changed.connect(_refresh_profile)
	set_mode("hidden")


# =========================================================================== build
func _build_top_left() -> void:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 4)
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_money = UITheme.label("0 $", 30, Color(0.55, 1.0, 0.55))
	_level = UITheme.label("NIVEL 1", 20)
	_xp_bar = UITheme.bar(1.0, Vector2(200, 10))
	v.add_child(_money)
	v.add_child(_level)
	v.add_child(_xp_bar)
	_root.add_child(v)
	v.position = Vector2(24, 16)


func _build_top_center() -> void:
	_race_box = VBoxContainer.new()
	_race_box.alignment = BoxContainer.ALIGNMENT_CENTER
	_race_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_race_box.add_theme_constant_override("separation", 0)
	_pos_label = UITheme.label("1/4", 56)
	_pos_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_lap_label = UITheme.label("TUR 1/2", 22)
	_lap_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_time_label = UITheme.label("00:00.00", 30)
	_time_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_race_box.add_child(_pos_label)
	_race_box.add_child(_lap_label)
	_race_box.add_child(_time_label)
	_root.add_child(_race_box)
	_race_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_race_box.offset_left = -150
	_race_box.offset_right = 150
	_race_box.offset_top = 6

	_free_box = VBoxContainer.new()
	_free_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_free_box.add_theme_constant_override("separation", 0)
	var title := UITheme.label("MOD LIBER", 20, UITheme.ACCENT)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_clock_label = UITheme.label("10:00", 34)
	_clock_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_free_box.add_child(title)
	_free_box.add_child(_clock_label)
	_root.add_child(_free_box)
	_free_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_free_box.offset_left = -150
	_free_box.offset_right = 150
	_free_box.offset_top = 10


func _build_top_right() -> void:
	minimap = Minimap.new()
	minimap.custom_minimum_size = Vector2(210, 210)
	_root.add_child(minimap)
	minimap.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	minimap.offset_left = -226
	minimap.offset_right = -16
	minimap.offset_top = 16
	minimap.offset_bottom = 226

	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 10)
	_root.add_child(col)
	col.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	col.offset_left = -320
	col.offset_right = -236
	col.offset_top = 16
	var pause := UITheme.button("II", Vector2(84, 64), 26)
	pause.pressed.connect(func() -> void: pause_pressed.emit())
	var reset := UITheme.button("RESET", Vector2(84, 64), 17)
	reset.tooltip_text = "Repune mașina pe drum"
	reset.pressed.connect(func() -> void: reset_pressed.emit())
	var cam := UITheme.button("CAM", Vector2(84, 64), 20)
	cam.pressed.connect(func() -> void: camera_pressed.emit())
	col.add_child(pause)
	col.add_child(reset)
	col.add_child(cam)


func _build_bottom() -> void:
	var box := Control.new()
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(box)
	box.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	box.offset_left = -200
	box.offset_right = 200
	box.offset_top = -230
	box.offset_bottom = -8

	_tacho = Gauge.new()
	_tacho.max_value = 8000.0
	_tacho.redline = 0.85
	_tacho.ticks = 8
	_tacho.label_scale = 0.001
	_tacho.accent = Color(0.35, 0.75, 1.0)
	_tacho.unit_text = "x1000 RPM"
	_tacho.position = Vector2(0, 70)
	_tacho.size = Vector2(150, 150)
	box.add_child(_tacho)

	_speedo = Gauge.new()
	_speedo.max_value = 300.0
	_speedo.ticks = 10
	_speedo.unit_text = "KM/H"
	_speedo.position = Vector2(160, 0)
	_speedo.size = Vector2(220, 220)
	box.add_child(_speedo)

	var nl := UITheme.label("NITRO", 14, Color(0.5, 0.8, 1.0))
	nl.position = Vector2(14, 20)
	box.add_child(nl)
	_nitro_bar = UITheme.bar(1.0, Vector2(130, 12), Color(0.35, 0.7, 1.0))
	_nitro_bar.position = Vector2(10, 44)
	_nitro_bar.size = Vector2(130, 12)
	box.add_child(_nitro_bar)


func _build_center() -> void:
	_countdown = UITheme.label("", 140, Color(1, 0.85, 0.3))
	_countdown.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_countdown.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_countdown.add_theme_constant_override("outline_size", 14)
	_root.add_child(_countdown)
	_countdown.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_countdown.offset_left = -300
	_countdown.offset_right = 300
	_countdown.offset_top = -140
	_countdown.offset_bottom = 40

	_msg = UITheme.label("", 34)
	_msg.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_root.add_child(_msg)
	_msg.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_msg.offset_left = -400
	_msg.offset_right = 400
	_msg.offset_top = 150

	_skill = UITheme.label("", 30, Color(1, 0.75, 0.25))
	_skill.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_root.add_child(_skill)
	_skill.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_skill.offset_left = -400
	_skill.offset_right = 400
	_skill.offset_top = 200


func _centered_panel() -> PanelContainer:
	var p := PanelContainer.new()
	_root.add_child(p)
	p.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	p.custom_minimum_size = Vector2(460, 0)
	p.grow_horizontal = Control.GROW_DIRECTION_BOTH
	p.grow_vertical = Control.GROW_DIRECTION_BOTH
	p.visible = false
	return p


func _build_pause() -> void:
	_pause_panel = _centered_panel()
	var v := VBoxContainer.new()
	_pause_panel.add_child(v)
	var t := UITheme.label("PAUZĂ", 44, UITheme.ACCENT)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	var resume := UITheme.button("CONTINUĂ")
	resume.pressed.connect(func() -> void: resume_pressed.emit())
	var menu := UITheme.button("MENIU PRINCIPAL")
	menu.pressed.connect(func() -> void: menu_pressed.emit())
	v.add_child(resume)
	v.add_child(menu)


func _build_results() -> void:
	_result_panel = _centered_panel()
	_result_panel.custom_minimum_size = Vector2(540, 0)
	var v := VBoxContainer.new()
	_result_panel.add_child(v)
	_result_title = UITheme.label("", 54, UITheme.ACCENT)
	_result_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_result_body = UITheme.label("", 26)
	_result_body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(_result_title)
	v.add_child(_result_body)
	var h := HBoxContainer.new()
	h.alignment = BoxContainer.ALIGNMENT_CENTER
	var retry := UITheme.button("REIA CURSA", Vector2(230, 72))
	retry.pressed.connect(func() -> void: retry_pressed.emit())
	var menu := UITheme.button("MENIU", Vector2(230, 72))
	menu.pressed.connect(func() -> void: menu_pressed.emit())
	h.add_child(retry)
	h.add_child(menu)
	v.add_child(h)


# =========================================================================== state
func set_mode(m: String) -> void:
	mode = m
	_root.visible = m != "hidden"
	_race_box.visible = m == "race"
	_free_box.visible = m == "free"
	_pause_panel.visible = false
	_result_panel.visible = false
	_countdown.text = ""
	_msg.text = ""
	_skill.text = ""
	touch.visible = GameData.show_touch
	touch.set_steer_mode(GameData.steer_mode)
	minimap.player = player
	minimap.world = world
	minimap.others.clear()
	if race:
		for d in race.drivers:
			minimap.others.append(d.car)
	_refresh_profile()


func show_pause(on: bool) -> void:
	_pause_panel.visible = on
	touch.visible = GameData.show_touch and not on


func show_results(r: Dictionary) -> void:
	var place := int(r["place"])
	_result_title.text = ["LOCUL 1!", "LOCUL 2", "LOCUL 3", "LOCUL 4"][place - 1]
	var lines := PackedStringArray()
	lines.append("Timp total: %s" % RaceManager.format_time(float(r["time"])))
	lines.append("Cel mai bun tur: %s" % RaceManager.format_time(float(r["best_lap"])))
	if bool(r["record"]):
		lines.append("RECORD PERSONAL NOU!")
	lines.append("")
	lines.append("+%d $     +%d XP" % [int(r["money"]), int(r["xp"])])
	if int(r["levels"]) > 0:
		lines.append("AI AVANSAT LA NIVELUL %d!" % GameData.level())
	_result_body.text = "\n".join(lines)
	_result_panel.visible = true
	touch.visible = false
	_countdown.text = ""


func flash(text: String, duration := 2.0) -> void:
	_msg.text = text
	_msg_time = duration


func show_skill(label: String, points: int, banked := false, money := 0) -> void:
	if banked:
		_skill.text = "%s  %d  →  +%d $" % [label, points, money]
		_skill.add_theme_color_override("font_color", Color(0.5, 1.0, 0.5))
		_skill_time = 2.0
	else:
		_skill.text = "%s  %d" % [label, points]
		_skill.add_theme_color_override("font_color", Color(1, 0.75, 0.25))
		_skill_time = 0.4


func _refresh_profile() -> void:
	_money.text = "%s $" % _fmt(GameData.money)
	var lp := GameData.level_progress()
	_level.text = "NIVEL %d   %d / %d XP" % [GameData.level(), lp.x, lp.y]
	_xp_bar.value = float(lp.x) / float(lp.y)


static func _fmt(v: int) -> String:
	var s := str(absi(v))
	var out := ""
	while s.length() > 3:
		out = "." + s.substr(s.length() - 3) + out
		s = s.substr(0, s.length() - 3)
	return ("-" if v < 0 else "") + s + out


func _unhandled_input(event: InputEvent) -> void:
	if mode == "hidden":
		return
	if event.is_action_pressed("pause"):
		if get_tree().paused:
			resume_pressed.emit()
		elif not _result_panel.visible:
			pause_pressed.emit()
	elif event.is_action_pressed("reset_car"):
		reset_pressed.emit()
	elif event.is_action_pressed("camera"):
		camera_pressed.emit()


func _process(delta: float) -> void:
	if mode == "hidden":
		return
	if _msg_time > 0.0:
		_msg_time -= delta
		if _msg_time <= 0.0:
			_msg.text = ""
	if _skill_time > 0.0:
		_skill_time -= delta
		if _skill_time <= 0.0:
			_skill.text = ""
	if player and is_instance_valid(player):
		_speedo.value = player.speed_kmh
		_speedo.max_value = 300.0 if player.max_speed_ms * 3.6 > 230.0 else 240.0
		_speedo.big_text = str(int(player.speed_kmh))
		_speedo.small_text = "R" if player.gear < 0 else str(player.gear)
		_speedo.queue_redraw()
		_tacho.value = player.rpm
		_tacho.queue_redraw()
		_nitro_bar.value = player.nitro
		touch.nitro_level = player.nitro
	if mode == "free" and day_night:
		_clock_label.text = day_night.clock_text()
	if mode == "race" and race and is_instance_valid(race):
		_pos_label.text = "%d/%d" % [race.place, race.drivers.size() + 1]
		_lap_label.text = "TUR %d/%d" % [race.current_lap(), race.laps]
		_time_label.text = RaceManager.format_time(race.race_time)
		minimap.target = Vector3.INF if race.done else race.next_gate_position()
		if race.countdown > 0.0 and race.countdown < 3.0:
			_countdown.text = str(int(ceil(race.countdown)))
		elif race.running and race.race_time < 1.0:
			_countdown.text = "START!"
		elif not race.done:
			_countdown.text = ""
	else:
		minimap.target = Vector3.INF
