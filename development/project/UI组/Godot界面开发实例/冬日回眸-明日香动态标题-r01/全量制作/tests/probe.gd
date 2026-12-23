extends SceneTree
# External probe, excluded from the shipping resource pack.
var out := OS.get_environment("ASUKA_OUTPUT").replace("\\","/")
var cases := OS.get_environment("W14_CASES").split(",",false)
var main: Node
var results := {}
var errors: Array[String] = []
var records := {}
var rows := {}

func _initialize() -> void:
	call_deferred("_run")

func _frames(n:=1) -> void:
	for i in n: await RenderingServer.frame_post_draw

func check(value:bool, note:String) -> void:
	if not value: errors.append(note)

func key(code:int,n:=2) -> void:
	for down in [true,false]:
		var ev:=InputEventKey.new()
		ev.keycode=code
		ev.physical_keycode=code
		ev.pressed=down
		Input.parse_input_event(ev)
		await _frames(1 if down else n)

func shot(label:String, extra:Dictionary={}) -> void:
	var im := root.get_texture().get_image()
	var path:=out+"/"+label+".png"
	check(im.save_png(path)==OK,label)
	records[label]={"png":FileAccess.get_sha256(path),"state":main.probe_state() if main else {},"extra":extra}

func state() -> Dictionary:
	return main.probe_state().gallery

func _run() -> void:
	var home:=OS.get_user_data_dir().replace("\\","/")
	if out.is_empty() or not home.to_lower().begins_with(out.to_lower()+"/roaming/"):
		quit(3)
		return
	root.size=Vector2i(1440,1080)
	await _frames(3)
	results={"profile":home,"renderer":RenderingServer.get_video_adapter_name(),"cases":cases}
	if cases.has("packed"):
		results.pack={"path":ProjectSettings.globalize_path("res://"),"project_binary":FileAccess.file_exists("res://project.binary"),
			"bytecode":FileAccess.file_exists("res://motion/gateway/director.gdc"),"source":FileAccess.file_exists("res://motion/gateway/director.gd")}
		check(results.pack.project_binary and results.pack.bytecode and not results.pack.source,"Pack identity")
	var catalog: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://motion/catalog/index.json"))
	for mode in ["portraits","cg"]:
		for row in catalog.get(mode,[]):
			check(row.get("eligible")==true and not rows.has(row.id),"Unapproved or repeated "+str(row.id))
			rows[row.id]=row
	if cases.has("faces") or cases.has("variety") or cases.has("ranges") or cases.has("patches") or cases.has("tone") or cases.has("men"): await _faces()
	if cases.has("glass"):await _faces()
	if cases.has("glass_set"):await _faces()
	if cases.has("prefetch"):
		var source:=out.get_base_dir().get_base_dir().path_join("actors/prefetch/exercise.gd")
		var experiment:RefCounted=load(source).new()
		results.prefetch=await experiment.exercise(self,rows)
		check(results.prefetch.ok,str(results.prefetch.get("errors",[])))
		if cases.has("close_prefetch"):
			_finish()
			return
	if cases.has("speed"):
		var source:=out.get_base_dir().get_base_dir().path_join("actors/speed.gd")
		var speed:RefCounted=load(source).new()
		results.speed=await speed.exercise(self,rows)
		check(results.speed.ok,str(results.speed.get("errors",[])))
	if cases.has("reference"):
		var path:=out.get_base_dir().get_base_dir().path_join("actors/reference.gd")
		var reference:RefCounted=load(path).new()
		results.reference=await reference.exercise(self,rows)
		check(results.reference.ok,str(results.reference.get("errors",[])))
	if cases.has("assets"): await _assets()
	if cases.has("voices"): await _voices()
	if cases.has("compare"):
		var path:=out.get_base_dir().path_join("regression.json")
		var pairs:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(path))
		var compare:RefCounted=load(get_script().resource_path.get_base_dir()+"/comparison.gd").new()
		results.compare=await compare.exercise(self,pairs)
	if cases.has("boundary"):
		var boundary:RefCounted=load(get_script().resource_path.get_base_dir()+"/boundary.gd").new()
		results.boundary=await boundary.run(self)
		check(results.boundary.get("uses_external",false),"Archive only")
	for part in cases:
		if part.begins_with("draw:"):
			var args:=part.split(":")
			var scan:RefCounted=load(get_script().resource_path.get_base_dir()+"/coverage.gd").new()
			var selection:=rows
			if cases.has("regression"):
				selection={}
				var path:=out.get_base_dir().path_join("regression.json")
				var subset:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(path))
				for id:String in subset[args[1]]:selection[id]=rows[id]
				results.regression=FileAccess.get_sha256(path)
			if cases.has("delta"):
				selection={}
				var path:=out.get_base_dir().path_join("recheck.json")
				var plan:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(path))
				for id:String in plan.ids:selection[id]=rows[id]
				results.delta={"ids":plan.ids,"digest":FileAccess.get_sha256(path)}
			if cases.has("five"):
				selection={}
				for name in ["extra_asu_035_v334","extra_asu_006_v499","extra_asu_037_v319","extra_asu_037_v332","extra_asu_037"]:
					selection["portrait:"+name]=rows["portrait:"+name]
			results.screen=await scan.exercise(self,selection,args[1],int(args[2]),int(args[3]))
			check(results.screen.freed and results.screen.count>0 and results.screen.failures.is_empty(),str(results.screen.failures.slice(0,6)))
	if cases.has("cg"): await _cg()
	if cases.has("poses"): await _poses()
	if cases.has("exercise"):
		var module:=load(get_script().resource_path.get_base_dir()+"/../actors/exercise.gd") as Script
		if module and module.can_instantiate():
			var test:RefCounted=module.new()
			results.exercise=await test.exercise(self,rows)
			check(results.exercise.ok,str(results.exercise.errors))
		else: errors.append("Actor self test")
	if cases.has("renderers"):
		results.renderers={}
		for path in ["res://motion/actors/stage.gd","res://motion/cg/stage.gd"]:
			var gd:=load(path) as Script
			results.renderers[path]=gd!=null and gd.can_instantiate()
			check(results.renderers[path],path)
	if not (cases.has("smoke") or cases.has("movie") or cases.has("rehearsal") or cases.has("perf") or cases.has("classic") or cases.has("daily") or cases.has("alias05") or cases.has("pending")):
		_finish()
		return
	var scene:=load("res://main.tscn") as PackedScene
	main=scene.instantiate()
	root.add_child(main)
	current_scene=main
	await _frames(6)
	if not main.has_method("gallery_choose"):
		errors.append("Missing gallery")
		_finish()
		return
	if cases.has("movie") or cases.has("rehearsal"):
		var program:RefCounted=load(get_script().resource_path.get_base_dir()+"/preview.gd").new()
		results.movie=await program.run(self,cases.has("movie"))
		if cases.has("movie"):check(results.movie.get("frames",0)==2340,"Movie length")
	if cases.has("pending"):
		var queue:RefCounted=load(get_script().resource_path.get_base_dir()+"/pending.gd").new()
		results.pending=await queue.run(self)
	if cases.has("alias05"):
		var alias_checker:RefCounted=load(get_script().resource_path.get_base_dir()+"/../gateway/alias05.gd").new()
		results.alias05=await alias_checker.run(self)
		check(results.alias05.ok,str(results.alias05.failures))
	if cases.has("smoke"): await _smoke()
	if cases.has("classic"):
		var frames:={}
		for n in [0,57,135,236,300,308,309,312,462,600,608,609,618,749]:
			main.probe_pose({"actor":true,"voice":true,"t":float(n)/60.0})
			await _frames(2)
			frames[str(n)]=stamp()
		results.classic=frames
	if cases.has("perf"):
		var perf:RefCounted=load(get_script().resource_path.get_base_dir()+"/performance.gd").new()
		results.perf=await perf.run(self)
	if cases.has("daily"):
		var sample:RefCounted=load(get_script().resource_path.get_base_dir()+"/daily.gd").new()
		results.daily=await sample.run(self)
	if cases.has("mix_check"):
		var checker:RefCounted=load(get_script().resource_path.get_base_dir()+"/mix_check.gd").new()
		results.mix_check=await checker.run(self)
	if cases.has("clock_test"):
		var timer:RefCounted=load(get_script().resource_path.get_base_dir()+"/clock_test.gd").new()
		results.clock_test=await timer.run(self)
	if cases.has("clock_controls"):
		var inputs:RefCounted=load(get_script().resource_path.get_base_dir()+"/clock_controls.gd").new()
		results.clock_controls=await inputs.run(self)
	if cases.has("controls"):
		var script:=load(get_script().resource_path.get_base_dir()+"/../gateway/controls.gd") as Script
		if script and script.can_instantiate():
			var ctl:RefCounted=script.new()
			results.controls=await ctl.run(self)
			check(results.controls.ok,str(results.controls.failures))
		else: errors.append("Missing controls")
	_finish()

func _finish() -> void:
	var f:=FileAccess.open(out+"/probe.json",FileAccess.WRITE)
	f.store_string(JSON.stringify({"details":results,"records":records,"errors":errors},"\t"))
	f.close()
	quit(0 if errors.is_empty() else 1)

func _smoke() -> void:
	var script:=load(get_script().resource_path.get_base_dir()+"/../gateway/self_test.gd") as Script
	if script and script.can_instantiate():
		results.unlocks=script.call("run")
		check(results.unlocks.ok,"Unlock masks")
	else: errors.append("Missing self test")
	await key(KEY_U)
	shot("unlocks")
	check(state().unlocked.is_empty(),"No initial progress")
	main.gallery_command("ending:kobato")
	await _frames(3)
	shot("kobato")
	check(state().unlocked==["kob28a","kob27","tl2_bg1"],"Kobato groups")
	main.gallery_command("all")
	await _frames(3)
	shot("all")
	check(state().unlocked.size()==15,"All")
	main.gallery_command("none")
	await key(KEY_L,5)
	shot("gallery")
	check(state().tab=="portraits","Portrait tab")
	check(not main.gallery_choose("portrait:missing") and not main.gallery_choose("../ignored"),"Missing target")
	if main.gallery_choose("portrait:asu02"):
		await _frames(16)
		shot("asuka")
	if rows.has("cg:cg_miy01") and main.gallery_choose("cg:cg_miy01"):
		for i in 140:
			await _frames()
			if state().stage.get("ready") and state().stage.get("id")=="cg:cg_miy01": break
		await _frames(3)
		shot("events")
		check(state().stage.get("id")=="cg:cg_miy01","CG target")
	await key(KEY_ESCAPE)
	await key(KEY_0,5)
	shot("zero")
	check(main.probe_state().actor and main.probe_state().actor_state.voice_playing,"Preserved CUT entry")
	await key(KEY_ESCAPE,5)
	check(not main.probe_state().actor and state().is_empty(),"Return")

func _faces() -> void:
	var io:=load("res://motion/asset_io.gd") as Script
	var module:=load("res://motion/faces/face.gd") as Script
	var data:Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://motion/portraits/index.json"))
	var ids:={}
	for r in data.portraits: ids[r.id]=r
	var names:=["asu02","asu02b","asu02j","asu02c","asu02f","asu02m","ai_01","ai_01a","ai_01b"]
	if cases.has("variety"):
		names=["miy01","aki01","ai_01d","nar01","kob01","hiy01","mis01","asu01","asu02i","eri01","kin01","kan01","ai_01"]
	if cases.has("ranges"):
		names=["ai_01","ai_01d","miy01","nar01","kaz06","kaa02c","kur01e","ari01","cit001","nar04","mas01h","kob03f"]
	if cases.has("patches"):
		names=["ai_01","nar04","miy01","mar01","mar01a","lr201","extra_pre_eri02","extra_asu_011","extra_ai_020","extra_kaz_016","extra_ai_020_v261","asu02","asu02j","asu02i"]
		names.append("extra_pre_kur01")
	if cases.has("tone"):
		names=["extra_pre_kur01","kur01","chi01","chi01a","sak01c","mar01","ten01e","ai_03c","dai01","miy01","hiy05","ban01","lr201","nar04","bok01","extra_kaz_016","extra_kaz_013_v60"]
		names.append_array(["men01","extra_kaz_017_v1313","chi01g","kab01h","ten02a","men02","ten01d","kab02h"])
	if cases.has("men"):names=["men01","men01a","men01b","men02","men02a","men02b"]
	if cases.has("glass"):names=["hiy05l","hiy_e05x","extra_hiy_023_v154"]
	if cases.has("glass_set"):
		names.assign(JSON.parse_string(FileAccess.get_file_as_string(out.get_base_dir()+"/glasses.json")))
	for name in names:
		var id:="portrait:"+str(name)
		if not rows.has(id) or not ids.has(id): continue
		var sprite:=Sprite2D.new()
		sprite.centered=false
		if rows[id].has("parts"):
			var image:Image=load("res://motion/actors/components.gd").compose(rows[id])
			if image: sprite.texture=ImageTexture.create_from_image(image)
		else: sprite.texture=io.call("texture",rows[id])
		if not sprite.texture:
			errors.append("No raw texture "+id)
			sprite.free()
			continue
		root.add_child(sprite)
		var sz:=sprite.texture.get_size()
		sprite.position=Vector2(720-sz.x/2.0,0.0)
		var face:RefCounted=module.new()
		var cfg:Dictionary=ids[id].facial.duplicate()
		cfg.id=id
		check(face.bind(sprite,cfg,sz),id+" bind")
		for n in [0,1,2]:
			if n==1 and cases.has("faces") and name not in ["ai_01","asu02b"]: continue
			face.apply_frame({"blink":n*0.5,"mouth":n*0.5,"gaze":Vector2.ZERO,"smile":0.0})
			await _frames(2)
			shot(str(name)+"-"+str(n),face.snapshot())
		face.clear()
		sprite.queue_free()
		await _frames(2)

func stamp() -> String:
	var im:=root.get_texture().get_image()
	im.convert(Image.FORMAT_RGB8)
	var hash:=HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(im.get_data())
	return hash.finish().hex_encode()

func _cg() -> void:
	var stage:Control=load("res://motion/cg/stage.gd").new()
	root.add_child(stage)
	var states:={"normal":{"t":0.9},"later":{"t":3.7},"shut":{"t":0.9,"closure":1.0},
		"original":{"t":0.9,"original":true},"high":{"t":0.9,"breath":1.0},"low":{"t":0.9,"breath":-1.0}}
	var examples:=["asu62","mis63","xx_01"] if cases.has("group") else ["cg_miy01","hiy09","mis74a"]
	if cases.has("hiy"):
		examples=["hiy13","hiy14"]
		states={"normal":{"t":0.9},"half":{"t":0.9,"closure":0.5},"shut":{"t":0.9,"closure":1.0}}
	if cases.has("eyelids"):
		examples=["hiy13","hiy14","asu62","mis63","xx_01","asu20","asu21","hiy10","ai_31","cg_asu05","cg_miy01a","asu68","ai_36","nar13a"]
		if cases.has("detail"): examples=["mis63","nar13a","asu20","xx_01","asu21","hiy14"]
		if cases.has("late"): examples=["asu68","hiy71","yy_09","e_yy_10a","mis72","nar66","cg_asu05","asu21","nar13a"]
		if cases.has("mis72"): examples=["mis72"]
		states={"normal":{"t":0.9},"shut":{"t":0.9,"closure":1.0}}
		if cases.has("supplement"):
			examples=["mis72","asu68","yy_10","hiy71","e_yy_10a","aki61","aki61a","xx_62","xx_63","xx_64","xx_67","ota_yy_01","aki61b","xx_01","hiy11","hiy11a","hiy11b","asu69","asu69a"]
	if cases.has("trial"):
		examples.assign(JSON.parse_string(FileAccess.get_file_as_string(out.get_base_dir()+"/eye-trial.json")))
	for name in examples:
		var id:="cg:"+str(name)
		if cases.has("supplement"):
			if not rows.has(id):
				for actual:String in rows:
					if actual.begins_with("cg:") and id in rows[actual].get("alias_ids",[]):
						id=actual
						break
			states={"normal":{"t":0.9},"shut":{"t":0.9,"closure":1.0}}
			if cases.has("trial") or name in ["mis72","asu68","yy_10","hiy71","e_yy_10a"]:
				states.half={"t":0.9,"closure":0.5}
		if cases.has("supplement") and name in ["aki61b","xx_01","hiy11","hiy11a","hiy11b","asu69","asu69a"]:
			states={"high":{"t":0.9,"breath":1.0},"low":{"t":0.9,"breath":-1.0}}
			if name in ["asu69","asu69a"]:
				states.normal={"t":0.9}
				states.shut={"t":0.9,"closure":1.0}
		if not rows.has(id):
			if cases.has("supplement"):results.get_or_add("not_admitted",[]).append(id)
			else: errors.append("Not in catalog "+id)
			continue
		stage.select(rows[id],true)
		for k in states:
			stage.tick(0.0,states[k])
			await _frames(2)
			var info:Dictionary=stage.snapshot()
			check(info.ready and info.id==id,id+" "+str(info))
			shot(name+"-"+k,info)
	stage.clear()
	stage.queue_free()
	await _frames(2)

func _poses() -> void:
	var stage:Control=load("res://motion/actors/stage.gd").new()
	root.add_child(stage)
	var priorities:=["asu02","asu02a","asu02b","asu02f","asu02j"]
	var pure:={}
	var pairs:=[]
	var dt:=1.0/60.0
	for key in priorities:
		var id:="portrait:"+str(key)
		stage.select(rows[id],true)
		pure[key]=[]
		for n in range(11):
			stage.tick(dt if n else 0.0,{"t":1.90+n*dt,"mouth":0.58,"voice":true})
			await _frames()
			pure[key].append(stamp())
			if n==8: shot(key+"-hold",stage.snapshot())
			if n==9: shot(key+"-cut",stage.snapshot())
	for a in priorities:
		for b in priorities:
			if a==b: continue
			stage.select(rows["portrait:"+a],true)
			stage.tick(0.0,{"t":1.90,"mouth":0.58,"voice":true})
			await _frames()
			stage.select(rows["portrait:"+b],false)
			var each:=[]
			for n in range(1,11):
				stage.tick(dt,{"t":1.90+n*dt,"mouth":0.58,"voice":true})
				await _frames()
				var snap:Dictionary=stage.snapshot()
				var expected:String=a if n<9 else b
				var rgb:=stamp()
				var ok:bool=snap.id=="portrait:"+expected and snap.pose_pending==(n<9) and rgb==pure[expected][n]
				check(ok,"%s:%s step %d"%[a,b,n])
				each.append([n,snap.id,snap.pose_wait,rgb,ok])
			pairs.append({"a":a,"b":b,"steps":each})
	results.cuts={"pure":pure,"pairs":pairs}
	for key in ["asu02d","asu02g","asu02i","asu02l","ai_01","ai_01a","ai_01b"]:
		var id:="portrait:"+str(key)
		stage.select(rows[id],true)
		stage.tick(0.0,{"t":1.8,"mouth":0.5,"voice":true})
		await _frames(2)
		check(stage.snapshot().ready and stage.snapshot().id==id,"ID "+id)
		shot(key+"-active",stage.snapshot())
	stage.select_slot(0,rows["portrait:asu02"],Vector2(465,1081),true)
	stage.select_slot(1,rows["portrait:ai_01"],Vector2(1000,1081),true)
	stage.tick(0.0,{"t":1.8,"voice":true,"mouth":0.63})
	await _frames(2)
	shot("duo",{"a":stage.snapshot(),"b":stage.snapshot(1)})
	stage.clear_slot(1)
	stage.queue_free()
	await _frames(3)

func _assets() -> void:
	var io:=load("res://motion/asset_io.gd") as Script
	var index: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://motion/asset_map.json"))
	var count:=0
	var bad:=[]
	var elapsed:=Time.get_ticks_usec()
	for row:Dictionary in rows.values():
		var img:Image
		if row.has("parts"):
			img=load("res://motion/actors/components.gd").compose(row)
		else:
			img=io.call("image",row)
		if not img or img.get_size()!=Vector2i(int(row.size[0]),int(row.size[1])):
			bad.append(row.id)
		count+=1
		if count%32==0: await _frames()
	var denied:Dictionary=rows.values()[0].duplicate()
	denied.eligible=false
	check(io.call("image",denied)==null,"Eligibility bypass")
	denied.eligible=true
	denied.id="bad-id"
	check(io.call("image",denied)==null,"Misbound asset id")
	results.assets={"count":count,"bad":bad,"keys":index.items.size(),"ms":(Time.get_ticks_usec()-elapsed)/1000.0,
		"identity":index.identity,"uses_external":not OS.has_environment("WINGS_EDITOR_INPUTS")}
	check(bad.is_empty(),"Failed asset reads "+str(bad.slice(0,4)))

func _voices() -> void:
	var index: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://motion/voices/index.json"))
	var node:=Node.new()
	root.add_child(node)
	var voice:RefCounted=load("res://motion/faces/voice.gd").new()
	voice.setup(node)
	var output:={}
	for who in index:
		var row:={"actor_id":who,"character_id":who,"eligible":true}
		voice.select(row,true)
		var started:=float(voice.tick(0.0,false))
		var before:Dictionary=voice.snapshot()
		var max_open:=started
		var duration:=float(index[who].duration)
		for n in ceili(duration*60):
			max_open=maxf(max_open,voice.tick(1.0/60.0,true))
		voice.tick(0.1,false)
		var final:Dictionary=voice.snapshot()
		output[who]={"before":before,"opened":max_open,"after":final}
		check(before.available and before.active and before.voice_id==index[who].voice_id and before.playing,who+" voice")
		check(max_open>0.05 and not final.playing and not final.active and final.mouth==0.0,who+" mouth")
	voice.select({"actor_id":"y0301","eligible":true},true)
	voice.tick(0.1,false)
	results.silent=voice.snapshot()
	check(not results.silent.available and not results.silent.playing and results.silent.mouth==0.0,"Silent actor")
	voice.stop()
	node.queue_free()
	await _frames(2)
	results.voices=output



