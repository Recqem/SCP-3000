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
const HOME=Vector2(148,556)
var ox=0.0
var oy=0.0
var comic_font=ThemeDB.fallback_font

func shade(col:Color):
    draw_rect(Rect2(-ox,-oy,size.x,size.y),col)

func bar(x,y,w,h,amount,col):
    draw_rect(Rect2(x,y,w,h),Color("06171d"))
    draw_rect(Rect2(x+1,y+1,(w-2)*clampf(amount,0.,1.),h-2),col)

func label(s,x,y,sz=21,col=Color.WHITE,w=-1,align=HORIZONTAL_ALIGNMENT_LEFT):
    draw_string(font,Vector2(x,y),s,align,w,sz,col)

func center(s,y,sz,col):
    label(s,0,y,sz,col,1280,HORIZONTAL_ALIGNMENT_CENTER)

var styles={}
func plate(rect:Rect2,color:Color,edge:Color,r=14):
    # Style boxes are cached: the HUD redraws every frame and should not allocate.
    var key=str(color)+str(edge)+str(r)
    var style=styles.get(key)
    if style==null:
        style=StyleBoxFlat.new()
        style.set_corner_radius_all(r)
        style.bg_color=color
        style.border_color=edge
        style.set_border_width_all(1)
        styles[key]=style
    draw_style_box(style,rect)

# In the dive HUD, controls hug the screen edges on wide phones.
var anchoring=false
func ax(x,w=0.):
    if not anchoring:return x
    var mid=x+w*.5
    return x-ox if mid<420 else (x+ox if mid>700 else x)

func home()->Vector2:
    return HOME-Vector2(ox if anchoring or (game and game.mode in ["game","cabin","helm"]) else 0.,0)

func button(key,title,x,y,w,h,on=false):
    x=ax(x,w)
    var rect=Rect2(x,y,w,h)
    controls[key]=rect
    plate(rect,sea if on else dark,sea if on else Color("64989aa0"),13)
    label(title,x,y+h*0.5+8,22,Color("092029") if on else white,w,HORIZONTAL_ALIGNMENT_CENTER)

func _draw():
    if game==null:return
    controls.clear()
    # The 1280x720 layout stays centred; extra screen width (20:9 phones) shows more ocean.
    ox=floorf((size.x-1280)*.5)
    oy=floorf((size.y-720)*.5)
    draw_set_transform(Vector2(ox,oy))
    var g=game
    anchoring=g.mode in ["game","cabin","helm"]
    if joy==-2:origin=home()
    if g.mode=="comic":
        shade(Color("071114"))
        var page=g.comic_pages[g.comic_index]
        g.comic.draw(self,page,g.comic_time,font)
        label("%d / %d"%[g.comic_index+1,g.comic_pages.size()],660,660,18,sea)
        button("skip","Пропустить",820,612,190,64)
        button("next","Далее  ›",1030,612,190,64,true)
        return
    if g.mode=="settings":
        settings_page()
        return
    if g.mode=="note":
        note_page(g.note_index)
        return
    if g.mode=="memory":
        memory_page(g.record_index)
        return
    if g.mode in ["paper","lastpaper"]:
        letter()
        return
    if g.mode=="cabin":
        var cx=-ox
        plate(Rect2(29+cx,22,560,75),dark,sea)
        label("БТ-07    /    КЛАСС D    /    D-714",51+cx,55,24,warm)
        label("Глубина %d м  •  Корпус %d/3  •  O₂ %d с  •  Энергия %d%%  •  Y-909 %d/3" % [924-g.craft.position.y,g.strength,g.oxygen,int(g.energy),g.samples],51+cx,82,16,white)
        var c=g.cabin
        button("home","В меню",1040,22,195,69)
        var e=g.emergency
        if g.launched:clarity_meter(g,29+cx,104)
        if e.water>.004:
            plate(Rect2(1040+ox,104,195,58),dark,Color("4aa0c0"))
            label("Вода  %d%%"%int(e.water*100),1058+ox,140,21,white)
            button("pump","Помпа: вкл" if e.pump else "Помпа",1040,170,195,62,e.pump)
        hints(g)
        if e.busy() or e.state!="ok":
            var burning=e.state in ["fire","spray"]
            var title="ПОЖАР   /   Пульт горит" if burning else ("ПРОБОИНА   /   Завари трещину" if e.state in ["crack","weld"] else "ТЕЧЬ   /   Завари обшивку")
            plate(Rect2(268,532,744,62),dark,warm)
            center(title,573,25,warm)
            if e.busy():
                plate(Rect2(340,628,600,20),dark,sea)
                draw_rect(Rect2(342,630,596*e.progress,16),sea)
            else:
                button("service","Огнетушитель" if burning else "Сварочный аппарат",437,609,406,81,true)
            return
        if e.open_leaks()>0:
            plate(Rect2(268,452,744,56),dark,Color("4aa0c0"))
            center("ТЕЧЬ ×%d   /   вода прибывает — завари пробоины"%e.open_leaks(),489,23,Color("bfe8ff"))
            button("service","Сварочный аппарат",281,612,240,76,true)
        else:
            button("service","Тренировка",281,612,240,76)
        button("helm","К управлению",982,612,258,76,true)
        button("sit","За пульт",811,22,215,69)
        button("torch","Фонарь",789,612,177,76,c.lantern.visible)
        stick_ring(g,"ШАГ")
        if c.focus!=null:
            var spot=c.camera.unproject_position(c.to_global(c.focus[2]))-Vector2(ox,oy)
            draw_arc(spot,30,0,TAU,40,warm,3,true)
            controls["use"]=Rect2(spot-Vector2(48,48),Vector2(96,96))
            button("use","◉  "+c.focus[1],516,520,254,68,true)
        if c.facing_screen():
            button("frame","Кадр %d / 3    ›"%(c.film_index+1),516,612,254,76)
        elif c.camera.position.z<1.68:
            button("paper","Записка",540,612,230,76)
            if c.camera.is_position_in_frustum(c.paper.global_position):
                var point=c.camera.unproject_position(c.paper.global_position)
                if point.distance_to(origin)>218:
                    controls["sheet"]=Rect2(point-Vector2(75,49),Vector2(150,98))
        if c.clock<9 and not g.launched:
            plate(Rect2(511,28,505,57),dark,sea)
            label("Слева — шаг. Справа — обзор. Архив сзади.",524,64,20,white)
        elif c.camera.position.z>=1.68 and not c.facing_screen():
            label("Корма   /   Архив на задней стене",606,62,21,white)
        return
    if g.mode=="decision":
        shade(Color("020d12ee"))
        center("СТАНЦИЯ «ГЛУБИНА-2»   /   ШЛЮЗ 07",128,36,warm)
        center("Три контейнера Y-909 на борту. Оператор ждёт груз. Ира ждёт на общей частоте.",206,24,white)
        center("Доказательства: журнал станции %s  •  записки %d из 4  •  записи буёв %d из 3"%["да" if g.station_found else "нет",g.found.size(),g.records.size()],258,20,sea)
        var ok=g.evidence()>=4
        center("Для полного эфира нужно не меньше 4 доказательств — у тебя %d."%g.evidence(),292,19,sea if ok else warm)
        button("return","Сдать груз Фонду",128,360,330,96)
        button("destroy","Уничтожить груз",475,360,330,96)
        button("truth","Раскрыть правду в эфире",822,360,330,96,true)
        label("Обещанная свобода",188,486,18,sea)
        label("Вернуть Y-909 в море",540,486,18,sea)
        label("Назвать имена на весь материк" if ok else "Попытка: улик мало",858,486,18,sea if ok else warm)
        if not g.read_paper:button("recover","Прочесть записку",500,540,280,62)
        button("home","В меню",520,632,240,62)
        return
    if g.mode!="game" and g.mode!="helm":
        shade(Color(0.01,0.04,0.06,0.02 if g.mode=="intro" else 0.76))
        if g.mode in ["intro","pause"]:
            button("exposure",["Свет • тёмный","Свет • средний","Свет • яркий"][g.exposure],37,35,237,60)
            button("settings","Настройки",290,35,200,60)
        if g.mode=="intro":
            neon(g.elapsed)
            center("S C P - 3 0 0 0   •   Т Ы    З Д Е С Ь    У Ж Е    Б Ы Л",222,17,sea)
            center("Ты — D-714. Фонд обещает свободу за три контейнера вещества Y-909.",563,21,white)
            button("start","ПОГРУЗИТЬСЯ",484,595,312,70,true)
            button("viewer","Осмотреть модель",846,595,280,70)
            button("quality","Графика: "+g.settings.QUALITY_NAMES[g.quality].to_lower(),154,595,280,70)
            button("sound","Без звука" if g.mute else "Звук",1080,35,152,60)
            if g.endings_seen.size()>0:
                center("Открыто концовок: %d из 3"%g.main_endings_seen(),690,18,sea)
            return
        elif g.mode=="pause":
            center("ПАУЗА   /   "+g.Story.CHAPTERS[g.chapter].to_upper(),105,40,white)
            center("Цель: "+objective_text(g),158,24,warm)
            center("Слева — движение, справа — поворот. Стрелки меняют глубину. «Курс» ведёт к цели.",206,21,white)
            center("Сканер и бур работают, пока палец лежит на кнопке. Существо слышит дрель.",242,21,sea)
            center("Y-909: %d из 3   •   Энергия %d%%   •   Записи буёв %d из 3   •   Записки %d из 4"%[g.samples,int(g.energy),g.records.size(),g.found.size()],290,20,sea)
            for k in g.records:
                pass
            button("pause","Продолжить",475,456,330,70,true)
            button("start","Начать заново",475,546,330,66)
        else:
            center(g.end_title if g.end_title!="" else ("ШЛЮЗ ОТКРЫТ" if g.mode=="won" else "СВЯЗЬ ПОТЕРЯНА"),206,54,white)
            center("Y-909     %d / 3       ·       Время     %d с       ·       Концовок открыто     %d / 3"%[g.samples,int(g.elapsed),g.main_endings_seen()],272,24,sea)
            draw_multiline_string(font,Vector2(126,348),g.end_text,HORIZONTAL_ALIGNMENT_CENTER,1028,25)
            button("start","Погрузиться снова",466,489,348,76,true)
        button("home","В главное меню",475,630,330,65)
        button("sound","Без звука" if g.mute else "Звук",1080,35,152,60)
        button("quality","Графика: "+g.settings.QUALITY_NAMES[g.quality].to_lower(),804,35,255,60)
        return
    var helm=g.mode=="helm"
    if g.view==0 and not helm:
        for x in [-ox,1280+ox]:
            var side=1 if x==-ox else -1
            draw_polyline(PackedVector2Array([Vector2(x+side*230,0),Vector2(x+side*60,114),Vector2(x,280),Vector2(x,451),Vector2(x+side*55,648),Vector2(x+side*274,720)]),Color("0a1b20"),30,true)
    if g.flash>0:
        shade(Color(.85,.32,.11,g.flash*.23))
    var lx=ax(34,361)-34
    plate(Rect2(34+lx,23,361,112),dark,Color("385c64"))
    label("O₂   %02d:%02d   ·   Корпус   %d/3"%[int(g.oxygen/60),int(g.oxygen)%60,g.strength],53+lx,59,23,warm if g.oxygen<45 or g.strength==1 else white)
    var depth_shown=924-g.craft.position.y
    if g.mind.unease()>.6 and int(g.elapsed*.7)%5==0:depth_shown+=37*sin(g.elapsed)
    label("%d м   /   %.1f атм   /   %.1f м/с"%[roundi(depth_shown),g.pressure,g.velocity.length()],53+lx,88,19,sea)
    label("Энергия",53+lx,121,17,warm if g.energy<20 else sea)
    bar(130+lx,110,110,12,g.energy/100.,Color(.5,.95,.85) if g.energy>=20 else Color(1,.5,.3))
    label("Y-909",256+lx,121,17,Color("ffc070"))
    for i in 3:
        var level=1. if i<g.samples else (g.fill if i==g.samples and g.drill_index>=0 else 0.)
        draw_rect(Rect2(312+lx+i*26,106,20,20),Color("06171d"))
        draw_rect(Rect2(314+lx+i*26,124-16*level,16,16*level),Color("ffb04a"))
    clarity_meter(g,34+lx,141)
    if g.emergency.water>.004 or g.emergency.open_leaks()>0:
        label("ТЕЧЬ ×%d   вода %d%%"%[g.emergency.open_leaks(),int(g.emergency.water*100)],53+lx,201,19,Color("bfe8ff"))
    var goal:Vector3=g.target()
    var dist=g.craft.position.distance_to(goal)
    var local=g.craft.to_local(goal) if helm else g.cam.to_local(goal)
    var angle=atan2(local.x,-local.z)
    var course="←  " if angle<-.2 else ("  →" if angle>.2 else "")
    plate(Rect2(443,24,394,60),dark,Color("385c64"))
    var unknown=g.objective=="find" and not g.located
    center(course+"   "+g.mind.garble(g.target_name(),7)+("    /    ? м" if unknown else "    /    %d м"%roundi(dist)),63,24,warm)
    label(g.Story.CHAPTERS[g.chapter],452,104,17,sea)
    if not helm and local.z< -0.2 and not unknown:
        var pt=g.cam.unproject_position(goal)-Vector2(ox,oy)
        pt.x=clampf(pt.x,68,1212)
        pt.y=clampf(pt.y,153,480)
        var pts=PackedVector2Array()
        for i in range(5):pts.append(pt+Vector2.UP.rotated(i*PI/2)*18)
        draw_polyline(pts,warm,2.5,true)
        if dist<14:
            label(g.target_name(),pt.x-30,pt.y+45,20,warm)
    # Y-909 deposits after the scan.
    if not helm and g.objective=="extract":
        for i in g.beast.ore.size():
            if g.beast.ore_left(i)<.05:continue
            var at=g.beast.ore_world(i)
            if g.cam.to_local(at).z<-.5 and at.distance_to(g.craft.position)<26:
                var pt=g.cam.unproject_position(at)-Vector2(ox,oy)
                draw_arc(pt,13,0,TAU,24,Color(1,.7,.3,.8),2,true)
    if g.listen_buoy>=0 or g.nearest_buoy()>=0:
        plate(Rect2(335,374,610,61),dark,sea)
        center("Запись буя   •   %d%%"%int(g.listening*25) if g.listening>0 else "Буй: сонар или 4 секунды без света и движения",412,22,white)
        if g.listening>0:draw_rect(Rect2(348,424,584*g.listening/4,4),sea)
    elif g.objective=="scan":
        var near=g.beast.position.distance_to(g.craft.position)<20. or g.nearest_body()<18.
        plate(Rect2(335,374,610,61),dark,Color("ffb04a") if near else sea)
        center("Скан поверхности   •   %d%%"%int(g.scan*100) if near else "Подойди к существу ближе 18 м для сканирования",412,22,white)
        if g.scan>0:draw_rect(Rect2(348,424,584*g.scan,4),Color("ffb04a"))
    elif g.objective=="extract" and (g.drill_index>=0 or g.drill_held):
        plate(Rect2(335,374,610,61),dark,Color("ffb04a"))
        center("Добыча Y-909   •   контейнер %d   •   %d%%"%[g.samples+1,int(g.fill*100)],412,22,white)
        draw_rect(Rect2(348,424,584*g.fill,4),Color("ffb04a"))
    if helm:
        center("ПУЛЬТ   /   МОНИТОР: "+["НОС","МАНИПУЛЯТОР","КОРМА"][g.monitor_view],136,18,sea)
    elif g.view!=0:
        center("ЗАДНЯЯ КАМЕРА" if g.view==1 else "ВНЕШНЯЯ КАМЕРА",136,18,sea)
    if g.message_time>0:
        plate(Rect2(150,146,980,49),dark,Color("335961"))
        center(g.message,178,21,white)
    if not helm:
        for i in g.ocean.notes:
            if g.found.has(i):continue
            var at=g.ocean.notes[i].position
            var near=g.craft.position.distance_to(at)
            if near<16 and g.cam.to_local(at).z<-.5:
                var pt=g.cam.unproject_position(at)-Vector2(ox,oy)
                draw_circle(pt,7,Color(1,.7,.35,.7))
                label("КАПСУЛА  %d м"%roundi(near),pt.x-52,pt.y-16,17,warm)
    if g.craft.position.distance_to(g.DOCK)<=13:
        center("ЗОНА СТАНЦИИ",232,18,sea)
    elif g.beast.position.distance_to(g.craft.position)<19 and g.beast.awake():
        center("АТАКА" if g.beast.state=="Атака" else ("ПОГАСИ СВЕТ И ЗАМРИ" if g.beast.state=="Взгляд" else ("ОНО КРУЖИТ" if g.beast.state=="Окружение" else "ДВИЖЕНИЕ РЯДОМ")),232,23,warm)
    if g.sonar>2.4:
        var t=(4-g.sonar)/1.6
        draw_arc(Vector2(640,360),maxf(1,t*732),0,TAU,100,Color(.55,1,.97,.55*(1-t)),3,true)
    button("pause","Ⅱ",1162,25,80,65)
    var alarm=g.emergency.state!="ok" or g.emergency.open_leaks()>0
    if helm:
        button("stand","ПОЖАР" if g.emergency.state=="fire" else ("ТЕЧЬ" if g.emergency.open_leaks()>0 else "Встать"),850,25,139,65,alarm)
        button("outside","Обзор",999,25,148,65)
        button("monitor","Монитор",999,100,148,56)
    else:
        button("cabin","ПОЖАР" if g.emergency.state=="fire" else ("ТЕЧЬ" if g.emergency.open_leaks()>0 else "Рубка"),850,25,139,65,alarm)
        button("cam","Камера",999,25,148,65)
    stick_ring(g,"ХОД")
    button("up","↑",275,497,76,75,g.dive_axis==1)
    button("down","↓",275,583,76,75,g.dive_axis==-1)
    button("guide","Курс",755,604,136,78,g.auto_helm)
    button("lamp","Свет",906,604,136,78,g.lamp and not g.power_out)
    button("ping","Сонар" if g.sonar<=0 else "%.1f с"%g.sonar,1057,604,181,78,g.sonar<=0 and (g.nearest_buoy()>=0 or g.objective=="find"))
    if g.objective in ["scan"]:
        button("scan","Скан  ◉",1057,516,181,72,g.scanning)
    if g.objective=="extract" or g.arm.out:
        button("arm","Манипулятор",1057,516,181,72,g.arm.out)
        if g.arm.deployed() and g.objective=="extract":
            button("drill","Бурить  ◉",866,516,181,72,g.drill_held)
    radar()
    hints(g)

func objective_text(g)->String:
    match g.objective:
        "station":return "дойти до заброшенной станции «Глубина-1»"
        "find":return "найти SCP-3000 гидролокатором"
        "scan":return "просканировать поверхность существа"
        "extract":return "заполнить контейнеры Y-909 (%d из 3)"%g.samples
        "return":return "вернуться с грузом на станцию «Глубина-2»"
        _:return "решить судьбу груза"

func radar():
    var pos=Vector2(625,601)
    draw_circle(pos,84,Color("04181ec9"))
    for r in [40,80]:
        draw_arc(pos,r,0,TAU,64,Color("619c9d96"),1.6,true)
    draw_line(pos,pos+Vector2.UP*76,sea,1)
    draw_circle(pos,4,white)
    var g=game
    for i in 3:
        if g.records.has(i):continue
        var b=g.craft.to_local(g.WAY[i])
        var q=Vector2(b.x,b.z)
        if q.length()<38:draw_circle(pos+q*2,3,Color("7dd3ff"))
    for i in 3:
        if i==0 and g.objective=="find" and not g.located:continue
        if i==1 and g.echo_time<=0:continue
        if i==2 and g.mind.false_echo_time<=0:continue
        var point=g.craft.to_local([g.target(),g.echo,g.mind.false_echo][i])
        var p=Vector2(point.x,point.z).limit_length(38)
        draw_circle(pos+p*2,5 if i==0 else 7,warm if i==0 else sea)

func release_all():
    for id in held:game.hold(held[id],false)
    held.clear()
    origin=home()
    joy=-2
    depth=-2
    look=-2
    game.stick=Vector2.ZERO
    game.dive_axis=0

var held={}
func touch(id,p,pressed):
    p-=Vector2(ox,oy)
    if not pressed:
        if held.has(id):
            game.hold(held[id],false)
            held.erase(id)
        if id==joy:
            joy=-2
            origin=home()
            game.stick=Vector2.ZERO
        if id==depth:
            depth=-2
            game.dive_axis=0
        if id==look:look=-2
        return
    for k in controls:
        if controls[k].has_point(p):
            if k in ["scan","drill"]:
                held[id]=k
                game.hold(k,true)
            elif k in ["up","down"]:
                depth=id
                game.dive_axis=1 if k=="up" else -1
            else:
                game.action("paper" if k=="sheet" else k)
            return
    if game.mode=="comic":
        game.action("next")
        return
    if game.mode=="cabin" and game.emergency.busy():return
    if game.mode not in ["game","cabin","helm"]:return
    # Floating stick: anywhere in the lower-left quarter, centred under the thumb.
    var h=home()
    if p.distance_to(h)<119 or (p.x<430 and p.y>330):
        joy=id
        origin=p if p.distance_to(h)>=60 else h
        game.stick=((p-origin)/69).limit_length()
    else:look=id

func drag(id,p,delta):
    p-=Vector2(ox,oy)
    delta*=game.settings.sensitivity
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
        if game.mode=="cabin" and e.keycode==KEY_U:
            game.action("use")
            return
        if game.mode=="comic" and e.keycode in [KEY_ENTER,KEY_SPACE]:
            game.action("next")
            return
        var keys={KEY_ENTER:"resume",KEY_T:"service",KEY_B:"cabin",KEY_N:"paper",KEY_F:"lamp",KEY_C:"cam",KEY_SPACE:"ping",KEY_P:"pause",KEY_ESCAPE:"pause",KEY_G:"guide",KEY_O:"settings",KEY_M:"arm",KEY_H:"sit",KEY_J:"stand",KEY_K:"outside",KEY_L:"monitor"}
        if keys.has(e.keycode):game.action(keys[e.keycode])
        if e.keycode==KEY_ENTER and game.mode in ["intro","lost","won"]:game.start()

func neon(t):
    var glow=.93+.07*sin(t*1.46)
    for i in 4:
        var pts=PackedVector2Array()
        var c=Vector2(460+120*i,138)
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
    shade(Color("030709cc"))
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
        "Им нужен только Y-909 из ран на его теле. Три банки.",
        "Если зелёный глаз открылся — гаси свет и замри.",
        "",
        "У причала решай сам: отдать груз, сжечь его — или в эфир."]
    for i in lines.size():label(lines[i],240,235+37*i,24,ink)
    label("Я помню, как меня зовут.  Максим.",240,624,23,Color("81442c"))
    button("back","Сложить",835,576,201,70)

const ART=preload("res://maps/memory.png")
func memory_page(i):
    shade(Color("061316"))
    var panel=clampi(i,0,2)
    var rec=game.Story.RECORDS[panel]
    draw_texture_rect_region(ART,Rect2(53,24,336,672),Rect2(512*panel+3,0,506,1024))
    label("БУЙ  0%d     /     ЗАПИСЬ ПРОШЛОГО СПУСКА     /     %d ИЗ 3"%[panel+1,game.records.size()],455,86,21,sea)
    label(rec.title,451,164,46,white)
    draw_line(Vector2(455,197),Vector2(1197,197),Color("36605e"),1)
    for j in rec.lines.size():
        draw_multiline_string(font,Vector2(455,253+82*j),game.mind.garble(rec.lines[j],j),HORIZONTAL_ALIGNMENT_LEFT,740,26,-1,Color("d5dfd9"))
    label("Тихий приём" if game.silent else "Импульс сонара",455,627,21,sea)
    label("+15 с кислорода  •  доказательство для эфира",455,662,18,warm)
    button("resume","Продолжить",912,601,289,74,true)

func stick_ring(g,title):
    draw_circle(origin,89,Color("05171a9c"))
    draw_arc(origin,89,0,TAU,64,Color("a3d4ce99"),2,true)
    draw_circle(origin+g.stick*69,34,Color("b4e1df9c"))
    label(title,origin.x-23,origin.y+125,18,sea)

func clarity_meter(g,x,y):
    var c=g.mind.clarity
    plate(Rect2(x,y,232,40),dark,Color("385c64"))
    label("Ясность",x+14,y+27,17,sea if c>.4 else warm)
    bar(x+96,y+14,122,12,c,Color(.5,.95,.85).lerp(Color(1,.55,.3),1.-c))

# Radio subtitles and inner voice; shown over every in-dive screen.
func hints(g):
    if g.radio_time>0 and g.settings.subtitles:
        var line:String=g.radio_msg[1]
        var shown=line.substr(0,int(g.radio_age*38))
        var who:String=g.radio_msg[0]
        plate(Rect2(300,250 if g.mode=="cabin" else 438,680,86),Color("04121acc"),Color("7dffb0") if g.radio_msg[2] else Color("c67f6a"),10)
        var y0=278 if g.mode=="cabin" else 466
        label("РАЦИЯ  •  "+who,320,y0,17,Color("7dffb0") if g.radio_msg[2] else Color("ffb29a"))
        draw_multiline_string(font,Vector2(320,y0+26),shown,HORIZONTAL_ALIGNMENT_LEFT,640,20,-1,white)
    if g.thought_time>0:
        var a=clampf(g.thought_time,0.,1.)*clampf((6.-g.thought_time)*1.5,0.,1.)
        center("«"+g.thought+"»",252 if g.mode=="game" else 200,21,Color(.85,.92,1.,a*.9))

func note_page(i):
    shade(Color("030709dd"))
    var story=game.Story
    var n=story.NOTES[i]
    var ink=Color("2b241c")
    plate(Rect2(183,42,914,636),Color("dccfae") if i!=2 else Color("cfd3c4"),Color("8f7b58"),4)
    label(n.from,240,98,18,Color("6a5a44"))
    label(n.title,240,150,34,ink)
    draw_line(Vector2(240,170),Vector2(1040,170),ink,2)
    for j in n.lines.size():
        label(game.mind.garble(n.lines[j],j+i*10),240,222+40*j,23,ink)
    label("Записка %d из 4"%(i+1),240,640,19,Color("6a5a44"))
    button("resume","Продолжить",835,592,220,66,true)

func settings_page():
    shade(Color("041014f2"))
    var s=game.settings
    center("НАСТРОЙКИ",96,40,white)
    var rows=[
        ["quality","Качество графики",s.QUALITY_NAMES[s.quality]],
        ["fps","Ограничение кадров","%d FPS"%s.fps],
        ["sens","Чувствительность обзора","%.1f"%s.sensitivity],
        ["vol","Громкость","%d%%"%int(s.volume*100)],
        ["vibrate","Вибрация",("вкл" if s.vibrate else "выкл")],
        ["subtitles","Субтитры рации",("вкл" if s.subtitles else "выкл")]]
    for i in rows.size():
        var y=140+i*78
        plate(Rect2(240,y,800,66),dark,Color("385c64"))
        label(rows[i][1],270,y+42,23,white)
        label(rows[i][2],690,y+42,23,warm)
        if rows[i][0] in ["sens","vol"]:
            button(rows[i][0]+"_down","−",840,y+6,80,54)
            button(rows[i][0]+"_up","+",940,y+6,80,54)
        else:
            button(rows[i][0],"Сменить",860,y+6,160,54)
    center("Низкое качество: 62% разрешения 3D, без теней и свечения, меньше частиц и водорослей.",630,18,sea)
    button("back","Готово",530,650,220,60,true)
