extends RefCounted
## Original background and quake jobs remain attached to the physical page
## captured at dispatch. Logical front/spare indices can swap during a job.
const Family = preload("res://formal/otr_aya_camera_family.gd")
const CANVAS := Vector2(800.0,600.0)
var backgrounds: Dictionary = {}
var local_quakes: Dictionary = {}
var screen_quake: Dictionary = {}
var shift := Vector2.ZERO
var host

func _init(stage) -> void:
	host=stage

func _failure(status: String) -> Dictionary:
	return {"ok":false,"status":status}

func _done(status: String, data: Dictionary = {}) -> Dictionary:
	return {"ok":true,"status":status}.merged(data,true)

func owns_jobs() -> bool:
	return not backgrounds.is_empty() or not local_quakes.is_empty() or not screen_quake.is_empty()

func _native_size(asset: Dictionary) -> Vector2i:
	var sz: Array = asset.get("geometry",{}).get("native_size",[])
	return Vector2i(int(sz[0]),int(sz[1])) if sz.size()==2 else Vector2i.ZERO

func _page_background(model, page: int) -> Dictionary:
	var view: Dictionary = model.pages[page]
	return view.get("background",{}) if view.get("background_verified",false) else {}

func _move_hosts(wanted: Vector2, renderer) -> void:
	if host==null or host._background==null or host._layers==null:
		return
	var difference := wanted-shift
	host._background.position+=difference
	host._layers.position+=difference
	shift=wanted
	renderer.aya_camera_shift=wanted
	renderer.layout()

func _update_quakes(now: int, renderer) -> void:
	var sum := Vector2.ZERO
	if not screen_quake.is_empty():
		var sample := Family.quake_sample(screen_quake.recipe,now-int(screen_quake.started),int(screen_quake.pc))
		if sample.get("done",false):
			screen_quake={}
		else:
			sum+=Vector2(sample.get("offset",Vector2i.ZERO))
	for p: Variant in local_quakes.keys():
		var q: Dictionary=local_quakes[p]
		var sample:=Family.quake_sample(q.recipe,now-int(q.started),int(q.pc))
		if sample.get("done",false):
			local_quakes.erase(p)
		else:
			sum+=Vector2(sample.get("offset",Vector2i.ZERO))
	_move_hosts(preload("res://system/visual_options.gd").offset(sum*minf(host.size.x/CANVAS.x,host.size.y/CANVAS.y)),renderer)

func _update_background(page: int, now: int, dispatcher, ctx: Dictionary, force := false) -> Dictionary:
	var job: Dictionary = backgrounds.get(page,{})
	if job.is_empty():
		return _done("otr_camera_background_idle")
	var model=dispatcher.model
	var bg:=_page_background(model,page)
	if bg.is_empty() or bg.asset!=job.asset:
		backgrounds.erase(page)
		return _done("otr_camera_prepared_picture_replaced")
	var elapsed: int = int(job.recipe.duration_ms) if force else maxi(0,now-int(job.started))
	var sample:=Family.view(job.recipe,job.size,job.initial,elapsed)
	if sample.is_empty():
		return _failure("otr_camera_background_sample_invalid")
	if bg.args!=sample.args:
		bg.args=sample.args
		var render=dispatcher.render
		if not render.active.is_empty():
			if not render.apply_aya_camera_page(page,sample.args):
				return _failure("otr_camera_active_page_identity_lost")
		elif page==model.visible_front:
			var result: Dictionary=dispatcher._commit_visible(ctx)
			if not result.get("ok",false):
				return result
	if sample.done:
		backgrounds.erase(page)
	return _done("otr_camera_background_complete" if sample.done else "otr_camera_background_running",
		{"physical_page":page,"crop":str(sample.crop),"duration_ms":job.recipe.duration_ms})

func advance(now: int, dispatcher, ctx: Dictionary) -> Dictionary:
	# Keep capture/install rectangles free of a transient shake offset.
	_move_hosts(Vector2.ZERO,dispatcher.render)
	for p: Variant in backgrounds.keys():
		var result:=_update_background(int(p),now,dispatcher,ctx)
		if not result.get("ok",false):return result
	return _done("otr_camera_state_advanced")

func repaint(now: int, dispatcher) -> void:
	_update_quakes(now,dispatcher.render)

func retire(renderer) -> void:
	_move_hosts(Vector2.ZERO,renderer)
	backgrounds={}
	local_quakes={}
	screen_quake={}

func run(row: Dictionary, ctx: Dictionary, dispatcher) -> Dictionary:
	var site: Dictionary = row.origin_site.merged({"source":"OTR","scene":row.scene,"card":row.get("aya_camera_card")})
	var recipe := Family.decode(site.native,row.source_operand_values,site)
	if not recipe.get("supported",false):
		return _failure(str(recipe.get("reason","otr_camera_recipe_unbound")))
	var model=dispatcher.model
	var now := int(ctx.get("source_now_ms",-1))
	var settings: Dictionary=ctx.get("source_settings",{})
	if now<0 or not settings.get("source_skip_latched") is bool or not settings.get("effects_enabled") is bool:
		return _failure("otr_camera_clock_or_settings_unbound")
	var fast: bool = settings.source_skip_latched or not settings.effects_enabled
	var page: int = model.physical(recipe.bank)
	match recipe.kind:
		"screen_quake":
			local_quakes.clear()
			screen_quake={} if fast else {"recipe":recipe,"started":now,"pc":site.start}
			return _done("otr_camera_screen_quake_registered",{"duration_ms":recipe.duration_ms,"approximate_samples":true})
		"local_quake":
			if page<0:return _failure("otr_camera_local_quake_page_unbound")
			if recipe.lifecycle=="stop":local_quakes.erase(page)
			elif not fast:local_quakes[page]={"recipe":recipe,"started":now,"pc":site.start}
			return _done("otr_camera_local_quake_"+str(recipe.lifecycle),{"physical_page":page,
				"duration_ms":recipe.duration_ms,"approximate_samples":true})
		"background":
			if page<0:return _failure("otr_camera_wait_page_unbound")
			var wait:=_update_background(page,now,dispatcher,ctx,fast)
			if wait.get("status")=="otr_camera_background_running":
				wait.status="source_task_busy"
			return wait
	var previous:=_page_background(model,page) if page>=0 else {}
	if previous.is_empty():
		return _failure("otr_camera_background_page_unverified")
	var size:=_native_size(previous.asset)
	if size==Vector2i.ZERO:
		return _failure("otr_camera_original_raster_unverified")
	if recipe.lifecycle=="stage":
		var view:=Family.view(recipe,size)
		if view.is_empty():
			return _failure("otr_camera_immediate_crop_unverified")
		return model.prepare_background(ctx,recipe.bank,previous.asset,view.args)
	if backgrounds.has(page):
		var end:=_update_background(page,now,dispatcher,ctx,true)
		if not end.get("ok",false):return end
	var rect: Array=previous.get("args",{}).get("rect",[])
	if rect.size()!=4:
		return _failure("otr_camera_previous_crop_unverified")
	var scale:=Vector2(float(rect[2])/size.x,float(rect[3])/size.y)
	if scale.x<=0 or scale.y<=0:
		return _failure("otr_camera_previous_crop_scale_unverified")
	var position:=Vector2i(Vector2(-float(rect[0]),-float(rect[1]))/scale)
	backgrounds[page]={"recipe":recipe,"asset":previous.asset,"size":size,"initial":position,"started":now}
	var first:=_update_background(page,now,dispatcher,ctx,fast)
	return _done("otr_camera_background_registered",{"physical_page":page,"duration_ms":recipe.duration_ms,
		"approx":recipe.approx}) if first.get("ok",false) else first

func wait_screen(now: int, fast: bool) -> Dictionary:
	if screen_quake.is_empty():
		return _done("otr_camera_screen_quake_idle")
	if fast or now-int(screen_quake.started)>=int(screen_quake.recipe.duration_ms):
		screen_quake={}
		return _done("otr_camera_screen_quake_complete")
	return _done("otr_renderer_running",{"kind":"camera_screen_quake","original_duration_ms":screen_quake.recipe.duration_ms})
