class_name Gauge
extends Control
## Cadran circular desenat din cod (vitezometru / tahometru).

var value := 0.0
var max_value := 300.0
var redline := 0.0            # fracție 0..1 de la care începe zona roșie (0 = fără)
var ticks := 10
var tick_labels := true
var label_scale := 1.0        # valoarea afișată pe gradație = i * max_value / ticks * label_scale
var accent := Color(1.0, 0.52, 0.1)
var big_text := ""
var small_text := ""
var unit_text := ""

const A0 := deg_to_rad(135.0)
const A1 := deg_to_rad(405.0)


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _draw() -> void:
	var font := get_theme_default_font()
	var c := size * 0.5
	var r := minf(size.x, size.y) * 0.5 - 4.0
	draw_circle(c, r, Color(0.02, 0.03, 0.05, 0.72))
	draw_arc(c, r, 0, TAU, 64, Color(1, 1, 1, 0.18), 2.0, true)
	var ring := r - 10.0
	draw_arc(c, ring, A0, A1, 64, Color(1, 1, 1, 0.12), 7.0, true)
	if redline > 0.0:
		draw_arc(c, ring, lerpf(A0, A1, redline), A1, 24, Color(0.95, 0.15, 0.15, 0.85), 7.0, true)
	var t := clampf(value / max_value, 0.0, 1.0)
	if t > 0.002:
		var col := accent if (redline == 0.0 or t < redline) else Color(1, 0.25, 0.2)
		draw_arc(c, ring, A0, lerpf(A0, A1, t), 64, col, 7.0, true)
	var fs := int(maxf(10.0, r * 0.14))
	for i in ticks + 1:
		var a := lerpf(A0, A1, float(i) / ticks)
		var d := Vector2(cos(a), sin(a))
		draw_line(c + d * (r - 20.0), c + d * (r - 30.0), Color(1, 1, 1, 0.7), 2.0, true)
		if tick_labels:
			var txt := str(int(round(i * max_value / ticks * label_scale)))
			var p := c + d * (r - 44.0)
			draw_string(font, p + Vector2(-30, fs * 0.35), txt, HORIZONTAL_ALIGNMENT_CENTER, 60, fs, Color(1, 1, 1, 0.6))
	# ac indicator
	var na := lerpf(A0, A1, t)
	var nd := Vector2(cos(na), sin(na))
	draw_line(c + nd * 8.0, c + nd * (r - 16.0), Color(1, 0.3, 0.2), 3.0, true)
	draw_circle(c, 7.0, Color(0.9, 0.9, 0.9))
	# texte
	var big := int(r * 0.42)
	if big_text != "":
		draw_string(font, Vector2(0, c.y + r * 0.46), big_text, HORIZONTAL_ALIGNMENT_CENTER, size.x, big, Color.WHITE)
	if unit_text != "":
		draw_string(font, Vector2(0, c.y + r * 0.66), unit_text, HORIZONTAL_ALIGNMENT_CENTER, size.x, int(r * 0.14), Color(1, 1, 1, 0.7))
	if small_text != "":
		draw_string(font, Vector2(0, c.y - r * 0.18), small_text, HORIZONTAL_ALIGNMENT_CENTER, size.x, int(r * 0.24), accent)
