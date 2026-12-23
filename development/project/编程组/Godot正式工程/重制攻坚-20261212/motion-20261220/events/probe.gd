extends Node
## Isolated consumer probe. No player, filesystem profile, extra game stages or alternate art.
const Bridge := preload("res://motion/bridge.gd")
const Hooks := preload("res://motion/events/hooks.gd")
const Events := preload("res://motion/events.gd")
const Media := preload("res://motion/asset_io.gd")
const Catalog := preload("res://formal/gallery_catalog.gd")
const Rating := preload("res://formal/age_rating.gd")
const Store := preload("res://formal/unified_picture_store.gd")
const VIEW := "res://event_viewer.gd"
const OTV := "res://event_otv.gd"
const ALLOWED := [53467,61135,700399,84597,717536]
var _row := {}
var game := "idle"
var catalog := Catalog.new()
var age := Rating.new()
var store := Store.new()
var effects := Events.new()
var failures := []
var proof := []
var checks := 0
var _front := false

func _ready() -> void:
	call_deferred("_run")

func _story_live() -> bool:
	return game=="story" and not _row.is_empty()

func _request(key: String) -> Variant:
	return effects if key=="events" and game in ["story","gallery"] else null

func _check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		print("EVENT FAIL ",label)
		failures.append(label)
	return ok

func _frames(n: int = 3) -> void:
	for i in n:
		await RenderingServer.frame_post_draw

func _check_front() -> bool:
	return _front

func _visit(_chapter: String) -> bool:
	return false

func _no_favorite(_key: String) -> bool:
	return false

func _story(id: int,pick: Dictionary) -> void:
	var req: Dictionary = pick.request
	var ref := {"source":req.source,"scene":req.scene,"step":0,"epoch":"fixture","visit_id":"1"}
	if not _check(ALLOWED.has(id) and id==req.use_id and age.protected_interval(ref).is_empty(),"age"):
		return
	var native := store.selection(req,{"original_site_admitted":true})
	if not _check(native.get("status")=="admitted_rendition" and native.gate_policy.kind=="exact_original_dispatch","admitted "+str(id)):
		return
	var tex := store.texture_for(native)
	if not _check(tex!=null and tex.get_meta(Hooks.VERIFIED,"")=="sha256:"+pick.sha,"verified"):
		return
	game="story"
	_row=ref
	var asset := {"asset_key":req.asset_key,"image_selection_request":req}
	var args := {}
	var target: Variant
	if req.source=="NP":
		asset=req
	if req.source=="OTV":
		target=Sprite2D.new()
		target.position=Vector2(640,480)
		target.scale=Vector2.ONE*minf(1280./tex.get_width(),960./tex.get_height())
		args.event_front=_check_front
		_front=false
	else:
		target=TextureRect.new()
		target.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
		target.stretch_mode=TextureRect.STRETCH_SCALE
		target.size=tex.get_size()*minf(1280./tex.get_width(),960./tex.get_height())
	add_child(target)
	target.texture=tex
	Hooks.display(self,target,asset,args)
	if req.source=="OTV":
		await _frames()
		_check(effects.active_count()==0,"spare is still")
		_front=true
	await _frames(5)
	var layer: Variant=target.get_node_or_null(Hooks.LAYER)
	if _check(layer!=null and effects.active_count()==1,"mounted "+str(id)):
		_check(layer._mesh.texture==tex and layer._detail.closed_brush.is_empty(),"unchanged source")
		var start: float=effects._live[target.get_instance_id()].time
		await _frames(5)
		_check(effects._live[target.get_instance_id()].time>start,"clock")
		proof.append({"id":pick.id,"size":pick.size,"rect":layer.details().rect,"eyes":layer.details().eyes})
		if req.source=="OTV":
			_check(layer.position==target.get_rect().position,"centered sprite")
			var copy:=Hooks.still(target)
			_check(not copy.has_meta(Hooks.TAG) and not copy.has_node(Hooks.LAYER),"retired copy")
			copy.free()
			_check(target.get_node_or_null(Hooks.LAYER)==layer,"live preserved")
		else:
			_check((layer.scale*tex.get_size()).is_equal_approx(target.size),"rectangle")
		target.modulate.a=0.5
		await _frames()
		_check(effects.active_count()==0,"fade")
		target.modulate.a=1.0
		await _frames()
		_check(effects.active_count()==1,"settled")
	if id==53467:
		effects.set_paused(true)
		_check(not target.has_node(Hooks.LAYER) and target.texture==tex,"paused")
		effects.set_paused(false)
		effects.rebind()
		await _frames()
		_check(effects.active_count()==1,"fresh binding")
		_row.scene="unrelated"
		await _frames()
		_check(not target.has_node(Hooks.LAYER),"different scene")
		_row.scene=req.scene
		var changed: Dictionary=req.duplicate(true)
		changed.site=changed.site+1
		Hooks.display(self,target,{"image_selection_request":changed})
		await _frames()
		_check(effects.active_count()==0,"different site")
		Hooks.display(self,target,asset,args)
		await _frames()
		target.texture=null
		await _frames()
		_check(effects.active_count()==0 and not target.has_node(Hooks.LAYER),"missing original")
	Hooks.display(self,target)
	target.queue_free()
	effects.reset("next")
	await _frames()

func _gallery(viewer_code: Script) -> void:
	game="gallery"
	_row={}
	var current: Dictionary={}
	for row: Dictionary in catalog.rows():
		if row.get("label")=="AI_07" and row.id in effects._links.gallery and effects._links.gallery[row.id].id=="cg:ai_07":
			current=row
			break
	if not _check(not current.is_empty() and age.allows_gallery_entry(current.id,"picture"),"AI_07 gate"):
		return
	_check(not catalog.entitled(current,{},"personal",_visit),"empty fixture locked")
	var fixture := {"ot_flags":{"249":1}}
	if not _check(catalog.available(current,fixture,"personal",_visit),"one approved picture"):
		return
	var screen: Variant=viewer_code.new()
	add_child(screen)
	screen.start([{"id":"fixture","title":"AI_07","variants":[current]}],0,0,catalog.texture_for,_no_favorite)
	await _frames(5)
	var sheet: Variant=screen._picture
	var layer: Variant=sheet.get_node_or_null(Hooks.LAYER)
	if _check(layer!=null and effects.active_count()==1 and not screen._warning.visible,"viewer authorized"):
		screen._zoom_step(1,Vector2(36,15))
		await _frames()
		_check((layer.scale*sheet.texture.get_size()).is_equal_approx(sheet.size),"viewer zoom")
		_check(layer._mesh.texture==sheet.texture,"same gallery texture")
		screen._show(0,0)
		await _frames()
		_check(effects.active_count()==1 and sheet.get_node_or_null(Hooks.LAYER)!=layer,"viewer reload")
	_check(fixture=={"ot_flags":{"249":1}},"unchanged flags")
	effects.reset("close")
	screen.queue_free()
	await _frames()

func _run() -> void:
	set_meta(Bridge.OWNER,self)
	var root:=OS.get_environment("EVENT_ROOT")
	if not _check(root.begins_with("X:") and age.configure(root) and catalog.configure(root),"root"):
		_finish()
		return
	store.configure(root)
	add_child(effects)
	effects.setup(self)
	effects.configure({"mode":"standard","events":true,"ambient_hz":24})
	Media.configure("standard")
	var viewer := load(VIEW) as Script
	var otv := load(OTV) as Script
	if not _check(viewer!=null and viewer.can_instantiate() and otv!=null and otv.can_instantiate(),"consumer scripts"):
		_finish()
		return
	if not _check(effects._available(),"links"):
		_finish()
		return
	var links: Dictionary=effects._links
	var checked_story:=0
	for key: String in links.story:
		var entry: Dictionary=links.story[key]
		var request: Dictionary=entry.request
		var bad: Dictionary=request.duplicate(true)
		bad.scene="?"
		var valid: Dictionary=request.duplicate(true)
		valid.use_id=int(key)
		if Events._same(valid,request) and not Events._same(bad,request):
			checked_story+=1
	_check(checked_story==439 and links.gallery.size()==74,"all links")
	for id: int in ALLOWED:
		await _story(id,links.story[str(id)])
	game="gallery"
	if _check(effects._available(),"gallery links"):
		await _gallery(viewer)
	_finish()

func _finish() -> void:
	game="idle"
	if is_instance_valid(effects) and effects.is_inside_tree():
		effects.reset("end")
	remove_meta(Bridge.OWNER)
	var result := {"ok":failures.is_empty() and proof.size()==5,"checks":checks,"failures":failures,"rows":proof}
	var output:=OS.get_environment("EVENT_OUTPUT")
	var file:=FileAccess.open(output.path_join("proof.json"),FileAccess.WRITE)
	if file!=null:
		file.store_string(JSON.stringify(result)+"\n")
		file.close()
	print("EVENT-PROBE ",JSON.stringify(result))
	get_tree().quit(0 if result.ok else 1)
