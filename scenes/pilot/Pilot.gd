extends Control
const TEXT=preload("Text.gd").DATA
const SEA=Color("10272e")
const ICE=Color("abe3d4")
const GOLD=Color("f5cc88")
const ZONES=["Поле сбора","Калинга","Каньон"]
const ZONE_IDS=["field","station","canyon"]
const PAD=Vector2(155,535)
const SCAN=Rect2(1000,438,248,106)
const PING=Rect2(1000,561,248,90)
const BAG=Rect2(1000,36,248,83)
const CABLE=Vector2(320,360)
const AREA=Rect2(274,172,702,380)
var dive=preload("Dive.gd").new()
var boat=CABLE
var axis=Vector2.ZERO
var pilot=-1
var finger=-1
var depth=0.0
var focus=""
var distance=INF
var items={}
var item_zone={}
var state={}
var font:Font
var history=[]
var supplies=[true,true]
const PACK=Rect2(1000,170,248,82)
var page=-1
var hint="Спуск • Дождись отметки 700 м"
var box:Label
var panel:ColorRect

func _ready():
	font=ThemeDB.fallback_font
	for i in 3:
		var x=415+220*i
		var beacon="b"+str(i+1)
		items[beacon]=Vector2(x,360)
		item_zone[beacon]=i
		for j in 3:
			var note="n"+str(1+i*3+j)
			items[note]=Vector2(x+[-63,65,30][j],[239,270,478][j])
			item_zone[note]=i
	state={"zone":"field","depth":0.0,"focus":"","distance":INF,"hold":false,"speed":0.0,"cable_distance":INF,"light_distance":INF,"eye_visible":false,"cloud":false}
	panel=ColorRect.new()
	panel.position=Vector2(208,104)
	panel.size=Vector2(864,504)
	panel.color=SEA
	add_child(panel)
	box=Label.new()
	box.position=Vector2(36,28)
	box.size=Vector2(792,348)
	box.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	box.add_theme_font_size_override("font_size",25)
	panel.add_child(box)
	panel.hide()
	dive.event.connect(receive)
	dive.start()

func receive(code):
	if TEXT.has(code):
		history.append(code)
		hint=TEXT[code].split("\n")[0].left(66)
	if code=="LOUD_ECHO": hint="Громкое эхо • Помутнение нарастает быстрее"
	if code=="RECORD_UNLOCKED": hint="9 записок • Открыта концовка «Запись»"

func release():
	pilot=-1
	finger=-1
	axis=Vector2.ZERO
	dive.reset_hold()

func _notification(what):
	if what==NOTIFICATION_APPLICATION_FOCUS_OUT: release()

func journal(i):
	release()
	set_process(false)
	page=clampi(i,0,history.size()-1)
	panel.show()
	box.text="ЖУРНАЛ    %d / %d    •    Записки %d / 9\n\n%s" % [page+1,history.size(),dive.notes.size(),TEXT[history[page]]]
	box.text+="\n\nСлева • Назад      Центр • Далее      Справа • Закрыть"

func inventory():
	release()
	set_process(false)
	page=-2
	panel.show()
	box.text="ОТСЕК    /    Выбери предмет\n\nЛевая часть • Глушитель, шум −40   ×%d\n\nЦентр • Фото семьи, помутнение −25   ×%d\n\nПравая часть • Закрыть" % [int(supplies[0]),int(supplies[1])]

func use_item(i):
	if i<2 and supplies[i]:
		if i==0 and dive.noise>0:
			dive.noise=maxf(0,dive.noise-40)
			supplies[i]=false
			hint="Глушитель установлен"
		elif i==1 and dive.fog>0:
			dive.fog=maxf(0,dive.fog-25)
			supplies[i]=false
			hint="На снимке вы с Митей. Ты снова помнишь его лицо."
		else: hint="Сейчас этот предмет не нужен"
	close_panel()

func close_panel():
	panel.hide()
	page=-1
	set_process(true)
	queue_redraw()

func touch(id:int,p:Vector2,down:bool,drag:bool):
	if not down:
		if id==pilot:
			pilot=-1
			axis=Vector2.ZERO
		if id==finger:
			finger=-1
			dive.reset_hold()
		return
	if drag:
		if id==pilot: axis=((p-PAD)/86).limit_length()
		if id==finger and not SCAN.has_point(p):
			finger=-1
			dive.reset_hold()
		return
	if page==-2:
		use_item(0 if p.x<492 else (1 if p.x<766 else 2))
		return
	if page>=0:
		if p.x<492: journal(page-1)
		elif p.x<766: journal(page+1)
		else:
			close_panel()
		return
	if dive.ending!="":
		get_tree().reload_current_scene()
		return
	if PACK.has_point(p): inventory()
	elif BAG.has_point(p): journal(history.size()-1)
	elif p.distance_to(PAD)<126 and pilot==-1:
		pilot=id
		axis=((p-PAD)/86).limit_length()
	elif SCAN.has_point(p) and finger==-1: finger=id
	elif PING.has_point(p): dive.sonar()
	elif dive.dock and p.y>=580 and p.y<=666 and p.x>=280 and p.x<970:
		if dive.choose(["rise","answer","record"][int((p.x-280)/230)]):
			journal(history.size()-1)

func _input(e):
	var offset=(size-Vector2(1280,720))/2
	if e is InputEventScreenTouch: touch(e.index,e.position-offset,e.pressed and not e.canceled,false)
	elif e is InputEventScreenDrag: touch(e.index,e.position-offset,true,true)
	elif e is InputEventMouseButton and e.button_index==1: touch(99,e.position-offset,e.pressed,false)
	elif e is InputEventMouseMotion and e.button_mask&1: touch(99,e.position-offset,true,true)

func _process(dt):
	if page!=-1 or dive.ending!="": return
	depth=minf(700,depth+dt*145)
	var v=axis if pilot>=0 else Input.get_vector("ui_left","ui_right","ui_up","ui_down")
	if v.length()<0.13 or depth<700: v=Vector2.ZERO
	boat=(boat+v*dt*136).clamp(Vector2(288,188),Vector2(mini(961,510+dive.count*220),536))
	var z=clampi(int((boat.x-305)/220),0,2)
	focus=""
	distance=INF
	for id in items:
		if done(id) or zone(id)!=z: continue
		var d=boat.distance_to(items[id])/6
		if d<distance:
			focus=id
			distance=d
	state.zone=ZONE_IDS[z]
	state.depth=depth
	state.focus=focus
	state.distance=distance
	state.hold=finger>=0 or Input.is_key_pressed(KEY_SPACE)
	state.speed=v.length()*22
	state.cable_distance=boat.distance_to(CABLE)/6
	state.light_distance=boat.distance_to(Vector2(635,360))/6
	state.eye_visible=boat.distance_to(Vector2(920,365))<38
	state.cloud=boat.distance_to(Vector2(590,420))<43
	dive.step(dt,state)
	queue_redraw()

func zone(id):
	return item_zone[id]

func done(id):
	return zone(id)<dive.count if id[0]=="b" else dive.notes.has(id)

func label(x,y,s,sz=23,col=ICE):
	draw_string(font,Vector2(x,y),s,HORIZONTAL_ALIGNMENT_LEFT,-1,sz,col)

func key(r,s,hot=false):
	draw_rect(r,ICE if hot else SEA)
	draw_rect(r,ICE,false,1)
	draw_string(font,r.position+Vector2(0,r.size.y/2+8),s,HORIZONTAL_ALIGNMENT_CENTER,r.size.x,23,SEA if hot else ICE)

func _draw():
	var offset=(size-Vector2(1280,720))/2
	panel.position=offset+Vector2(208,104)
	draw_rect(Rect2(Vector2.ZERO,size),Color("040e15"))
	draw_set_transform(offset)
	label(38,67,"НЕРЕЙ    /    ПУЛЬТ НАВИГАЦИИ",29)
	label(38,112,"Глубина %d м       Маяки %d / 3       Шум %d       Помутнение %d" % [depth,dive.count,dive.noise,dive.fog],22)
	key(PACK,"Отсек • %d" % (int(supplies[0])+int(supplies[1])))
	key(BAG,"Журнал • %d/9" % dive.notes.size())
	draw_rect(AREA,Color("092027"))
	for i in 3:
		var x=305+i*220
		draw_line(Vector2(x,172),Vector2(x,552),Color("234149"))
		label(x+18,209,ZONES[i],20,ICE if i<=dive.count else Color("59716f"))
	for i in 6:
		draw_line(Vector2(274,230+i*55),Vector2(976,230+i*55),Color("133138"))
	draw_circle(Vector2(590,420),43,Color("324441"))
	draw_circle(Vector2(920,365),38,Color("402f30"))
	draw_circle(CABLE,18,ICE,false,2)
	label(292,402,"Трос",18)
	for id in items:
		if done(id) or zone(id)>dive.count: continue
		var p=items[id]
		if id[0]=="b":
			draw_circle(p,16,GOLD,false,4)
			draw_circle(p,5,GOLD)
		elif dive.cooldown>0 or boat.distance_to(p)<94:
			draw_rect(Rect2(p-Vector2(8,11),Vector2(16,22)),ICE)
	if dive.cooldown>3: draw_circle(boat,18+(4-dive.cooldown)*122,Color("659d91"),false,2)
	draw_circle(boat,11,Color.WHITE)
	draw_circle(boat,36,Color("81b6ac"),false,1)
	draw_circle(PAD,111,SEA)
	draw_circle(PAD,110,ICE,false,2)
	draw_circle(PAD+axis*76,34,ICE)
	label(34,218,"Золотой круг",21,GOLD)
	label(34,251,"Маяк • 2 сек")
	label(34,312,"Лист • 1 сек")
	label(34,350,"Ищи сонаром",19)
	var near=distance<=6 and depth>=690
	key(SCAN,("Маяк" if focus.begins_with("b") else "Записка") if near else "Сканировать",near)
	key(PING,"Сонар  %.1f" % dive.cooldown if dive.cooldown>0 else "Сонар")
	if dive.held>0: draw_rect(Rect2(1000,535,248*dive.held/(2 if focus[0]=="b" else 1),8),GOLD)
	if dive.dock:
		for i in 3:
			if i<2 or dive.notes.size()==9: key(Rect2(280+230*i,580,218,86),["Подъём","Ответить","Запись"][i])
	elif depth<700: label(290,618,"Автоматический спуск к отметке 700 м")
	elif near: label(290,618,"Остановись и удерживай кнопку справа",24,GOLD)
	elif dive.count<3: label(290,618,"Веди аппарат к золотому кругу • маяк "+str(dive.count+1))
	else: label(290,618,"Вернись к тросу слева для подъёма",24,GOLD)
	label(38,699,hint if dive.ending=="" else "Погружение завершено. Коснись экрана для повтора.",20)
