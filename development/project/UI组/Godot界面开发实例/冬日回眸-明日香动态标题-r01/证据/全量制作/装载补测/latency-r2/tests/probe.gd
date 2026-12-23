extends SceneTree
var base:=OS.get_environment("ASUKA_OUTPUT").replace("\\","/")
var out:=""
var errors:=[]
var reports:=[]
func _initialize()->void:
	call_deferred("run")
func _frames(n:=1)->void:
	for i in n:await RenderingServer.frame_post_draw
func shot(_label:String,_detail:Dictionary)->void:
	pass
func stamp() -> String:
	var im:=root.get_texture().get_image()
	im.convert(Image.FORMAT_RGB8)
	var hash:=HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(im.get_data())
	return hash.finish().hex_encode()
func run()->void:
	var profile:=OS.get_user_data_dir().replace("\\","/")
	if not profile.to_lower().begins_with(base.to_lower()+"/roaming/") or AudioServer.get_driver_name()!="Dummy":
		quit(2)
		return
	root.size=Vector2i(1440,1080)
	await _frames(3)
	var source:=get_script().resource_path.get_base_dir() as String
	var plan:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(source+"/plan.json"))
	var doc:Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://motion/catalog/index.json"))
	var inventory:={}
	for row:Dictionary in doc.portraits:
		if row.eligible:inventory[row.id]=row
	var scanner:RefCounted=load(plan.helper).new()
	var packed:=FileAccess.file_exists("res://project.binary") and FileAccess.file_exists("res://motion/actors/stage.gdc") and not FileAccess.file_exists("res://motion/actors/stage.gd")
	if not packed:errors.append("missing binary")
	for n in plan.order.size():
		out=base+"/pass"+str(n)
		DirAccess.make_dir_absolute(out)
		var lookup:={}
		for id:String in plan.order[n]:
			lookup[id]=inventory[id]
		var item:Dictionary=await scanner.exercise(self,lookup,"portraits",0,lookup.size())
		if not item.freed or not item.failures.is_empty():errors.append(item)
		reports.append(item)
	var report:={"errors":errors,"details":{"profile":profile,"binary":packed,"samples":reports,"driver":AudioServer.get_driver_name(),
		"renderer":RenderingServer.get_video_adapter_name(),"system":OS.get_version(),"cpu":OS.get_processor_name()}}
	var f:=FileAccess.open(base+"/probe.json",FileAccess.WRITE)
	f.store_string(JSON.stringify(report))
	f.close()
	quit(0 if errors.is_empty() else 3)
