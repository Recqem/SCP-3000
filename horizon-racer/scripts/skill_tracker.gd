class_name SkillTracker
extends Node
## Puncte de „skill” stil festival: drift și sărituri. Lanțul se încasează (bani + XP)
## după 1.6 s fără manevre.

signal chain_updated(label: String, points: int)
signal chain_banked(label: String, points: int, money: int, xp: int)

var car: Car
var _drift := 0.0
var _air := 0.0
var _idle := 0.0
var _jumps := 0


func reset() -> void:
	_drift = 0.0
	_air = 0.0
	_idle = 0.0
	_jumps = 0


func _physics_process(delta: float) -> void:
	if car == null or not is_instance_valid(car) or car.locked:
		return
	var active := false
	if car.on_ground and car.slip_angle > 14.0 and car.slip_angle < 95.0 and car.speed_kmh > 35.0:
		_drift += delta * car.speed_kmh * car.slip_angle * 0.06
		active = true
	if car.air_time > 0.35:
		if car.air_time - delta <= 0.35:
			_jumps += 1
		_air += delta * (150.0 + car.speed_kmh * 2.0)
		active = true
	_idle = 0.0 if active else _idle + delta
	var total := int(_drift + _air)
	if total <= 0:
		return
	var label := "DRIFT" if _drift >= _air else ("SALT" if _jumps <= 1 else "SALTURI x%d" % _jumps)
	if _idle < 1.6:
		chain_updated.emit(label, total)
	else:
		var money := total / 4
		var xp := total / 2
		GameData.add_rewards(money, xp)
		chain_banked.emit(label, total, money, xp)
		reset()
