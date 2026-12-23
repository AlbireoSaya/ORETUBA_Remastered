extends RefCounted
# Measure normal unforced presentation on the same private display as the visual tests.
func footprint() -> Dictionary:
	return {"nodes":Performance.get_monitor(Performance.OBJECT_NODE_COUNT),
		"resources":Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT),
		"texture_bytes":Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),
		"objects":Performance.get_monitor(Performance.OBJECT_COUNT),
		"orphan_nodes":Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)}

func sample(host:SceneTree,count:int) -> Dictionary:
	var at:=Time.get_ticks_usec()
	var readings:=[]
	for n in count:
		await host._frames()
		var next:=Time.get_ticks_usec()
		readings.append(next-at)
		at=next
	readings.sort()
	return {"frames":count,"fps":float(count)*1000000.0/readings.reduce(func(a,b):return a+b),
		"median_us":readings[count/2],"p95_us":readings[floori(count*.95)],"max_us":readings.back(),"memory":footprint()}

func run(host:SceneTree) -> Dictionary:
	var main:Node=host.main
	var report:={"start":footprint(),"sections":{},"changes":[],"cycles":[]}
	main.action("gallery")
	await host._frames(3)
	main.gallery_command("full")
	for id:String in ["portrait:asu02","portrait:asu02b","portrait:asu02j","portrait:ai_01","portrait:miy01",
			"portrait:hiy03","portrait:y0301","cg:cg_miy01","cg:hiy09","cg:asu62","cg:mis63","portrait:ai_01"]:
		if not host.rows.has(id):
			if id!="portrait:y0301": host.errors.append("Unknown performance target "+id)
			continue
		var t0:=Time.get_ticks_usec()
		var picked:bool=main.gallery_choose(id)
		var begin:Dictionary=host.state()
		var prior_t:float=begin.t
		var elapsed:=Time.get_ticks_usec()-t0
		if not begin.full: main.gallery_command("full")
		var path:=[]
		var ready:=false
		while Time.get_ticks_usec()-t0<5000000:
			await host._frames()
			var now:Dictionary=host.state()
			path.append([now.stage.get("id",""),now.t-prior_t,now.stage.get("pose_wait",0),Time.get_ticks_usec()-t0])
			if now.stage.get("id")==id and now.stage.get("ready") and not now.stage.get("pose_pending",false):
				ready=true
				break
		host.check(picked and ready,"Switch "+id)
		if begin.stage.get("pose_pending",false):
			host.check(path.back()[1]>=0.149999 and (path.size()==1 or path[-2][1]<0.15),"Elapsed cut "+id)
		report.changes.append({"id":id,"choose_us":elapsed,"ready_us":Time.get_ticks_usec()-t0,"path":path})
		if id in ["portrait:asu02","portrait:ai_01","cg:cg_miy01","cg:asu62"] and not report.sections.has(id):
			await host._frames(10)
			report.sections[id]=await sample(host,90)
	for attempt in 3:
		var gallery:Node=main.get("_actor")
		var stage:Node=gallery.get("_stage")
		var gallery_ref:=weakref(gallery) as WeakRef
		var stage_ref:=weakref(stage) as WeakRef
		if host.state().full: main.gallery_command("back")
		main.gallery_command("back")
		await host._frames(6)
		var report_cycle:={"gallery_freed":not gallery_ref.get_ref(),"stage_freed":not stage_ref.get_ref(),
			"state_cleared":host.state().is_empty(),"memory":footprint()}
		report.cycles.append(report_cycle)
		host.check(report_cycle.gallery_freed and report_cycle.stage_freed and report_cycle.state_cleared,"Exit "+str(attempt))
		if attempt<2:
			main.action("gallery")
			main.gallery_choose("portrait:asu02")
			await host._frames(4)
	report.end=footprint()
	return report

