class_name AIDriver
extends Node
## Șofer AI: urmează traseul cu „pure pursuit”, planifică viteza după curbura drumului
## (cu distanța de frânare), folosește nitro pe drepte și se repune pe drum dacă se blochează.

var car: Car
var path: PackedVector3Array
var tracker: PathTracker
var skill := 1.0
var base_power := 1.0
var lateral := 0.0
var rival_tracker: PathTracker   # jucătorul (pentru rubber banding)
var world: World

var _radius := PackedFloat32Array()
var _stuck := 0.0
var _flip := 0.0
var _line_timer := 0.0
var respawns := 0


func setup(c: Car, p: PackedVector3Array, start_idx: int, skill_value: float, power: float) -> void:
	car = c
	path = p
	tracker = PathTracker.new(p, start_idx)
	skill = skill_value
	base_power = power
	lateral = randf_range(-1.8, 1.8)
	_compute_radii()


func _compute_radii() -> void:
	var n := path.size()
	_radius.resize(n)
	for i in n:
		var a := path[posmod(i - 2, n)]
		var b := path[i]
		var c := path[(i + 2) % n]
		var d1 := Vector2(b.x - a.x, b.z - a.z)
		var d2 := Vector2(c.x - b.x, c.z - b.z)
		var ang := absf(d1.angle_to(d2))
		_radius[i] = (d1.length() + d2.length()) * 0.5 / maxf(ang, 0.0005)


func _physics_process(delta: float) -> void:
	if car == null or not is_instance_valid(car):
		return
	tracker.update(car.global_position)
	var n := path.size()
	var spd := car.linear_velocity.length()

	# schimbă ușor trasa ca mașinile să nu meargă în șir indian
	_line_timer -= delta
	if _line_timer <= 0.0:
		_line_timer = randf_range(3.0, 7.0)
		lateral = clampf(lateral + randf_range(-1.5, 1.5), -2.6, 2.6)

	# ---- direcție
	var look := int((7.0 + spd * 0.55) / World.ROAD_STEP) + 1
	var ti := (tracker.idx + look) % n
	var t := World.path_transform(path, ti, lateral, 0.0)
	var local := car.global_transform.affine_inverse() * t.origin
	var ang := atan2(local.x, local.z)
	car.in_steer = clampf(-ang * 2.2, -1.0, 1.0)

	# ---- viteză dorită: minimul vitezei admise în curbele de pe distanța de frânare
	var mu := 0.95 * clampf(car.grip / 1.9, 0.8, 1.2) * skill
	var brake_a := 7.0
	var desired := car.max_speed_ms * 1.1
	var horizon := mini(int((spd * spd / (2.0 * brake_a) + 35.0) / World.ROAD_STEP) + 3, 70)
	for k in range(1, horizon):
		var i := (tracker.idx + k) % n
		var vc := sqrt(9.81 * _radius[i] * mu)
		var allowed := sqrt(vc * vc + 2.0 * brake_a * k * World.ROAD_STEP)
		desired = minf(desired, allowed)
	# încetinește dacă e departe de linia ideală (ex. după o coliziune)
	if absf(local.x) > 6.0 and spd > 10.0:
		desired = minf(desired, 15.0)

	var err := desired - spd
	if err > 1.0:
		car.in_throttle = 1.0
		car.in_brake = 0.0
	elif err < -1.5:
		car.in_throttle = 0.0
		car.in_brake = clampf(-err / 6.0, 0.25, 1.0)
	else:
		car.in_throttle = 0.4
		car.in_brake = 0.0
	car.in_handbrake = false
	car.in_nitro = desired > car.max_speed_ms * 0.95 and absf(car.in_steer) < 0.2 and car.nitro > 0.35 and skill > 0.9

	# ---- rubber banding față de jucător
	var mult := base_power
	if rival_tracker:
		var gap := (tracker.progress() - rival_tracker.progress()) * World.ROAD_STEP
		mult *= clampf(1.0 - gap / 1600.0, 0.88, 1.12)
	car.power_mult = mult

	# ---- blocat / răsturnat / în apă
	if car.locked:
		_stuck = 0.0
		_flip = 0.0
		return
	_stuck = _stuck + delta if spd < 1.5 else 0.0
	_flip = _flip + delta if car.is_flipped() else 0.0
	if _stuck > 3.0 or _flip > 2.0 or car.global_position.y < World.WATER_LEVEL - 0.5:
		if OS.is_debug_build() and OS.has_environment("AI_DEBUG"):
			print("[AI] respawn %s idx=%d stuck=%.1f flip=%.1f y=%.1f" % [car.display_name, tracker.idx, _stuck, _flip, car.global_position.y])
		respawn()


func respawn() -> void:
	respawns += 1
	_stuck = 0.0
	_flip = 0.0
	var i := tracker.idx
	if world and path == world.loop_points:
		i = world.safe_loop_index(i)
		tracker.idx = i
	car.teleport(World.path_transform(path, i, lateral * 0.5, 0.8))
