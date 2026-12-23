class_name DayNight
extends Node
## Ciclu zi/noapte: rotește DirectionalLight3D (soare / lună) și ajustează cerul, ceața
## și lumina ambientală. Aprinde farurile mașinii jucătorului noaptea.

signal lights_changed(on: bool)

var sun: DirectionalLight3D
var env: Environment
var sky_mat: ProceduralSkyMaterial
var time_of_day := 10.0       # ore (0-24)
var cycle_minutes := 8.0      # minute reale pentru o zi întreagă
var running := true
var night := false

const DAY_TOP := Color(0.22, 0.47, 0.88)
const DAY_HORIZON := Color(0.68, 0.8, 0.93)
const SUNSET_HORIZON := Color(1.0, 0.56, 0.3)
const SUNSET_TOP := Color(0.32, 0.36, 0.62)
const NIGHT_TOP := Color(0.01, 0.015, 0.05)
const NIGHT_HORIZON := Color(0.04, 0.06, 0.12)


func _process(delta: float) -> void:
	if running:
		time_of_day = fmod(time_of_day + delta * 24.0 / (cycle_minutes * 60.0), 24.0)
	apply()


func apply() -> void:
	if sun == null:
		return
	var angle := (time_of_day - 6.0) / 24.0 * TAU      # 0 = răsărit, PI/2 = amiază
	var elev := sin(angle)
	var day := smoothstep(-0.12, 0.25, elev)
	var sunset := clampf(1.0 - absf(elev) / 0.32, 0.0, 1.0)

	if elev > -0.05:
		sun.rotation = Vector3(-clampf(angle, 0.05, PI - 0.05), deg_to_rad(35.0), 0.0)
		sun.light_color = Color(1.0, 0.96, 0.9).lerp(Color(1.0, 0.6, 0.35), sunset)
		sun.light_energy = lerpf(0.0, 1.25, day)
		sun.shadow_enabled = true
	else:
		# luna
		var moon_angle := fposmod(angle - PI, TAU)
		sun.rotation = Vector3(-clampf(moon_angle, 0.2, PI - 0.2), deg_to_rad(215.0), 0.0)
		sun.light_color = Color(0.55, 0.65, 1.0)
		sun.light_energy = 0.18
		sun.shadow_enabled = false

	var top := NIGHT_TOP.lerp(DAY_TOP, day).lerp(SUNSET_TOP, sunset * 0.6)
	var hor := NIGHT_HORIZON.lerp(DAY_HORIZON, day).lerp(SUNSET_HORIZON, sunset * 0.75 * clampf(day + 0.3, 0.0, 1.0))
	if sky_mat:
		sky_mat.sky_top_color = top
		sky_mat.sky_horizon_color = hor
		sky_mat.ground_horizon_color = hor
		sky_mat.ground_bottom_color = top.darkened(0.4)
	if env:
		env.ambient_light_energy = lerpf(0.25, 1.0, day)
		env.fog_light_color = hor
		env.background_energy_multiplier = lerpf(0.6, 1.0, day)

	var is_night := day < 0.35
	if is_night != night:
		night = is_night
		lights_changed.emit(night)


func clock_text() -> String:
	var h := int(time_of_day)
	var m := int((time_of_day - h) * 60.0)
	return "%02d:%02d" % [h, m]
