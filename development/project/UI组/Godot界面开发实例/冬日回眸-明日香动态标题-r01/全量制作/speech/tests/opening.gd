extends SceneTree
var out:=OS.get_environment("ASUKA_OUTPUT").replace("\\","/")
var cases:=OS.get_environment("W14_CASES").split(",",false)
var errors:=[]
var records:={}
var main:Node
var gallery:Control
var stage:Control
var profiles:={}
var rows:={}
var results:={}
var base_dir:=""

func _frames(n:=1)->void:
	await frames(n)
func stamp()->String:
	var im:=root.get_texture().get_image()
	im.convert(Image.FORMAT_RGB8)
	var hash:=HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(im.get_data())
	return hash.finish().hex_encode()
func shot(label:String,extra:Dictionary={})->void:
	snap(label,extra)
func state()->Dictionary:
	return main.probe_state().gallery
func key(code:int,n:=2)->void:
	for down in [true,false]:
		var ev:=InputEventKey.new()
		ev.keycode=code
		ev.physical_keycode=code
		ev.pressed=down
		Input.parse_input_event(ev)
		await frames(1 if down else n)

func _initialize()->void:
	call_deferred("run")
func frames(n:=1)->void:
	for k in n:await RenderingServer.frame_post_draw
func check(ok:bool,message:String)->void:
	if not ok:errors.append(message)
func data(rel:String)->Variant:
	return JSON.parse_string(FileAccess.get_file_as_string("res://motion/"+rel))
func external(path:String)->RefCounted:
	var location:=base_dir+"/"+path
	if cases.has("event-external") and path.begins_with("../inspection/eventcritical/revisions/"):
		location=out+"/candidate.gd"
	if cases.has("stagemiy") and path=="../inspection/stage/blink-lines/continuous.gd":
		location=out+"/miy_probe.gd"
	var impl:=load(location) as GDScript
	if not impl or not impl.can_instantiate():
		errors.append("Probe failed to compile "+path)
		finish(OS.get_user_data_dir(),[])
		return null
	return impl.new()
func snap(label:String,details:Dictionary,img:Image=null)->void:
	if not img:img=root.get_texture().get_image()
	var file:=out+"/"+label+".png"
	check(img.get_size()==root.size,"Window pixels")
	check(img.save_png(file)==OK,"Frame "+label)
	details.png=FileAccess.get_sha256(file)
	records[label]=details
func sample(id:String)->void:
	var row:Dictionary=rows[id]
	var name:String=id.get_slice(":",1)
	check(main.gallery_choose(id),"Pick "+id)
	for n in 19:main._process(1.0/60)
	await frames(2)
	var state:Dictionary=stage.snapshot()
	check(state.id==id and state.ready and state.expression_mix>=0.999 and not state.pose_pending,"Ready "+id)
	var profile:Dictionary=profiles[id]
	var info:Dictionary=data("voices/index.json")[row.actor_id]
	var levels:Array=JSON.parse_string(FileAccess.get_file_as_string(info.curve))
	var weak:=0
	var peak:=0
	var stop:=0
	for i in levels.size():
		if levels[i]>levels[peak]:peak=i
		if absf(levels[i]-0.23)<absf(levels[weak]-0.23):weak=i
		if levels[i]==0 and i>10:stop=i
	var displays:=["panel"] if cases.has("enamel") else ["panel","full"]
	for display:String in displays:
		var full:=display=="full"
		if gallery.full!=full:main.gallery_command("full")
		var values:={"art":0.0,"end":0.0,"rest":0.0,"weak":levels[weak],"soft":0.35,"half":0.5,"high":0.7,"peak":levels[peak],"max":1.0}
		if cases.has("remaining"):
			values={"art":0.0,"end":0.0,"rest":0.0,"weak":levels[weak],"half":0.5,"peak":levels[peak]}
		if cases.has("enamel"):values={"end":0.0,"rest":0.0,"half":0.5,"peak":levels[peak]}
		for key:String in values:
			var amount:float=values[key]
			var speaking:=0.0 if key in ["art","end"] else 1.0
			stage.tick(0.0,{"t":0.81,"mouth":amount,"voice":true,"speech":speaking,"original":key=="art"})
			await frames(2)
			var s:Dictionary=stage.snapshot()
			var coords:Array=profile.facial.mouth.rect
			var center:=Vector2(coords[0]+coords[2]/2.0,coords[1]+coords[3]/2.0)
			var pos:Vector2=stage.get_global_transform_with_canvas()*stage.stage_at(center)
			pos=root.get_final_transform()*pos
			var stamp:={"id":id,"amplitude":amount,"tick":0.81,"mouth":s.mouth,"voice":info.voice_id,
				"source":profile.facial.mouth,"center":[pos.x,pos.y],"scale":s.scale,"mode":s.mode,"frame":display,"face":s.face,"speech":speaking,
				"at_100hz":{"rest":stop,"weak":weak,"peak":peak},"original":key=="art"}
			snap(name+"-"+display+"-"+key,stamp)
func compare_eyes()->void:
	for face:String in ["asu02","asu02j","asu02c"]:
		var id:="portrait:"+face
		check(main.gallery_choose(id),"Candidate "+id)
		for n in 19:main._process(1.0/60)
		await frames(2)
		if not gallery.full:main.gallery_command("full")
		for t:float in [0.52,0.85,0.897]:
			for amp:float in [0.0,1.0]:
				stage.tick(0.0,{"t":t,"voice":true,"speech":1.0,"mouth":amp})
				await frames(2)
				var s:Dictionary=stage.snapshot()
				check(s.ready and s.id==id and s.expression_mix==1 and not s.pose_pending and s.face.cut,"Eye "+id)
				snap("eye-%s-%03d-%d"%[face,roundi(t*1000),int(amp)],{"id":id,"t":t,"face":s.face,"amp":amp})
func run()->void:
	var home:=OS.get_user_data_dir().replace("\\","/")
	if not home.to_lower().begins_with(out.to_lower()+"/roaming/") or AudioServer.get_driver_name()!="Dummy":
		quit(2)
		return
	base_dir=get_script().resource_path.get_base_dir()
	root.size=Vector2i(1080,810)
	for name in ["bridge","video","stagecheck","stageclock","stagebus","stagefringe","stagephase","stageblink","event","stress","landmarks","cuts","changes","peaks","edges","fit","fit2","retire","expression","symbols","arch"]:
		if cases.has(name):root.size=Vector2i(1440,1080)
	await frames(3)
	var catalog:Dictionary=data("catalog/index.json")
	for q:Dictionary in catalog.portraits:
		if q.eligible: rows[q.id]=q
	for q:Dictionary in data("portraits/index.json").portraits:profiles[q.id]=q
	if cases.has("truepairs") or cases.has("regions"):
		root.size=Vector2i(1440,1080)
		await frames(3)
		if cases.has("truepairs"):
			var truepairs:=external("../inspection/body-02/truepairs.gd")
			if not truepairs:return
			results.truepairs=await truepairs.run(self)
			check(results.truepairs.get("ok",false),str(results.truepairs.get("failures",[])))
		if cases.has("regions"):
			var regions:=external("../inspection/body-02/regions.gd")
			if not regions:return
			results.regions=await regions.run(self)
			check(results.regions.get("ok",false),str(results.regions.get("failures",[])))
		finish(home,[])
		return
	if cases.has("statusid"):
		root.size=Vector2i(1440,1080)
		await frames(3)
		main=load("res://main.tscn").instantiate()
		root.add_child(main)
		current_scene=main
		await frames(4)
		var status_script:=load(out+"/status_id.gd") as GDScript
		if status_script and status_script.can_instantiate():
			results.statusid=await status_script.new().run(self)
			check(results.statusid.get("ok",false),str(results.statusid.get("failures",[])))
		else:
			check(false,"Status probe does not compile")
		finish(home,[])
		return
	if cases.has("menulabels"):
		root.size=Vector2i(1440,1080)
		await frames(3)
		var menu_labels:=external("../inspection/menu/menu_labels_probe.gd")
		if not menu_labels:return
		results.menulabels=await menu_labels.run(self)
		check(results.menulabels.get("ok",false),str(results.menulabels.get("failures",[])))
		if cases.has("displaylabels"):
			main=load("res://main.tscn").instantiate()
			root.add_child(main)
			current_scene=main
			await frames(4)
			main.action("gallery")
			gallery=main.get_node("Gallery")
			await frames(3)
			for sample:Array in [["屈指靠近下巴","portrait:extra_hiy_002_v275",6,"hiy"],["张掌","portrait:pon01h",3,"pon"],["张掌","portrait:pon01k",3,"pon-k"],["叉腰点颊","portrait:cit01m",2,"cit"]]:
				gallery._sheet.search.text=sample[0]
				gallery.search_for(sample[0])
				check(gallery.book.matches.size()==int(sample[2]) and sample[1] in gallery.book.matches,"Live result "+sample[3])
				check(main.gallery_choose(sample[1]),"Live choose "+sample[3])
				await frames(22)
				var shown:Dictionary=state()
				check(shown.id==sample[1] and shown.stage.ready and shown.stage.id==sample[1] and not shown.full,"Live image "+sample[3])
				check(shown.audio.available and shown.audio.voice_id!="","Live voice "+sample[3])
				if sample[3]=="pon":
					main.gallery_command("field:3")
					check(gallery.book.choices.size()==2,"Two palm poses")
					await frames(2)
				snap("live-"+sample[3],{"id":shown.id,"matches":gallery.book.matches,"state":shown})
			if cases.has("packed") or cases.has("cg-entry"):
				var event_entry:=external("event_entry.gd")
				if not event_entry:return
				results.event_entry=await event_entry.run(self)
				check(results.event_entry.get("ok",false),"Event art menu and wire state")
			main.gallery_command("back")
			await frames(4)
			check(state().is_empty(),"Gallery closed after captions")
		finish(home,[])
		return
	if cases.has("menu"):
		var menu:=external("../inspection/menu/menu_probe.gd")
		if not menu:return
		results.menu=await menu.run(self)
		check(results.menu.get("ok",false),str(results.menu.get("failures",[])))
		if cases.size()==1 or (cases.has("packed") and cases.size()==2):
			finish(home,[])
			return
	if cases.has("event") or cases.has("stress") or cases.has("landmarks") or cases.has("cuts") or cases.has("changes") or cases.has("peaks") or cases.has("edges") or cases.has("fit") or cases.has("fit2") or cases.has("retire") or cases.has("expression") or cases.has("symbols") or cases.has("arch"):
		var job:String="event" if cases.has("event") else ("cuts" if cases.has("cuts") else "landmarks")
		if cases.has("changes"):job="changes"
		if cases.has("peaks"):job="peaks"
		if cases.has("edges"):job="edges"
		if cases.has("fit"):job="fit"
		if cases.has("fit2"):job="fit2"
		if cases.has("retire"):job="retire"
		if cases.has("expression"):job="expression"
		if cases.has("symbols"):job="symbols"
		if cases.has("arch"):job="arch"
		if cases.has("stress"):job="stress"
		var path:String=job+".gd"
		if job=="event":path="../inspection/event/inspect.gd"
		if job=="event" and cases.has("filtered"):path="../inspection/event/candidate.gd"
		if job=="event" and cases.has("filtered"):
			for arg:String in cases:
				if arg.begins_with("revision-") and arg.length()==11 and arg.right(2).is_valid_int():
					path="../inspection/event/revisions/"+arg.right(2)+"/candidate.gd"
					if cases.has("critical-event") or cases.has("event-external"):path="../inspection/eventcritical/revisions/"+arg.right(2)+"/candidate.gd"
		if job=="stress":path="../inspection/event/stress.gd"
		if job=="changes":path="../inspection/body/changes.gd"
		if job=="peaks":path="../inspection/body/peaks.gd"
		if job=="edges":path="../inspection/body/edges.gd"
		if job=="fit":path="../inspection/body/fit.gd"
		if job=="fit2":path="../inspection/body/fit2.gd"
		if job=="retire":path="../inspection/body/retire.gd"
		if job=="expression":path="../inspection/body/expression.gd"
		if job=="symbols":path="../inspection/body/symbols.gd"
		if job=="arch":path="../inspection/body/arch.gd"
		var tool:=external(path)
		if not tool:return
		if job=="landmarks" and cases.has("naturaleyes"):job="naturaleyes"
		results[job]=await tool.run(self)
		check(results[job].get("ok",false),str(results[job].get("failures",[])))
		if job=="expression" and cases.has("turnback"):
			var turnback:=external("../inspection/body/turnback.gd")
			if not turnback:return
			results.turnback=await turnback.run(self)
			check(results.turnback.get("ok",false),str(results.turnback.get("failures",[])))
		if job=="retire" and cases.has("cohort"):
			var cohort:=external("../inspection/body/cohort.gd")
			if not cohort:return
			results.cohort=await cohort.run(self)
			check(results.cohort.get("ok",false),str(results.cohort.get("failures",[])))
		if job=="retire" and cases.has("families"):
			var families:=external("../inspection/body/families.gd")
			if not families:return
			results.families=await families.run(self)
			check(results.families.get("ok",false),str(results.families.get("failures",[])))
		finish(home,[])
		return
	if cases.has("safety"):
		root.size=Vector2i(1440,1080)
		await frames(3)
		var test: GDScript=load(out+"/safe_probe.gd") as GDScript
		if not test or not test.can_instantiate():
			check(false,"safety probe failed to load")
			finish(home,[])
			return
		var safe_instance:RefCounted=test.new()
		results.safety=await safe_instance.run(self)
		check(results.safety.get("ok",false),str(results.safety.get("failures",[])))
		finish(home,[])
		return
	if cases.has("bridge"):
		var bridge:RefCounted=load(base_dir+"/../bridge/exercise.gd").new()
		results.bridge=await bridge.exercise(self,rows)
		check(results.bridge.get("ok",false),str(results.bridge.get("errors",[])))
	main=load("res://main.tscn").instantiate()
	root.add_child(main)
	current_scene=main
	await frames(4)
	if cases.has("rapid"):
		var rapid:=external("rapid.gd")
		if not rapid:return
		results.rapid=await rapid.run(self)
		finish(home,[])
		return
	if cases.has("stageblink"):
		var title_test:=external("../inspection/stage/blink-lines/continuous.gd")
		if not title_test:return
		results.stageblink=await title_test.run(self)
		check(results.stageblink.get("ok",false),str(results.stageblink.get("failures",[])))
		finish(home,[])
		return
	if cases.has("stagecheck") or cases.has("stageclock") or cases.has("stagebus") or cases.has("stagefringe") or cases.has("stagephase"):
		var name:="clock_check" if cases.has("stagebus") else ("fringe" if cases.has("stagefringe") else "inspect")
		if cases.has("stagephase"):name="fringe_phase"
		var script:=external("../inspection/stage/"+name+".gd")
		if not script:return
		results.stage=await script.run(self)
		check(results.stage.get("ok",false),str(results.stage.get("failures",[])))
		finish(home,[])
		return
	for kind in ["transit","loop"]:
		if cases.has(kind):
			var hook:=external("../gateway/"+kind+".gd")
			if not hook:return
			results[kind]=await hook.run(self)
			check(results[kind].get("ok",false),str(results[kind].get("failures",[])))
	if cases.has("bridge") or cases.has("transit") or cases.has("loop"):
		finish(home,[])
		return
	main.set_process(false)
	main.action("gallery")
	gallery=main.get_node("Gallery")
	stage=gallery.get_node("Illustration").get_child(-1)
	check(stage.has_method("stage_at"),"Actor stage")
	var ids:=["portrait:hiy07c","portrait:ban01","portrait:bok01"]
	if cases.has("eleven"):
		ids.append_array(["portrait:ban01c","portrait:bok01a","portrait:bok01b","portrait:hiy07","portrait:hiy07a","portrait:hiy07b","portrait:hiy07e","portrait:hiy07h"])
	elif not cases.has("three"):
		for q:Dictionary in catalog.portraits:
			if q.actor_id in ["ban","bok"] and q.id not in ids: ids.append(q.id)
	if cases.has("remaining"):ids=ids.slice(3)
	if cases.has("enamel"):ids=["portrait:ban01e","portrait:ban01f","portrait:ban01h","portrait:ban01a","portrait:ban01c","portrait:ban01g","portrait:asu02","portrait:asu02j","portrait:asu02c","portrait:hiy07c","portrait:ban01","portrait:bok01"]
	if cases.has("eyes"):
		await compare_eyes()
		if not cases.has("enamel"):ids.clear()
	if cases.has("panelblink"):
		var panel_test:=external("../inspection/eyes/panel-lines/panel.gd")
		if not panel_test:return
		results.panelblink=await panel_test.run(self)
		check(results.panelblink.get("ok",false),str(results.panelblink.get("failures",[])))
	elif cases.has("tracks"):
		var tracks:=external("tracks.gd")
		if not tracks:return
		results.tracks=await tracks.exercise(self)
	elif cases.has("visible"):
		var screen:=external("visibility.gd")
		if not screen:return
		results.visibility=await screen.exercise(self)
	elif cases.has("video"):
		var film:=external("voices.gd")
		if not film:return
		results.film=await film.capture(self)
	elif cases.has("natural"):
		var test:RefCounted=load(get_script().resource_path.get_base_dir()+"/natural.gd").new()
		await test.exercise(self)
	else:
		for id:String in ids:
			await sample(id)
	main.gallery_command("back")
	main.gallery_command("back")
	await frames(4)
	finish(home,ids)

func finish(home:String,ids:Array)->void:
	var f:=FileAccess.open(out+"/probe.json",FileAccess.WRITE)
	f.store_string(JSON.stringify({"errors":errors,"details":results,"window":[root.size.x,root.size.y],"profile":home,"rows":ids,"records":records,
		"packed":FileAccess.file_exists("res://project.binary"),"renderer":RenderingServer.get_video_adapter_name()}))
	f.close()
	quit(0 if errors.is_empty() else 3)
