extends RefCounted
signal event(code: String)
var seen := {}
var notes := {}
var count := 0
var noise := 0.0
var cooldown := 0.0
var fog := 0.0
var calm := 0.0
var voice := 24.0
var held := 0.0
var target := ""
var dock := false
var ending := ""

func start():
	for i in range(1,4):
		once("RAD_INTRO_"+str(i))

func once(code:String) -> bool:
	if seen.has(code): return false
	seen[code] = true
	event.emit(code)
	return true

func sonar() -> bool:
	if ending != "" or cooldown>0: return false
	cooldown = 4
	noise = minf(100,noise+40)
	event.emit("PING")
	if noise>=65: event.emit("LOUD_ECHO")
	return true

func reset_hold():
	target = ""
	held = 0

func step(delta:float, f:Dictionary):
	if ending!="" or not is_finite(delta) or delta<=0: return
	var dt := minf(delta,0.25)
	cooldown=maxf(0,cooldown-dt)
	noise=maxf(0,noise-3*dt)
	if f.depth>=500 and once("RAD_SCALE"): event.emit("COIL_PASS")
	if f.depth>=690: once("VOICE_1")
	var z := ["field","station","canyon"].find("field" if not f.has("zone") else f.zone)
	var valid := seen.has("VOICE_1") and z>=0 and z<=count
	if valid: once(["RAD_A1_ARRIVE","RAD_A2_ARRIVE","RAD_A3_ENTER"][z])
	if valid and z==1 and f.get("light_distance",INF)<=5 and once("RAD_A2_LIGHT"): event.emit("LURE_OFF")
	var old := int(fog/25)
	var eye:bool = valid and z==2 and f.get("eye_visible",false)
	if eye and once("RAD_A3_EYE"): fog+=25
	var rate := 9*int(eye)+3*int(f.get("body_distance",INF)<15)+7*int(f.get("cloud",false))+int(count==3)
	calm=0 if rate>0 else calm+dt
	fog=clampf(fog+dt*(rate*(1.5 if noise>=65 else 1.0)-(5 if calm>=3 else 0)),0,100)
	if mini(3,old)!=mini(3,int(fog/25)): event.emit("FOG_"+str(mini(3,int(fog/25))))
	if count==3:
		dock=f.get("cable_distance",INF)<=4
		if dock: once("RAD_FIN_2")
		else:
			voice-=dt
			if voice<=0:
				event.emit("VOICE_FIN")
				voice+=24
	var id:String=f.get("focus","")
	var beacon := z==count and id=="b"+str(z+1)
	var note := id.length()==2 and id[0]=="n" and id[1] in "123456789" and floori((int(id[1])-1)/3.0)==z and not notes.has(id)
	if not valid or not f.get("hold",false) or f.get("distance",INF)>6 or absf(f.get("speed",0))>1.5 or not (beacon or note):
		reset_hold()
		return
	if target!=id:
		reset_hold()
		target=id
	held+=dt
	if held+0.00001 < (2 if beacon else 1): return
	reset_hold()
	if note:
		notes[id]=true
		event.emit("NOTE_"+id[1])
		if notes.size()==9: event.emit("RECORD_UNLOCKED")
	else:
		count+=1
		for code in [["LOG_01","RAD_A1_AFTER","VOICE_2"],["LOG_02","SHIFT_6","RAD_A2_AFTER","VOICE_3"],["LOG_03","RAD_A3_AFTER","AWAKE","RAD_FIN_1"]][z]:
			event.emit(code)

func choose(choice:String) -> bool:
	if not dock or ending!="" or not choice in ["rise","answer","record"]: return false
	if choice=="record" and notes.size()!=9: return false
	ending=choice
	reset_hold()
	event.emit({"rise":"END_NINTH","answer":"END_VOICE","record":"END_RECORD"}[choice])
	return true
