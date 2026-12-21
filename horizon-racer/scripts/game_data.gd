extends Node
## Starea globală a jocului (autoload "GameData"): bani, XP, nivel, mașini deblocate,
## setări de control. Se salvează în user://horizon_racer_save.cfg.

signal profile_changed

const SAVE_PATH := "user://horizon_racer_save.cfg"

enum SteerMode { JOYSTICK, BUTTONS, TILT }
const STEER_MODE_NAMES := ["JOYSTICK", "BUTOANE", "ÎNCLINARE"]

const DIFFICULTY_NAMES := ["ÎNCEPĂTOR", "NORMAL", "EXPERT"]
const DIFFICULTY_REWARD := [0.75, 1.0, 1.5]
const DIFFICULTY_AI_SKILL := [0.82, 0.94, 1.04]
const DIFFICULTY_AI_POWER := [0.86, 0.96, 1.05]

## Mașinile jocului. accel / handling sunt 0..1, max_speed în km/h, mass în kg.
## drive: "fwd" (tracțiune față), "rwd" (spate), "awd" (integrală).
const CARS := [
	{
		"id": "vulpe", "name": "Vulpe Hatch", "price": 0, "level": 1,
		"max_speed": 168.0, "accel": 0.50, "handling": 0.85, "mass": 1050.0,
		"drive": "fwd", "style": "hatch", "color": Color(0.96, 0.55, 0.12),
		"desc": "Hatchback agil și iertător. Perfect pentru început.",
	},
	{
		"id": "falcon", "name": "Falcon RS", "price": 12000, "level": 2,
		"max_speed": 208.0, "accel": 0.68, "handling": 0.78, "mass": 1250.0,
		"drive": "rwd", "style": "coupe", "color": Color(0.16, 0.45, 0.95),
		"desc": "Coupé echilibrat cu tracțiune spate. Îi place să derapeze.",
	},
	{
		"id": "taur", "name": "Taur V8", "price": 26000, "level": 3,
		"max_speed": 232.0, "accel": 0.88, "handling": 0.52, "mass": 1550.0,
		"drive": "rwd", "style": "muscle", "color": Color(0.80, 0.10, 0.12),
		"desc": "Muscle car brutal: accelerație uriașă, control greu.",
	},
	{
		"id": "hyperion", "name": "Hyperion X", "price": 55000, "level": 5,
		"max_speed": 286.0, "accel": 1.0, "handling": 0.92, "mass": 1320.0,
		"drive": "awd", "style": "hyper", "color": Color(0.10, 0.88, 0.62),
		"desc": "Hypercar cu tracțiune integrală. Cel mai rapid din festival.",
	},
]

var money := 3000
var xp := 0
var unlocked: Array[String] = ["vulpe"]
var selected := "vulpe"
var steer_mode: int = SteerMode.JOYSTICK
var show_touch := true
var best_times := {}  # difficulty(String) -> seconds


func _ready() -> void:
	_register_inputs()
	load_game()


# --------------------------------------------------------------------------- cars
func get_car(id: String) -> Dictionary:
	for c in CARS:
		if c["id"] == id:
			return c
	return CARS[0]


func car_index(id: String) -> int:
	for i in CARS.size():
		if CARS[i]["id"] == id:
			return i
	return 0


func is_unlocked(id: String) -> bool:
	return unlocked.has(id)


## Returnează "" dacă s-a cumpărat, altfel motivul refuzului.
func buy_car(id: String) -> String:
	var c := get_car(id)
	if is_unlocked(id):
		return "Deja deținută"
	if level() < int(c["level"]):
		return "Necesită nivelul %d" % int(c["level"])
	if money < int(c["price"]):
		return "Bani insuficienți"
	money -= int(c["price"])
	unlocked.append(id)
	selected = id
	save_game()
	profile_changed.emit()
	return ""


func select_car(id: String) -> void:
	if is_unlocked(id):
		selected = id
		save_game()
		profile_changed.emit()


# --------------------------------------------------------------------------- progression
static func xp_needed_for(lvl: int) -> int:
	return 1000 + (lvl - 1) * 500


func level() -> int:
	var lvl := 1
	var rem := xp
	while rem >= xp_needed_for(lvl):
		rem -= xp_needed_for(lvl)
		lvl += 1
	return lvl


## x = XP în nivelul curent, y = XP necesar pentru nivelul următor.
func level_progress() -> Vector2i:
	var lvl := 1
	var rem := xp
	while rem >= xp_needed_for(lvl):
		rem -= xp_needed_for(lvl)
		lvl += 1
	return Vector2i(rem, xp_needed_for(lvl))


## Adaugă recompense; întoarce câte niveluri s-au câștigat.
func add_rewards(add_money: int, add_xp: int) -> int:
	var before := level()
	money += add_money
	xp += add_xp
	save_game()
	profile_changed.emit()
	return level() - before


func record_time(difficulty: int, seconds: float) -> bool:
	var key := str(difficulty)
	if not best_times.has(key) or seconds < float(best_times[key]):
		best_times[key] = seconds
		save_game()
		return true
	return false


# --------------------------------------------------------------------------- save / load
func save_game() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("profile", "money", money)
	cfg.set_value("profile", "xp", xp)
	cfg.set_value("profile", "unlocked", Array(unlocked))
	cfg.set_value("profile", "selected", selected)
	cfg.set_value("profile", "best_times", best_times)
	cfg.set_value("settings", "steer_mode", steer_mode)
	cfg.set_value("settings", "show_touch", show_touch)
	cfg.save(SAVE_PATH)


func load_game() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SAVE_PATH) != OK:
		return
	money = int(cfg.get_value("profile", "money", money))
	xp = int(cfg.get_value("profile", "xp", xp))
	unlocked.clear()
	for id in cfg.get_value("profile", "unlocked", ["vulpe"]):
		unlocked.append(String(id))
	if not unlocked.has("vulpe"):
		unlocked.append("vulpe")
	selected = String(cfg.get_value("profile", "selected", "vulpe"))
	if not unlocked.has(selected):
		selected = "vulpe"
	best_times = cfg.get_value("profile", "best_times", {})
	steer_mode = int(cfg.get_value("settings", "steer_mode", steer_mode))
	show_touch = bool(cfg.get_value("settings", "show_touch", show_touch))


func reset_progress() -> void:
	money = 3000
	xp = 0
	unlocked = ["vulpe"]
	selected = "vulpe"
	best_times = {}
	save_game()
	profile_changed.emit()


# --------------------------------------------------------------------------- input map
## Acțiunile sunt create din cod ca proiectul să nu depindă de editarea manuală a Input Map.
func _register_inputs() -> void:
	var keys := {
		"accelerate": [KEY_W, KEY_UP],
		"brake": [KEY_S, KEY_DOWN],
		"steer_left": [KEY_A, KEY_LEFT],
		"steer_right": [KEY_D, KEY_RIGHT],
		"handbrake": [KEY_SPACE],
		"nitro": [KEY_SHIFT],
		"reset_car": [KEY_R],
		"camera": [KEY_C],
		"pause": [KEY_ESCAPE, KEY_P],
	}
	for action in keys:
		if not InputMap.has_action(action):
			InputMap.add_action(action, 0.15)
		for k in keys[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = k
			InputMap.action_add_event(action, ev)
	# Gamepad
	_add_joy_axis("accelerate", JOY_AXIS_TRIGGER_RIGHT, 1.0)
	_add_joy_axis("brake", JOY_AXIS_TRIGGER_LEFT, 1.0)
	_add_joy_axis("steer_left", JOY_AXIS_LEFT_X, -1.0)
	_add_joy_axis("steer_right", JOY_AXIS_LEFT_X, 1.0)
	_add_joy_button("handbrake", JOY_BUTTON_A)
	_add_joy_button("nitro", JOY_BUTTON_B)
	_add_joy_button("reset_car", JOY_BUTTON_Y)
	_add_joy_button("camera", JOY_BUTTON_X)
	_add_joy_button("pause", JOY_BUTTON_START)


func _add_joy_axis(action: String, axis: JoyAxis, value: float) -> void:
	var ev := InputEventJoypadMotion.new()
	ev.axis = axis
	ev.axis_value = value
	InputMap.action_add_event(action, ev)


func _add_joy_button(action: String, button: JoyButton) -> void:
	var ev := InputEventJoypadButton.new()
	ev.button_index = button
	InputMap.action_add_event(action, ev)
