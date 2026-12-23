extends RefCounted
const FastArt := preload("res://fast/art.gd")
## Exact source cue timeline; compositing/tween sampling is a preview, not native pixels.
const SOURCE_SHA := "5a509d0e1cc1bd79e397d48f939a12f9540e754a5a87c74dac909b25d05c9f82"
const PROGRAM_SHA := "66c59d02338888f8e64d3a749c10a2c80e50bef6bddc9975040b3c714983bfe3"
var movie
var phase := ""
var seen := false
var input_name := ""
var cancel_phase := ""
var snapshot_preserved := false
var cross_alpha := 0.0
var card_receipts: Array = []
var black: Texture2D
var beige: Texture2D

func _init(owner) -> void:
	movie=owner

func ready_input(name:String)->bool:
	if not movie.active() or not movie._started:return false
	if phase=="tail":return name=="escape" or name=="player_skip"
	if phase not in ["cross","hold"] or not input_name.is_empty():return false
	return name in ["escape","player_skip"] or (phase=="hold" and seen and name in ["confirm","cancel","left","right"])

func accept_input(name:String)->bool:
	if not ready_input(name):return false
	if phase=="tail":return true
	input_name=name
	cancel_phase=phase
	movie._sequence_skip=name
	if phase=="cross":
		if movie._motion!=null:movie._motion.kill()
		cross_alpha=movie._background.modulate.a
		snapshot_preserved=movie._background.texture!=null and (movie._previous.texture!=null or cross_alpha>=1.0)
	return true

func _asset_valid(row:Dictionary,catalog)->bool:
	var path:String=row.get("path","")
	if not path.begins_with("res://media/"):return false
	var local:String=catalog.physical_path(path)
	if local.is_empty() or not FastArt.exists(local):return false
	var packed:=FastArt.info(local)
	if not packed.is_empty():
		return int(packed[0])==int(row.get("bytes",-1)) and FastArt.source_sha(local)==row.get("sha256")
	var f:=FileAccess.open(local,FileAccess.READ)
	return f!=null and f.get_length()==int(row.get("bytes",-1)) and FastArt.source_sha(local)==row.get("sha256")

func _shared_last_card(card: Dictionary, catalog, location: Dictionary) -> Texture2D:
	var asset: Dictionary = card.get("asset", {})
	var source: Dictionary = asset.get("source_original_ref", {})
	var key := "OTR:pic.lpk:sr0_16.elg"
	var original_site := "s03c_19a.tob@24735:vm+64"
	var native_size: Variant = asset.get("geometry", {}).get("native_size")
	if (card.get("index") != 16 or card.get("load_pc") != 6292
			or asset.get("selected_original_use_id") != 703957 or asset.get("asset_key") != key
			or not native_size is Array or native_size.size() != 2 or native_size[0] != 800 or native_size[1] != 600
			or source.get("source") != "OTR" or source.get("scene") != location.get("scene")
			or source.get("site") != original_site or source.get("role") != "reel-image"
			or source.get("via", {}).get("site") != "sr_05.sob@6276"):
		return null
	var request := {"source": "OTR", "scene": location["scene"], "site": original_site,
		"use_id": 703957, "asset_key": key, "role": "reel-image"}
	var selected: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
	var texture: Texture2D = catalog.picture_selection_texture(selected)
	if texture == null:
		return null
	var raster := texture.get_size()
	return texture if raster.x >= 800 and raster.y >= 600 and raster.x * 600 == raster.y * 800 else null


func _solid(color:Color)->Texture2D:
	var img:=Image.create(800,600,false,Image.FORMAT_RGBA8)
	img.fill(color)
	return ImageTexture.create_from_image(img)

func _live(operation:int)->bool:
	return movie.active() and movie._operation==operation

func _cross(texture:Texture2D,ms:int,catalog,operation:int)->bool:
	phase="cross"
	movie._set_background(texture,{"background_size":[800,600],"transition_ms":ms},catalog)
	movie._layout()
	await movie._wait_cue(float(ms)/1000.0,operation)
	if not _live(operation) or not input_name.is_empty():return false
	if movie._motion!=null:movie._motion.kill()
	movie._background.modulate.a=1.0
	movie._previous.texture=null
	return true

func _hold(ms:int,operation:int)->bool:
	phase="hold"
	await movie.get_tree().process_frame
	while _live(operation) and input_name.is_empty() and movie._sequence_elapsed*1000.0<float(ms):
		await movie.get_tree().process_frame
	return _live(operation) and input_name.is_empty()

func _fade_audio(ms:int)->void:
	if movie._audio_fader!=null:movie._audio_fader.kill()
	if movie._bgm.playing:
		movie._audio_fader=movie._new_tween()
		movie._audio_fader.tween_property(movie._bgm,"volume_db",-80.0,float(ms)/1000.0)

func _fail(reason:String)->Dictionary:
	return {"ok":false,"status":reason,"did_start":false,"released":true}

func play(program:Dictionary,args:Dictionary,catalog,location:Dictionary)->Dictionary:
	if movie.active():return _fail("movie_busy")
	if program.get("source_additive_pin")!=PROGRAM_SHA or program.get("schema")!="wingless-otr-sr05-native-credits/1" or program.get("source_sha256")!=SOURCE_SHA or program.get("source")!="OTR" or program.get("scene")!="sr_05.sob" or program.get("return_pc")!=7572:return _fail("otr_sr05_program_unbound")
	if args.get("source")!="OTR" or args.get("scene")!="sr_05.sob" or args.get("film_id")!="otr.credits.sr_05" or not args.get("seen") is bool or location.get("source")!="OTR" or location.get("scene")!="s03c_19a.tob":return _fail("otr_sr05_parent_unbound")
	var call:Variant=args.get("call")
	var resume:Variant=args.get("resume")
	if call!=24735 or resume!=24928:return _fail("otr_sr05_source_sites_unbound")
	for key:String in ["operation_id","epoch","visit_id"]:
		if not args.get(key) is String or args[key].is_empty():return _fail("otr_sr05_operation_unbound")
	var cards:Array=program.get("cards",[])
	if cards.size()!=17:return _fail("otr_sr05_card_count")
	var textures:Array[Texture2D]=[]
	for card:Dictionary in cards:
		var asset:Dictionary=card.get("asset",{})
		var tex: Texture2D
		if card.get("index") == 16 and catalog.picture_library_status() != "absent":
			tex = _shared_last_card(card, catalog, location)
			if tex == null:
				return _fail("otr_sr05_last_card_original_rendition_unavailable")
		else:
			if not _asset_valid(asset,catalog):return _fail("otr_sr05_card_bytes_unavailable")
			tex = catalog.texture({"files":{"main":asset.path}})
			if tex==null or tex.get_size()!=Vector2(800,600):return _fail("otr_sr05_card_decode_failed")
		textures.append(tex)
	var bgm:Dictionary=program.get("bgm",{})
	if not _asset_valid(bgm,catalog):return _fail("otr_sr05_bgm_bytes_unavailable")
	var stream:AudioStream=catalog.audio(bgm.path)
	if stream==null or absf(stream.get_length()-129.111134)>0.1:return _fail("otr_sr05_bgm_decode_failed")
	seen=args.seen
	black=_solid(Color.BLACK)
	beige=_solid(Color(1.0,254.0/255.0,249.0/255.0))
	movie._begin(args.duplicate(true),true)
	var operation:int=movie._operation
	movie._canvas=Vector2(800,600)
	movie._set_background(black,{"background_size":[800,600]},catalog)
	movie._layout()
	movie._bgm.stream=stream
	movie._bgm.volume_db=0.0
	movie._bgm.play()
	movie._bgm_elapsed=0.0
	movie._sequence_elapsed=0.0
	movie._started=true
	for i:int in range(cards.size()):
		var card:Dictionary=cards[i]
		if not await _cross(textures[i],int(card.cross_ms),catalog,operation):break
		if not await _hold(int(card.absolute_threshold_ms),operation):break
		if not await _cross(black if i==16 else beige,int(card.seam_ms),catalog,operation):break
		card_receipts.append({"index":i,"load_pc":int(card.load_pc),"cross_pc":int(card.cross_pc),"hold_pc":int(card.hold_pc),"seam_pc":int(card.seam_pc),"threshold_ms":int(card.absolute_threshold_ms),"observed_source_ms":movie._sequence_elapsed*1000.0})
	if not _live(operation):return _fail("superseded")
	phase="tail"
	movie._audio_tail=true
	var cancelled:=not input_name.is_empty()
	if cancelled:
		# Freeze both drawn textures and the current alpha; overlay black without
		# destroying or re-sampling their mixed source page.
		movie._overlay.texture=black
		movie._overlay_rect=Rect2(0,0,800,600)
		movie._overlay.modulate.a=0.0
		movie._layout()
		movie._image_motion=movie._new_tween()
		movie._image_motion.tween_property(movie._overlay,"modulate:a",1.0,1.2)
		_fade_audio(1100)
		await movie._wait_cue(1.2,operation,true)
		if not _live(operation):return _fail("superseded")
		movie._overlay.modulate.a=1.0
	else:
		if card_receipts.size()!=17:
			movie.cancel()
			return _fail("otr_sr05_incomplete_natural")
		while _live(operation) and movie._bgm.playing and movie._sequence_elapsed<stream.get_length()+1.0:
			await movie.get_tree().process_frame
		if not _live(operation):return _fail("superseded")
		if movie._bgm.playing:
			_fade_audio(1100)
			await movie._wait_cue(1.2,operation,true)
			if not _live(operation):return _fail("superseded")
	var clock:float=movie._sequence_elapsed*1000.0
	movie._finish("cancelled" if cancelled else "ended",input_name)
	var receipt:Dictionary=movie._last_receipt.duplicate(true)
	receipt.merge({"otr_sr05_receipt_schema":"otr-sr05-source-receipt/1","source_sha256":SOURCE_SHA,"source_program_sha256":PROGRAM_SHA,"source_ret_pc":7572,"source_parent_resume":24928,"source_tail_completed":true,"source_natural_mark_pc":null if cancelled else 7024,"natural_mark_written":not cancelled,"source_card_receipts":card_receipts,"source_cancel_input":input_name,"cancel_phase":cancel_phase,"snapshot_preserved":snapshot_preserved,"cross_alpha":cross_alpha,"source_clock_ms":clock,"visual_sampling":"approximate_realtime"},true)
	if input_name in ["left","right"]:
		receipt["cancel_input"]="repeat"
		receipt["new_repeat_input"]=true
	phase=""
	return receipt
