@tool
extends Node3D
## Switches meshes named *_LOD0, *_LOD1, *_LOD2, *_LOD3 by camera distance (GeometryInstance3D visibility ranges).
## Attach to the root of an instanced GLB or to any parent node.
@export var distances: PackedFloat32Array = [6.0, 14.0]
## 0 = never culled
@export var cull_distance := 0.0

func _ready() -> void:
	apply()

func apply() -> void:
	var by_base := {}
	for n in find_children("*", "GeometryInstance3D", true, false):
		var i := String(n.name).rfind("_LOD")
		if i < 0:
			continue
		var base := String(n.name).substr(0, i)
		if not by_base.has(base):
			by_base[base] = []
		by_base[base].append([int(String(n.name).substr(i + 4)), n])
	for base in by_base:
		var levels: Array = by_base[base]
		levels.sort_custom(func(a, b): return a[0] < b[0])
		# Godot measures the range to the centre of the AABB. All LODs share one box and have no margins,
		# so exactly one level is visible at any distance (no holes, no double drawing).
		var box := AABB()
		for k in levels.size():
			var g: GeometryInstance3D = levels[k][1]
			var bb: AABB = (g as MeshInstance3D).mesh.get_aabb() if g is MeshInstance3D and g.mesh else g.get_aabb()
			if g is MeshInstance3D and g.skin:
				bb = bb.grow(0.5) # room for animation
			box = bb if k == 0 else box.merge(bb)
		for k in levels.size():
			var g: GeometryInstance3D = levels[k][1]
			var last := k == levels.size() - 1
			g.custom_aabb = box
			g.visibility_range_begin = 0.0 if k == 0 else distances[mini(k - 1, distances.size() - 1)]
			g.visibility_range_end = cull_distance if last else distances[mini(k, distances.size() - 1)]
			g.visibility_range_begin_margin = 0.0
			g.visibility_range_end_margin = 0.0
