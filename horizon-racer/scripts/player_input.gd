class_name PlayerInput
extends Node
## Combină tastatura / gamepad-ul cu controalele tactile și le trimite mașinii jucătorului.

var car: Car
var touch: TouchControls
var enabled := true


func _physics_process(_delta: float) -> void:
	if not enabled or car == null or not is_instance_valid(car):
		return
	var steer := Input.get_axis("steer_left", "steer_right")
	var gas := Input.get_action_strength("accelerate")
	var brk := Input.get_action_strength("brake")
	var hb := Input.is_action_pressed("handbrake")
	var nit := Input.is_action_pressed("nitro")
	if touch and touch.visible:
		steer = clampf(steer + touch.steer, -1.0, 1.0)
		gas = maxf(gas, touch.gas)
		brk = maxf(brk, touch.brake)
		hb = hb or touch.handbrake
		nit = nit or touch.nitro
	car.in_steer = steer
	car.in_throttle = gas
	car.in_brake = brk
	car.in_handbrake = hb
	car.in_nitro = nit
