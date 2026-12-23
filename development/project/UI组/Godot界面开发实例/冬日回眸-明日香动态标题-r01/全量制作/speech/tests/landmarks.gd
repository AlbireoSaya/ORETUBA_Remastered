extends RefCounted
# One resident actor, shared between the two read-only inspectors.
const PHASES:=[0.52,0.85,0.925,1.8,3.7,5.5]
func run(host:SceneTree)->Dictionary:
	var eyes:RefCounted=host.external("../inspection/eyes/inspector.gd")
	var blink:bool=host.cases.has("naturaleyes")
	var review:bool=host.cases.has("alignment")
	var body:RefCounted=null if blink else host.external("../inspection/body/inspector.gd")
	var coverage:RefCounted=host.external("../inspection/body/coverage.gd") if host.cases.has("coverage") else body
	if not eyes or (not blink and (not body or not coverage)):return {"ok":false,"failures":["Missing inspector"]}
	var phases:Array=PHASES.duplicate()
	if blink:
		phases.clear()
		for i in range(46,76):phases.append(i/60.0)
		if host.cases.has("critical"):
			phases.clear()
			for i in [52,64,65,66]:phases.append(i/60.0)
	var stage:Control=load("res://motion/actors/stage.gd").new()
	host.root.add_child(stage)
	var ids:Array=host.rows.keys()
	if host.cases.has("target"):ids=JSON.parse_string(FileAccess.get_file_as_string(host.out+"/target.json"))
	for arg:String in host.cases:
		if arg.begins_with("range:"):
			var r:=arg.split(":")
			ids=ids.slice(int(r[1]),int(r[1])+int(r[2]))
	var f:=FileAccess.open(host.out+"/landmarks.jsonl",FileAccess.WRITE)
	var phases_only:bool=host.cases.has("intermediate")
	var secondary:RefCounted
	var supplement:FileAccess
	var here:String=host.out
	var destination:=here+"/intermediate"
	var skip:Array=[]
	var pending:Array=[]
	var picks:Array=[52/60.0,64/60.0,65/60.0,66/60.0]
	if phases_only:
		skip=JSON.parse_string(FileAccess.get_file_as_string(destination+"/reuse.json"))
		secondary=host.external("../inspection/eyes/inspector.gd")
		supplement=FileAccess.open(destination+"/landmarks.jsonl",FileAccess.WRITE)
	var failures:=[]
	var saved:={}
	var n:=0
	var gpu:=0
	for id:String in ids:
		var row:Dictionary=host.rows[id]
		stage.select(row,true)
		eyes.prepare(host,stage,row)
		if not blink:body.prepare(host,stage,row)
		for t:float in phases:
			var keep:bool=not blink and coverage.keep(id,t)
			if review:
				keep=id.begins_with("portrait:yuu02") and (abs(t-0.52)<0.0001 or abs(t-3.7)<0.0001)
			stage.tick(0.0,{"t":t,"mouth":0.0,"voice":false,"speech":0.0})
			await host._frames()
			var snap:Dictionary=stage.snapshot()
			var im:Image=null
			if t<5.0 or keep:
				im=host.root.get_texture().get_image()
				gpu+=1
			var a:Dictionary=eyes.inspect(host,stage,row,t,snap,im)
			var b:Dictionary={} if blink else body.inspect(host,stage,row,t,snap,im)
			var item:={"id":id,"t":t,"size":row.size,"face":snap.get("face",{}),"eyes":a,"body":b,"ready":snap.ready,"mode":snap.mode,
				"sha256":row.get("sha256",""),"recipe_id":row.get("recipe_id",""),"parts":[]}
			for part:Dictionary in row.get("parts",[]):item.parts.append(part.sha256)
			if not snap.ready or snap.id!=id or snap.pose_pending or snap.expression_mix!=1 or not a.get("ok",true) or not b.get("ok",true):
				failures.append([id,t,snap.id,a.get("error",""),b.get("error","")])
			if keep:
				var label:="body-%s-%03d.png"%[id.get_slice(":",1),roundi(1000.0*t)]
				host.check(im.save_png(host.out+"/"+label)==OK,"Body frame "+id)
				item["png"]=label
				saved[label]=FileAccess.get_sha256(host.out+"/"+label)
			f.store_line(JSON.stringify(item))
		if phases_only and id not in skip and int(stage.snapshot().face.get("blink_eyes",0))>0:
			# Share the resident actor. Route only the second reader's open()
			# to its own stream and restore the parent before drawing a frame.
			host.out=destination
			secondary.prepare(host,stage,row)
			host.out=here
			pending.append(id)
			for t:float in picks:
				stage.tick(0.0,{"t":t,"mouth":0.0,"voice":false,"speech":0.0})
				await host._frames()
				var snap:Dictionary=stage.snapshot()
				var im:Image=host.root.get_texture().get_image()
				var pupil:Dictionary=secondary.inspect(host,stage,row,t,snap,im)
				if not snap.ready or snap.id!=id or snap.pose_pending or snap.expression_mix!=1 or not pupil.get("ok",false):
					failures.append([id,t,"Intermediate blink inspection"])
				var item:={"id":id,"t":t,"size":row.size,"face":snap.face,"eyes":pupil,"body":{},"ready":snap.ready,"mode":snap.mode,
					"sha256":row.get("sha256",""),"recipe_id":row.get("recipe_id",""),"parts":[]}
				for part:Dictionary in row.get("parts",[]):item.parts.append(part.sha256)
				supplement.store_line(JSON.stringify(item))
		n+=1
		if n%30==0:f.flush()
	eyes.finish()
	if phases_only:
		secondary.finish()
		supplement.close()
		var roster:=FileAccess.open(destination+"/target.json",FileAccess.WRITE)
		roster.store_string(JSON.stringify(pending))
		roster.close()
		var detail:={"ok":failures.is_empty(),"failures":failures,"count":pending.size(),"gpu_frames":pending.size()*picks.size(),"phases":picks,
			"marks":FileAccess.get_sha256(destination+"/landmarks.jsonl"),"rgb":FileAccess.get_sha256(destination+"/eyes.rgb"),"saved":{}}
		host.results.intermediate=detail
		var report:=FileAccess.open(destination+"/probe.json",FileAccess.WRITE)
		report.store_string(JSON.stringify({"details":{"naturaleyes":detail},"errors":failures,"window":[1440,1080]}))
		report.close()
	if not blink:body.finish()
	f.close()
	stage.queue_free()
	await host._frames(4)
	return {"ok":failures.is_empty(),"failures":failures,"gpu_frames":gpu,"count":n,"phases":phases,"marks":FileAccess.get_sha256(host.out+"/landmarks.jsonl"),"saved":saved}

