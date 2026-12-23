extends SceneTree
## Read-only tests on the build's manuscript. Never copy text into logs or gameplay saves.
const Page=preload("res://dialogue/h12_pages.gd")
const Style=preload("res://formal/ui/story_choice_style.gd")
const Rows=preload("res://dialogue/h12_rows.gd")
var sample:Dictionary={}
var records:=0
var scenes:=0
var failed:=0
var checked:=0
var longest:=0
var longest_option:=0
var max_pages:=0
var pass_count:=0

func _init()->void:
	call_deferred("_run")

func _scan(folder:String)->void:
	for dir:String in DirAccess.get_directories_at(folder):
		_scan(folder.path_join(dir))
	for f:String in DirAccess.get_files_at(folder):
		if not f.ends_with(".json"):continue
		var rows:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(folder.path_join(f))).steps
		var max_len:=""
		scenes+=1
		for entry:Dictionary in rows.values():
			var txt:String=entry.get("text","")
			records+=1
			if txt.length()>max_len.length():max_len=txt
			if txt.length()>75 or "\n" in txt:sample[txt]=true
		if not max_len.is_empty():sample[max_len]=true
		longest=maxi(longest,max_len.length())

func _run()->void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/"):
		quit(2)
		return
	var sets:=ProjectSettings.globalize_path("res://").get_base_dir().get_base_dir().path_join("formal_data/manuscript-r01")
	if not FileAccess.file_exists(sets.path_join("choices.json")):
		sets=ProjectSettings.globalize_path("res://../formal_data/manuscript-r01").simplify_path()
	if not FileAccess.file_exists(sets.path_join("choices.json")):
		printerr("No staged manuscript.")
		quit(2)
		return
	_scan(sets.path_join("scenes"))
	var captions:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(sets.path_join("choices.json"))).groups
	var rows:=Rows.new()
	root.add_child(rows)
	rows.size=Vector2(1280,541)
	for item:Dictionary in captions.values():
		if item.has("prompt"):sample[item.prompt]=true
		var total:int=item.options.size()
		for txt:String in item.options.values():
			var b:=Button.new()
			b.text=txt
			rows.add_child(b)
			longest_option=maxi(longest_option,txt.length())
		for b:Button in rows.get_children():Style.configure(b,1280,false)
		rows.set_mode(true)
		var boxes:Array[Rect2]=[]
		for box:Rect2 in rows._rects:
			for other:Rect2 in boxes:
				if box.intersects(other):failed+=1
			if box.end.y>541. or box.position.y<0. or box.end.x>1280. or box.position.x<0.:failed+=1
			boxes.append(box)
		if boxes.size()!=total:failed+=1
		for b:Button in rows.get_children():b.free()
	rows.free()
	var p:=Page.new()
	var widget:=RichTextLabel.new()
	root.add_child(widget)
	p.attach(widget,null)
	for family:String in ["汇文正楷","宋体","黑体"]:
		for px in [32,40]:
			p.style({"font_family":family,"text_size":px,"line_spacing":22 if px==40 else 10},false)
			for txt:String in sample:
				checked+=1
				p.begin(txt)
				var shown:=""
				var good:=true
				while true:
					var display:=widget.text
					good=good and widget.get_content_height()<=widget.size.y and widget.get_content_width()<=widget.size.x and widget.position.y+widget.size.y<=185
					good=good and (txt.strip_edges().is_empty() or not display.strip_edges().is_empty())
					shown+=display
					if not p.turn():break
				max_pages=maxi(max_pages,p.ranges.size())
				if good and shown==txt and p.full()==txt:pass_count+=1
				else:
					failed+=1
					if failed<=5:print("FAULT hash=",txt.sha256_text()," font=",family," px=",px," pages=",p.ranges)
	widget.free()
	if scenes==0 or checked==0 or captions.is_empty():failed+=1
	print("CORPUS ",JSON.stringify({"records":records,"scenes":scenes,"unique_samples":sample.size(),"choice_groups":captions.size(),"max_body_chars":longest,"max_option_chars":longest_option,"max_pages":max_pages,"attempts":checked,"pass":pass_count,"failures":failed}))
	quit(0 if failed==0 else 1)
