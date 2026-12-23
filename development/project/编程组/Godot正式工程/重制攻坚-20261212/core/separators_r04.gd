extends SceneTree
## The same RichTextLabel and next-page action used by lines and prompts.
const Pager:=preload("res://dialogue/h12_pages.gd")
const Reader:=preload("res://formal/ui/h12_reader.gd")
var cases:Array=[]
var errors:=0
var extra:=0
var _message:=RichTextLabel.new()
var _state:={"kind":"line"}
var _chapter_line:={}
var _revealed:=0.
var elapsed:=0.
func _initialize()->void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/"):
		quit(2)
		return
	call_deferred("_run")
func _run()->void:
	var reader:=Reader.new()
	reader.host=self
	reader.ui=self
	var pager:=reader.pages
	var indicator:=Label.new()
	root.add_child(_message)
	root.add_child(indicator)
	pager.attach(_message,indicator)
	for family in ["汇文正楷","宋体","黑体"]:
		for pair in [[24,4],[32,10],[39,18],[40,22],[40,4]]:
			pager.style({"text_size":pair[0],"line_spacing":pair[1],"font_family":family},false)
			for fixture:String in ["甲\n\n乙\n\n丙","甲\n\n\n乙\n\n\n丙","\n\n\n甲\n　\n乙\n\n\n","甲\n　\n乙\n丙\n丁\n戊",("甲　乙\n\n丙丁\n").repeat(7)]:
				pager.begin(fixture)
				var reconstructed:=""
				var sequential:=true
				var spans:=0
				for span:Vector2i in pager.ranges:
					if span.x!=reconstructed.length():sequential=false
					var piece:=fixture.substr(span.x,span.y-span.x)
					reconstructed+=piece
					if not piece.replace("　"," ").strip_edges().is_empty():spans+=1
				var count:=0
				var visible:=""
				var ok:=sequential and reconstructed==fixture and pager.full()==fixture
				while true:
					count+=1
					var item:=_message.text.replace("　"," ").strip_edges()
					visible+=item.replace("\n","").replace(" ","")
					ok=ok and not item.is_empty() and _message.get_content_height()<=_message.size.y and _message.get_content_width()<=_message.size.x
					ok=ok and indicator.visible==(spans>1) and indicator.text=="%d / %d"%[count,spans]
					ok=ok and pager.full()==fixture
					if not reader.advance_page():break
				ok=ok and count==spans and visible==fixture.replace("　","").replace("\n","")
				var raw:=pager.ranges.size()
				if raw>count:extra+=1
				var key:="%s-%d-%d-%d"%[family,pair[0],pair[1],fixture.length()]
				cases.append({"key":key,"raw":raw,"visible":count,"ok":ok,"ranges":str(pager.ranges)})
				if not ok:
					errors+=1
					printerr("ERROR_SEPARATOR ",key," ",pager.ranges)
	var file:=FileAccess.open(OS.get_environment("APPDATA").path_join("separators.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"ok":errors==0 and extra>0,"cases":cases,"ungroupable":extra},"  "))
	file.close()
	print("SEPARATORS_R04 ",cases.size()-errors,"/",cases.size()," suppressed=",extra)
	reader.host=null
	reader.ui=null
	indicator.free()
	_message.free()
	quit(0 if errors==0 and extra>0 else 1)
