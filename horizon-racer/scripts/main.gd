extends Node
## Punctul de intrare: construiește lumea, lumina, mediul, camera, HUD-ul și meniul,
## apoi comută între stări: meniu/garaj, mod liber și cursă.

const AI_COLORS := [Color(0.95, 0.85, 0.15), Color(0.6, 0.2, 0.85), Color(0.92, 0.92, 0.95), Color(0.1, 0.1, 0.12)]
const RACE_LAPS := 2

var world: World
var sun: DirectionalLight3D
var day_night: DayNight
var camera: ChaseCamera
var hud: HUD
var menu: Menu
var audio: EngineAudio
var skill: SkillTracker
var player_input: PlayerInput

var player: Car
var showroom_car: Car
var ai_cars: Array[Car] = []
var race: RaceManager
var mode := "menu"
var last_difficulty := 1
var _player_flip := 0.0


func _ready() -> void:
	world = World.new()
	world.name = "World"
	add_child(world)
	world.build()
	_setup_environment()

	camera = ChaseCamera.new()
	camera.world = world
	camera.far = 900.0
	add_child(camera)
	camera.make_current()

	audio = EngineAudio.new()
	add_child(audio)
	skill = SkillTracker.new()
	add_child(skill)
	player_input = PlayerInput.new()
	add_child(player_input)

	hud = HUD.new()
	add_child(hud)
	hud.world = world
	hud.day_night = day_night
	player_input.touch = hud.touch
	hud.pause_pressed.connect(_on_pause)
	hud.resume_pressed.connect(_on_resume)
	hud.menu_pressed.connect(_enter_menu)
	hud.retry_pressed.connect(func() -> void: start_race(last_difficulty))
	hud.reset_pressed.connect(_reset_player)
	hud.camera_pressed.connect(func() -> void: camera.cycle_mode())

	skill.chain_updated.connect(func(label: String, pts: int) -> void: hud.show_skill(label, pts))
	skill.chain_banked.connect(func(label: String, pts: int, money: int, _xp: int) -> void: hud.show_skill(label, pts, true, money))

	menu = Menu.new()
	add_child(menu)
	menu.start_race.connect(start_race)
	menu.start_free_roam.connect(start_free_roam)
	menu.preview_car.connect(_show_showroom_car)

	day_night.lights_changed.connect(_on_lights_changed)
	_enter_menu()


func _setup_environment() -> void:
	sun = DirectionalLight3D.new()
	sun.name = "Sun"
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 140.0
	sun.shadow_blur = 1.5
	add_child(sun)

	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sun_angle_max = 25.0
	sky_mat.sun_curve = 0.1
	var sky := Sky.new()
	sky.sky_material = sky_mat
	sky.radiance_size = Sky.RADIANCE_SIZE_64
	sky.process_mode = Sky.PROCESS_MODE_INCREMENTAL

	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_white = 6.0
	env.fog_enabled = true
	env.fog_density = 0.0016
	env.fog_sky_affect = 0.25
	env.glow_enabled = true
	env.glow_intensity = 0.6
	env.glow_bloom = 0.05
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)

	day_night = DayNight.new()
	day_night.sun = sun
	day_night.env = env
	day_night.sky_mat = sky_mat
	add_child(day_night)
	day_night.apply()


# =========================================================================== sessions
func _clear_session() -> void:
	get_tree().paused = false
	if race and is_instance_valid(race):
		race.queue_free()
	race = null
	hud.race = null
	for c in ai_cars:
		if is_instance_valid(c):
			c.queue_free()
	ai_cars.clear()
	if player and is_instance_valid(player):
		player.queue_free()
	player = null
	if showroom_car and is_instance_valid(showroom_car):
		showroom_car.queue_free()
	showroom_car = null
	player_input.car = null
	player_input.enabled = true
	skill.car = null
	skill.reset()
	audio.car = null
	hud.player = null


func _spawn_car(stats: Dictionary, color: Color, t: Transform3D, headlights: bool) -> Car:
	var car := Car.new()
	car.setup(stats, color, headlights)
	add_child(car)
	car.global_transform = t
	car.set_lights(day_night.night)
	return car


func _enter_menu() -> void:
	_clear_session()
	mode = "menu"
	hud.set_mode("hidden")
	menu.show_main()
	day_night.running = false
	day_night.time_of_day = 17.0
	day_night.apply()
	_show_showroom_car(GameData.selected)


func _show_showroom_car(id: String) -> void:
	if mode != "menu":
		return
	if showroom_car and is_instance_valid(showroom_car):
		showroom_car.queue_free()
	var stats := GameData.get_car(id)
	showroom_car = _spawn_car(stats, stats["color"], world.showroom_transform, false)
	showroom_car.locked = true
	camera.start_orbit(world.showroom_transform.origin)


func start_free_roam() -> void:
	_clear_session()
	mode = "free"
	menu.visible = false
	var stats := GameData.get_car(GameData.selected)
	player = _spawn_car(stats, stats["color"], world.spawn_transform, true)
	_attach_player()
	day_night.time_of_day = 9.0
	day_night.running = true
	day_night.apply()
	hud.set_mode("free")
	hud.flash("MOD LIBER – explorează, driftează, sari de pe rampe!", 3.5)


func start_race(difficulty: int) -> void:
	_clear_session()
	mode = "race"
	last_difficulty = difficulty
	menu.visible = false
	day_night.running = false
	day_night.time_of_day = 17.4
	day_night.apply()

	race = RaceManager.new()
	race.world = world
	add_child(race)

	var stats := GameData.get_car(GameData.selected)
	player = _spawn_car(stats, stats["color"], race.grid_slot(3), true)
	# adversari: mașini apropiate ca performanță de cea a jucătorului
	var my_idx := GameData.car_index(GameData.selected)
	var picks: Array[int] = [maxi(my_idx - 1, 0), my_idx, mini(my_idx + 1, GameData.CARS.size() - 1)]
	if difficulty == 0:
		picks = [maxi(my_idx - 1, 0), maxi(my_idx - 1, 0), my_idx]
	for k in 3:
		var s: Dictionary = GameData.CARS[picks[k]]
		ai_cars.append(_spawn_car(s, AI_COLORS[k], race.grid_slot(k), false))
	race.setup(world, player, ai_cars, RACE_LAPS, difficulty)
	race.finished.connect(_on_race_finished)
	race.message.connect(func(t: String) -> void: hud.flash(t, 1.6))
	_attach_player()
	hud.race = race
	hud.set_mode("race")


func _attach_player() -> void:
	player_input.car = player
	player_input.enabled = true
	skill.car = player
	audio.car = player
	hud.player = player
	camera.follow(player)
	camera.fov = 70.0


func _on_race_finished(result: Dictionary) -> void:
	# pilot automat pentru mașina jucătorului după linia de sosire
	player_input.enabled = false
	var auto := AIDriver.new()
	auto.setup(player, world.loop_points, race.player_tracker.idx, 0.8, 0.8)
	auto.world = world
	player.add_child(auto)
	skill.car = null
	hud.show_results(result)


# =========================================================================== events
func _on_pause() -> void:
	if mode == "menu":
		return
	get_tree().paused = true
	hud.show_pause(true)


func _on_resume() -> void:
	get_tree().paused = false
	hud.show_pause(false)


func _on_lights_changed(on: bool) -> void:
	for c in [player, showroom_car] + ai_cars:
		if c and is_instance_valid(c):
			(c as Car).set_lights(on)


func _reset_player() -> void:
	if player == null or not is_instance_valid(player) or get_tree().paused:
		return
	if race and not race.done:
		player.teleport(race.respawn_transform())
	else:
		player.teleport(world.nearest_road_transform(player.global_position, player.global_basis.z))
	_player_flip = 0.0


func _physics_process(delta: float) -> void:
	if player == null or not is_instance_valid(player):
		return
	# repunere automată: în apă sau răsturnat
	if player.global_position.y < World.WATER_LEVEL - 0.6 or player.global_position.y < -50.0:
		hud.flash("Ai ajuns în apă!", 1.5)
		_reset_player()
		return
	_player_flip = _player_flip + delta if (player.is_flipped() and player.speed_kmh < 10.0) else 0.0
	if _player_flip > 2.5:
		_reset_player()
