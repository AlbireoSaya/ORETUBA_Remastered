extends SceneTree
## Same Player mount, configuration and choice-control churn on the immutable base and the joint overlay.
## No recorded route, real player save, or audio output involved.
var host
var live := {}
var candidates := {}
var counts: Array = []
var errors: Array = []
var settings_loops := 0
var choices_loops := 0
func _initialize() -> void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/"):
		quit(2)
		return
	call_deferred("_run")

func _walk(obj:Object, path:String, depth:int) -> void:
	if obj==null or not is_instance_valid(obj) or depth>7 or obj is Resource:return
	var id:=str(obj.get_instance_id())
	if live.has(id):return
	live[id]=true
	var script:Script=obj.get_script()
	if obj is RefCounted:
		candidates[id]=path+" "+(script.resource_path if script!=null else "")
	if script!=null:
		for p in obj.get_property_list():
			if not p.usage & PROPERTY_USAGE_SCRIPT_VARIABLE or p.type not in [TYPE_NIL,TYPE_OBJECT]:continue
			var v:Variant=obj.get(p.name)
			if v is Object and is_instance_valid(v) and v is RefCounted and not v is Resource:
				_walk(v,path+"."+str(p.name),depth+1)
	if obj is Node:
		for child in obj.get_children():
			if child.get_script()!=null or child.get_child_count()!=0:
				_walk(child,path+"/"+str(child.name),depth+1)

func _settle() -> void:
	await create_timer(.35).timeout
	await process_frame
	await process_frame

func _sample(step:String) -> void:
	await _settle()
	live.clear()
	_walk(host,"player",0)
	var data:={"step":step,"K":live.size(),"objects":Performance.get_monitor(Performance.OBJECT_COUNT),"nodes":get_node_count(),"orphans":Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT),"resources":Performance.get_monitor(Performance.OBJECT_RESOURCE_COUNT)}
	counts.append(data)
	print("CYCLE ",JSON.stringify(data))

func _run() -> void:
	var deadline:=Time.get_ticks_msec()+65000
	if OS.get_environment("A1_ENTRY")=="startup":
		var boot=load("res://formal/title_startup.tscn").instantiate()
		root.add_child(boot)
		var panel=boot.get_node("Title")
		if panel.has_method("dismiss_startup_notice"):
			panel.dismiss_startup_notice()
		await process_frame
		_walk(boot,"startup",0)
		while current_scene==null:
			if Time.get_ticks_msec()>deadline:
				printerr("Startup timeout")
				quit(1)
				return
			await process_frame
		host=current_scene
	else:
		host=load("res://formal/player.tscn").instantiate()
		root.add_child(host)
		current_scene=host
	while not host._title_data_initialized:
		if Time.get_ticks_msec()>deadline:
			printerr("Player timeout")
			quit(1)
			return
		await process_frame
	if not host._available:errors.append("Player unavailable")
	await _sample("loaded")
	if OS.get_environment("A1_CYCLE")!="boot":
		for i in 20:
			host._open_overlay(host._settings)
			await process_frame
			if host._overlay!=host._settings:
				errors.append("settings open")
				break
			host._close_overlay()
			await process_frame
			if host._overlay!=null:
				errors.append("settings close")
				break
			settings_loops+=1
			if i in [0,4,9,19]:await _sample("settings-%d"%(i+1))
		host._title.hide()
		host._story.show()
		host._dialogue.show()
		host._playing=true
		for i in 60:
			var options:=[]
			for j in (7 if i%2==1 else 2):
				options.append({"id":"row-"+str(j),"text":"去车站","enabled":true})
			var state:={"kind":"choice","options":options,"prompt":"选择一项","reference":{"source":"fixture","scene":"repeat","step":"repeat"}}
			host._state=state
			host._choice.show()
			host._show_choices(state)
			if host._choice_rows.get_child_count()!=options.size():
				errors.append("choice count")
				break
			await process_frame
			choices_loops+=1
			host._choice.hide()
			host._clear_rows(host._choice_rows)
			await process_frame
			if i in [1,9,29,59]:await _sample("choices-%d"%(i+1))
		host._state={}
		host._story.hide()
		host._title.show()
		host._playing=false
	await _sample("end")
	current_scene=null
	host.queue_free()
	host=null
	await _settle()
	Node.print_orphan_nodes()
	var summary:={"settings":settings_loops,"choices":choices_loops,"samples":counts,"errors":errors,"ids":candidates,"final_nodes":get_node_count(),"final_orphans":Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)}
	var file:=FileAccess.open(OS.get_environment("APPDATA").path_join("cycles.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(summary,"  "))
	file.close()
	print("CYCLE_DONE settings=",settings_loops," choices=",choices_loops," errors=",errors)
	quit(0 if errors.is_empty() else 1)
