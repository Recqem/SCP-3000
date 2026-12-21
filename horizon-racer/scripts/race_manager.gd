class_name RaceManager
extends Node3D
## Mod cursă: grilă de start, numărătoare inversă, checkpoint-uri în ordine, ture,
## clasament live față de 3 adversari AI și calculul recompenselor la final.

signal finished(result: Dictionary)
signal message(text: String)

const CP_COUNT := 10
const REWARD_MONEY := [6000, 3500, 2000, 800]
const REWARD_XP := [900, 600, 350, 150]

var world: World
var path: PackedVector3Array
var player: Car
var drivers: Array[AIDriver] = []
var laps := 2
var difficulty := 1
var player_tracker: PathTracker

var cp_idx: Array[int] = []
var gates: Array[Node3D] = []
var next_cp := 0
var laps_done := 0
var lap_started := false
var countdown := 4.0
var running := false
var done := false
var race_time := 0.0
var lap_start_time := 0.0
var best_lap := 0.0
var place := 4

var _gate_mat_next: StandardMaterial3D
var _gate_mat_later: StandardMaterial3D
var _last_count := -1


func grid_slot(slot: int) -> Transform3D:
	var n := world.loop_points.size()
	var row := slot / 2
	var lat := 3.2 if slot % 2 == 0 else -3.2
	return World.path_transform(world.loop_points, n - 5 - row * 5 - (slot % 2) * 2, lat, 0.7)


func setup(w: World, p: Car, ai_cars: Array[Car], lap_count: int, diff: int) -> void:
	world = w
	path = w.loop_points
	player = p
	laps = lap_count
	difficulty = diff
	var n := path.size()
	_gate_mat_next = _glow(Color(0.15, 0.85, 1.0), 2.5)
	_gate_mat_later = _glow(Color(1.0, 0.65, 0.1), 0.8)
	for k in CP_COUNT:
		cp_idx.append(int(round(float(k) * n / CP_COUNT)) % n)
		gates.append(_make_gate(k))

	player_tracker = PathTracker.new(path, n - 15)
	player.locked = true
	for car in ai_cars:
		var d := AIDriver.new()
		var start := int(round(n - 5 - (drivers.size() / 2) * 5))
		d.setup(car, path, start, GameData.DIFFICULTY_AI_SKILL[diff], GameData.DIFFICULTY_AI_POWER[diff])
		d.rival_tracker = player_tracker
		d.world = world
		car.add_child(d)
		car.locked = true
		drivers.append(d)
	_update_gates()


func _glow(c: Color, energy: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.emission_enabled = true
	m.emission = c
	m.emission_energy_multiplier = energy
	return m


func _make_gate(k: int) -> Node3D:
	var g := Node3D.new()
	g.transform = World.path_transform(path, cp_idx[k], 0.0, 0.0)
	add_child(g)
	var half := World.ROAD_HALF + 1.0
	var parts := Node3D.new()
	parts.name = "Parts"
	g.add_child(parts)
	if k != 0:   # poarta 0 = arcul de start/sosire din lume
		for s: float in [1.0, -1.0]:
			var pillar := MeshInstance3D.new()
			var bm := BoxMesh.new()
			bm.size = Vector3(0.5, 6.0, 0.5)
			pillar.mesh = bm
			pillar.position = Vector3(s * half, 3.0, 0)
			parts.add_child(pillar)
		var banner := MeshInstance3D.new()
		var bb := BoxMesh.new()
		bb.size = Vector3(half * 2.0 + 0.5, 0.7, 0.25)
		banner.mesh = bb
		banner.position = Vector3(0, 6.0, 0)
		parts.add_child(banner)
	var area := Area3D.new()
	area.collision_layer = 0
	area.collision_mask = 2
	area.monitorable = false
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(half * 2.0 + 4.0, 9.0, 4.0)
	cs.shape = box
	cs.position = Vector3(0, 3.5, 0)
	area.add_child(cs)
	g.add_child(area)
	area.body_entered.connect(_on_gate.bind(k))
	return g


func _update_gates() -> void:
	for k in gates.size():
		var parts := gates[k].get_node("Parts") as Node3D
		var is_next := k == next_cp and not done
		var is_later := k == (next_cp + 1) % CP_COUNT and not done
		parts.visible = is_next or is_later
		for child in parts.get_children():
			(child as MeshInstance3D).material_override = _gate_mat_next if is_next else _gate_mat_later


func next_gate_position() -> Vector3:
	return path[cp_idx[next_cp]]


func _on_gate(body: Node3D, k: int) -> void:
	if done or not running or body != player or k != next_cp:
		return
	if k == 0:
		if lap_started:
			var lap_time := race_time - lap_start_time
			if best_lap == 0.0 or lap_time < best_lap:
				best_lap = lap_time
			laps_done += 1
			lap_start_time = race_time
			if laps_done >= laps:
				_finish()
				return
			message.emit("TURUL %d / %d" % [laps_done + 1, laps] if laps_done + 1 < laps else "ULTIMUL TUR!")
		else:
			lap_started = true
			lap_start_time = race_time
	else:
		message.emit("CHECKPOINT  %s" % format_time(race_time))
	next_cp = (k + 1) % CP_COUNT
	_update_gates()


func _process(delta: float) -> void:
	if countdown > 0.0:
		countdown -= delta
		var c := int(ceil(countdown))
		if c != _last_count:
			_last_count = c
		if countdown <= 0.0:
			running = true
			player.locked = false
			for d in drivers:
				d.car.locked = false
	if running and not done:
		race_time += delta
	if player and is_instance_valid(player):
		player_tracker.update(player.global_position)
	if not done:
		place = compute_place()


func compute_place() -> int:
	var p := player_tracker.progress()
	var ahead := 0
	for d in drivers:
		if d.tracker.progress() > p:
			ahead += 1
	return ahead + 1


func current_lap() -> int:
	return clampi(laps_done + 1, 1, laps)


func respawn_transform() -> Transform3D:
	player_tracker.idx = world.safe_loop_index(player_tracker.idx)
	return World.path_transform(path, player_tracker.idx, 0.0, 0.8)


func _finish() -> void:
	done = true
	running = false
	place = compute_place()
	_update_gates()
	var mult: float = GameData.DIFFICULTY_REWARD[difficulty]
	var money := int(REWARD_MONEY[place - 1] * mult * laps / 2.0)
	var xp := int(REWARD_XP[place - 1] * mult * laps / 2.0)
	var record := GameData.record_time(difficulty, race_time)
	var levels := GameData.add_rewards(money, xp)
	finished.emit({
		"place": place, "time": race_time, "best_lap": best_lap, "money": money, "xp": xp,
		"record": record, "levels": levels, "difficulty": difficulty,
	})


static func format_time(t: float) -> String:
	var m := int(t / 60.0)
	var s := fmod(t, 60.0)
	return "%02d:%05.2f" % [m, s]
