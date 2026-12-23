class_name TouchControls
extends Control
## Controale tactile multi-touch: joystick virtual flotant (sau butoane ◀ ▶ / înclinare)
## în stânga, iar în dreapta GAZ, FRÂNĂ, FRÂNĂ DE MÂNĂ și NITRO.
## Funcționează și cu mouse-ul pe desktop (emulate_touch_from_mouse).

const JOY_R := 90.0
const DEADZONE := 0.08

var steer := 0.0
var gas := 0.0
var brake := 0.0
var handbrake := false
var nitro := false
var steer_mode := 0          # GameData.SteerMode
var nitro_level := 1.0       # doar pentru afișare
var tilt_calibration := 0.0

var _buttons := {}           # nume -> {c, r, label, col}
var _fingers := {}           # index deget -> nume buton / "joy"
var _joy_active := false
var _joy_base := Vector2.ZERO
var _joy_knob := Vector2.ZERO
var _joy_home := Vector2.ZERO


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	resized.connect(_layout)
	_layout()


func set_steer_mode(m: int) -> void:
	steer_mode = m
	_release_all()
	_layout()


func calibrate_tilt() -> void:
	tilt_calibration = Input.get_accelerometer().x


func _layout() -> void:
	var s := size
	_buttons = {
		"gas": {"c": Vector2(s.x - 115, s.y - 120), "r": 82.0, "label": "GAZ", "col": Color(0.25, 0.9, 0.4)},
		"brake": {"c": Vector2(s.x - 290, s.y - 92), "r": 64.0, "label": "FRÂNĂ", "col": Color(1.0, 0.32, 0.25)},
		"handbrake": {"c": Vector2(s.x - 290, s.y - 248), "r": 54.0, "label": "FRÂNĂ\nMÂNĂ", "col": Color(1.0, 0.8, 0.2)},
		"nitro": {"c": Vector2(s.x - 112, s.y - 300), "r": 56.0, "label": "NITRO", "col": Color(0.3, 0.65, 1.0)},
	}
	if steer_mode == GameData.SteerMode.BUTTONS:
		_buttons["left"] = {"c": Vector2(120, s.y - 120), "r": 78.0, "label": "", "col": Color(1, 1, 1)}
		_buttons["right"] = {"c": Vector2(300, s.y - 120), "r": 78.0, "label": "", "col": Color(1, 1, 1)}
	_joy_home = Vector2(190, s.y - 175)
	queue_redraw()


func _release_all() -> void:
	_fingers.clear()
	_joy_active = false
	_apply()


func _notification(what: int) -> void:
	if what == NOTIFICATION_VISIBILITY_CHANGED and not visible:
		_release_all()


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree():
		return
	if event is InputEventScreenTouch:
		var t := event as InputEventScreenTouch
		if t.pressed:
			_down(t.index, t.position)
		else:
			_up(t.index)
	elif event is InputEventScreenDrag:
		var d := event as InputEventScreenDrag
		_move(d.index, d.position)


func _button_at(pos: Vector2) -> String:
	for name in _buttons:
		var b: Dictionary = _buttons[name]
		if pos.distance_to(b["c"]) <= float(b["r"]) * 1.12:
			return String(name)
	return ""


func _down(idx: int, pos: Vector2) -> void:
	var name := _button_at(pos)
	if name != "":
		_fingers[idx] = name
		_apply()
		return
	if steer_mode == GameData.SteerMode.JOYSTICK and pos.x < size.x * 0.45 and pos.y > size.y * 0.3:
		_fingers[idx] = "joy"
		_joy_active = true
		_joy_base = pos
		_joy_knob = pos
		_apply()


func _move(idx: int, pos: Vector2) -> void:
	if not _fingers.has(idx):
		return
	var cur: String = _fingers[idx]
	if cur == "joy":
		_joy_knob = _joy_base + (pos - _joy_base).limit_length(JOY_R)
		_apply()
		return
	# glisare între butoane (ex. din GAZ pe FRÂNĂ fără a ridica degetul)
	var name := _button_at(pos)
	var steer_names := ["left", "right"]
	if name != "" and name != cur and steer_names.has(name) == steer_names.has(cur):
		_fingers[idx] = name
		_apply()


func _up(idx: int) -> void:
	if not _fingers.has(idx):
		return
	if _fingers[idx] == "joy":
		_joy_active = false
	_fingers.erase(idx)
	_apply()


func _held(name: String) -> bool:
	for f in _fingers:
		if _fingers[f] == name:
			return true
	return false


func _apply() -> void:
	gas = 1.0 if _held("gas") else 0.0
	brake = 1.0 if _held("brake") else 0.0
	handbrake = _held("handbrake")
	nitro = _held("nitro")
	match steer_mode:
		GameData.SteerMode.JOYSTICK:
			var v := 0.0
			if _joy_active:
				v = (_joy_knob.x - _joy_base.x) / JOY_R
				v = 0.0 if absf(v) < DEADZONE else signf(v) * (absf(v) - DEADZONE) / (1.0 - DEADZONE)
			steer = v
		GameData.SteerMode.BUTTONS:
			steer = (1.0 if _held("right") else 0.0) - (1.0 if _held("left") else 0.0)
	queue_redraw()


func _process(_delta: float) -> void:
	if steer_mode == GameData.SteerMode.TILT:
		var acc := Input.get_accelerometer()
		var v := clampf((acc.x - tilt_calibration) / 4.5, -1.0, 1.0)
		steer = 0.0 if absf(v) < DEADZONE else v
		queue_redraw()


func _draw() -> void:
	var font := get_theme_default_font()
	for name in _buttons:
		var b: Dictionary = _buttons[name]
		var c: Vector2 = b["c"]
		var r: float = b["r"]
		var col: Color = b["col"]
		var held := _held(String(name))
		draw_circle(c, r, Color(col, 0.5 if held else 0.18))
		draw_arc(c, r, 0.0, TAU, 48, Color(col, 0.95), 3.0, true)
		if name == "nitro":
			draw_arc(c, r - 8.0, -PI * 0.5, -PI * 0.5 + TAU * nitro_level, 48, Color(0.5, 0.8, 1.0), 6.0, true)
		if name == "left" or name == "right":
			var dir := -1.0 if name == "left" else 1.0
			var tri := PackedVector2Array([c + Vector2(dir * 30, 0), c + Vector2(-dir * 18, -28), c + Vector2(-dir * 18, 28)])
			draw_colored_polygon(tri, Color(1, 1, 1, 0.9 if held else 0.6))
			continue
		var lines := String(b["label"]).split("\n")
		var fs := 22 if lines.size() == 1 else 17
		var y0 := c.y - (lines.size() - 1) * fs * 0.55 + fs * 0.35
		for i in lines.size():
			draw_string(font, Vector2(c.x - r, y0 + i * fs * 1.1), lines[i], HORIZONTAL_ALIGNMENT_CENTER, r * 2.0, fs, Color.WHITE)
	if steer_mode == GameData.SteerMode.JOYSTICK:
		var base := _joy_base if _joy_active else _joy_home
		var knob := _joy_knob if _joy_active else _joy_home
		draw_circle(base, JOY_R, Color(1, 1, 1, 0.1 if not _joy_active else 0.16))
		draw_arc(base, JOY_R, 0.0, TAU, 48, Color(1, 1, 1, 0.45), 3.0, true)
		draw_circle(knob, 40.0, Color(1, 1, 1, 0.5 if _joy_active else 0.3))
		if not _joy_active:
			draw_string(font, base + Vector2(-JOY_R, JOY_R + 26), "DIRECȚIE", HORIZONTAL_ALIGNMENT_CENTER, JOY_R * 2.0, 16, Color(1, 1, 1, 0.55))
	elif steer_mode == GameData.SteerMode.TILT:
		var c := Vector2(190, size.y - 150)
		draw_arc(c, 80.0, PI + 0.4, TAU - 0.4, 32, Color(1, 1, 1, 0.4), 4.0, true)
		var a := -PI * 0.5 + steer * 1.1
		draw_line(c, c + Vector2(cos(a), sin(a)) * 80.0, Color(1, 0.6, 0.2), 5.0, true)
		draw_string(font, c + Vector2(-90, 40), "ÎNCLINĂ TELEFONUL", HORIZONTAL_ALIGNMENT_CENTER, 180, 16, Color(1, 1, 1, 0.6))
