extends SceneTree
const Session := preload("res://formal/session.gd")
const Data := preload("res://formal/data_paths.gd")
const Book := preload("res://formal/manuscript.gd")
const View := preload("res://formal/script_text_format.gd")
const Prelude := preload("res://formal/prelude_opening.gd")
const NoWait := preload("res://formal/prelude_chapter_unwaited.gd")
const Pin := preload("res://formal/manuscript_pin.gd")
var session := Session.new()
var totals := {}
var failures := {}
var missing := {}
var visited := {}
var hit := {}
var high := 0
var marks := RegEx.create_from_string("<-?[0-9]+>|\\\\[rn]")
func _initialize() -> void:
	run.call_deferred()

func fail(where: String, text: String) -> void:
	if failures.get(where,0)<4:
		print("FAIL ",where," ",text)
	failures[where] = failures.get(where,0)+1

func count(field: String, qty := 1) -> void:
	totals[field] = totals.get(field,0)+qty

func verify(doc: Dictionary, step: Dictionary, source: String, edition: String) -> void:
	var ref := {"source":source,"scene":doc.scene,"step":step.id}
	var key := Book.group_for(ref)
	if visited.has(key):
		return
	visited[key] = true
	var row := Book.lookup(ref)
	if row.is_empty():
		fail("unmapped "+source,key+" "+Book.last_error)
		return
	if row.text == "":
		count("blank "+source)
		return
	var line: Dictionary
	if source == "Prelude":
		var old: Dictionary = step
		if NoWait.handles(step):
			old = NoWait._text(step, doc.scene, NoWait.Windows[doc.scene]).merged({"id":step.id})
		line = prelude._translated_page(doc.scene, old)
	else:
		line = session._store.read_line(doc, step)
	if line.is_empty() or line.text!=row.text or line.speaker!=row.speaker:
		fail("read "+source,key+" "+session._store.last_error)
		return
	if source!="Prelude" and (step.get("voice")!=line.get("voice") or step.get("voice_request")!=line.get("voice_request")):
		fail("voice "+source,key)
	if not Book.saved_matches(ref,line,row):
		fail("identity "+source,key)
	var bad := line.duplicate()
	bad.text += "!"
	if Book.saved_matches(ref,bad,row):
		fail("tampered "+source,key)
	if step.has("voice") or step.has("voice_request"):
		count("voices "+source)
	count("read "+edition)
	hit[key] = true

var prelude: Node
func run() -> void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/runtime/light/"):
		quit(2)
		return
	var clock := Time.get_ticks_usec()
	if not session._prepare() or not session._prepare_np_r10():
		print("SESSION INIT ERROR ",session._error)
		quit(3)
		return
	print("SESSION ",Pin.INDEX_SHA," prepare_ms=",(Time.get_ticks_usec()-clock)/1000.0," scenes=",Book._scenes.size()," indexed=",Book._index.size())
	clock = Time.get_ticks_usec()
	var first := Book.line("OT","s01_02e.sob","line-494")
	print("INDEX first_line_us=",Time.get_ticks_usec()-clock," ",first.get("id")," ",Book.last_error)
	if first.is_empty():
		quit(4)
		return
	var path := Data.root().get_base_dir().path_join("prelude-source/integration/full-pack/")
	prelude = Prelude.new()
	for source: String in Book._index:
		for scene: String in Book._index[source]:
			var ref := {"source":source,"scene":scene}
			var start := Time.get_ticks_usec()
			var rows := Book._steps(source,scene)
			high=maxi(high,Time.get_ticks_usec()-start)
			if Time.get_ticks_usec()-start>30000:
				print("COLD >30ms ",scene," ",Time.get_ticks_usec()-start)
			if not Book._scenes.has(source+":"+scene) or Book._scenes.size()>6:
				fail("cache",source+":"+scene+" "+Book.last_error)
			if rows.is_empty() and not session._store._scene_files.get(source,{}).has(scene):
				count("reserved " + source)
				continue
			var doc: Dictionary
			if source=="Prelude":
				doc = JSON.parse_string(FileAccess.get_file_as_string(path.path_join("scenes/"+scene+".json")))
			else:
				doc = session._load_target_scene(ref)
			if doc.is_empty():
				fail("doc "+source,scene+" "+session._store.last_error)
				continue
			for step: Dictionary in doc.steps:
				if step.kind=="line" or (source=="Prelude" and NoWait.handles(step)):
					verify(doc,step,source,source)
			if source=="OTA":
				var old_scene := session._store._legacy_entries.get(scene, {}) as Dictionary
				if not old_scene.is_empty():
					var old_doc: Dictionary = session._store._read_object(session._store._pack_root.path_join(old_scene.file),old_scene.sha256)
					for item: Dictionary in old_doc.steps+old_doc.get("native_prompts",[]):
						if item.kind=="line" and rows.has(item.id) and not visited.has(source+":"+scene+"@"+item.id):
							verify(old_doc,item,source,"OTA(legacy)")
			if source=="NP":
				var r10 := session._load_target_scene(ref,false,false,Session.NP_R10_SHA)
				for step: Dictionary in r10.get("steps",[]):
					if step.kind=="line":
						verify(r10,step,source,"NP10")
			if source=="OT":
				for step: Dictionary in doc.get("native_lines",[]):
					if step.get("kind")=="line" and rows.has(step.id):
						verify(doc,step,source,"OT(native)")
			for item:Dictionary in doc.get("native_lines",[]):
				if item.get("kind")=="line" and rows.has(item.id):
					verify(doc,item,source,source+"(native)")
			if source=="OT" and scene=="s03_23a.sob":
				for pc in [2177,4798]:
					var key := "native-line:OTR:s03_23a.tob@TOB_FILE:%d"%pc
					var ref0 := {"source":source,"scene":scene,"step":key}
					var row0 := Book.lookup(ref0)
					if not Book.legacy_matches(row0,"…………。","") or not session._ot_host._r_coda_silence_ready(pc):
						fail("coda",key)
					else:
						visited[Book.group_for(ref0)]=true
						hit[Book.group_for(ref0)]=true
						count("OTR coda")
			if source=="OT" and Book._supplements.has(scene):
				for group: Dictionary in Book._supplements[scene].before:
					for extra: Dictionary in group.actions:
						var pin: Dictionary = extra.source_dialogue
						var actual: Dictionary = session._store.step_at(doc,extra.id)
						if actual.get("source_dialogue") != pin or not visited.has(source+":"+scene+"@"+extra.id):
							fail("supplement",extra.id)
							continue
						session._scene=doc
						session._reference=ref.merged({"step":extra.id})
						session._product="main"
						session._epoch="probe"
						session._visit_id="1"
						session._normal_source_origin_known=true
						session._state={"ot":{"flags":{"892":0,"905":0}}}
						session._approx_visit={"normal_G892_zero":true}
						session._clear_source_dialogue()
						session._reference_audio_entry={}
						if session._source_dialogue_path(pin):
							fail("supplement accepted stale",extra.id)
						if pin.previous_line=="":
							session._reference_audio_entry={"scene":scene,"epoch":"probe","visit_id":"1","mode":"normal"}
						else:
							session._source_dialogue_previous={"source":source,"scene":scene,"step":pin.previous_line,"epoch":"probe","visit_id":"1"}
						if not session._source_dialogue_path(pin):
							fail("supplement predecessor",extra.id)
						session._state.ot.flags["905"]=1
						if session._source_dialogue_path(pin):
							fail("supplement accepted wrong flag",extra.id)
						count("supplement")
			for id: String in rows:
				var row: Dictionary=rows[id]
				var key := source+":"+scene+"@"+id
				if not visited.has(key):
					var sub:=source+" / "+id.get_slice("-",0).get_slice(":",0).get_slice("/",0)
					if missing.get(sub,0)<2 and missing.size()<25:
						print("NOT IN DEFAULT VIEW ",key)
					missing[sub]=missing.get(sub,0)+1
				if marks.search(row.text)!=null and marks.search(View.visible_text(source,row.text,row.speaker,source+":"+scene,id))!=null:
					fail("control "+source,key)
				count("bound "+source)
			count("scenes")
		print("FINISHED ",source," ",totals)
	prelude.free()
	var choices := Book._read("choices.json",Pin.CHOICES_SHA,"wingless-choices/1")
	for group: String in choices.groups:
		var labels: Dictionary=choices.groups[group]
		var split:=group.find(":")
		var sep:=group.find("@")
		var test: Dictionary={"source":group.left(split),"scene":group.substr(split+1,sep-split-1),"step":group.substr(sep+1),"options":[]}
		for option: String in labels.options:
			test.options.append({"id":option,"text":"?"})
		if not Book.localize_menu(test) or test.get("prompt")!=labels.get("prompt"):
			fail("menu",group)
		for option: Dictionary in test.options:
			if option.text!=labels.options[option.id]:
				fail("menu_text",group)
		count("menus")
	print("RESULT ",JSON.stringify({"index":Pin.INDEX_SHA,"counts":totals,"failures":failures,"unvisited":missing,"successful":hit.size(),"peak_one_scene_us":high,"elapsed_ms":(Time.get_ticks_usec()-clock)/1000.0}))
	quit(0 if failures.is_empty() and missing.is_empty() and totals.get("supplement")==72 else 5)
