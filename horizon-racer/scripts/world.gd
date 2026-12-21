class_name World
extends Node3D
## Lume open-world generată procedural: dealuri low-poly, un circuit închis (traseul cursei),
## două drumuri care traversează harta, un sat, un lac, copaci, stânci și rampe.

const MAP_HALF := 500.0
const GRID := 125                 # celule de teren pe latură (8 m fiecare)
const ROAD_HALF := 7.0            # jumătate din lățimea drumului
const ROAD_STEP := 5.0            # distanța dintre punctele de pe drum
const WATER_LEVEL := 1.0
const SEG_CELL := 64.0            # celula grilei spațiale pentru distanța la drum

var loop_points := PackedVector3Array()          # circuitul (închis)
var roads: Array[PackedVector3Array] = []        # toate drumurile, circuitul primul
var roads_closed: Array[bool] = []
var minimap_lines: Array[PackedVector2Array] = []
var village_center := Vector2.ZERO
var loop_ramp_indices := PackedInt32Array()   # rampele de pe circuit (de evitat la repunere)
var spawn_transform := Transform3D.IDENTITY
var showroom_transform := Transform3D.IDENTITY

var _noise := FastNoiseLite.new()
var _detail := FastNoiseLite.new()
var _heights := PackedFloat32Array()
var _road_d := PackedFloat32Array()
var _cell := 8.0
var _seg_grid := {}
var _seg_a := PackedVector2Array()
var _seg_b := PackedVector2Array()
var _rng := RandomNumberGenerator.new()
var _occupied: Array[Vector3] = []   # x, z, rază (pentru a evita suprapunerea obiectelor)


func build(seed_value := 20261221) -> void:
	_rng.seed = seed_value
	_noise.seed = seed_value
	_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_noise.frequency = 0.0042
	_noise.fractal_octaves = 3
	_detail.seed = seed_value + 7
	_detail.frequency = 0.03

	_make_roads()
	_build_seg_grid()
	_build_terrain()
	_build_water()
	_build_roads_mesh()
	_build_start_gantry()
	_build_ramps()
	_build_village()
	_build_trees_and_rocks()

	spawn_transform = path_transform(loop_points, loop_points.size() - 8, 0.0)
	showroom_transform = path_transform(loop_points, loop_points.size() - 22, 0.0)


# =========================================================================== heights
## Câmpul de înălțime pe care stau drumurile: dealuri line, cu pante sub ~18%.
func road_height(x: float, z: float) -> float:
	return 16.0 + 5.0 * sin(x * 0.011) + 4.5 * cos(z * 0.0095 + 1.0) + 2.5 * sin((x + z) * 0.017)


func _compute_height(x: float, z: float, road_d: float) -> float:
	var base := road_height(x, z)
	var f := smoothstep(ROAD_HALF + 5.0, ROAD_HALF + 42.0, road_d)
	var n := _noise.get_noise_2d(x, z) * 42.0 + _detail.get_noise_2d(x, z) * 2.5
	var edge := maxf(absf(x), absf(z))
	var border := smoothstep(395.0, MAP_HALF, edge) * 75.0
	return base + f * n + border


## Înălțimea terenului (interpolată exact ca triunghiurile mesh-ului).
func height_at(x: float, z: float) -> float:
	var n := GRID + 1
	var gx := clampf((x + MAP_HALF) / _cell, 0.0, GRID - 0.001)
	var gz := clampf((z + MAP_HALF) / _cell, 0.0, GRID - 0.001)
	var i := int(gx)
	var j := int(gz)
	var fx := gx - i
	var fz := gz - j
	var h00 := _heights[j * n + i]
	var h10 := _heights[j * n + i + 1]
	var h01 := _heights[(j + 1) * n + i]
	var h11 := _heights[(j + 1) * n + i + 1]
	if fx + fz <= 1.0:
		return h00 + (h10 - h00) * fx + (h01 - h00) * fz
	return h11 + (h01 - h11) * (1.0 - fx) + (h10 - h11) * (1.0 - fz)


# =========================================================================== roads
func _make_roads() -> void:
	var raw := PackedVector2Array()
	var count := 720
	for i in count:
		var a := TAU * float(i) / count
		var r := 285.0 + 40.0 * sin(3.0 * a + 0.6) + 16.0 * cos(5.0 * a) + 14.0 * sin(2.0 * a + 1.3)
		raw.append(Vector2(cos(a) * r, sin(a) * r * 0.92))
	loop_points = _resample(raw, true)
	roads.append(loop_points)
	roads_closed.append(true)

	# Două drumuri care traversează harta: est-vest și nord-sud, legate de circuit.
	var east := _loop_extreme(Vector2(1, 0))
	var west := _loop_extreme(Vector2(-1, 0))
	var north := _loop_extreme(Vector2(0, -1))
	var south := _loop_extreme(Vector2(0, 1))
	var ew := PackedVector2Array()
	var ns := PackedVector2Array()
	var steps := 120
	for i in steps + 1:
		var t := float(i) / steps
		ew.append(west.lerp(east, t) + Vector2(0.0, 38.0 * sin(t * TAU)))
		ns.append(north.lerp(south, t) + Vector2(30.0 * sin(t * TAU + 0.4) * sin(t * PI), 0.0))
	roads.append(_resample(ew, false))
	roads_closed.append(false)
	roads.append(_resample(ns, false))
	roads_closed.append(false)

	# centrul satului = intersecția celor două drumuri transversale
	var best := INF
	for p in roads[1]:
		for q in roads[2]:
			var d := Vector2(p.x, p.z).distance_squared_to(Vector2(q.x, q.z))
			if d < best:
				best = d
				village_center = Vector2(p.x, p.z)

	for r in roads.size():
		var line := PackedVector2Array()
		var pts := roads[r]
		for i in range(0, pts.size(), 2):
			line.append(Vector2(pts[i].x, pts[i].z))
		if roads_closed[r]:
			line.append(line[0])
		else:
			line.append(Vector2(pts[pts.size() - 1].x, pts[pts.size() - 1].z))
		minimap_lines.append(line)


func _loop_extreme(dir: Vector2) -> Vector2:
	var best := -INF
	var res := Vector2.ZERO
	for p in loop_points:
		var v := Vector2(p.x, p.z)
		var s := v.normalized().dot(dir)
		if s > best:
			best = s
			res = v
	return res


func _resample(raw: PackedVector2Array, closed: bool) -> PackedVector3Array:
	var pts := raw.duplicate()
	if closed:
		pts.append(raw[0])
	var out := PackedVector3Array()
	out.append(_to3(pts[0]))
	var since := 0.0
	for i in range(pts.size() - 1):
		var a := pts[i]
		var b := pts[i + 1]
		var seg := a.distance_to(b)
		if seg <= 0.0001:
			continue
		var t := 0.0
		while since + (seg - t) >= ROAD_STEP:
			t += ROAD_STEP - since
			out.append(_to3(a.lerp(b, t / seg)))
			since = 0.0
		since += seg - t
	if closed:
		if out[out.size() - 1].distance_to(out[0]) < ROAD_STEP * 0.6:
			out.remove_at(out.size() - 1)
	elif since > 1.0:
		out.append(_to3(pts[pts.size() - 1]))
	return out


func _to3(p: Vector2) -> Vector3:
	return Vector3(p.x, road_height(p.x, p.y), p.y)


func _build_seg_grid() -> void:
	for r in roads.size():
		var pts := roads[r]
		var cnt := pts.size()
		var segs := cnt if roads_closed[r] else cnt - 1
		for i in segs:
			var a := Vector2(pts[i].x, pts[i].z)
			var b3 := pts[(i + 1) % cnt]
			var b := Vector2(b3.x, b3.z)
			var id := _seg_a.size()
			_seg_a.append(a)
			_seg_b.append(b)
			var m := (a + b) * 0.5
			var key := Vector2i(floori(m.x / SEG_CELL), floori(m.y / SEG_CELL))
			if not _seg_grid.has(key):
				_seg_grid[key] = []
			(_seg_grid[key] as Array).append(id)


## Distanța (orizontală) până la cel mai apropiat drum. Exactă până la ~60 m.
func road_distance(x: float, z: float) -> float:
	var p := Vector2(x, z)
	var cx := floori(x / SEG_CELL)
	var cz := floori(z / SEG_CELL)
	var best := 1.0e9
	for dx in range(-1, 2):
		for dz in range(-1, 2):
			var key := Vector2i(cx + dx, cz + dz)
			if not _seg_grid.has(key):
				continue
			var list: Array = _seg_grid[key]
			for id in list:
				var a := _seg_a[id]
				var ab := _seg_b[id] - a
				var t := clampf((p - a).dot(ab) / maxf(ab.length_squared(), 0.0001), 0.0, 1.0)
				var d := p.distance_squared_to(a + ab * t)
				if d < best:
					best = d
	return sqrt(best)


## Transform pe drum la indexul `idx`, orientat în sensul de mers (+Z = înainte).
static func path_transform(pts: PackedVector3Array, idx: int, lateral: float, lift := 0.6) -> Transform3D:
	var n := pts.size()
	var i := posmod(idx, n)
	var p := pts[i]
	var fwd := (pts[(i + 1) % n] - pts[posmod(i - 1, n)]).normalized()
	var side := Vector3.UP.cross(fwd).normalized()
	var up := fwd.cross(side).normalized()
	var origin := p + side * lateral + Vector3.UP * lift
	return Transform3D(Basis(side, up, fwd), origin)


## Index sigur pentru repunere pe circuit: nu chiar pe o rampă.
func safe_loop_index(idx: int) -> int:
	var n := loop_points.size()
	for r in loop_ramp_indices:
		var d := posmod(idx - r, n)
		if d <= 4 or d >= n - 3:
			return posmod(r - 4, n)
	return idx


## Cel mai apropiat punct de drum, orientat cât mai aproape de direcția `forward`.
func nearest_road_transform(pos: Vector3, forward: Vector3) -> Transform3D:
	var best := INF
	var best_r := 0
	var best_i := 0
	for r in roads.size():
		var pts := roads[r]
		for i in pts.size():
			var d := pts[i].distance_squared_to(pos)
			if d < best:
				best = d
				best_r = r
				best_i = i
	var pts2 := roads[best_r]
	var i0 := clampi(best_i, 1, pts2.size() - 2) if not roads_closed[best_r] else best_i
	var t := path_transform(pts2, i0, 0.0, 0.8)
	if t.basis.z.dot(forward) < 0.0:
		t.basis = t.basis.rotated(Vector3.UP, PI)
	return t


# =========================================================================== terrain
func _build_terrain() -> void:
	var n := GRID + 1
	_cell = MAP_HALF * 2.0 / GRID
	_heights.resize(n * n)
	_road_d.resize(n * n)
	for j in n:
		for i in n:
			var x := -MAP_HALF + i * _cell
			var z := -MAP_HALF + j * _cell
			var d := road_distance(x, z)
			_road_d[j * n + i] = d
			_heights[j * n + i] = _compute_height(x, z, d)

	var mb := MeshBuilder.new()
	for j in GRID:
		for i in GRID:
			var p00 := _gp(i, j)
			var p10 := _gp(i + 1, j)
			var p01 := _gp(i, j + 1)
			var p11 := _gp(i + 1, j + 1)
			var d00 := _road_d[j * n + i]
			var d10 := _road_d[j * n + i + 1]
			var d01 := _road_d[(j + 1) * n + i]
			var d11 := _road_d[(j + 1) * n + i + 1]
			mb.tri_up(p00, p10, p01, _terrain_color(p00, p10, p01, minf(d00, minf(d10, d01)), i, j, 0))
			mb.tri_up(p10, p11, p01, _terrain_color(p10, p11, p01, minf(d10, minf(d11, d01)), i, j, 1))

	var mi := MeshInstance3D.new()
	mi.name = "Terrain"
	mi.mesh = mb.to_mesh(MeshBuilder.vertex_color_material(0.95))
	add_child(mi)

	var body := StaticBody3D.new()
	body.name = "TerrainBody"
	body.collision_layer = 1
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(mb.verts)
	var cs := CollisionShape3D.new()
	cs.shape = shape
	body.add_child(cs)
	add_child(body)


func _gp(i: int, j: int) -> Vector3:
	return Vector3(-MAP_HALF + i * _cell, _heights[j * (GRID + 1) + i], -MAP_HALF + j * _cell)


func _terrain_color(a: Vector3, b: Vector3, c: Vector3, road_d: float, i: int, j: int, k: int) -> Color:
	var nrm := (b - a).cross(c - a).normalized()
	var slope := absf(nrm.y)
	var h := (a.y + b.y + c.y) / 3.0
	var hv := float(((i * 73856093) ^ (j * 19349663) ^ (k * 83492791)) & 1023) / 1023.0
	if h < WATER_LEVEL + 1.3:
		return Color(0.80, 0.74, 0.52).darkened(hv * 0.08)
	if h > 72.0:
		return Color(0.93, 0.95, 0.98).darkened(hv * 0.05)
	if slope < 0.78:
		return Color(0.46, 0.44, 0.41).darkened(hv * 0.12)
	if road_d < ROAD_HALF + 2.5:
		return Color(0.47, 0.40, 0.29).darkened(hv * 0.08)
	var g1 := Color(0.33, 0.56, 0.21)
	var g2 := Color(0.47, 0.62, 0.25)
	var tint := (_noise.get_noise_2d(a.x * 2.3, a.z * 2.3) + 1.0) * 0.5
	return g1.lerp(g2, tint).darkened(hv * 0.07)


func _build_water() -> void:
	var mi := MeshInstance3D.new()
	mi.name = "Water"
	var pm := PlaneMesh.new()
	pm.size = Vector2(MAP_HALF * 2.4, MAP_HALF * 2.4)
	mi.mesh = pm
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(0.12, 0.38, 0.55, 0.82)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.roughness = 0.08
	m.metallic = 0.2
	mi.material_override = m
	mi.position.y = WATER_LEVEL
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _build_roads_mesh() -> void:
	var mb := MeshBuilder.new()
	var col := PackedVector3Array()
	for r in roads.size():
		var y_off := 0.06 if r == 0 else 0.09 + 0.01 * r
		_road_ribbon(mb, col, roads[r], roads_closed[r], y_off)
	var mi := MeshInstance3D.new()
	mi.name = "Roads"
	mi.mesh = mb.to_mesh(MeshBuilder.vertex_color_material(0.8))
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)

	var body := StaticBody3D.new()
	body.name = "RoadBody"
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(col)
	var cs := CollisionShape3D.new()
	cs.shape = shape
	body.add_child(cs)
	add_child(body)


func _road_ribbon(mb: MeshBuilder, col: PackedVector3Array, pts: PackedVector3Array, closed: bool, y_off: float) -> void:
	var cnt := pts.size()
	var sides := PackedVector3Array()
	for i in cnt:
		var prev := pts[posmod(i - 1, cnt)] if (closed or i > 0) else pts[i]
		var next := pts[(i + 1) % cnt] if (closed or i < cnt - 1) else pts[i]
		var t := next - prev
		t.y = 0.0
		t = t.normalized()
		sides.append(Vector3(-t.z, 0.0, t.x))
	var asphalt := Color(0.19, 0.19, 0.21)
	var asphalt2 := Color(0.22, 0.22, 0.24)
	var white := Color(0.92, 0.92, 0.92)
	var yellow := Color(0.95, 0.78, 0.15)
	var segs := cnt if closed else cnt - 1
	for i in segs:
		var i2 := (i + 1) % cnt
		var a := pts[i] + Vector3.UP * y_off
		var b := pts[i2] + Vector3.UP * y_off
		var sa := sides[i]
		var sb := sides[i2]
		var c := asphalt if (i % 8) < 4 else asphalt2
		var l0 := a + sa * ROAD_HALF
		var r0 := a - sa * ROAD_HALF
		var l1 := b + sb * ROAD_HALF
		var r1 := b - sb * ROAD_HALF
		mb.tri_up(l0, r0, r1, c)
		mb.tri_up(l0, r1, l1, c)
		col.append_array(PackedVector3Array([l0, r0, r1, l0, r1, l1]))
		# marcaje laterale albe
		var lift := Vector3.UP * 0.015
		for s: float in [1.0, -1.0]:
			var o0 := ROAD_HALF - 0.55
			var o1 := ROAD_HALF - 0.3
			var q0 := a + sa * o0 * s + lift
			var q1 := a + sa * o1 * s + lift
			var q2 := b + sb * o1 * s + lift
			var q3 := b + sb * o0 * s + lift
			mb.tri_up(q0, q1, q2, white)
			mb.tri_up(q0, q2, q3, white)
		# linie centrală întreruptă
		if i % 3 == 0:
			var m0 := a + sa * 0.15 + lift
			var m1 := a - sa * 0.15 + lift
			var m2 := b - sb * 0.15 + lift
			var m3 := b + sb * 0.15 + lift
			mb.tri_up(m0, m1, m2, yellow)
			mb.tri_up(m0, m2, m3, yellow)


# =========================================================================== props
func _paint(color: Color, emission := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.7
	if emission > 0.0:
		m.emission_enabled = true
		m.emission = color
		m.emission_energy_multiplier = emission
	return m


func _box_mesh(size: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = mat
	return mi


func _build_start_gantry() -> void:
	var t := path_transform(loop_points, 0, 0.0, 0.0)
	var g := Node3D.new()
	g.name = "StartGantry"
	g.transform = t
	add_child(g)
	var dark := _paint(Color(0.12, 0.12, 0.14))
	var body := StaticBody3D.new()
	g.add_child(body)
	for s: float in [1.0, -1.0]:
		var pillar := _box_mesh(Vector3(0.8, 8.0, 0.8), dark)
		pillar.position = Vector3(s * (ROAD_HALF + 1.6), 4.0, 0.0)
		g.add_child(pillar)
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = Vector3(0.8, 8.0, 0.8)
		cs.shape = bs
		cs.position = pillar.position
		body.add_child(cs)
	# banner în carouri
	var squares := 12
	var width := (ROAD_HALF + 1.6) * 2.0
	for k in squares:
		for row in 2:
			var white := (k + row) % 2 == 0
			var sq := _box_mesh(Vector3(width / squares, 0.6, 0.3), _paint(Color.WHITE if white else Color(0.05, 0.05, 0.05), 0.4 if white else 0.0))
			sq.position = Vector3(-width * 0.5 + (k + 0.5) * width / squares, 7.4 + row * 0.6, 0.0)
			g.add_child(sq)
	# linia de start pe asfalt
	for k in 14:
		for row in 2:
			if (k + row) % 2 == 0:
				var tile := _box_mesh(Vector3(ROAD_HALF * 2.0 / 14.0, 0.02, 0.7), _paint(Color(0.95, 0.95, 0.95)))
				tile.position = Vector3(-ROAD_HALF + (k + 0.5) * ROAD_HALF * 2.0 / 14.0, 0.1, (row - 0.5) * 0.7)
				tile.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				g.add_child(tile)


func _build_ramps() -> void:
	var n := loop_points.size()
	# [drum, index, decalaj lateral, lățime, înălțime]
	var spots := [
		[loop_points, int(n * 0.2), 0.0, 8.5, 1.4],
		[loop_points, int(n * 0.47), 0.0, 8.5, 1.4],
		[loop_points, int(n * 0.74), 0.0, 8.5, 1.4],
		[roads[1], int(roads[1].size() * 0.28), 3.0, 5.0, 1.8],
		[roads[1], int(roads[1].size() * 0.72), -3.0, 5.0, 1.8],
		[roads[2], int(roads[2].size() * 0.25), 3.0, 5.0, 1.8],
		[roads[2], int(roads[2].size() * 0.78), -3.0, 5.0, 1.8],
	]
	loop_ramp_indices.clear()
	var mb := MeshBuilder.new()
	var body := StaticBody3D.new()
	body.name = "Ramps"
	add_child(body)
	for s in spots:
		var pts: PackedVector3Array = s[0]
		var idx: int = s[1]
		var lat: float = s[2]
		if pts == loop_points:
			loop_ramp_indices.append(idx)
		var t := path_transform(pts, idx, lat, 0.03)
		# ridică rampa pe drum (rampa urmează panta drumului)
		var fwd := (pts[(idx + 1) % pts.size()] - pts[idx]).normalized()
		var side := t.basis.x
		var up := fwd.cross(side).normalized()
		t.basis = Basis(side, up, fwd)
		_ramp(mb, body, t, s[3], 9.0, s[4])
	var mi := MeshInstance3D.new()
	mi.mesh = mb.to_mesh(MeshBuilder.vertex_color_material(0.6))
	add_child(mi)


func _ramp(mb: MeshBuilder, body: StaticBody3D, t: Transform3D, width: float, length: float, height: float) -> void:
	var w := width * 0.5
	var l := length * 0.5
	var local := [
		Vector3(-w, 0, -l), Vector3(w, 0, -l), Vector3(w, 0, l), Vector3(-w, 0, l),
		Vector3(w, height, l), Vector3(-w, height, l),
	]
	var p: Array[Vector3] = []
	for v in local:
		p.append(t * v)
	# panta în dungi portocalii/albe
	var strips := 6
	for k in strips:
		var t0 := float(k) / strips
		var t1 := float(k + 1) / strips
		var a := p[0].lerp(p[5], t0)
		var b := p[1].lerp(p[4], t0)
		var c := p[1].lerp(p[4], t1)
		var d := p[0].lerp(p[5], t1)
		var col := Color(0.98, 0.5, 0.08) if k % 2 == 0 else Color(0.95, 0.95, 0.92)
		var out := ((b - a).cross(d - a)).normalized()
		if out.dot(t.basis.y) < 0:
			out = -out
		mb.quad(a, b, c, d, out, col)
	var grey := Color(0.35, 0.35, 0.38)
	mb.quad(p[3], p[2], p[4], p[5], t.basis.z, grey)          # spate vertical
	mb.tri(p[0], p[3], p[5], -t.basis.x, grey)                 # laterale
	mb.tri(p[1], p[2], p[4], t.basis.x, grey)
	var cs := CollisionShape3D.new()
	var shape := ConvexPolygonShape3D.new()
	shape.points = PackedVector3Array(p)
	cs.shape = shape
	body.add_child(cs)
	_occupied.append(Vector3(t.origin.x, t.origin.z, 6.0))


func _build_village() -> void:
	var mb := MeshBuilder.new()
	var body := StaticBody3D.new()
	body.name = "Village"
	add_child(body)
	var wall_colors := [Color(0.93, 0.88, 0.78), Color(0.85, 0.72, 0.55), Color(0.78, 0.84, 0.88), Color(0.94, 0.8, 0.7)]
	var roof_colors := [Color(0.62, 0.2, 0.15), Color(0.35, 0.3, 0.32), Color(0.55, 0.3, 0.18)]
	var placed := 0
	var tries := 0
	while placed < 14 and tries < 300:
		tries += 1
		var ang := _rng.randf() * TAU
		var dist := _rng.randf_range(20.0, 85.0)
		var x := village_center.x + cos(ang) * dist
		var z := village_center.y + sin(ang) * dist
		if road_distance(x, z) < ROAD_HALF + 7.0 or _is_occupied(x, z, 9.0):
			continue
		var w := _rng.randf_range(6.0, 9.0)
		var d := _rng.randf_range(6.0, 8.0)
		var h := _rng.randf_range(3.5, 5.0)
		var y := minf(minf(height_at(x - w * 0.5, z - d * 0.5), height_at(x + w * 0.5, z - d * 0.5)),
				minf(height_at(x - w * 0.5, z + d * 0.5), height_at(x + w * 0.5, z + d * 0.5))) - 0.4
		var yaw := _rng.randf() * TAU
		var basis := Basis(Vector3.UP, yaw)
		var tr := Transform3D(basis, Vector3(x, y, z))
		_house(mb, tr, w, d, h, wall_colors[placed % wall_colors.size()], roof_colors[placed % roof_colors.size()])
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = Vector3(w, h + 2.0, d)
		cs.shape = bs
		cs.transform = Transform3D(basis, Vector3(x, y + (h + 2.0) * 0.5, z))
		body.add_child(cs)
		_occupied.append(Vector3(x, z, maxf(w, d) * 0.75))
		placed += 1
	var mi := MeshInstance3D.new()
	mi.mesh = mb.to_mesh(MeshBuilder.vertex_color_material(0.85))
	add_child(mi)


func _house(mb: MeshBuilder, tr: Transform3D, w: float, d: float, h: float, wall: Color, roof: Color) -> void:
	var local := MeshBuilder.new()
	local.box(Vector3(0, h * 0.5, 0), Vector3(w, h, d), wall)
	# acoperiș în două ape
	var rh := 2.2
	var a := Vector3(-w * 0.55, h, -d * 0.55)
	var b := Vector3(w * 0.55, h, -d * 0.55)
	var c := Vector3(w * 0.55, h, d * 0.55)
	var e := Vector3(-w * 0.55, h, d * 0.55)
	var r0 := Vector3(-w * 0.55, h + rh, 0)
	var r1 := Vector3(w * 0.55, h + rh, 0)
	local.quad(a, b, r1, r0, Vector3(0, 1, -1), roof)
	local.quad(e, c, r1, r0, Vector3(0, 1, 1), roof)
	local.tri(a, e, r0, Vector3.LEFT, wall.darkened(0.1))
	local.tri(b, c, r1, Vector3.RIGHT, wall.darkened(0.1))
	# ușă și ferestre
	local.box(Vector3(0, 1.1, d * 0.5 + 0.03), Vector3(1.1, 2.2, 0.06), Color(0.35, 0.22, 0.12))
	for s: float in [-1.0, 1.0]:
		local.box(Vector3(s * w * 0.3, h * 0.6, d * 0.5 + 0.03), Vector3(1.1, 0.9, 0.06), Color(0.55, 0.75, 0.9))
	for i in local.verts.size():
		mb.verts.append(tr * local.verts[i])
		mb.normals.append((tr.basis * local.normals[i]).normalized())
		mb.colors.append(local.colors[i])


func _is_occupied(x: float, z: float, r: float) -> bool:
	for o in _occupied:
		if Vector2(o.x, o.y).distance_to(Vector2(x, z)) < o.z + r:
			return true
	return false


func _build_trees_and_rocks() -> void:
	# --- mesh-uri
	var pine := MeshBuilder.new()
	pine.frustum(Vector3.ZERO, 0.28, 0.22, 1.4, 6, Color(0.42, 0.28, 0.16))
	pine.frustum(Vector3(0, 1.1, 0), 1.9, 0.0, 2.4, 7, Color(0.16, 0.42, 0.2), true)
	pine.frustum(Vector3(0, 2.3, 0), 1.5, 0.0, 2.2, 7, Color(0.19, 0.47, 0.22), true, 0.3)
	pine.frustum(Vector3(0, 3.5, 0), 1.05, 0.0, 2.0, 7, Color(0.22, 0.52, 0.25), true, 0.6)
	var leaf := MeshBuilder.new()
	leaf.frustum(Vector3.ZERO, 0.3, 0.24, 2.0, 6, Color(0.45, 0.31, 0.18))
	leaf.frustum(Vector3(0, 1.8, 0), 0.9, 2.1, 1.2, 7, Color(0.36, 0.6, 0.2), true)
	leaf.frustum(Vector3(0, 3.0, 0), 2.1, 1.5, 1.3, 7, Color(0.4, 0.64, 0.22))
	leaf.frustum(Vector3(0, 4.3, 0), 1.5, 0.0, 1.1, 7, Color(0.44, 0.68, 0.25))
	var rock := MeshBuilder.new()
	rock.frustum(Vector3(0, -0.4, 0), 1.3, 1.6, 0.9, 6, Color(0.52, 0.5, 0.47), false, 0.2)
	rock.frustum(Vector3(0, 0.5, 0), 1.6, 0.0, 1.2, 6, Color(0.58, 0.56, 0.52), false, 0.2)

	var pine_xf: Array[Transform3D] = []
	var leaf_xf: Array[Transform3D] = []
	var rock_xf: Array[Transform3D] = []
	var body := StaticBody3D.new()
	body.name = "TreesAndRocks"
	add_child(body)
	var trunk_shape := CylinderShape3D.new()
	trunk_shape.radius = 0.45
	trunk_shape.height = 4.0
	var rock_shape := SphereShape3D.new()
	rock_shape.radius = 1.4

	var attempts := 0
	while pine_xf.size() + leaf_xf.size() < 650 and attempts < 6000:
		attempts += 1
		var x := _rng.randf_range(-430.0, 430.0)
		var z := _rng.randf_range(-430.0, 430.0)
		var rd := road_distance(x, z)
		if rd < ROAD_HALF + 5.0:
			continue
		var y := height_at(x, z)
		if y < WATER_LEVEL + 1.0 or y > 65.0:
			continue
		# păduri: densitate mai mare unde zgomotul e pozitiv
		var dens := _noise.get_noise_2d(x * 1.7 + 300.0, z * 1.7)
		if dens < -0.05 and _rng.randf() > 0.25:
			continue
		if _is_occupied(x, z, 1.5):
			continue
		var s := _rng.randf_range(0.8, 1.45)
		var tr := Transform3D(Basis(Vector3.UP, _rng.randf() * TAU).scaled(Vector3.ONE * s), Vector3(x, y - 0.1, z))
		if y > 30.0 or _rng.randf() < 0.55:
			pine_xf.append(tr)
		else:
			leaf_xf.append(tr)
		var cs := CollisionShape3D.new()
		cs.shape = trunk_shape
		cs.position = Vector3(x, y + 2.0, z)
		body.add_child(cs)

	attempts = 0
	while rock_xf.size() < 70 and attempts < 2000:
		attempts += 1
		var x := _rng.randf_range(-440.0, 440.0)
		var z := _rng.randf_range(-440.0, 440.0)
		if road_distance(x, z) < ROAD_HALF + 6.0 or _is_occupied(x, z, 2.0):
			continue
		var y := height_at(x, z)
		var s := _rng.randf_range(0.6, 1.6)
		rock_xf.append(Transform3D(Basis(Vector3.UP, _rng.randf() * TAU).scaled(Vector3(s, s * 0.8, s)), Vector3(x, y, z)))
		var cs := CollisionShape3D.new()
		cs.shape = rock_shape
		cs.position = Vector3(x, y, z)
		body.add_child(cs)
		_occupied.append(Vector3(x, z, 1.8 * s))

	var mat := MeshBuilder.vertex_color_material(0.9)
	_multimesh("Pines", pine.to_mesh(mat), pine_xf)
	_multimesh("Leafy", leaf.to_mesh(mat), leaf_xf)
	_multimesh("Rocks", rock.to_mesh(mat), rock_xf)


func _multimesh(node_name: String, mesh: Mesh, xforms: Array[Transform3D]) -> void:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.instance_count = xforms.size()
	mm.mesh = mesh
	for k in xforms.size():
		mm.set_instance_transform(k, xforms[k])
		var v := _rng.randf_range(0.85, 1.1)
		mm.set_instance_color(k, Color(v, v * _rng.randf_range(0.95, 1.05), v))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	add_child(mmi)
