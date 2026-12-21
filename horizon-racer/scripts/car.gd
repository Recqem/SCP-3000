class_name Car
extends VehicleBody3D
## Mașină bazată pe VehicleBody3D. Primește comenzi (in_*) de la PlayerInput sau AIDriver.
## Fața mașinii este pe +Z (convenția VehicleBody3D).

const WHEEL_RADIUS := 0.36
const REVERSE_MAX := 8.0                  # m/s
const GEAR_SPLITS := [0.0, 0.15, 0.29, 0.44, 0.61, 0.79, 1.0]

# ---- comenzi (setate din exterior în fiecare frame de fizică)
var in_throttle := 0.0
var in_brake := 0.0
var in_steer := 0.0          # -1 stânga ... +1 dreapta
var in_handbrake := false
var in_nitro := false

# ---- stare
var stats: Dictionary = {}
var display_name := ""
var body_color := Color.WHITE
var locked := false          # blocată (numărătoare inversă / final)
var power_mult := 1.0        # folosit de AI (rubber banding / dificultate)
var max_speed_ms := 50.0
var accel := 6.0
var steer_max := 0.5
var grip := 2.0
var drive := "rwd"
var nitro := 1.0
var nitro_active := false
var gear := 1
var rpm := 900.0
var speed_kmh := 0.0
var forward_speed := 0.0
var slip_angle := 0.0
var air_time := 0.0
var on_ground := true
var wheels: Array[VehicleWheel3D] = []

var _steer := 0.0
var _rear_grip := 2.0
var _headlight: SpotLight3D
var _head_mat: StandardMaterial3D
var _tail_mat: StandardMaterial3D
var _flames: Array[MeshInstance3D] = []


func setup(s: Dictionary, color: Color, with_headlights := false) -> void:
	stats = s
	display_name = String(s["name"])
	body_color = color
	mass = float(s["mass"])
	max_speed_ms = float(s["max_speed"]) / 3.6
	var a := float(s["accel"])
	var h := float(s["handling"])
	accel = 3.4 + 5.2 * a
	steer_max = deg_to_rad(25.0 + 11.0 * h)
	grip = 1.45 + 0.85 * h
	_rear_grip = grip
	drive = String(s["drive"])

	center_of_mass_mode = RigidBody3D.CENTER_OF_MASS_MODE_CUSTOM
	center_of_mass = Vector3(0.0, 0.28, 0.05)
	collision_layer = 2
	collision_mask = 1 | 2
	can_sleep = false
	continuous_cd = true
	angular_damp = 0.4
	linear_damp = 0.02

	var shape := BoxShape3D.new()
	shape.size = Vector3(1.8, 0.6, 4.2)
	var cs := CollisionShape3D.new()
	cs.shape = shape
	cs.position = Vector3(0, 0.72, 0)
	add_child(cs)
	var cabin := BoxShape3D.new()
	cabin.size = Vector3(1.4, 0.45, 1.9)
	var cs2 := CollisionShape3D.new()
	cs2.shape = cabin
	cs2.position = Vector3(0, 1.2, -0.3)
	add_child(cs2)

	_build_body(String(s["style"]), color)
	_build_wheels()
	if with_headlights:
		_headlight = SpotLight3D.new()
		_headlight.spot_range = 55.0
		_headlight.spot_angle = 34.0
		_headlight.light_energy = 4.0
		_headlight.light_color = Color(1.0, 0.95, 0.85)
		_headlight.position = Vector3(0, 0.85, 2.3)
		_headlight.basis = Basis.looking_at(Vector3(0, -0.13, 1.0))
		_headlight.visible = false
		add_child(_headlight)


func set_lights(on: bool) -> void:
	if _headlight:
		_headlight.visible = on
	if _head_mat:
		_head_mat.emission_energy_multiplier = 3.0 if on else 0.6


func teleport(t: Transform3D) -> void:
	global_transform = t
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	_steer = 0.0
	air_time = 0.0


func is_flipped() -> bool:
	return global_basis.y.y < 0.35


# =========================================================================== physics
func _physics_process(delta: float) -> void:
	var b := global_basis
	var vel := linear_velocity
	var spd := vel.length()
	forward_speed = vel.dot(b.z)
	speed_kmh = spd * 3.6

	var contacts := 0
	for w in wheels:
		if w.is_in_contact():
			contacts += 1
	on_ground = contacts > 0
	air_time = 0.0 if on_ground else air_time + delta

	var flat_v := Vector3(vel.x, 0.0, vel.z)
	var flat_f := Vector3(b.z.x, 0.0, b.z.z)
	if flat_v.length() > 3.0 and flat_f.length() > 0.1 and forward_speed > 0.0:
		slip_angle = rad_to_deg(flat_f.normalized().angle_to(flat_v.normalized()))
	else:
		slip_angle = 0.0

	var throttle := in_throttle
	var brake_in := in_brake
	var hb := in_handbrake
	if locked:
		throttle = 0.0
		brake_in = 1.0
		hb = false

	# ---- nitro
	nitro_active = in_nitro and nitro > 0.02 and throttle > 0.1 and not locked
	if nitro_active:
		nitro = maxf(0.0, nitro - delta * 0.2)
	else:
		nitro = minf(1.0, nitro + delta * 0.045)
	var vmax := max_speed_ms * (1.15 if nitro_active else 1.0)
	var a := accel * power_mult * (1.55 if nitro_active else 1.0)

	# ---- motor / frână / marșarier
	var drive_force := 0.0   # N total
	var decel := 0.0         # m/s² cerută frânelor
	if throttle > 0.01:
		if forward_speed > -1.0:
			var r := clampf(forward_speed / vmax, 0.0, 1.2)
			var curve := clampf((1.0 - r) * 3.2, 0.0, 1.0) * (1.0 - 0.35 * r)
			drive_force = mass * a * curve * throttle
		else:
			decel = 9.0 * throttle
	if locked:
		decel = 14.0
	elif brake_in > 0.01:
		if forward_speed > 1.0:
			decel = maxf(decel, 11.0 * brake_in)
		elif throttle <= 0.01 and forward_speed > -REVERSE_MAX:
			drive_force = -mass * 3.8 * brake_in
	if throttle <= 0.01 and brake_in <= 0.01:
		decel = 0.7   # frână de motor

	var traction := 0
	for w in wheels:
		if w.use_as_traction:
			traction += 1
	var per_wheel := drive_force / maxf(1.0, traction)
	var step := 1.0 / float(Engine.physics_ticks_per_second)
	var brake_imp := mass * decel * step / 4.0
	for w in wheels:
		var rear := w.position.z < 0.0
		var ef := per_wheel if w.use_as_traction else 0.0
		if hb and rear:
			ef = 0.0
		w.engine_force = ef
		w.brake = brake_imp
		if hb and rear:
			w.brake = maxf(brake_imp, mass * 6.0 * step / 2.0)

	# ---- direcție (sensibilă la viteză)
	var speed_factor := lerpf(1.0, 0.3, clampf(spd / (max_speed_ms * 0.85), 0.0, 1.0))
	var target := -in_steer * steer_max * speed_factor
	if locked:
		target = 0.0
	_steer = move_toward(_steer, target, delta * 2.8)
	for w in wheels:
		if w.use_as_steering:
			w.steering = _steer

	# ---- aderență spate: frâna de mână / drift de putere
	var target_rear := grip
	if hb and spd > 4.0:
		target_rear = grip * 0.5
	elif slip_angle > 12.0 and throttle > 0.6 and spd > 12.0 and drive != "fwd":
		target_rear = grip * 0.82
	_rear_grip = move_toward(_rear_grip, target_rear, delta * (8.0 if target_rear < _rear_grip else 2.6))
	for w in wheels:
		if w.position.z < 0.0:
			w.wheel_friction_slip = _rear_grip

	# ---- asistență drift (arcade): peste ~28° de derapaj frânează rotația ca să nu facă spin
	if on_ground and spd > 5.0 and slip_angle > 28.0:
		var k := clampf((slip_angle - 28.0) / 22.0, 0.0, 1.0)
		apply_torque(Vector3.UP * (-angular_velocity.y) * mass * 3.0 * k)

	# ---- aerodinamică: rezistență + apăsare
	apply_central_force(-vel * spd * 0.32)
	if on_ground:
		apply_central_force(-b.y * spd * spd * 0.9)
	else:
		# în aer: îndreaptă ușor mașina ca să aterizeze pe roți
		var axis := b.y.cross(Vector3.UP)
		apply_torque(axis * mass * 3.0 - angular_velocity * mass * 0.4)

	_update_engine(delta, throttle, brake_in)
	_update_visuals(delta, brake_in)


func _update_engine(delta: float, throttle: float, brake_in: float) -> void:
	var target_rpm := 900.0
	if forward_speed < -0.5 and brake_in > 0.0 and not locked:
		gear = -1
		target_rpm = 1200.0 + absf(forward_speed) / REVERSE_MAX * 3500.0
	else:
		var r := clampf(absf(forward_speed) / max_speed_ms, 0.0, 1.0)
		var g := 1
		while g < 6 and r > GEAR_SPLITS[g]:
			g += 1
		gear = g
		var lo: float = GEAR_SPLITS[g - 1]
		var hi: float = GEAR_SPLITS[g]
		var t := clampf((r - lo) / (hi - lo), 0.0, 1.0)
		target_rpm = (1000.0 if g == 1 else 3200.0) + t * (6200.0 if g == 1 else 4000.0)
		target_rpm = maxf(target_rpm, 900.0 + throttle * 1800.0)
		if not on_ground:
			target_rpm = lerpf(target_rpm, 7600.0, throttle * 0.6)
	rpm = lerpf(rpm, clampf(target_rpm, 800.0, 7800.0), 1.0 - exp(-delta * 10.0))


func _update_visuals(_delta: float, brake_in: float) -> void:
	if _tail_mat:
		_tail_mat.emission_energy_multiplier = 3.5 if (brake_in > 0.05 or in_handbrake) else 0.9
	for f in _flames:
		f.visible = nitro_active
		if nitro_active:
			f.scale = Vector3.ONE * randf_range(0.8, 1.25)


# =========================================================================== build
func _paint(color: Color, rough: float, metal := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = rough
	m.metallic = metal
	return m


func _add_box(size: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	mi.position = pos
	add_child(mi)
	return mi


func _build_body(style: String, color: Color) -> void:
	var paint := _paint(color, 0.32, 0.15)
	var glass := _paint(Color(0.08, 0.1, 0.14), 0.1, 0.6)
	var dark := _paint(Color(0.07, 0.07, 0.08), 0.8)
	_head_mat = _paint(Color(1, 0.97, 0.85), 0.2)
	_head_mat.emission_enabled = true
	_head_mat.emission = Color(1, 0.95, 0.8)
	_head_mat.emission_energy_multiplier = 0.6
	_tail_mat = _paint(Color(0.9, 0.05, 0.05), 0.3)
	_tail_mat.emission_enabled = true
	_tail_mat.emission = Color(1, 0.05, 0.05)
	_tail_mat.emission_energy_multiplier = 0.9

	var blen := 4.1
	var wid := 1.8
	var ch_h := 0.5
	var ch_y := 0.68
	var cab := Vector3(1.48, 0.45, 1.9)
	var cab_z := -0.25
	match style:
		"hatch":
			blen = 3.8; wid = 1.72; ch_h = 0.55; cab = Vector3(1.5, 0.55, 2.0); cab_z = -0.45
		"coupe":
			blen = 4.2; wid = 1.8; ch_h = 0.5; cab = Vector3(1.44, 0.42, 1.8); cab_z = -0.3
		"muscle":
			blen = 4.5; wid = 1.86; ch_h = 0.58; cab = Vector3(1.5, 0.46, 1.85); cab_z = -0.55
		"hyper":
			blen = 4.4; wid = 1.96; ch_h = 0.42; ch_y = 0.62; cab = Vector3(1.3, 0.36, 1.7); cab_z = -0.15

	_add_box(Vector3(wid, ch_h, blen), Vector3(0, ch_y, 0), paint)
	var cab_y := ch_y + ch_h * 0.5 + cab.y * 0.5
	_add_box(cab, Vector3(0, cab_y, cab_z), glass)
	_add_box(Vector3(cab.x + 0.04, 0.07, cab.z * 0.78), Vector3(0, cab_y + cab.y * 0.5, cab_z - 0.05), paint)
	# stâlpi laterali ai caroseriei (dau impresia de ferestre)
	for s: float in [-1.0, 1.0]:
		_add_box(Vector3(0.05, cab.y, cab.z * 0.25), Vector3(s * (cab.x * 0.5 + 0.005), cab_y, cab_z - cab.z * 0.36), paint)
	# bare de protecție
	_add_box(Vector3(wid + 0.04, 0.22, 0.22), Vector3(0, ch_y - ch_h * 0.35, blen * 0.5), dark)
	_add_box(Vector3(wid + 0.04, 0.22, 0.22), Vector3(0, ch_y - ch_h * 0.35, -blen * 0.5), dark)
	# faruri / stopuri
	for s: float in [-1.0, 1.0]:
		_add_box(Vector3(0.38, 0.12, 0.06), Vector3(s * (wid * 0.5 - 0.3), ch_y + ch_h * 0.2, blen * 0.5 + 0.01), _head_mat)
		_add_box(Vector3(0.42, 0.12, 0.06), Vector3(s * (wid * 0.5 - 0.3), ch_y + ch_h * 0.2, -blen * 0.5 - 0.01), _tail_mat)
	match style:
		"coupe":
			_add_box(Vector3(wid * 0.9, 0.06, 0.35), Vector3(0, ch_y + ch_h * 0.5 + 0.28, -blen * 0.5 + 0.25), paint)
			for s: float in [-0.6, 0.6]:
				_add_box(Vector3(0.06, 0.25, 0.2), Vector3(s, ch_y + ch_h * 0.5 + 0.12, -blen * 0.5 + 0.25), dark)
		"muscle":
			_add_box(Vector3(0.6, 0.14, 0.9), Vector3(0, ch_y + ch_h * 0.5 + 0.07, blen * 0.25), dark)
			for s: float in [-1.0, 1.0]:
				_add_box(Vector3(0.22, 0.02, blen * 0.98), Vector3(s * 0.25, ch_y + ch_h * 0.5 + 0.005, 0), _paint(Color.WHITE, 0.4))
		"hyper":
			_add_box(Vector3(wid * 1.02, 0.07, 0.5), Vector3(0, ch_y + ch_h * 0.5 + 0.45, -blen * 0.5 + 0.3), dark)
			for s: float in [-0.7, 0.7]:
				_add_box(Vector3(0.06, 0.45, 0.25), Vector3(s, ch_y + ch_h * 0.5 + 0.2, -blen * 0.5 + 0.3), dark)
			for s: float in [-1.0, 1.0]:
				_add_box(Vector3(0.18, 0.3, 1.6), Vector3(s * (wid * 0.5 - 0.05), ch_y + 0.05, -0.6), dark)
	# flăcări nitro
	var flame_mat := _paint(Color(0.3, 0.6, 1.0), 0.2)
	flame_mat.emission_enabled = true
	flame_mat.emission = Color(0.35, 0.65, 1.0)
	flame_mat.emission_energy_multiplier = 6.0
	for s: float in [-0.45, 0.45]:
		var mi := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.0
		cm.bottom_radius = 0.12
		cm.height = 0.7
		cm.radial_segments = 8
		mi.mesh = cm
		mi.material_override = flame_mat
		mi.position = Vector3(s, ch_y - ch_h * 0.3, -blen * 0.5 - 0.4)
		mi.rotation = Vector3(-PI * 0.5, 0, 0)
		mi.visible = false
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)
		_flames.append(mi)


func _build_wheels() -> void:
	var tire := _paint(Color(0.06, 0.06, 0.06), 0.9)
	var rim := _paint(Color(0.75, 0.75, 0.78), 0.3, 0.8)
	var spots := [Vector3(0.82, 0.52, 1.32), Vector3(-0.82, 0.52, 1.32), Vector3(0.82, 0.52, -1.28), Vector3(-0.82, 0.52, -1.28)]
	for k in 4:
		var w := VehicleWheel3D.new()
		var p: Vector3 = spots[k]
		w.position = p
		var front := k < 2
		w.use_as_steering = front
		w.use_as_traction = drive == "awd" or (drive == "fwd" and front) or (drive == "rwd" and not front)
		w.wheel_radius = WHEEL_RADIUS
		w.wheel_rest_length = 0.22
		w.suspension_travel = 0.22
		w.suspension_stiffness = 38.0
		w.suspension_max_force = mass * 60.0
		w.damping_compression = 2.3
		w.damping_relaxation = 3.3
		w.wheel_friction_slip = grip
		w.wheel_roll_influence = 0.12
		var tm := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = WHEEL_RADIUS
		cyl.bottom_radius = WHEEL_RADIUS
		cyl.height = 0.28
		cyl.radial_segments = 14
		cyl.rings = 1
		tm.mesh = cyl
		tm.material_override = tire
		tm.rotation = Vector3(0, 0, PI * 0.5)
		w.add_child(tm)
		var rm := MeshInstance3D.new()
		var rc := CylinderMesh.new()
		rc.top_radius = 0.2
		rc.bottom_radius = 0.2
		rc.height = 0.3
		rc.radial_segments = 6
		rc.rings = 1
		rm.mesh = rc
		rm.material_override = rim
		rm.rotation = Vector3(0, 0, PI * 0.5)
		w.add_child(rm)
		add_child(w)
		wheels.append(w)
