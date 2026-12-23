# Same approved, non-sensitive fixture rows travel via the *unmodified*
	# program. Each synthetic call is compared to that original direct call.
	var program = preload("res://formal/ot_approx_program.gd").new()
	var entries := {}
	for index in requests.size():
		var desc: Dictionary = requests[index].duplicate(true)
		desc.erase("ot_unified_picture")
		desc.erase("image_selection_request")
		var files := {}
		files[desc.asset_key] = desc
		var key := "action-" + str(index)
		entries[key] = {"id":key, "origin_site":{"coordinate":"SOB_CODE","offset":index+1},
			"args":{}, "operations":[{"method":"stage_visual","args":{},"bindings":files}], "wait":"complete"}
	program._scenes.demo = entries
	var first: Dictionary = entries.values()[0]
	var pin := {"initial_source_route":{"mode":"chapter01_visible_only_inherited","first_original_source_operations":[first]},
		"alternate_program_action_ids":entries.keys(),"preserve_default_program_UI_ids":[]}
	var flags := {"864":0,"905":0}
	var baseline: Dictionary = program.preflight_inherited("demo",pin,flags,cat)
	var observed: Dictionary = cat.preflight_inherited(program,"demo",pin,flags)
	checks.failure_order = observed==baseline and observed.get("reason")=="ot_picture_rendition_unavailable" and observed.get("picture",{}).get("use_id")==1
	checks.after_failure = cat._active_batch==null
	var bad := flags.duplicate()
	bad["905"]=1
	checks.flags = cat.preflight_inherited(program,"demo",pin,bad)=={"ok":false} and cat._active_batch==null
	var not_admitted := pin.duplicate(true)
	not_admitted.initial_source_route.first_original_source_operations[0].id = "unknown"
	checks.bad_proof = cat.preflight_inherited(program,"demo",not_admitted,flags)=={"ok":false}
	program._scenes.demo = {"action-0":first}
	pin.alternate_program_action_ids = ["action-0"]
	var admitted: Dictionary = cat.preflight_inherited(program,"demo",pin,flags)
	checks.reentry = admitted==program.preflight_inherited("demo",pin,flags,cat) and admitted=={"ok":true,"checked_bindings":1}
	checks.scope_gone = cat._active_batch==null
	checks.disallow = p.selection(requests[0].image_selection_request,{}).is_empty()
