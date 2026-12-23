extends RefCounted
# 只读消费同帧实机画面。只保存外部探针新批次内的无缩放 RGB，不动输入图及运行状态。
var _file: FileAccess
var _init_done := false
var _failure := ""
var _count := 0
var _source: Rect2
var _eyes: Array
var _meta: Dictionary

func prepare(host: SceneTree, _stage: Control, row: Dictionary) -> void:
	if not _init_done:
		_init_done = true
		var path := str(host.get("out")) + "/eyes.rgb"
		if FileAccess.file_exists(path):
			_failure = "eyes.rgb exists"
		else:
			_file = FileAccess.open(path, FileAccess.WRITE)
			if not _file:
				_failure = "eyes.rgb open %d" % FileAccess.get_open_error()
	if _count > 0 and _count % 30 == 0 and _file:
		_file.flush()
	_count += 1
	var profiles: Dictionary = host.get("profiles")
	var profile: Dictionary = profiles[row.id]
	_eyes = profile.facial.eyes
	var parts: Array = []
	for part: Dictionary in row.get("parts", []):
		parts.append(part.sha256)
	_meta = {"id":row.id, "sha256":row.get("sha256",""), "recipe_id":row.get("recipe_id",""),
		"parts":parts, "source_size":row["size"], "landmarks":_eyes.size()}
	var region := Rect2()
	var eye_width := 0.0
	for eye: Dictionary in _eyes:
		for key: String in ["rect","brow"]:
			var a: Array = eye[key]
			var box := Rect2(a[0],a[1],a[2],a[3])
			region = region.merge(box) if region.has_area() else box
			eye_width = maxf(eye_width,box.size.x)
	if _eyes.is_empty():
		var head: Array = profile.body.head
		var radius := clampf((profile.body.neck[1] - head[1]) * 0.95,120.0,300.0)
		region = Rect2(head[0]-radius,head[1]-radius*0.52,2.0*radius,radius)
	else:
		var margin := maxf(16.0,eye_width*0.25)
		region = region.grow_individual(margin,margin*0.64,margin,margin*0.83)
		if _eyes.size() == 1:
			# 侧脸/遮发，留出同一头部范围供核对是否错误露出另一只眼。
			var h: Array = profile.body.head
			var span := maxf(eye_width*1.35,96.0)
			region = region.merge(Rect2(h[0]-span,region.position.y,2.0*span,region.size.y))
	_source = region
	_meta["source_roi"] = [region.position.x,region.position.y,region.size.x,region.size.y]

func _screen(stage: Control, tr: Transform2D, pt: Vector2) -> Vector2:
	var p: Vector2 = stage.call("stage_at",pt)
	return tr*p

func inspect(host: SceneTree, stage: Control, row: Dictionary, t: float, info: Dictionary, im: Image) -> Dictionary:
	var result := _meta.duplicate()
	var face: Dictionary = info.get("face",{})
	var gaze: Vector2 = face.get("gaze", Vector2.ZERO)
	var ready: bool = info.get("ready",false) and info.get("id","") == row.id and not info.get("pose_pending",true) and float(info.get("expression_mix",0.0)) >= 0.999
	result.merge({"phase":"t%04d" % roundi(t*1000.0), "ready":ready, "ok":false, "available":false,
		"blink":face.get("blink",0.0),"gaze":[gaze.x,gaze.y],"cut":face.get("cut",false),
		"blink_eyes":face.get("blink_eyes",0),"gaze_eyes":face.get("gaze_eyes",0),
		"offset":-1,"bytes":0,"w":0,"h":0})
	if not _failure.is_empty():
		result.error = _failure
		return result
	if im == null or im.is_empty():
		result.ok = ready and is_equal_approx(t,5.5)
		result.reason = "info_only"
		return result
	var tr: Transform2D = host.root.get_final_transform()*stage.get_global_transform_with_canvas()
	var center := _screen(stage,tr,_source.get_center())
	var span := _screen(stage,tr,_source.end)-_screen(stage,tr,_source.position)
	var ratio := span/_source.size
	var extent := Vector2i(ceili(span.x)+4,ceili(span.y)+4)
	var nominal := Rect2i(Vector2i((center-Vector2(extent)*0.5).round()),extent)
	var rect := nominal.intersection(Rect2i(Vector2i.ZERO,im.get_size()))
	result.center = [center.x,center.y]
	result.scale = [ratio.x,ratio.y]
	result.clipped = nominal != rect
	result.roi = [rect.position.x,rect.position.y,rect.size.x,rect.size.y]
	result.w = rect.size.x
	result.h = rect.size.y
	var anchors: Array = []
	for eye: Dictionary in _eyes:
		var a: Array = eye.rect
		var c := _screen(stage,tr,Vector2(a[0]+a[2]*0.5,a[1]+a[3]*0.5))
		anchors.append([c.x,c.y])
	result.anchors = anchors
	if not rect.has_area() or not ready:
		result.error = "no area or unready"
		return result
	var tile := im.get_region(rect)
	if tile.get_format() != Image.FORMAT_RGB8:
		tile.convert(Image.FORMAT_RGB8)
	var rgb := tile.get_data()
	if rgb.size() != rect.size.x*rect.size.y*3:
		result.error = "invalid RGB length"
		return result
	result.offset = _file.get_position()
	_file.store_buffer(rgb)
	result.bytes = _file.get_position() - int(result.offset)
	result.available = result.bytes == rgb.size() and _file.get_error() == OK
	result.ok = result.available
	if not result.available:
		_failure = "eyes.rgb write"
		result.error = _failure
	return result

func finish() -> void:
	if _file:
		_file.flush()
		_file.close()
		_file = null
