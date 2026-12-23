extends RefCounted
## Replay MAIN's actual continuation lattice from a retired original child.
const ChapterRoutes := preload("res://formal/prelude_chapter_routes.gd")
const Gate := preload("res://prelude_main_gate.gd")
const SOURCE := "Prelude"
const MAIN := "main.sob"
const RESUMES := [2500,2732,2896,2940,3056,3148]
const WRAPPER_ENTRY := 8
const WRAPPER_CHILD := 436
const CHILD_RESUME := 452
const WRAPPER_CLEANUP := 464
const WRAPPER_RETURN := 532
const MOVIE_NAME := "movieplay.sob"
const MOVIE_SHA := "107d40db66fe0d1ea426c4993d8dd6d1218325d4c36004183b856f77a0a31e2d"
const MOVIE_CALL := 2880
const MOVIE_RESUME := 2896


static func select(flags: Dictionary, parent: Dictionary, main: PackedByteArray, movie: Dictionary = {}) -> Dictionary:
	var cursor: Variant = parent.get("actual_main_resume_pc")
	if not _owner(parent) or not cursor is int or not cursor in RESUMES or ChapterRoutes.digest(main) != Gate.MAIN_SHA:
		return {}
	for word: String in ["0","2","3","4","5","6","7","8","64","65","66","181"]:
		if not _word(flags.get(word)):
			return {}
	var path: Array[int] = [cursor]
	match cursor:
		2500:
			var mode: int = int(flags["181"])
			if mode not in [0,1,2,3,4,5]:
				return {}
			if mode >= 3:
				path.append_array([2540,2196,2208,580] if mode == 3 else [2540,2216,2228,580])
				return _title(flags, path)
			path.append_array([2516 if mode == 0 else 2540,2568,2584,2608])
			if flags["64"] == 0:
				path.append_array([2620,2688])
				if flags["2"] != 0 and flags["3"] != 0 and flags["4"] != 0:
					path.append(2708)
					return _interlude(1,path)
				path.append(2732)
			else:
				path.append_array([2740,2764])
				if flags["65"] == 0:
					path.append_array([2776,2848])
					if flags["6"] == 2 and flags["7"] == 2:
						path.append(MOVIE_CALL)
						return {"ok":true,"status":"original_movie_service_required","source":SOURCE,
							"scene":MOVIE_NAME,"call_pc":MOVIE_CALL,"resume_pc":MOVIE_RESUME,"path":path,
							"main_source_sha256":Gate.MAIN_SHA}
					path.append(2940)
				else:
					path.append_array([2948,2972])
					if flags["66"] == 0:
						path.append_array([2984,3012])
						if flags["5"] == 2:
							path.append(3032)
							return _interlude(3,path)
		2896:
			if not movie_return_matches(movie,parent) or flags["0"] != 1:
				return {}
			path.append_array([2904,2916])
			return _interlude(2,path)
		3148:
			path.append_array([3160,3176,3188,2196,2208,580])
			return _title(flags,path)
		2732, 2940, 3056:
			pass
		_:
			return {}
	# @2732 and @2940 jump directly to @3056. No re-evaluation of older gates.
	if path.back() != 3056:
		path.append(3056)
	path.append(3080)
	if flags["8"] == 0:
		path.append_array([3092,3104])
		if flags["66"] != 0:
			path.append(3124)
			return _interlude(4,path)
	path.append_array([3148,3160,3176,3188,2196,2208,580])
	return _title(flags,path)


static func movie_return_matches(ticket: Dictionary, owner: Dictionary) -> bool:
	return ticket.get("ok") == true and ticket.get("status") == "prelude_movie_child_returned" \
		and ticket.get("source") == SOURCE and ticket.get("scene") == MOVIE_NAME \
		and ticket.get("main_source_sha256") == Gate.MAIN_SHA and ticket.get("source_sha256") == MOVIE_SHA \
		and ticket.get("source_ret_pc") == 2768 and ticket.get("retirement_pc") == 2168 \
		and ticket.get("main_call_pc") == MOVIE_CALL and ticket.get("main_resume_pc") == MOVIE_RESUME \
		and ticket.get("terminal_source_write_pc") == 2748 and ticket.get("source_flags") == {"0":1} \
		and ticket.get("decoder_released") == true and ticket.get("source_disposition") in ["natural","player_skip"] \
		and _identity_matches(ticket,owner)


static func interlude_source(plan: Dictionary, routes, main: PackedByteArray) -> Dictionary:
	if plan.get("status") not in ["call_original_interlude","call_original_staff"] \
			or ChapterRoutes.digest(main) != Gate.MAIN_SHA:
		return {}
	var rows: Array = routes._contract.get("normal_tail_routes", [])
	for item: Dictionary in rows:
		var owner: Dictionary = item.get("owner", {})
		var marker: Dictionary = item.get("marker", {})
		var tail: Dictionary = item.get("return", {})
		if owner.get("class") != "main_local_wrapper" or owner.get("wrapped_by_main_pc") != plan.get("call_pc") \
				or owner.get("wrapped_return_destination_after_main_cleanup") != plan.get("resume_pc") \
				or owner.get("call_pc") != WRAPPER_CHILD or owner.get("resume_pc") != CHILD_RESUME \
				or marker.get("scene") != plan.get("scene") or marker.get("pc") != plan.get("marker_pc") \
				or tail.get("scene") != plan.get("scene") or tail.get("pc") != plan.get("return_pc") \
				or item.get("flag") != plan.get("flag") or item.get("value") != 1:
			continue
		var bytes: PackedByteArray = routes.source_bytes(marker.scene, marker.source_sha256)
		if bytes.is_empty() or ChapterRoutes.code_sha(bytes,int(marker.pc),int(marker.pc)+12) != marker.span_sha256 \
				or ChapterRoutes.code_sha(bytes,int(tail.pc),int(tail.pc)+4) != tail.span_sha256:
			return {}
		return item.duplicate(true)
	return {}


static func _interlude(index: int, path: Array[int]) -> Dictionary:
	var plan: Dictionary = Gate.INTERLUDES[index]
	return plan.merged({"ok":true,"source":SOURCE,"status":"call_original_staff" if index == 4 else "call_original_interlude",
		"path":path,"wrapper_entry_pc":WRAPPER_ENTRY,"outer_cleanup_pc":int(plan.call_pc)+8}, true)


static func _title(flags: Dictionary, path: Array[int]) -> Dictionary:
	var second: bool = flags["64"] != 0
	return {"ok":true,"source":SOURCE,"status":"original_title_reentry",
		"title_scene":"title2.sob" if second else "title.sob","title_call_pc":1216 if second else 1272,
		"loop_entry_pc":580,"reset_reason_word":1 if 2216 in path else -1,"path":path}


static func _owner(value: Dictionary) -> bool:
	return value.get("source") == SOURCE and value.get("scene") == MAIN \
		and value.get("main_source_sha256") == Gate.MAIN_SHA \
		and value.get("generation") is int and value.get("epoch") is String and not value.epoch.is_empty() \
		and value.get("visit_id") is String and not value.visit_id.is_empty() \
		and value.get("frame_id") is String and not value.frame_id.is_empty()


static func _identity_matches(a: Dictionary, b: Dictionary) -> bool:
	for name: String in ["generation","epoch","visit_id","frame_id"]:
		if a.get(name) == null or a.get(name) != b.get(name):
			return false
	return true


static func _word(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and float(value) == floorf(float(value)) \
		and float(value) >= 0 and float(value) <= 4294967295.0


