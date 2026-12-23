class_name Minimap
extends Control
## Minimap rotit după direcția mașinii: drumuri, adversari, următorul checkpoint.

const SCALE := 0.42        # pixeli pe metru

var world: World
var player: Car
var others: Array[Car] = []
var target := Vector3.INF   # următorul checkpoint (INF = niciunul)


func _ready() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _process(_delta: float) -> void:
	if visible:
		queue_redraw()


func _draw() -> void:
	var s := size
	var c := s * 0.5
	draw_rect(Rect2(Vector2.ZERO, s), Color(0.1, 0.22, 0.12, 0.78))
	if world == null or player == null or not is_instance_valid(player):
		return
	var p := Vector2(player.global_position.x, player.global_position.z)
	var f := player.global_basis.z
	var ang := -PI * 0.5 - Vector2(f.x, f.z).angle()
	for k in world.minimap_lines.size():
		var line := world.minimap_lines[k]
		var pts := PackedVector2Array()
		pts.resize(line.size())
		for i in line.size():
			pts[i] = c + (line[i] - p).rotated(ang) * SCALE
		draw_polyline(pts, Color(0.15, 0.15, 0.17) if k == 0 else Color(0.3, 0.3, 0.32), 9.0 if k == 0 else 7.0)
		draw_polyline(pts, Color(0.85, 0.85, 0.85, 0.9) if k == 0 else Color(0.65, 0.65, 0.65, 0.8), 3.0)
	for o in others:
		if is_instance_valid(o):
			var q := c + (Vector2(o.global_position.x, o.global_position.z) - p).rotated(ang) * SCALE
			q = q.clamp(Vector2(6, 6), s - Vector2(6, 6))
			draw_circle(q, 6.0, Color.BLACK)
			draw_circle(q, 4.5, o.body_color)
	if target != Vector3.INF:
		var q := c + (Vector2(target.x, target.z) - p).rotated(ang) * SCALE
		q = q.clamp(Vector2(10, 10), s - Vector2(10, 10))
		draw_circle(q, 9.0, Color(0.0, 0.0, 0.0, 0.6))
		draw_circle(q, 7.0, Color(0.15, 0.85, 1.0))
	# jucătorul: săgeată în centru, mereu în sus
	var tri := PackedVector2Array([c + Vector2(0, -11), c + Vector2(8, 8), c + Vector2(0, 4), c + Vector2(-8, 8)])
	draw_colored_polygon(tri, Color(1.0, 0.55, 0.1))
	draw_polyline(PackedVector2Array([tri[0], tri[1], tri[2], tri[3], tri[0]]), Color.WHITE, 1.5, true)
	draw_rect(Rect2(Vector2.ZERO, s), Color(1, 1, 1, 0.35), false, 2.0)
