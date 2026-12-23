extends SceneTree

var output := OS.get_environment("WFO_OUT")
var qa := OS.get_environment("WFO_QA")
var mode := OS.get_environment("WFO_MODE")
var setup: Dictionary
var data: Script
var art: Script
var failures := []
var result := {}
var completed := false


func _initialize() -> void:
	# A GDScript error must not leave an unattended worker running.
	create_timer(2.0).timeout.connect(_watchdog)
	call_deferred("_run")


func _watchdog() -> void:
	if not completed:
		quit(81)


func _check(ok: bool, msg: String) -> bool:
	if not ok and failures.size() < 80:
		failures.append(msg)
		print("CHECK FAILED ", msg)
	return ok


func _run() -> void:
	setup = JSON.parse_string(FileAccess.get_file_as_string(qa.path_join("probe.json")))
	if not _check(FileAccess.get_sha256(setup.delta) == setup.overlay, "QA version"):
		_end()
		return
	if not _check(ProjectSettings.load_resource_pack(setup.base), "base"):
		_end()
		return
	if mode=="expressions":_read_old_expressions()
	if mode in ["portraits","rigcheck","rigs","portable","poses","sheet"]:_source_profiles()
	if mode != "regular" and not _check(ProjectSettings.load_resource_pack(setup.delta), "overlay"):
		_end()
		return
	if OS.get_environment("WFO_ACCEL")=="1":
		_check(GDExtensionManager.load_extension("res://raster.gdextension") == GDExtensionManager.LOAD_STATUS_OK, "load raster")
	if mode in ["regular","qualify","inventory"]:
		var release: String = setup.src if mode == "regular" else setup.game
		var perf = load("res://qualification.gd").new()
		var report: Dictionary = perf.execute(release.path_join("formal_data"), output, mode == "inventory")
		_check(report.errors.is_empty(), str(report.errors).left(320))
		result = {"mode": mode, "delta": setup.overlay, "keys": report.keys(), "stage": report.get("stage_identity"), "optional": report.get("optional_identity")}
		_end()
		return
	data = load("res://fast/data.gd")
	art = load("res://fast/art.gd")
	var count := 0
	for path: String in setup.scripts:
		var script := load("res://" + path) as Script
		if _check(script != null and script.can_instantiate(), path):
			count += 1
	_check(data._voices.size() == setup.tables.voices and art._table.size() == setup.tables.art and data._documents.size() == setup.tables.documents, "table sizes")
	result = {"mode":mode,"scripts":count,"tables":setup.tables,"delta":setup.overlay}
	if mode == "audio":
		_audio()
	if mode in ["sound","soundlocal"]:
		_sound()
	if mode == "wave":
		_waves()
	if mode=="expressions":_compare_expressions()
	if mode=="scorebake":_score_pack()
	if mode=="score":_score_compare()
	if mode=="focusbake":_focus_index()
	if mode=="focus":_focus_check()
	if mode=="portraits":_test_portraits()
	if mode=="hud":_test_hud()
	if mode=="routing":_test_dispatch()
	if mode=="rating":_check_ranges()
	if mode=="captions":_check_captions()
	if mode=="sheets":_check_initial_pictures()
	if mode=="seals":_seals()
	if mode=="compose":_composition_test()
	if mode=="sidebooks":_test_sidebooks()
	if mode=="pressure":_test_pressure()
	if mode=="stageindex":_test_stageindex()
	if mode=="realrigs":_real_rigs()
	if mode=="pieces":_layers_trial()
	if mode=="mixcheck":_test_mixcheck()
	if mode in ["poolinfo","pool"]:_test_pool()
	if mode in ["extrabuild","extracheck"]:_test_extra_tables()
	if mode == "blend":
		_blend_matrix()
	if mode == "scale":
		_test_scale()
	if mode == "grid":
		_test_grid()
	if mode == "matte":
		_alpha_pairs()
	if mode == "filters":
		_test_filters()
	if mode == "paintfx":
		_test_ot_filter()
	if mode in ["books","bookcheck"]:
		_books()
	if mode in ["prefetch","paint","checks"]:
		_test_prefetch()
	if mode == "prime":
		_prime_test()
	if mode in ["literals","literalcheck"]:
		_literals()
	if mode in ["flow","flowcheck"]:
		_flow_test()
	if mode.begins_with("bands_"):
		_band_check()
	if mode in ["bandlive","bandhandoff"]:
		_band_live_check()
	if mode in ["program","programcheck"]:
		_programs()
	if mode == "story":
		_story()
	if mode == "lines":
		_lines()
	if mode in ["sheet","rigcheck","portable"]:_sheet_motion()
	if mode in ["poses","portable","rigs","rigcheck"]:
		_poses()
	if mode == "variant":
		_variant_speed()
	if mode == "database":
		_compile_documents()
	if mode == "archive" or mode == "wire":
		_archive()
	if mode in ["art","donors","external","imageproof"]:
		_art()
	if mode in ["mask","native","portrait"]:
		if _check(ClassDB.class_exists(&"WinglessRaster"), "load"):
			_native()
	if mode == "compile" and failures.is_empty():
		var name: String = setup.files.values()[0]
		var image: Image = art.decode(setup.game.path_join(name))
		_check(image != null and image.get_data_size() > 0, "sample")
		if image != null:
			result.sample = str(image.get_size())
	_end()


func _end() -> void:
	result.ok = failures.is_empty()
	result.errors = failures
	if art and art.can_instantiate():
		art.release()
	var f := FileAccess.open(output.path_join("result.json"), FileAccess.WRITE)
	f.store_string(JSON.stringify(result))
	f.close()
	completed = true
	quit(0 if failures.is_empty() else 1)


func _audio() -> void:
	var records: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(qa.path_join("voices.json")))
	var catalog = load("res://formal/presentation_catalog.gd").open(setup.game.path_join("formal_data"))
	_check(catalog.error.is_empty(), "catalog " + catalog.error)
	var count := 0
	var max_gap := 0.0
	var total := 0.0
	var failed := []
	for key: String in records:
		var record: Dictionary = records[key]
		var name := "res://" + key.trim_prefix("formal_data/")
		var before := AudioStreamWAV.load_from_file(setup.src.path_join(key))
		var after: AudioStream = catalog.audio(name)
		if before == null or after == null:
			_check(false, "voice decode " + key)
			failed.append(key)
			continue
		var gap := absf(before.get_length() - after.get_length()) * before.mix_rate
		if not _check(gap <= 1.1, "length " + key + " " + str(gap)):
			failed.append(key)
		max_gap = maxf(max_gap, gap)
		total += before.get_length()
		if after is AudioStreamOggVorbis:
			count += 1
			_check(record.has("sha") and not after.loop, "codec " + key)
		else:
			_check(after is AudioStreamWAV and after.data == before.data, "voice PCM " + key)
	result.audio = {"count":records.size(),"encoded":count,"duration":total,"max_gap_samples":max_gap,"failed":failed}


func _stats(values: Array) -> Dictionary:
	if values.is_empty():
		return {}
	var sorted := values.duplicate()
	sorted.sort()
	var total := 0.0
	for duration in sorted:
		total += duration
	return {"n":sorted.size(),"sum_ms":total/1000.0,"p50_ms":sorted[sorted.size()/2]/1000.0,
		"p95_ms":sorted[floori(sorted.size()*.95)]/1000.0,"max_ms":sorted.back()/1000.0}


func _art() -> void:
	var old_times := []
	var new_times := []
	var cold_original := []
	var cold_optimized := []
	var pixels := 0
	var mismatches := []
	var patches := 0
	var log := FileAccess.open(output.path_join("images.ndjson"), FileAccess.WRITE)
	for code: String in setup.files:
		var leaf: String = setup.files[code]
		var path: String = setup.game.path_join(leaf)
		var raw: String = setup.src.path_join(leaf)
		var row: Array = art.info(path)
		var partitioned:bool=row.size()==10 and row[9] is Array and row[9].size()==3 \
			and int(row[9][2]) in [6,8] and int(row[9][0])>0 and int(row[9][1])>0 \
			and art._packed(path).ends_with(".wfi")
		if not _check((row.size()==9 and art._packed(path).ends_with(".webp")) or partitioned, "registry " + code):
			continue
		if (mode == "donors" and row[8] != 2) or (mode == "external" and row[8] == 2):
			continue
		if row[6] != "":
			patches += 1
		var before := Time.get_ticks_usec()
		var original: Image
		var verified := false
		if row[8] == 2:
			var bytes := FileAccess.get_file_as_bytes("res://portrait-reuse/"+code+".png")
			original = Image.new()
			verified = data.sha(bytes) == code and original.load_png_from_buffer(bytes) == OK
		else:
			verified = FileAccess.get_sha256(raw) == code
			original = Image.load_from_file(raw)
		var middle := Time.get_ticks_usec()
		var compact: bool = art.verified(path, row, true)
		var optimized: Image = art.decode(path)
		var finish := Time.get_ticks_usec()
		if not _check(verified and compact and original != null and optimized != null and original.get_size() == optimized.get_size(), "decode " + code):
			mismatches.append(leaf)
			continue
		original.convert(Image.FORMAT_RGBA8)
		optimized.convert(Image.FORMAT_RGBA8)
		if not _check(original.get_data() == optimized.get_data(), "pixels " + code):
			mismatches.append(leaf)
			continue
		old_times.append(middle - before)
		new_times.append(finish - middle)
		if row[0] > 1048576:
			cold_original.append(middle - before)
			cold_optimized.append(finish - middle)
		pixels += original.get_width() * original.get_height()
		var proof:=[code,middle-before,finish-middle,row[6]!="",row[0],row[4]]
		if mode=="imageproof":
			var linked:Array=[] if row[6]=="" else art.info(art._parent(path,row[6]))
			var receipt:String=data.sha(var_to_bytes([row,linked]))
			proof.append_array([receipt,data.sha(optimized.get_data()),original.get_width(),original.get_height(),row[5]])
		log.store_line(JSON.stringify(proof))
		if old_times.size() % 250 == 0:
			log.flush()
			print("verified ", old_times.size())
	log.close()
	result.images = {"before":_stats(old_times),"after":_stats(new_times),"large_before":_stats(cold_original),
		"large_after":_stats(cold_optimized),"pixels":pixels,"mismatches":mismatches,"patches":patches}
	if mode=="imageproof":
		result.image_proof={"art":FileAccess.get_sha256("res://fast/art.gd"),"index":FileAccess.get_sha256("res://fast/art.idx"),
			"decoder":Engine.get_version_info().string,"data":FileAccess.get_sha256("res://fast/data.gd"),
			"receipts":FileAccess.get_sha256(output.path_join("images.ndjson"))}


func _story() -> void:
	var root: String = setup.game.path_join("formal_data")
	var count := 0
	var total := 0
	for key: String in data._documents:
		var bytes := FileAccess.get_file_as_bytes(setup.src.path_join(key))
		var original: Variant = JSON.parse_string(bytes.get_string_from_utf8().trim_prefix("\ufeff"))
		var item: Variant = data.document(setup.game.path_join(key),data.sha(bytes))
		if _check(item != null and item==original and var_to_bytes(item)==var_to_bytes(original), "document " + key):
			count += 1
			total += bytes.size()
	var runner = load("res://formal/trial_ota_store.gd").new()
	_check(runner.open_manifest(root.path_join("执行稿/r07/manifest.json"),root.path_join("text")), "open " + runner.last_error)
	var scenes := {}
	var steps := 0
	var adjacent := 0
	var branches := 0
	var max_scene := {}
	var max_count := 0
	var t := Time.get_ticks_usec()
	for source: String in runner._scene_files:
		scenes[source] = 0
		for name: String in runner._scene_files[source]:
			var doc: Dictionary = runner.load_scene(source, name)
			if not _check(not doc.is_empty(),source + "/" + name + " " + runner.last_error):
				continue
			scenes[source] += 1
			if doc.steps.size() > max_count:
				max_count = doc.steps.size()
				max_scene = doc
			for i in doc.steps.size():
				var step: Dictionary = doc.steps[i]
				if not _check(is_same(runner.step_at(doc,step.id),step), "step " + source + "/" + name + "#" + step.id):
					break
				steps += 1
				if step.kind in ["action","line","parallel"] and i + 1 < doc.steps.size():
					var target: Dictionary = runner.next_reference(doc, step.id)
					_check(target.get("step") == doc.steps[i+1].id and target.get("source") == source and target.get("scene") == name, "next " + name + " " + step.id)
					adjacent += 1
				elif step.kind in ["branch","choice"]:
					for entry: Dictionary in step.get("cases",step.get("options",[])):
						_check(runner.next_reference(doc,step.id,entry.id) == entry.target, "edge " + name)
						branches += 1
	_check(runner.step_at(max_scene, "__absent__").is_empty() and not runner.last_error.is_empty(), "missing cursor")
	result.execution = {"documents":count,"original_bytes":total,"scenes":scenes,"steps":steps,"sequential":adjacent,
		"options":branches,"largest":max_count,"duration_ms":(Time.get_ticks_usec()-t)/1000.0}
	var picture = load("res://formal/unified_picture_store.gd").new()
	picture.configure(root)
	_check(picture.status()=="active", "picture index "+picture.error)
	var records := 0
	for pin: Dictionary in picture._scene_pins.values():
		var calls: Dictionary = picture._scene_rows(pin.source, pin.scene)
		_check(calls.size() == pin.rows and picture.error.is_empty(), "calls " + pin.scene + " " + picture.error)
		for row: Dictionary in calls.values():
			var q: Dictionary = row.request
			_check(picture.selection_record(q) == row,"selection " + pin.scene)
			_check(picture.exact_requests_at(q.source, q.scene, q.site, q.asset_key).has(q),"site " +pin.scene)
			records += 1
	result.requests = records
	result.picture_scenes = picture._scene_pins.size()


func _native() -> void:
	if not _check(ClassDB.class_exists(&"WinglessRaster"), "class not ready"):
		return
	var top := PackedByteArray([1,2,3,4,5,6,7,8])
	var bottom := PackedByteArray([19,20,21,23,24,25,26,27])
	var mask := PackedFloat64Array([1,2,1,0,0,0,0,0,1,1])
	var r: Variant = ClassDB.class_call_static(&"WinglessRaster",&"apply_mask",top,bottom,mask)
	_check(r is PackedByteArray and r == PackedByteArray([1,2,3,23,5,6,7,27]) and top[3] == 4 and bottom[7] == 27, "immutable input")
	mask[1] = 9
	_check(ClassDB.class_call_static(&"WinglessRaster",&"apply_mask",top,bottom,mask) == null, "out of range")
	result.native = str(r)
	if mode == "native":
		var sizes := [1,32,128,1024,4096,74011,1111111,4505677,21280002]
		var buf := FileAccess.get_file_as_bytes(setup.src.path_join("formal_data/media-resources.json"))
		var timings := {}
		for n: int in sizes:
			var block := buf.slice(0,n)
			var t0 := Time.get_ticks_usec()
			var ref := ""
			for j in 4:
				var h := HashingContext.new()
				h.start(HashingContext.HASH_SHA256)
				h.update(block)
				ref=h.finish().hex_encode()
			var t1 := Time.get_ticks_usec()
			for j in 4:
				var hash_value: Variant = ClassDB.class_call_static(&"WinglessRaster",&"sha256_bytes",block)
				_check(hash_value is String and hash_value == ref,"system digest "+str(n))
			var t2 := Time.get_ticks_usec()
			timings[n]=[(t1-t0)/4.0,(t2-t1)/4.0]
		result.hash_us=timings
	if mode == "mask":
		_masks()


func _masks() -> void:
	var reuse := load("res://formal/portrait_reuse.gd")
	var fast := load("res://fast/mask.gd")
	var sizes := {}
	for ticket: String in reuse.SITES:
		var entry: Array = reuse.SITES[ticket]
		var key := ticket.split("|")[2]
		sizes.get_or_add(key, {})[Vector2i(int(entry[1]),int(entry[2]))] = true
	var tile := PackedByteArray()
	tile.resize(257*257*4)
	for i in tile.size():
		tile[i] = (i*23+(i>>10)*47+((i>>2)%27)*3) % 256
		if i%4==3 and i%12==3:
			tile[i] = 239+(i%17)
	var source := Image.create_from_data(257,257,false,Image.FORMAT_RGBA8,tile)
	var back := Image.create_empty(2048,2048,false,Image.FORMAT_RGBA8)
	var front := Image.create_empty(2048,2048,false,Image.FORMAT_RGBA8)
	for y in range(0,2048,257):
		for x in range(0,2048,257):
			back.blit_rect(source,Rect2i(0,0,257,257),Vector2i(x,y))
	source.flip_y()
	for y in range(0,2048,257):
		for x in range(0,2048,257):
			front.blit_rect(source,Rect2i(0,0,257,257),Vector2i(x,y))
	var old := []
	var fresh := []
	var pix := 0
	var detail := FileAccess.open(output.path_join("masks.ndjson"),FileAccess.WRITE)
	for key: String in reuse.SPECS:
		var spec: Dictionary = reuse.SPECS[key]
		if not _check(sizes.has(key), "size " + key):
			continue
		for canvas: Vector2i in sizes[key]:
			var ratio := Vector2(canvas) / Vector2(spec.native_size[0],spec.native_size[1])
			for part: Dictionary in spec.parts:
				var keep: bool = part.get("keep_alpha",false)
				if not (part.feather > 0 or keep or part.has("protect") or part.has("bands")):
					continue
				var dst: Rect2 = reuse._rect(part.dst)
				var logical := Rect2(dst.position*ratio,dst.size*ratio)
				var src: Rect2 = reuse._rect(part.src)
				var box := Rect2(src.position.floor(),src.end.ceil()-src.position.floor())
				var span := logical.size/src.size
				var sampling := Rect2(logical.position+(box.position-src.position)*span,box.size*span)
				var wh := Vector2i(box.size)
				var limit := maxf(wh.x/2048.0,wh.y/2048.0)
				if limit > 1.0:
					wh = Vector2i((Vector2(wh)/limit).round().max(Vector2.ONE))
				dst = Rect2(sampling.position/ratio,sampling.size/ratio)
				var scale := Vector2(wh)/dst.size
				var top := front.get_region(Rect2i(Vector2i.ZERO,wh))
				var under := back.get_region(Rect2i(Vector2i.ZERO,wh))
				var top2 := front.get_region(Rect2i(Vector2i.ZERO,wh))
				var under2 := back.get_region(Rect2i(Vector2i.ZERO,wh))
				var t0 := Time.get_ticks_usec()
				# Use the old renderer's actual parallel bands, including its edge rounding.
				if wh.x*wh.y >= 196608:
					var workers := clampi(OS.get_processor_count()-1,1,4)
					var strips := mini(wh.y,workers*3)
					var blocks: Array[Dictionary] = []
					for i in strips:
						var y := floori(float(i*wh.y)/strips)
						var end := floori(float((i+1)*wh.y)/strips)
						var band := Rect2i(0,y,wh.x,end-y)
						blocks.append({"top":top.get_region(band),"base":under.get_region(band),"y":y,"done":false})
					var task := WorkerThreadPool.add_group_task(reuse._block.bind(blocks,wh,part,dst,scale,keep),strips,workers,true,"Reference portrait rows")
					WorkerThreadPool.wait_for_group_task_completion(task)
					for block: Dictionary in blocks:
						_check(block.done, "block " + key)
						var segment: Image = block.base
						under.blit_rect(segment,Rect2i(Vector2i.ZERO,segment.get_size()),Vector2i(0,block.y))
				else:
					reuse._stripe(top,under,0,wh,part,dst,scale,keep)
				var t1 := Time.get_ticks_usec()
				var accepted: bool = fast.apply(top2,under2,wh,part,dst,scale,keep)
				var t2 := Time.get_ticks_usec()
				var same := under.get_data() == under2.get_data()
				_check(accepted and same, key + " " + str(wh) + " " + str(accepted))
				pix += wh.x*wh.y
				old.append(t1-t0)
				fresh.append(t2-t1)
				detail.store_line(JSON.stringify([key,str(wh),t1-t0,t2-t1,accepted,same]))
				if old.size()%40==0:
					detail.flush()
					print("masks ",old.size())
	detail.close()
	result.masks = {"old":_stats(old),"native":_stats(fresh),"pixels":pix,"keys":sizes.size()}
