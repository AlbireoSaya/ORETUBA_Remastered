extends RefCounted
const FastArt := preload("res://fast/art.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
# Source wait calculator. Native probe results must be explicit; no stream length substitution.
static func resolve(item:Dictionary, local_ms:int, native:Dictionary) -> Dictionary:
	var value := local_ms
	if item.has("voice_wait_formula"):
		if not native.has("h668_word") or not native.h668_word is int:
			return {"ok":false,"status":"source_h668_observation_missing"}
		if native.h668_word==0:
			if not native.has("h613_ms") or not native.h613_ms is int or native.h613_ms < 0:
				return {"ok":false,"status":"source_h613_observation_missing"}
			value = native.h613_ms + 200
		else:
			if not native.has("text_base_ms") or not native.text_base_ms is int or native.text_base_ms < 0:
				return {"ok":false,"status":"source_text_base_missing"}
			value = native.text_base_ms + 1500
	var limit := int(item.wait_literal_ms) if item.wait_mode == "literal" else value
	if limit < 0:
		return {"ok":false,"status":"source_local_wait_unknown"}
	return {"ok":true,"limit_ms":limit,"retained_local_ms":value,"comparison":"elapsed > limit"}

static func elapsed_complete(elapsed:int, limit:int) -> bool:
	return elapsed > limit

# One-use bundle is scoped to the live catalog and exact scene plan. Keep
# source validation on both paths. A miss always falls through to _verify.
const OPENING_SLOT:=&"wingless_opening_preflight"
static func _caption_digest(catalog)->String:
	var file:String=catalog.root.path_join(Pictures.OPENING_CAPTION_FILE)
	return FileAccess.get_sha256(file) if FileAccess.file_exists(file) else ""

static func reserve(catalog)->bool:
	if catalog==null or catalog.has_meta(OPENING_SLOT) or not Pictures.enabled(catalog):return false
	var original:Dictionary=catalog.fresh_ot_opening_service()
	if original.is_empty():return false
	var cap:=_caption_digest(catalog)
	var recordings:Dictionary={}
	var verified:=_verify(original,catalog,recordings)
	if not verified.get("ok",false) or not verified.has("plan") or recordings.is_empty():return false
	verified["opening_clips"]=recordings
	# The normalized plan owns forty subtitle textures. The backing images
	# have a separate bounded LRU. Hold the same textures, never pixel copies.
	catalog.set_meta(OPENING_SLOT,{"root":catalog.root,"original":original,"approved":verified,
		"art":catalog._pictures._recent.values(),"captions":cap,"stamp":Time.get_ticks_msec()})
	return true

static func preflight(plan:Dictionary,catalog)->Dictionary:
	if catalog is Object and catalog.has_meta(OPENING_SLOT):
		var buffer:Dictionary=catalog.get_meta(OPENING_SLOT)
		catalog.remove_meta(OPENING_SLOT)
		if buffer.root==catalog.root and Time.get_ticks_msec()-int(buffer.stamp)<=90000 and buffer.original==plan \
				and buffer.captions==_caption_digest(catalog):
			return buffer.approved
	return _verify(plan,catalog,{})

static func _verify(plan:Dictionary,catalog,recordings:Dictionary)->Dictionary:
	if plan.get("schema","") != "wingless-ot-opening-source-candidate/1" or plan.get("steps",[]).size()!=40 or plan.get("source_sha256")!="55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444":
		return {"ok":false,"status":"invalid_source_plan"}
	var expected:=[5632,5792,5940,6960,7120,7280,7440,7600,7760,8776,8936,9096,9256,9416,9576,9736,9896,10648,10808,10968,11128,11288,11620,11780,11940,12100,12260,12808,12968,13128,13288,14336,14496,14644,14776,14924,15068,15216,16288,16460]
	for index:int in range(40):
		if int(plan.steps[index].get("source_pc",-1))!=expected[index]:
			return {"ok":false,"status":"invalid_source_site_order"}
	var store:Variant=catalog.get("_pictures") if catalog is Object and Pictures.enabled(catalog) else null
	var queued:bool=store is Object and store.has_method("start_caption_reads") and store.start_caption_reads(catalog.root)
	var approved := Pictures.opening_plan(catalog, plan, true, true)
	if queued:store.finish_caption_reads()
	if not approved.ok:return approved
	var count:=0
	for path:String in plan.media:
		if Pictures.enabled(catalog) and path.ends_with(".png"):
			count+=1
			continue
		var physical:String=catalog.physical_path(path)
		if physical.is_empty() or FastArt.source_sha(physical)!=plan.media[path].sha256:
			return {"ok":false,"status":"source_object_unavailable","path":path}
		if path.ends_with(".png"):
			if catalog.texture({"files":{"main":path}})==null:
				return {"ok":false,"status":"source_png_unavailable","path":path}
		else:
			var stream:AudioStream=catalog.audio(path)
			recordings[path]=stream
			if stream==null or stream.get_length()<=0:
				return {"ok":false,"status":"source_audio_unavailable","path":path}
		count+=1
	return {"ok":true,"status":"source_media_verified_candidate_held","objects":count,"activation":false,"plan":approved.plan}
