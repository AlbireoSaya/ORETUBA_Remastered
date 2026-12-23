extends RefCounted
# The first script is a direct, unpredicted selection. The second prepares exactly the same next row.
const Stage:=preload("res://motion/actors/stage.gd")
const Forecast:=preload("res://motion/actors/forecast.gd")
const STEP:=1.0/60.0

func capture(host:SceneTree,stage:Stage,first:Dictionary,last:Dictionary,warm:bool) -> Dictionary:
	stage.select(first,true)
	stage.tick(0,{"t":1.1,"mouth":0.72,"voice":true})
	await host._frames(2)
	var prepared:=false
	var ticket:RefCounted
	if warm:
		host.check(stage.prepare_pose(last),"Prepare "+last.id)
		var timeout:=Time.get_ticks_msec()+6000
		while Forecast._active and Time.get_ticks_msec()<timeout:await host._frames()
		ticket=stage._forecast
		prepared=ticket!=null and not ticket._ready.is_empty()
		host.check(prepared and not Forecast._active,"Pending "+last.id)
	var at:=Time.get_ticks_usec()
	stage.select(last,false)
	var cost:=Time.get_ticks_usec()-at
	if warm and prepared:
		host.check(not ticket._published.try_wait(),"Not consumed "+last.id)
	var ids:=[]
	var hashes:=[]
	var marks:=[]
	var before:=stage.snapshot()
	for n in range(1,16):
		stage.tick(STEP,{"t":1.1+STEP*n,"voice":true,"mouth":float(n)/20.0})
		var snap:=stage.snapshot()
		ids.append(snap.id)
		if n in [8,9,15]:
			await host._frames(2)
			hashes.append(host.stamp())
			marks.append([snap.id,snap.vertices,snap.pose_pending,snap.expression_mix])
	host.check(ids[-1]==last.id,"Wrong final image "+last.id)
	if before.pose_pending:
		host.check(ids.slice(0,8).all(func(x):return x==first.id) and ids.slice(8).all(func(x):return x==last.id),"Cut timing "+last.id)
	return {"immediate_us":cost,"consumed":prepared,"delayed":before.pose_pending,"ids":ids,"rgb":hashes,"states":marks}

func exercise(host:SceneTree,plan:Dictionary) -> Dictionary:
	var stage:=Stage.new()
	host.root.add_child(stage)
	var audit:={}
	for person:String in plan.pairs:
		var pair:Array=plan.pairs[person]
		var first:Dictionary=host.rows[pair[0]]
		var last:Dictionary=host.rows[pair[1]]
		var plain:Dictionary=await capture(host,stage,first,last,false)
		var warm:Dictionary=await capture(host,stage,first,last,true)
		for k in ["ids","rgb","states","delayed"]:
			host.check(plain[k]==warm[k],"Prepared path "+person+" "+k)
		audit[person]={"source":pair[0],"target":pair[1],"plain":plain,"prepared":warm}
	var released:=weakref(stage) as WeakRef
	stage.queue_free()
	await host._frames(3)
	host.check(Forecast._active==null and not released.get_ref(),"Worker or stage alive")
	return audit

