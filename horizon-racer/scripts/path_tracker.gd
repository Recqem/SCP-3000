class_name PathTracker
extends RefCounted
## Urmărește progresul unei mașini pe un traseu închis (index + tur) pentru clasament.

var path: PackedVector3Array
var idx := 0
var lap := 0


func _init(p: PackedVector3Array, start_idx := 0) -> void:
	path = p
	idx = posmod(start_idx, p.size())
	# pornind în spatele liniei de start, primul trecut peste ea duce la turul 0
	lap = -1 if idx > p.size() / 2 else 0


func update(pos: Vector3) -> void:
	var n := path.size()
	var best := idx
	var best_d := INF
	for o in range(-5, 18):
		var i := posmod(idx + o, n)
		var d := pos.distance_squared_to(path[i])
		if d < best_d:
			best_d = d
			best = i
	if best < n * 0.25 and idx > n * 0.75:
		lap += 1
	elif best > n * 0.75 and idx < n * 0.25:
		lap -= 1
	idx = best


func progress() -> float:
	return float(lap * path.size() + idx)
