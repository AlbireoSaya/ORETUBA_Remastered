# Reuse two historical, byte-pinned plain-color test fixtures. No live
# artwork, image fabrication or edits. Only move fresh copies in QA_OUT.
func _worker_cases() -> void:
	var cat := Catalog.new()
	var p = cat._pictures
	p._root = folder.path_join("fixtures")
	p._configured = true
	var main := "3b44ab4bd9593cca3bed6ff87d74ca27dd81dedd6ab8d420ff79df5028a698bb"
	var patch := "514cf363dc4e0f7f824f08548c88a2e3298a850e33c5ca282d1e41469815f7b7"
	var large := {"role":"main","sha256":main,"path":"objects/3b/"+main+".png","bytes":99,"raster_size":[16,16]}
	var small := {"role":"main","sha256":patch,"path":"objects/51/"+patch+".png","bytes":92,"raster_size":[8,8]}
	var base_path: String = p._root.path_join(large.path)
	var current: String = p._root.path_join(small.path)
	var jobs := {}
	jobs[main] = Pictures.OpeningBackgrounds.Job.new(base_path,large)
	jobs[patch] = Pictures.OpeningBackgrounds.Job.new(current,small)
	checks.join_small_group = Pictures.join_preflight_jobs(jobs) and jobs[main].image.get_size()==Vector2i(16,16) and jobs[patch].image.get_size()==Vector2i(8,8)
	var row := {"gate_policy":{"kind":"exact_original_dispatch"},"rendition":{"operation":"file","binding_provider":"r09","parts":[small]}}
	checks.initial = p.preflight_ot_selection(row,{},jobs)
	checks.warm = p.preflight_ot_selection(row,{}) and p._preflight_decoded.size()==1
	var wrong := row.duplicate(true)
	wrong.rendition.parts[0].raster_size = [9,8]
	checks.warm_size = not p.preflight_ot_selection(wrong,{},jobs)
	var composed := {"gate_policy":{"kind":"exact_original_dispatch"},"rendition":{"operation":"replace_rgba","binding_provider":"r09",
		"parts":[large.merged({"role":"base"},true),small.merged({"role":"patch"},true)],"composition":{"patch_rect":[1,1,9,9]}}}
	checks.patch_before = p.preflight_ot_selection(composed,{},jobs)
	wrong = composed.duplicate(true)
	wrong.rendition.composition.patch_rect = [12,12,20,20]
	checks.patch_bounds = not p.preflight_ot_selection(wrong,{},jobs)
	var moved := DirAccess.rename_absolute(current,current+".good") == OK
	checks.no_file_warm = moved and not p.preflight_ot_selection(row,{},jobs)
	var swapped := DirAccess.rename_absolute(current+".test",current) == OK
	checks.swap = swapped and FileAccess.get_file_as_bytes(current).size()==92 and FileAccess.get_sha256(current)!=patch
	checks.changed_same_path = not p.preflight_ot_selection(row,{},jobs) and not p.preflight_ot_selection(composed,{},jobs)
	var denied := {}
	denied[main] = Pictures.OpeningBackgrounds.Job.new(base_path,large)
	denied[patch] = Pictures.OpeningBackgrounds.Job.new(current,small)
	checks.failed_worker = not Pictures.join_preflight_jobs(denied) and denied[patch].image==null
	var restored := DirAccess.rename_absolute(current,current+".bad") == OK and DirAccess.rename_absolute(current+".good",current)==OK
	checks.restored = restored and p.preflight_ot_selection(row,{},jobs) and p.preflight_ot_selection(composed,{})
	var first_job: WeakRef = weakref(jobs[main])
	jobs.clear()
	denied.clear()
	checks.no_job_retained = first_job.get_ref()==null
	var requests: Array = []
	var failed_rows: Array = []
	for idx in 3:
		var req := {"source":"OT","scene":"demo","site":idx+1,"asset_key":"asset"+str(idx),"use_id":idx,"role":"background"}
		var part := large.duplicate(true)
		if idx>0:
			var bad_sha := ("bad"+str(idx)).sha256_text()
			part.sha256 = bad_sha
			part.path = "objects/"+bad_sha.left(2)+"/"+bad_sha+".png"
		failed_rows.append({"request":req,"status":"admitted_rendition","gate_policy":{"kind":"exact_original_dispatch"},
			"rendition":{"binding_provider":"r09","operation":"file","parts":[part]}})
		requests.append({"asset_key":req.asset_key,"image_selection_request":req,"files":{},"operation":"file","geometry":{},"ot_unified_picture":true})
	var scene := JSON.stringify({"source":"OT","schema":Pictures.SCENE_SCHEMA,"scene":"demo","selections":failed_rows})
	_write_fixture("fixtures/demo.json",scene)
	p._scene_pins[Pictures._scene_key("OT","demo")] = {"rows":3,"file":"demo.json","sha256":scene.sha256_text()}
	checks.failure_order = cat.preflight_ot_series(requests,{}) == requests[1]
	checks.reentry = cat.preflight_ot_series([requests[0]],{}).is_empty() and cat.preflight_ot_series([requests[2],requests[1]],{}) == requests[2]
	checks.disallow = p.selection(requests[0].image_selection_request,{}).is_empty()
