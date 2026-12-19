extends Control

signal dive_requested
@export_file("*.tscn") var dive_scene: String
var movie := VideoStreamPlayer.new()
var face := TextureRect.new()
var popup := AcceptDialog.new()
var motion := CheckButton.new()
var focused := true

func _ready() -> void:
	var black := ColorRect.new()
	black.color = Color("01060a")
	cover(black)
	movie.stream = preload("res://scenes/menu/abyss.ogv")
	movie.expand = true
	movie.loop = true
	cover(movie)
	movie.play()
	face.texture = preload("res://scenes/menu/face.png")
	face.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	add_child(face)
	for i in 3:
		var button := Button.new()
		button.flat = true
		button.name = ["Dive", "Controls", "Settings"][i]
		button.position = Vector2(58, 371 + i * 87)
		button.size = Vector2(492,73)
		button.pressed.connect(activate.bind(i))
		button.button_down.connect(func(): button.modulate = Color(0.7,1,0.87))
		button.button_up.connect(func(): button.modulate = Color.WHITE)
		face.add_child(button)
	add_child(popup)
	popup.min_size = Vector2i(570,225)
	popup.get_ok_button().text = "Назад"
	motion.text = "Анимация воды и SCP-3000"
	motion.button_pressed = true
	motion.toggled.connect(func(enabled:bool): movie.paused = not enabled or not focused)
	popup.add_child(motion)
	resized.connect(layout)
	layout()

func _notification(what: int) -> void:
	# Не тратим процессор на декодирование видео, пока приложение свёрнуто.
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		focused = false
		movie.paused = true
	elif what == NOTIFICATION_APPLICATION_FOCUS_IN or what == NOTIFICATION_WM_WINDOW_FOCUS_IN:
		focused = true
		movie.paused = not motion.button_pressed

func cover(node: Control) -> void:
	add_child(node)
	node.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE

func layout() -> void:
	var factor := minf(size.x/1280.0, size.y/720.0)
	face.size = Vector2(1280,720)
	face.scale = Vector2.ONE * factor
	face.position = Vector2((size.x-1280*factor)*0.18,(size.y-720*factor)/2)

func activate(index:int) -> void:
	if index == 0:
		if dive_scene != "":
			get_tree().change_scene_to_file(dive_scene)
			return
		if dive_requested.get_connections().size() > 0:
			dive_requested.emit()
			return
	popup.title = ["Погружение","Управление","Настройки"][index]
	motion.visible = index == 2
	popup.dialog_text = ["Демонстрация меню. Игровая сцена пока не подключена.","Веди джойстик вверх или вниз для движения.\nВлево и вправо — поворот.\nУ маяка нажми «Стык».",""][index]
	popup.popup_centered()
