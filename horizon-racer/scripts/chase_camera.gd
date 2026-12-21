class_name ChaseCamera
extends Camera3D
## Cameră third-person care urmărește mașina (3 moduri) + mod orbită pentru meniu/garaj.

const MODES := [Vector2(6.2, 2.2), Vector2(9.5, 3.4), Vector2.ZERO]  # (distanță, înălțime); 2 = capotă

var target: Car
var world: World
var mode := 0
var orbit := false
var orbit_center := Vector3.ZERO
var _orbit_angle := 0.6
var _dir := Vector3.BACK


func follow(car: Car) -> void:
	target = car
	orbit = false
	h_offset = 0.0
	if car:
		_dir = _flat(car.global_basis.z)
		global_position = car.global_position - _dir * 8.0 + Vector3.UP * 3.0
		look_at(car.global_position + Vector3.UP, Vector3.UP)


func start_orbit(center: Vector3) -> void:
	orbit = true
	target = null
	orbit_center = center
	h_offset = -2.6
	fov = 55.0


func cycle_mode() -> void:
	mode = (mode + 1) % MODES.size()


func _flat(v: Vector3) -> Vector3:
	v.y = 0.0
	return v.normalized() if v.length() > 0.001 else Vector3.BACK


func _physics_process(delta: float) -> void:
	if orbit:
		_orbit_angle += delta * 0.25
		var p := orbit_center + Vector3(cos(_orbit_angle) * 7.5, 2.4, sin(_orbit_angle) * 7.5)
		global_position = p
		look_at(orbit_center + Vector3.UP * 0.6, Vector3.UP)
		return
	if target == null or not is_instance_valid(target):
		return
	var tpos := target.global_position
	var fwd := _flat(target.global_basis.z)
	var vel := target.linear_velocity
	vel.y = 0.0
	var desired_dir := fwd
	if vel.length() > 4.0 and vel.dot(fwd) > 0.0:
		desired_dir = fwd.lerp(vel.normalized(), 0.4).normalized()
	_dir = _dir.lerp(desired_dir, 1.0 - exp(-4.0 * delta)).normalized()

	var speed_t := clampf(target.speed_kmh / 260.0, 0.0, 1.0)
	var target_fov := 68.0 + speed_t * 14.0 + (10.0 if target.nitro_active else 0.0)
	fov = lerpf(fov, target_fov, 1.0 - exp(-3.0 * delta))

	if mode == 2:
		var hood := target.global_transform * Transform3D(Basis(Vector3.UP, PI), Vector3(0, 1.3, 0.4))
		global_transform = hood
		return

	var m: Vector2 = MODES[mode]
	var dist := m.x + speed_t * 1.5
	var desired := tpos - _dir * dist + Vector3.UP * m.y
	if world:
		desired.y = maxf(desired.y, world.height_at(desired.x, desired.z) + 1.0)
	if global_position.distance_to(desired) > 40.0:
		global_position = desired
	else:
		global_position = global_position.lerp(desired, 1.0 - exp(-12.0 * delta))
	look_at(tpos + Vector3.UP * 1.1 + _dir * 2.5, Vector3.UP)
