extends RefCounted
# Exercise the displayed viewport for every admitted row. No full-frame library is dumped.
func exercise(host:SceneTree, rows:Dictionary, kind:String, start:int, limit:int) -> Dictionary:
	var portraits:=kind=="portraits"
	var file:="res://motion/actors/stage.gd" if portraits else "res://motion/cg/stage.gd"
	var stage:Control=load(file).new()
	var checks:RefCounted=load(get_script().resource_path.get_base_dir()+"/../actors/geometry.gd").new() if portraits else null
	var keys:=[]
	for key:String in rows:
		if key.begins_with("portrait:" if portraits else "cg:"): keys.append(key)
	var marks:=[]
	var failures:=[]
	var chosen:=keys.slice(start,mini(keys.size(),start+limit)) if start>=0 else []
	if start<0:
		chosen=[]
		for id:String in keys:
			var initial:=["miy01","miy02a","hiy03","hiy05","kob07f","ai_01","asu_b01x","chi01i","kur04","hiy08"]
			if start==-2:
				initial=["extra_kaz_015","extra_kaz_015_v28","extra_kaz_016","extra_kaz_017","extra_pre_kur01","chi01i","asu_b01x","miy01","mar01"]
			if (portraits and id.trim_prefix("portrait:") in initial) or (not portraits and rows[id].mode=="static"):
				chosen.append(id)
	host.root.add_child(stage)
	var begin:=Time.get_ticks_usec()
	var stream:=FileAccess.open(host.out+"/screen.jsonl",FileAccess.WRITE)
	var seen:={}
	for id:String in chosen:
		var row:Dictionary=rows[id]
		var init:=Time.get_ticks_usec()
		stage.select(row,true)
		var cost:=Time.get_ticks_usec()-init
		var first:=""
		var second:=""
		var snap:={}
		var geometry:={}
		for n in 2:
			stage.tick(0.0,{"t":0.81 if n==0 else 3.24,"mouth":0.0 if n==0 else 0.63,"voice":true})
			await host._frames()
			if n==0:
				first=host.stamp()
				snap=stage.snapshot()
				if checks: geometry=checks.inspect(stage)
			else: second=host.stamp()
		var expected:bool=row.get("quality","")!="static" if portraits else row.get("mode")=="motion"
		var moving:=first!=second
		var reason:=""
		if not snap.get("ready",false) or snap.id!=id:
			reason="missing"
		elif portraits and not geometry.get("ok",false):
			reason="geometry"
		elif snap.mode!=("dynamic" if expected else "static"):
			reason="unexpected_mode"
		elif moving!=expected:
			reason="static_pixels" if expected else "unexpected_motion"
		elif not portraits and int(snap.get("people",0))>1:
			var channels:Array=snap.get("channels",[])
			if channels.size()>1 and channels[0]==channels[1]:reason="shared_phase"
		if not reason.is_empty(): failures.append([id,reason])
		var trace:={"id":id,"load_us":cost,"elapsed_us":Time.get_ticks_usec()-init,
			"mode":snap.get("mode",""),"error":snap.get("error",""),"failure":reason,
			"first":first,"second":second,"geometry":geometry,"people":snap.get("people",0),
			"eyes":snap.get("eyes",snap.get("face",{}).get("eyes",0)),"voice_face":snap.get("face",{}).get("can_speak",false),
			"lid":snap.get("face",{}).get("closed_source",""),"blink_eyes":snap.get("face",{}).get("blink_eyes",0),
			"gaze_eyes":snap.get("face",{}).get("gaze_eyes",0),"assembled":row.has("parts")}
		stream.store_line(JSON.stringify(trace))
		if marks.size()%20==0: stream.flush()
		marks.append(id)
		var actor:=str(row.get("actor_id",""))
		var samples:=["asu","ai","miy","kob","hiy","mis","nar","y0301","kan"]
		if start<0:
			host.shot("new-"+id.get_slice(":",1),{"id":id,"state":stage.snapshot()})
		elif portraits and actor in samples and not seen.has(actor):
			seen[actor]=true
			host.shot("actual-"+actor,{"id":id,"state":stage.snapshot()})
		if not portraits and id in ["cg:cg_miy01","cg:hiy09","cg:asu62","cg:mis63","cg:xx_01"]:
			host.shot("actual-"+id.trim_prefix("cg:"),{"id":id,"state":stage.snapshot()})
	stream.close()
	if not portraits:stage.clear()
	var ref:=weakref(stage) as WeakRef
	stage.queue_free()
	await host._frames(3)
	return {"kind":kind,"begin":start,"limit":limit,"total":keys.size(),"count":marks.size(),
		"failures":failures,"freed":not ref.get_ref(),"elapsed_ms":(Time.get_ticks_usec()-begin)/1000.0,
		"screen_sha256":FileAccess.get_sha256(host.out+"/screen.jsonl")}

