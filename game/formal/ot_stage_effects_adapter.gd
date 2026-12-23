extends RefCounted
const FastArt := preload("res://fast/art.gd")
## Bounded integration of the exact source-raster operations with actual Stage front/spare.
## This explicitly does not dispatch unverified H214/H251 sampling recipes as visual actions.
const Model = preload("res://formal/ot_background_effects.gd")
const META := "ot_bg_effects"
const STATE_SCHEMA := "wingless-ot-stage-effects-adapter/1"
var _stage: Control
var _state=Model.new()
var _cross_pending:=false
var _remainder_ms:=0.0

func _init(stage: Control) -> void:
	_stage=stage

static func receipt(ok: bool,status: String,extra: Dictionary={}) -> Dictionary:
	return {"ok":ok,"status":status}.merged(extra,true)

func _chapter():
	return _stage._chapter01

func _settled() -> bool:
	if _cross_pending:return false
	var c=_chapter()
	if c!=null and not c._transition.is_empty():return false
	if not _stage._remaining_motion("transition").is_empty():return false
	return true

func _entry(group: int) -> Dictionary:
	if group==0:return _stage._background_data
	if group==1 and _chapter()!=null:return _chapter()._pending.get("background",{})
	return {}

func _source_texture_checked(asset: Dictionary, catalog) -> Dictionary:
	if asset.get("operation","file")!="file" or asset.has("solid_color"):
		return receipt(false,"effects_native_file_asset_required")
	var geometry:Dictionary=asset.get("geometry",{})
	var native:Variant=geometry.get("native_size")
	var raster:Variant=geometry.get("raster_size")
	var origin:Variant=geometry.get("native_origin")
	if not native is Array or not raster is Array or native.size()!=2 or raster.size()!=2 or not origin is Array or origin.size()!=2:
		return receipt(false,"effects_native_geometry_required")
	var w:=int(native[0]);var h:=int(native[1])
	if w<=0 or h<=0 or int(raster[0])!=w or int(raster[1])!=h or int(origin[0])!=0 or int(origin[1])!=0:
		return receipt(false,"effects_raster_geometry_not_native_zero_origin")
	var files:Dictionary=asset.get("files",{})
	if not files.has("main"):return receipt(false,"effects_native_main_missing")
	var resource:String=files.main
	var leaf:=resource.get_file().get_basename().to_lower()
	if leaf.length()!=64:return receipt(false,"effects_hash_named_original_required")
	var path:String=catalog.physical_path(resource)
	if path.is_empty() or not FastArt.exists(path):return receipt(false,"effects_original_file_unavailable")
	if FastArt.source_sha(path)!=leaf:return receipt(false,"effects_original_file_hash_mismatch")
	var tex:Texture2D=catalog.texture(asset)
	if tex==null or int(tex.get_width())!=w or int(tex.get_height())!=h:
		return receipt(false,"effects_original_raster_dimensions_mismatch")
	return receipt(true,"effects_original_file_bound",{"texture":tex,"sha256":leaf})

## Pure render hook for Stage._set_background, previous/restore and Chapter01 former snapshot.
## Caller uses the untouched descriptor to rebuild exact derived raster; no Image in saved state.
func render_bound_texture(asset: Dictionary,args: Dictionary,catalog,base: Texture2D) -> Dictionary:
	if not args.has(META):return receipt(base!=null,"original_texture",{"texture":base})
	var fx:Variant=args[META]
	if not fx is Dictionary:return receipt(false,"effects_metadata_invalid")
	var verified:=_source_texture_checked(asset,catalog)
	if not verified.ok:return verified
	if str(fx.get("source_sha256",""))!=verified.sha256:
		return receipt(false,"effects_snapshot_source_pin_mismatch")
	var original:Image=verified.texture.get_image()
	var output:Image=original
	if fx.has("processing_word"):
		var proc:=Model.process_newly_bound_raster(output,int(fx.processing_word),true)
		if not proc.ok:return receipt(false,proc.status)
		output=proc.image
	if fx.has("pan_origin"):
		var word:Variant=fx.pan_origin
		if not word is Array or word.size()!=2:return receipt(false,"effects_pan_metadata_invalid")
		var crop:=Model.crop_pan(output,Vector2i(int(word[0]),int(word[1])))
		if not crop.ok:return receipt(false,crop.status)
		output=crop.image
	return receipt(true,"derived_source_raster",{"texture":ImageTexture.create_from_image(output)})

func _write_group(group: int,entry: Dictionary,catalog) -> Dictionary:
	if group==0:
		if not _stage._set_background(entry.asset,entry.args,catalog):
			return receipt(false,"effects_stage_install_failed")
	else:
		var c=_chapter()
		if c==null or c._pending.is_empty():return receipt(false,"effects_spare_not_established")
		c._pending["background"]=entry
	return receipt(true,"effects_group_applied",{"group":group})

## Called only after the real Session/Presentation's source capability and guard admission.
## Adapter additionally checks required frame scope, source native bitmap and prior effects.
func apply_exact(args: Dictionary,catalog) -> Dictionary:
	var op:String=args.get("op","")
	if op not in ["background_process_word","background_pan_absolute","background_base_color"]:
		return receipt(false,"effects_native_sampling_or_operation_unbound")
	if not _settled():return receipt(false,"effects_overlap_transition_unproved")
	var group:=int(args.get("group",-1))
	if group not in [0,1]:return receipt(false,"effects_group_invalid")
	var old:=_entry(group)
	if old.is_empty():return receipt(false,"effects_page_not_prepared")
	var entry:Dictionary=old.duplicate(true)
	var ba:Dictionary=entry.get("args",{})
	# A legacy shader task not tracked by the companion may not be blindly discarded/modified.
	# Source H208 cancellation and source raster write need one owning state machine.
	if ba.has("source_noise") or ba.has("source_haze"):
		return receipt(false,"effects_legacy_dynamic_owner_unproved")
	if op=="background_base_color":
		var color:=int(args.get("packed_color",-1))
		if color<0 or color>0xffffff:return receipt(false,"effects_base_color_invalid")
		# H414 changes base color, opaque bound raster unaffected. Caller must prove blank.
		if entry.asset.has("solid_color"):
			if not bool(args.get("blank_context_proven",false)):
				return receipt(false,"effects_blank_context_unproved")
			entry.asset.solid_color=color
		elif not bool(args.get("opaque_bitmap_proven",false)):
			return receipt(false,"effects_bitmap_opacity_unproved")
		var r:=_write_group(group,entry,catalog)
		if r.ok:_state.set_base_color(group,color,false)
		return r
	var checked:=_source_texture_checked(entry.asset,catalog)
	if not checked.ok:return checked
	var fx:Dictionary=ba.get(META,{}).duplicate(true)
	if fx.is_empty():
		fx={"source_sha256":checked.sha256,"original_rect":ba.get("rect",[]).duplicate(true)}
	if str(fx.get("source_sha256",""))!=checked.sha256:return receipt(false,"effects_descriptor_changed")
	match op:
		"background_process_word":
			if not bool(args.get("fresh_bind_G761_reset",false)) or fx.has("processing_word"):
				return receipt(false,"effects_previous_G761_unproved")
			var word:=int(args.get("processing_word",-1))
			var p:=Model.decode_processing_word(word)
			if not p.ok or not p.bounded_raster_supported:return receipt(false,"effects_processing_kernel_unbound",{"recipe":p})
			fx.processing_word=word
		"background_pan_absolute":
			var v:Variant=args.get("origin")
			if not v is Array or v.size()!=2:return receipt(false,"effects_pan_origin_unbound")
			fx.pan_origin=[int(v[0]),int(v[1])]
			ba.canvas=[800,600]
			ba.rect=[0,0,800,600]
	ba[META]=fx
	entry.args=ba
	var trial:=render_bound_texture(entry.asset,entry.args,catalog,checked.texture)
	if not trial.ok:return trial
	var r:=_write_group(group,entry,catalog)
	if r.ok:
		if op=="background_pan_absolute":
			_state.set_pan(group,Vector2i(int(fx.pan_origin[0]),int(fx.pan_origin[1])),false)
		else:
			_state.stop_background_slot(group,false)
	return r

## Candidate state probes deliberately never modify a Stage texture/material/position.
## Actual dynamic sampling remains absent; no exact visual action dispatch calls these methods.
func candidate_background_task(slot: int,physical_group: int,kind: String,recipe: Dictionary,duration_ms: int=-1,keep_final: bool=false,policy: String="restore_source") -> Dictionary:
	if not _settled() or physical_group not in [0,1] or _entry(physical_group).is_empty():
		return receipt(false,"effects_candidate_context_unbound")
	var context:String=_state.snapshot().physical_contexts[physical_group]
	var r:Dictionary=_state.register_background(slot,context,kind,recipe,duration_ms,keep_final,policy)
	if r.ok:r["visual_status"]="inactive_candidate_no_native_samples"
	return r

func candidate_independent_camera(recipe: Dictionary,duration_ms: int,g781_after: int) -> Dictionary:
	var r:Dictionary=_state.register_independent_camera(recipe,duration_ms,g781_after)
	if r.ok:r["visual_status"]="inactive_candidate_no_native_samples"
	return r

func candidate_wait_camera(input: Dictionary={},restoring: bool=false) -> Dictionary:
	return _state.wait_camera(input,restoring)

func candidate_wait_background_slot(slot: int,input: Dictionary={},restoring: bool=false) -> Dictionary:
	return _state.wait_background_slot(slot,input,restoring)

func candidate_cancel_camera(restoring: bool=false) -> Dictionary:
	return _state.cancel_camera(restoring)

func candidate_stop_background_slot(slot: int,restoring: bool=false) -> Dictionary:
	return _state.stop_background_slot(slot,restoring)

## Phase2 Chapter01 commit hook, not a change to transition scheduling, waits or kernel.
func note_cross_registered(duration_ms: int) -> void:
	assert(not _cross_pending,"effect slot exchange needs prior physical completion")
	_state.exchange_logical_slots()
	_cross_pending=true
	if duration_ms<=0:note_cross_completed()

func note_cross_completed() -> void:
	if not _cross_pending:return
	_state.exchange_physical_contexts()
	_cross_pending=false

func tick(delta_seconds: float) -> void:
	if delta_seconds<0:return
	var msec:=delta_seconds*1000.0+_remainder_ms
	var ms:=floori(msec)
	_remainder_ms=msec-float(ms)
	_state.manager_update(ms)

func snapshot() -> Dictionary:
	return {"schema":STATE_SCHEMA,"cross_pending":_cross_pending,"remainder_ms":_remainder_ms,"model":_state.snapshot()}

func restore(value: Dictionary) -> Dictionary:
	if value.get("schema")!=STATE_SCHEMA or not value.get("model") is Dictionary:
		return receipt(false,"effects_adapter_snapshot_invalid")
	var r:Dictionary=_state.restore(value.model)
	if not r.ok:return r
	_cross_pending=bool(value.get("cross_pending",false))
	_remainder_ms=clampf(float(value.get("remainder_ms",0)),0.0,0.999999)
	return receipt(true,"effects_adapter_snapshot_restored")

func reset() -> void:
	_state=Model.new();_cross_pending=false;_remainder_ms=0.0
