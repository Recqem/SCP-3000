extends SceneTree
func _initialize():
	run.call_deferred()

func run():
	for choice in ["rise","answer","record"]:
		var p=load("res://scenes/pilot/Pilot.tscn").instantiate()
		root.add_child(p)
		p.set_process(false)
		for i in 24: p._process(0.25)
		p.touch(1,p.PAD+Vector2(80,0),true,false)
		p._process(0.1)
		assert(p.boat.x>320)
		p.touch(1,p.PAD,false,false)
		assert(p.dive.sonar() and not p.dive.sonar())
		p.inventory()
		p.use_item(0)
		assert(p.dive.noise==0 and not p.supplies[0])
		for z in 3:
			if choice=="record":
				for i in 3:
					p.boat=p.items["n"+str(z*3+i+1)]
					scan(p,4)
			p.boat=p.items["b"+str(z+1)]
			scan(p,3)
			assert(p.dive.count==z and p.dive.held==0)
			scan(p,8)
			assert(p.dive.count==z+1)
		p.boat=p.CABLE
		p._process(0.1)
		if choice!="record": assert(not p.dive.choose("record"))
		p.touch(2,Vector2(300+230*["rise","answer","record"].find(choice),620),true,false)
		assert(p.dive.ending==choice and p.page>=0)
		print(choice," OK ",p.dive.notes.size()," notes")
		p.free()
	quit()
func scan(p,steps):
	p.touch(0,p.SCAN.get_center(),true,false)
	for i in steps: p._process(0.25)
	p.touch(0,p.SCAN.get_center(),false,false)
