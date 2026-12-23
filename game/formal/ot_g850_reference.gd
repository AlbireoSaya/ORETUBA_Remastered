extends RefCounted
const FastArt := preload("res://fast/art.gd")
## User-approved reference body audio, not native execution receipts.
## Normal manual path proof is an actual product predecessor and static
## all-path source gap certificate. No pretend native source VM receipt.
const CHANNEL:="se:7"
var pending:Dictionary={}
var owner:Dictionary={}
func reserve(host,location:Dictionary,action:Dictionary,ctx:Dictionary)->Dictionary:
	if ctx.get("reference_mode")!="reference_approximate":return {"ok":false,"status":"reference_mode_unbound"}
	var row:Dictionary=action.args.row
	if location.get("source")!="OT" or location.get("scene")!=row.scene or location.get("step")!=action.id or row.line_id==null or int(row.source_slot)!=7 or row.call_id!=action.args.call_id or int(action.origin.site.offset)!=int(row.write_pc):return {"ok":false,"status":"reference_g850_identity_invalid"}
	if not owner.is_empty() or not pending.is_empty():return {"ok":false,"status":"reference_g850_prior_body_pending"}
	pending={"row":row.duplicate(true),"epoch":location.get("epoch"),"visit_id":location.get("visit_id")}
	return {"ok":true,"status":"reference_g850_reserved"}
func start_body(host,location:Dictionary,ctx:Dictionary)->Dictionary:
	if pending.is_empty():return {"ok":true,"status":"no_reference_g850_pending"}
	var row:Dictionary=pending.row
	if ctx.get("reference_mode")!="reference_approximate" or location.get("source")!="OT" or location.get("scene")!=row.scene or location.get("step")!=row.line_id or location.get("epoch")!=pending.epoch or location.get("visit_id")!=pending.visit_id:
		pending.clear()
		return {"ok":false,"status":"reference_g850_body_path_changed"}
	# Native skip-body entry is not reconstructed; held skip conservatively
	# suppresses in reference mode. Exact G850 config denial also clears.
	if not ctx.get("sound_enabled") is bool or not ctx.get("skip_held") is bool:
		pending.clear()
		return {"ok":false,"status":"reference_g850_config_unknown"}
	if not ctx.sound_enabled or ctx.skip_held or int(ctx.get("G914",0))!=0 or int(ctx.get("G915",0))!=0 or int(ctx.get("G905",0))!=0:
		pending.clear()
		return {"ok":true,"status":"reference_g850_denied_or_skipped"}
	if not host._muted:
		if host._audio.has(CHANNEL):return {"ok":false,"status":"reference_g850_unowned_slot7"}
		var media_path:String=row.pin.path
		var physical:String=host._catalog.physical_path(media_path)
		# Product media may be mounted outside res://; hash physical bytes.
		if physical.is_empty() or not FastArt.exists(physical) or FastArt.source_sha(physical)!=row.pin.sha256:
			pending.clear()
			return {"ok":false,"status":"reference_g850_asset_unverified"}
		var player:AudioStreamPlayer=host._start_sound(CHANNEL,media_path,false,0.0,float(ctx.base_volume_db))
		if player==null:
			pending.clear()
			return {"ok":false,"status":"reference_g850_decode_failed"}
		player.set_meta("ot_reference_g850_call_id",row.call_id)
	owner=pending.duplicate(true)
	pending.clear()
	return {"ok":true,"status":"reference_g850_started"}
func finish_body(host,location:Dictionary)->Dictionary:
	if owner.is_empty():return {"ok":true,"status":"no_reference_g850_owner"}
	var row:Dictionary=owner.row
	if location.get("source")!="OT" or location.get("scene")!=row.scene or location.get("step")!=row.line_id or location.get("epoch")!=owner.epoch or location.get("visit_id")!=owner.visit_id:return {"ok":false,"status":"reference_g850_body_owner_changed"}
	if host._audio.has(CHANNEL):
		var p:AudioStreamPlayer=host._audio[CHANNEL]
		if p.get_meta("ot_reference_g850_call_id","")!=row.call_id:return {"ok":false,"status":"reference_g850_slot_owner_changed"}
		host._stop_sound(CHANNEL)
	owner.clear()
	return {"ok":true,"status":"reference_g850_completed"}
func clear(host)->void:
	if not owner.is_empty() and host._audio.has(CHANNEL):
		var p:AudioStreamPlayer=host._audio[CHANNEL]
		if p.get_meta("ot_reference_g850_call_id","")==owner.row.call_id:host._stop_sound(CHANNEL)
	pending.clear()
	owner.clear()
func snapshot()->Dictionary:
	return {"schema":"ot-reference-g850/1","owner":owner.duplicate(true),"pending":pending.duplicate(true)}
## Product bookmark restore only. No native H647/native re-entry claim.
func restore_descriptor(s:Dictionary)->void:
	owner={}
	pending={}
	if s.get("schema")!="ot-reference-g850/1" or not s.get("owner") is Dictionary:return
	var v:Dictionary=s.owner
	if not v.get("row") is Dictionary or v.row.get("line_id")==null or int(v.row.get("source_slot",-1))!=7:return
	owner=v.duplicate(true)
func restore_player(host,channel:String,player:AudioStreamPlayer,sound:Dictionary)->bool:
	if channel!=CHANNEL:return true
	if owner.is_empty() or sound.get("path")!=owner.row.pin.path:return false
	player.set_meta("ot_reference_g850_call_id",owner.row.call_id)
	return true
func rebind_restored_body(host,location:Dictionary,enabled:bool)->void:
	if owner.is_empty():return
	var row:Dictionary=owner.row
	if not enabled or location.get("source")!="OT" or location.get("scene")!=row.scene or location.get("step")!=row.line_id:
		clear(host)
		return
	owner.epoch=location.get("epoch")
	owner.visit_id=location.get("visit_id")
