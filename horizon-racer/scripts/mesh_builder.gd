class_name MeshBuilder
extends RefCounted
## Construiește mesh-uri low-poly cu umbrire plată (flat shading) și culori pe vertex.
## Ordinea vârfurilor e corectată automat ca fața să privească spre direcția cerută.

var verts := PackedVector3Array()
var normals := PackedVector3Array()
var colors := PackedColorArray()


## Triunghi a cărui față vizibilă privește în direcția `outward`.
func tri(a: Vector3, b: Vector3, c: Vector3, outward: Vector3, color: Color) -> void:
	# În Godot fața din față are ordinea orară; normala ei = -(b-a)x(c-a).
	var n := -(b - a).cross(c - a)
	if n.dot(outward) < 0.0:
		var t := b
		b = c
		c = t
		n = -n
	n = n.normalized()
	verts.append(a)
	verts.append(b)
	verts.append(c)
	normals.append(n)
	normals.append(n)
	normals.append(n)
	colors.append(color)
	colors.append(color)
	colors.append(color)


## Triunghi orientat în sus (pentru teren / drum).
func tri_up(a: Vector3, b: Vector3, c: Vector3, color: Color) -> void:
	tri(a, b, c, Vector3.UP, color)


## Patrulater a-b-c-d (în ordine pe contur).
func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, outward: Vector3, color: Color) -> void:
	tri(a, b, c, outward, color)
	tri(a, c, d, outward, color)


## Trunchi de con / con (r1 = 0) cu axa verticală.
func frustum(base: Vector3, r0: float, r1: float, h: float, sides: int, color: Color, cap_bottom := false, twist := 0.0) -> void:
	for k in sides:
		var a0 := TAU * float(k) / sides + twist
		var a1 := TAU * float(k + 1) / sides + twist
		var d0 := Vector3(cos(a0), 0.0, sin(a0))
		var d1 := Vector3(cos(a1), 0.0, sin(a1))
		var b0 := base + d0 * r0
		var b1 := base + d1 * r0
		var t0 := base + d0 * r1 + Vector3.UP * h
		var t1 := base + d1 * r1 + Vector3.UP * h
		var mid := (d0 + d1).normalized()
		var out := (mid + Vector3.UP * ((r0 - r1) / maxf(h, 0.001))).normalized()
		if r1 <= 0.001:
			tri(b0, b1, t0, out, color)
		else:
			quad(b0, b1, t1, t0, out, color)
			tri(base + Vector3.UP * h, t0, t1, Vector3.UP, color)
		if cap_bottom:
			tri(base, b0, b1, Vector3.DOWN, color)


## Cutie orientată pe axe.
func box(center: Vector3, size: Vector3, color: Color) -> void:
	var h := size * 0.5
	var p := [
		center + Vector3(-h.x, -h.y, -h.z), center + Vector3(h.x, -h.y, -h.z),
		center + Vector3(h.x, -h.y, h.z), center + Vector3(-h.x, -h.y, h.z),
		center + Vector3(-h.x, h.y, -h.z), center + Vector3(h.x, h.y, -h.z),
		center + Vector3(h.x, h.y, h.z), center + Vector3(-h.x, h.y, h.z),
	]
	quad(p[0], p[1], p[2], p[3], Vector3.DOWN, color)
	quad(p[4], p[5], p[6], p[7], Vector3.UP, color)
	quad(p[0], p[1], p[5], p[4], Vector3.FORWARD, color)
	quad(p[3], p[2], p[6], p[7], Vector3.BACK, color)
	quad(p[0], p[3], p[7], p[4], Vector3.LEFT, color)
	quad(p[1], p[2], p[6], p[5], Vector3.RIGHT, color)


func is_empty() -> bool:
	return verts.is_empty()


func to_mesh(material: Material = null) -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	if material:
		mesh.surface_set_material(0, material)
	return mesh


static func vertex_color_material(roughness := 0.9, metallic := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = roughness
	m.metallic = metallic
	return m
