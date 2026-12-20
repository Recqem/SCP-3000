extends Node3D
## Viewer for the SCP-3000 head model.
##
## Loads the GLB from MODEL_PATH when it exists, otherwise shows a simple
## placeholder so the scene runs before the model is downloaded.
## Drag (one finger or mouse) orbits the camera, pinch or the wheel zooms,
## and after a few idle seconds the camera slowly circles the head.

const MODEL_PATH := "res://assets/models/scp3000_head.glb"
const FIT_SIZE := 1.5          ## Longest side of the model after fitting, in metres.
const MIN_DISTANCE := 1.0
const MAX_DISTANCE := 5.0
const IDLE_BEFORE_AUTO_ROTATE := 3.0

@export var auto_rotate_speed := 0.15  ## Radians per second.
@export var sway_amount := 0.04        ## Idle "breathing" sway, radians.
@export var drag_sensitivity := 0.008

@onready var _pivot: Node3D = $Pivot
@onready var _model_root: Node3D = $Pivot/ModelRoot
@onready var _cam_yaw: Node3D = $CameraYaw
@onready var _cam_pitch: Node3D = $CameraYaw/CameraPitch
@onready var _camera: Camera3D = $CameraYaw/CameraPitch/Camera3D
@onready var _status: Label = $UI/Status

var _yaw := 0.6
var _pitch := -0.15
var _distance := 2.4
var _touches := {}
var _pinch_start := 0.0
var _distance_at_pinch := 0.0
var _idle := 0.0
var _time := 0.0


func _ready() -> void:
	var model := _load_model()
	_model_root.add_child(model)
	_fit_to_view(model)
	_apply_camera()


func _load_model() -> Node3D:
	if ResourceLoader.exists(MODEL_PATH):
		var scene := load(MODEL_PATH) as PackedScene
		if scene:
			_status.text = "SCP-3000: модель загружена"
			return scene.instantiate() as Node3D
	_status.text = "Модель не найдена: положите GLB в " + MODEL_PATH
	return _make_placeholder()


## Scales and centres the model so any export size fits the camera framing.
func _fit_to_view(model: Node3D) -> void:
	var acc: Array = [null]
	_collect_aabb(model, acc)
	if acc[0] == null:
		return
	var box: AABB = acc[0]
	var longest := box.get_longest_axis_size()
	if longest <= 0.0:
		return
	var s := FIT_SIZE / longest
	_model_root.scale = Vector3.ONE * s
	_model_root.position = -box.get_center() * s


func _collect_aabb(node: Node, acc: Array) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		var box: AABB = mi.global_transform * mi.get_aabb()
		acc[0] = box if acc[0] == null else (acc[0] as AABB).merge(box)
	for child in node.get_children():
		_collect_aabb(child, acc)


func _make_placeholder() -> Node3D:
	var root := Node3D.new()
	root.name = "Placeholder"

	var skin := StandardMaterial3D.new()
	skin.albedo_color = Color(0.42, 0.45, 0.27)
	skin.roughness = 0.45
	var head := MeshInstance3D.new()
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.28
	capsule.height = 1.4
	head.mesh = capsule
	head.rotation_degrees = Vector3(0, 0, 90)
	head.material_override = skin
	root.add_child(head)

	var eye_mat := StandardMaterial3D.new()
	eye_mat.albedo_color = Color(0.95, 0.95, 0.92)
	eye_mat.emission_enabled = true
	eye_mat.emission = Color(0.6, 0.6, 0.58)
	for side in [-1.0, 1.0]:
		var eye := MeshInstance3D.new()
		var sphere := SphereMesh.new()
		sphere.radius = 0.045
		sphere.height = 0.09
		eye.mesh = sphere
		eye.material_override = eye_mat
		eye.position = Vector3(0.38, 0.12, 0.22 * side)
		root.add_child(eye)
	return root


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed:
			_touches[event.index] = event.position
		else:
			_touches.erase(event.index)
		_start_pinch_if_needed()
		_idle = 0.0
	elif event is InputEventScreenDrag:
		_touches[event.index] = event.position
		if _touches.size() == 1:
			_orbit(event.relative)
		elif _touches.size() == 2 and _pinch_start > 0.0:
			var points: Array = _touches.values()
			var d: float = (points[0] as Vector2).distance_to(points[1])
			_distance = clampf(_distance_at_pinch * _pinch_start / maxf(d, 1.0), MIN_DISTANCE, MAX_DISTANCE)
		_idle = 0.0
	elif event is InputEventMouseMotion and (event.button_mask & MOUSE_BUTTON_MASK_LEFT):
		_orbit(event.relative)
		_idle = 0.0
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_distance = clampf(_distance * 0.9, MIN_DISTANCE, MAX_DISTANCE)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_distance = clampf(_distance * 1.1, MIN_DISTANCE, MAX_DISTANCE)
		_idle = 0.0


func _start_pinch_if_needed() -> void:
	if _touches.size() == 2:
		var points: Array = _touches.values()
		_pinch_start = (points[0] as Vector2).distance_to(points[1])
		_distance_at_pinch = _distance
	else:
		_pinch_start = 0.0


func _orbit(relative: Vector2) -> void:
	_yaw -= relative.x * drag_sensitivity
	_pitch = clampf(_pitch - relative.y * drag_sensitivity, -1.2, 1.2)


func _process(delta: float) -> void:
	_time += delta
	_idle += delta
	if _idle > IDLE_BEFORE_AUTO_ROTATE:
		_yaw += auto_rotate_speed * delta
	# Slow underwater sway; cheap, no skeleton needed.
	_pivot.rotation.z = sin(_time * 0.7) * sway_amount
	_pivot.rotation.y = sin(_time * 0.43) * sway_amount * 0.6
	_pivot.position.y = sin(_time * 0.5) * 0.03
	_apply_camera()


func _apply_camera() -> void:
	_cam_yaw.rotation.y = _yaw
	_cam_pitch.rotation.x = _pitch
	_camera.position = Vector3(0, 0, _distance)
