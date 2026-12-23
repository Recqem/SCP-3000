class_name UITheme
extends RefCounted
## Tema UI comună (butoane mari pentru touch, panouri semi-transparente).

const ACCENT := Color(1.0, 0.52, 0.1)


static func make() -> Theme:
	var t := Theme.new()
	t.default_font_size = 24
	t.set_stylebox("normal", "Button", box(Color(0.07, 0.08, 0.11, 0.88), Color(1, 1, 1, 0.14)))
	t.set_stylebox("hover", "Button", box(Color(0.13, 0.15, 0.2, 0.92), Color(ACCENT, 0.9)))
	t.set_stylebox("pressed", "Button", box(Color(0.95, 0.45, 0.08, 0.95), Color(1, 0.8, 0.4)))
	t.set_stylebox("disabled", "Button", box(Color(0.1, 0.1, 0.1, 0.6), Color(1, 1, 1, 0.05)))
	t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
	t.set_color("font_color", "Button", Color.WHITE)
	t.set_color("font_hover_color", "Button", Color.WHITE)
	t.set_color("font_pressed_color", "Button", Color.WHITE)
	t.set_color("font_disabled_color", "Button", Color(1, 1, 1, 0.35))
	t.set_stylebox("panel", "PanelContainer", box(Color(0.05, 0.06, 0.09, 0.84), Color(1, 1, 1, 0.1)))
	t.set_constant("outline_size", "Label", 6)
	t.set_color("font_outline_color", "Label", Color(0, 0, 0, 0.85))
	t.set_color("font_color", "Label", Color.WHITE)
	var bg := box(Color(1, 1, 1, 0.12), Color(0, 0, 0, 0), 6, 0)
	var fill := box(ACCENT, Color(0, 0, 0, 0), 6, 0)
	t.set_stylebox("background", "ProgressBar", bg)
	t.set_stylebox("fill", "ProgressBar", fill)
	t.set_constant("separation", "VBoxContainer", 12)
	t.set_constant("separation", "HBoxContainer", 12)
	return t


static func box(bg: Color, border: Color, radius := 14, border_w := 2) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(border_w)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = 20
	sb.content_margin_right = 20
	sb.content_margin_top = 12
	sb.content_margin_bottom = 12
	return sb


static func label(text: String, size := 24, color := Color.WHITE) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


static func button(text: String, min_size := Vector2(0, 72), size := 28) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = min_size
	b.add_theme_font_size_override("font_size", size)
	return b


static func bar(max_value := 1.0, min_size := Vector2(200, 14), color := ACCENT) -> ProgressBar:
	var p := ProgressBar.new()
	p.max_value = max_value
	p.show_percentage = false
	p.custom_minimum_size = min_size
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_theme_stylebox_override("fill", box(color, Color(0, 0, 0, 0), 6, 0))
	return p
