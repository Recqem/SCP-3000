extends Control
var game
var font=ThemeDB.fallback_font
var white=Color("e4faf7")
var sea=Color("83d7d1")
var warm=Color("ffd19a")
var dark=Color("06171de8")
var controls={}
var joy=-2
var look=-2
var depth=-2
var origin=Vector2(148,556)

func label(s,x,y,sz=21,col=Color.WHITE,w=-1,align=HORIZONTAL_ALIGNMENT_LEFT):
    draw_string(font,Vector2(x,y),s,align,w,sz,col)

func center(s,y,sz,col):
    label(s,0,y,sz,col,1280,HORIZONTAL_ALIGNMENT_CENTER)

func plate(rect:Rect2,color:Color,edge:Color,r=14):
    var style=StyleBoxFlat.new()
    style.set_corner_radius_all(r)
    style.bg_color=color
    style.border_color=edge
    style.set_border_width_all(1)
    draw_style_box(style,rect)

func button(key,title,x,y,w,h,on=false):
    var rect=Rect2(x,y,w,h)
    controls[key]=rect
    plate(rect,sea if on else dark,sea if on else Color("64989aa0"),13)
    label(title,x,y+h*0.5+8,22,Color("092029") if on else white,w,HORIZONTAL_ALIGNMENT_CENTER)

func _draw():
    if game==null:return
    controls.clear()
    var g=game
    if g.mode=="memory":
        memory_page(g.stage-1)
        return
    if g.mode in ["paper","lastpaper"]:
        letter()
        return
    if g.mode=="cabin":
        plate(Rect2(29,22,468,75),dark,sea)
        label("БТ-07    /    КЛАСС D    /    D-714",51,55,24,warm)
        label("Глубина %d м    •    Корпус %d/3    •    O₂ %d с" % [924-g.craft.position.y,g.strength,g.oxygen],51,82,18,white)
        var c=g.cabin
        button("home","В меню",1040,22,195,69)
        var e=g.emergency
        if e.state!="ok":
            var burning=e.state in ["fire","spray"]
            plate(Rect2(268,532,744,62),dark,warm)
            center("ПОЖАР   /   Пульт горит" if burning else "ПРОБОИНА   /   Завари трещину",573,25,warm)
            if e.state in ["spray","weld"]:
                plate(Rect2(340,628,600,20),dark,sea)
                draw_rect(Rect2(342,630,596*e.progress,16),sea)
            else:
                button("service","Огнетушитель" if burning else "Сварочный аппарат",437,609,406,81,true)
            return
        button("service","Тренировка",281,612,240,76)
        button("helm","К управлению",982,612,258,76,true)
        button("torch","Фонарь",789,612,177,76,c.lantern.visible)
        draw_circle(origin,89,Color("06181cb5"))
        draw_arc(origin,89,0,TAU,56,Color("86c6beae"),2,true)
        draw_circle(origin+g.stick*69,33,Color("bde7e0b8"))
        label("ШАГ",122,681,18,sea)
        if c.facing_screen():
            button("frame","Кадр %d / 3    ›"%(c.film_index+1),516,612,254,76)
        elif c.camera.position.z<1.68:
            button("paper","Записка",540,612,230,76)
            if c.camera.is_position_in_frustum(c.paper.global_position):
                var point=c.camera.unproject_position(c.paper.global_position)
                if point.distance_to(origin)>218:
                    controls["sheet"]=Rect2(point-Vector2(75,49),Vector2(150,98))
        if c.clock<9:
            plate(Rect2(511,28,505,57),dark,sea)
            label("Слева — шаг. Справа — обзор. Архив сзади.",524,64,20,white)
        elif c.camera.position.z>=1.68 and not c.facing_screen():
            label("Корма   /   Архив на задней стене",606,62,21,white)
        return
    if g.mode=="decision":
        draw_rect(Rect2(0,0,1280,720),Color("020d12ee"))
        center("ПРИЧАЛ   /   СЕАНС 07",150,38,warm)
        center("Оператор Фонда просит передать архив по закрытому каналу.",246,26,white)
        center("Ира ждёт на общей частоте. До открытия шлюза хватит одной передачи.",295,24,sea)
        button("home","В меню",520,590,240,68)
        center("Тихий приём   •   %d из 3"%g.remembered,363,22,warm)
        button("erase","Отдать архив Фонду",199,435,415,82)
        if g.read_paper:button("send","Выйти в общий эфир",660,435,415,82,true)
        else:button("recover","Прочесть записку",660,435,415,82,true)
        return
    if g.mode!="game":
        draw_rect(Rect2(0,0,1280,720),Color(0.01,0.04,0.06,0.02 if g.mode=="intro" else 0.76))
        if g.mode in ["intro","pause"]:
            button("exposure",["Свет • тёмный","Свет • средний","Свет • яркий"][g.exposure],37,35,237,60)
        if g.mode=="intro":
            neon(g.elapsed)
            center("С Е Д Ь М О Й     С П У С К",188,17,sea)
            center("Ты — D-714. Фонд приказал забрать три записи у буёв и вернуться.",563,21,white)
            button("start","ПОГРУЗИТЬСЯ",484,595,312,70,true)
            button("viewer","Осмотреть модель",846,595,280,70)
            button("quality","Графика: эконом" if g.low else "Графика: полная",154,595,280,70)
            button("sound","Без звука" if g.mute else "Звук",1080,35,152,60)
            return
        elif g.mode=="pause":
            center("ПАУЗА",105,58,white)
            center("Слева — движение, справа — поворот. Стрелки меняют глубину.",161,24,white)
            center("«Курс» ведёт к следующей цели. Считывай записи в радиусе 8 м.",203,23,sea)
            center("Остановись и погаси свет, если существо близко.",245,22,warm)
            for i in range(g.stage):
                center(g.LOGS[i],310+i*42,21,white)
            button("pause","Продолжить",475,456,330,70,true)
            button("start","Начать заново",475,546,330,66)
        else:
            center("ШЛЮЗ ОТКРЫТ" if g.mode=="won" else "СВЯЗЬ ПОТЕРЯНА",206,54,white)
            center("Записи     %d / 3       ·       Время     %d с"%[g.stage,int(g.elapsed)],272,24,sea)
            draw_multiline_string(font,Vector2(126,348),g.end_text,HORIZONTAL_ALIGNMENT_CENTER,1028,25)
            button("start","Погрузиться снова",466,489,348,76,true)
        button("home","В главное меню",475,630,330,65)
        button("sound","Без звука" if g.mute else "Звук",1080,35,152,60)
        button("quality","Графика: эконом" if g.low else "Графика: полная",804,35,255,60)
        return
    if g.view==0:
        for x in [0,1280]:
            var side=1 if x==0 else -1
            draw_polyline(PackedVector2Array([Vector2(x+side*230,0),Vector2(x+side*60,114),Vector2(x,280),Vector2(x,451),Vector2(x+side*55,648),Vector2(x+side*274,720)]),Color("0a1b20"),30,true)
    if g.flash>0:
        draw_rect(Rect2(0,0,1280,720),Color(.85,.32,.11,g.flash*.23))
    plate(Rect2(34,23,361,87),dark,Color("385c64"))
    label("O₂   %02d:%02d   ·   Корпус   %d/3"%[int(g.oxygen/60),int(g.oxygen)%60,g.strength],53,59,23,warm if g.oxygen<45 or g.strength==1 else white)
    label("%d м    /    %.1f м/с    /    Записи   %d/3"%[roundi(924-g.craft.position.y),g.velocity.length(),g.stage],53,90,19,sea)
    var goal:Vector3=g.WAY[g.stage]
    var dist=g.craft.position.distance_to(goal)
    var local=g.cam.to_local(goal)
    var angle=atan2(local.x,-local.z)
    var course="←  " if angle<-.2 else ("  →" if angle>.2 else "")
    plate(Rect2(443,24,394,60),dark,Color("385c64"))
    center(course+"   "+g.CALLS[g.stage]+"    /    %d м"%roundi(dist),63,24,warm)
    if local.z< -0.2:
        var pt=g.cam.unproject_position(goal)
        pt.x=clampf(pt.x,68,1212)
        pt.y=clampf(pt.y,153,480)
        var pts=PackedVector2Array()
        for i in range(5):pts.append(pt+Vector2.UP.rotated(i*PI/2)*18)
        draw_polyline(pts,warm,2.5,true)
        if dist<8 and g.stage<3:
            label("БУЙ",pt.x-20,pt.y+45,20,warm)
    if g.stage<3 and dist<=8:
        plate(Rect2(335,374,610,61),dark,sea)
        center("Тихий приём   •   %d%%"%int(g.listening*25) if g.listening>0 else "Сонар или 4 секунды без света и движения",412,22,white)
        if g.listening>0:draw_rect(Rect2(348,424,584*g.listening/4,4),sea)
    if g.view!=0:
        center("ЗАДНЯЯ КАМЕРА" if g.view==1 else "ВНЕШНЯЯ КАМЕРА",117,18,sea)
    if g.message_time>0:
        plate(Rect2(150,126,980,49),dark,Color("335961"))
        center(g.message,158,21,white)
    if g.craft.position.distance_to(g.WAY[3])<=13:
        center("ЗОНА ПРИЧАЛА",212,18,sea)
    elif g.beast.position.distance_to(g.craft.position)<19:
        center("АТАКА" if g.beast.state=="Атака" else ("ПОГАСИ СВЕТ И ЗАМРИ" if g.beast.state=="Взгляд" else "ДВИЖЕНИЕ РЯДОМ"),212,23,warm)
    if g.sonar>2.4:
        var t=(4-g.sonar)/1.6
        draw_arc(Vector2(640,360),maxf(1,t*732),0,TAU,100,Color(.55,1,.97,.55*(1-t)),3,true)
    button("pause","Ⅱ",1162,25,80,65)
    button("cabin","ПОЖАР" if g.emergency.state=="fire" else "Рубка",850,25,139,65,g.emergency.state!="ok")
    button("cam","Камера",999,25,148,65)
    draw_circle(origin,89,Color("05171a9c"))
    draw_arc(origin,89,0,TAU,64,Color("a3d4ce99"),2,true)
    draw_circle(origin+g.stick*69,34,Color("b4e1df9c"))
    label("ХОД",125,681,18,sea)
    button("up","↑",275,497,76,75,g.dive_axis==1)
    button("down","↓",275,583,76,75,g.dive_axis==-1)
    button("guide","Курс",755,604,136,78,g.auto_helm)
    button("lamp","Свет",906,604,136,78,g.lamp)
    button("ping","Сонар" if g.sonar<=0 else "%.1f с"%g.sonar,1057,604,181,78,g.sonar<=0 and dist<=8)
    radar()

func radar():
    var pos=Vector2(625,601)
    draw_circle(pos,84,Color("04181ec9"))
    for r in [40,80]:
        draw_arc(pos,r,0,TAU,64,Color("619c9d96"),1.6,true)
    draw_line(pos,pos+Vector2.UP*76,sea,1)
    draw_circle(pos,4,white)
    for i in 2:
        if i==1 and game.echo_time<=0:continue
        var point=game.craft.to_local(game.WAY[game.stage] if i==0 else game.echo)
        var p=Vector2(point.x,point.z).limit_length(38)
        draw_circle(pos+p*2,5 if i==0 else 7,warm if i==0 else sea)

func release_all():
    joy=-2
    depth=-2
    look=-2
    game.stick=Vector2.ZERO
    game.dive_axis=0

func touch(id,p,pressed):
    if not pressed:
        if id==joy:
            joy=-2
            game.stick=Vector2.ZERO
        if id==depth:
            depth=-2
            game.dive_axis=0
        if id==look:look=-2
        return
    for k in controls:
        if controls[k].has_point(p):
            if k in ["up","down"]:
                depth=id
                game.dive_axis=1 if k=="up" else -1
            else:
                game.action("paper" if k=="sheet" else k)
            return
    if game.mode=="cabin" and game.emergency.state!="ok":return
    if game.mode not in ["game","cabin"]:return
    if p.distance_to(origin)<119:
        joy=id
        game.stick=((p-origin)/69).limit_length()
    else:look=id

func drag(id,p,delta):
    if id==joy:
        game.stick=((p-origin)/69).limit_length()
    if id==look:
        if game.mode=="cabin":
            game.cabin.look_around(delta)
            return
        game.auto_helm=false
        game.yaw-=delta.x*0.0045
        game.pitch=clampf(game.pitch-delta.y*0.004,-0.91,0.91)

func _input(e):
    if e is InputEventMouse and e.device == -1:return
    if game==null:return
    if e is InputEventScreenTouch:touch(e.index,e.position,e.pressed)
    elif e is InputEventScreenDrag:drag(e.index,e.position,e.relative)
    elif e is InputEventMouseButton and e.button_index==MOUSE_BUTTON_LEFT:touch(-1,e.position,e.pressed)
    elif e is InputEventMouseMotion:drag(-1,e.position,e.relative)
    elif e is InputEventKey and e.pressed and not e.echo:
        if game.mode=="cabin" and e.keycode in [KEY_F,KEY_R]:
            game.action("torch" if e.keycode==KEY_F else "frame")
            return
        var keys={KEY_ENTER:"resume",KEY_T:"service",KEY_B:"cabin",KEY_N:"paper",KEY_F:"lamp",KEY_C:"cam",KEY_SPACE:"ping",KEY_P:"pause",KEY_ESCAPE:"pause",KEY_G:"guide"}
        if keys.has(e.keycode):game.action(keys[e.keycode])
        if e.keycode==KEY_ENTER and game.mode in ["intro","lost","won"]:game.start()

func neon(t):
    var glow=.93+.07*sin(t*1.46)
    for i in 4:
        var pts=PackedVector2Array()
        var c=Vector2(460+120*i,103)
        if i==0:
            pts.append(c+Vector2(-19,-44))
            pts.append(c+Vector2(19,-44))
            pts.append(c+Vector2(-5,-5))
            for n in 31:
                var a=-PI*.5+PI*1.5*n/30.0
                pts.append(c+Vector2(19*cos(a),19.5+24.5*sin(a)))
        else:
            for k in 2:
                for n in 21:
                    var a=PI*(k+n/20.0)
                    pts.append(c+Vector2(19*cos(a),25*(1-2*k)+19*sin(a)))
            pts.append(pts[0])
        for width in [68,48,34,22,14,9,5]:
            draw_polyline(pts,Color(.0,.98,.93,glow*1.88/width),width,true)
        draw_polyline(pts,Color(.45,1.0,.99,glow),2.6,true)

func letter():
    draw_rect(Rect2(0,0,1280,720),Color("030709cc"))
    var ink=Color("33291f")
    plate(Rect2(183,42,914,636),Color("e4d3ad"),Color("aa9065"),4)
    label("ФОНД   /   БТ-07     •     ЛИЧНЫЕ ВЕЩИ",240,106,21,ink)
    label("D-714     /     I I I I I I",796,106,22,Color("853f26"))
    draw_line(Vector2(240,131),Vector2(1040,131),ink,2)
    label("Если ты снова не узнаёшь свой почерк",240,184,32,ink)
    var lines=[
        "Проведи пальцем по краю листа. Шесть зарубок.",
        "Я делал по одной, пока ждал, когда откроют люк.",
        "Они каждый раз обещают свободу за последний спуск.",
        "",
        "Ира — твоя сестра. Она прячет наши голоса в буях.",
        "Считай сонаром все три записи. Если увидишь зелёные",
        "глаза, погаси свет и остановись.",
        "",
        "У причала передай архив в общий эфир. Пусть услышат все."]
    for i in lines.size():label(lines[i],240,235+37*i,24,ink)
    label("Я помню, как меня зовут.  Максим.",240,624,23,Color("81442c"))
    button("back","Сложить",835,576,201,70)

const ART=preload("res://maps/memory.png")
const TITLES=["Зарубки","Голос в наушниках","Пока я помню"]
const LINES=[
    ["На стенке люка шесть косых черт.","Я провожу пальцем по последней.","Под ногтем остаётся оранжевая краска.","","В записи шепчет девочка. Она считает","ступеньки вместе со мной. На седьмой","мы оба смеёмся."],
    ["«Максим, помнишь, как мы прятались","под лестницей, когда гремел гром?»","","Я узнаю голос сестры раньше, чем имя.","Ира работает на станции. После каждого","спуска она заново учит меня вспоминать.","Сегодня она оставила мне мой голос."],
    ["За стеклом открывается зелёный глаз.","С катушки звучит мой собственный голос.","","«Я обещал Ире вернуться. Если отдам","записи Фонду, меня снова отправят вниз.","Код общего канала я оставил на листке","под пультом. Пусть услышит весь причал»."]
]
func memory_page(i):
    draw_rect(Rect2(0,0,1280,720),Color("061316"))
    draw_texture_rect_region(ART,Rect2(53,24,336,672),Rect2(512*i+3,0,506,1024))
    label("БТ–07     /     ЗАПИСЬ  0%d   ИЗ   03"%(i+1),455,86,21,sea)
    label(TITLES[i],451,164,46,white)
    draw_line(Vector2(455,197),Vector2(1197,197),Color("36605e"),1)
    for j in LINES[i].size():
        label(LINES[i][j],455,253+41*j,26,Color("d5dfd9"))
    label("Тихий приём" if game.silent else "Импульс сонара",455,627,21,sea)
    label("+15 с кислорода  •  лимит 240 с",455,662,18,warm)
    button("resume","Продолжить",912,601,289,74,true)
