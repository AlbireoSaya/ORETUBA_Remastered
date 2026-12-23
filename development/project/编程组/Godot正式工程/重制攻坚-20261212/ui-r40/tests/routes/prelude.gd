extends RefCounted
## Read-only, isolated RichTextLabel test. The live chapter and quick-slot round trip
## are handled separately by the release runner.
func run(tree):
	var root=load("res://formal/data_paths.gd").root()
	var applied=load("res://formal/prelude_opening.gd")
	var pages=load("res://dialogue/h12_pages.gd").new()
	var format=load("res://formal/script_text_format.gd")
	var input=FileAccess.get_file_as_string(root.path_join("manuscript-r01/scenes/otp/03_02b.json"))
	var script:Dictionary=JSON.parse_string(input)
	var id:="prelude:03_02b.sob:pc:2968"
	var line:Dictionary=script.steps[id]
	var body:String=format.visible_text("Prelude",line.text,line.speaker,"Prelude:03_02b.sob",id)
	var msg:=RichTextLabel.new()
	var wrong:=RichTextLabel.new()
	var label:=Label.new()
	tree.root.add_child(msg)
	tree.root.add_child(label)
	pages.attach(msg,label)
	pages.style({"text_size":48,"line_spacing":20},false)
	pages.begin(body)
	var checks:Dictionary={}
	var count:int=pages.page_count()
	checks.multipage=count>1
	checks.not_first=not applied._owns_final_page(msg,pages,body)
	checks.first_owns=applied._owns_page(msg,pages,body)
	checks.page_two=pages.turn_readable()
	var second:=msg.text
	var offset:int=pages.cursor()
	var checkpoint:Dictionary={"h12_cursor":offset,"h12_body_sha256":body.sha256_text()}
	checks.legacy_first=applied.restored_page_offset({},body)==0
	checks.wrong_manuscript=applied.restored_page_offset(checkpoint,body+"？")==0
	checks.invalid_ignored=true
	for invalid in [-1,body.length(),true,"1",1.5]:
		var altered=checkpoint.duplicate()
		altered.h12_cursor=invalid
		if applied.restored_page_offset(altered,body)!=0:checks.invalid_ignored=false
	pages.begin(body)
	pages.begin(body,applied.restored_page_offset(checkpoint,body))
	checks.same_size=pages.cursor()==offset and offset>0 and msg.text==second
	checks.not_early=true
	while pages.more():
		if applied._owns_final_page(msg,pages,body):checks.not_early=false
		pages.turn_readable()
	checks.final=applied._owns_final_page(msg,pages,body)
	wrong.text=msg.text
	checks.wrong_label=not applied._owns_final_page(wrong,pages,body)
	checks.wrong_prefix=not applied._owns_final_page(msg,pages,"！"+body.substr(1))
	msg.text=msg.text.substr(1)
	checks.truncated=not applied._owns_final_page(msg,pages,body)
	msg.text=body
	checks.full_compat=applied._owns_final_page(msg,null,body)
	pages.style({"text_size":36,"line_spacing":10},false)
	pages.begin(body,applied.restored_page_offset(checkpoint,body))
	var span:Vector2i=pages.ranges[pages.page]
	checks.reflow=span.x<=offset and offset<span.y and msg.text==body.substr(span.x,span.y-span.x)
	label.free()
	msg.free()
	wrong.free()
	var opening=applied.new()
	tree.root.add_child(opening)
	var stage=load("res://candidate_stage_03.gd").new()
	var layer:=CanvasLayer.new()
	tree.root.add_child(layer)
	layer.add_child(stage)
	opening._canvas=layer
	opening._stage=stage
	var panel:Control=opening._make_service_panel()
	var native_size:Vector2=tree.root.get_visible_rect().size
	checks.native_unmodified=stage.size==native_size
	var controller=load("res://formal/ui/h12_canvas.gd").new()
	controller.name="H12Canvas"
	tree.root.add_child(controller)
	var frames:=[]
	for resolution:Vector2i in [Vector2i(1920,1080),Vector2i(1440,1080),Vector2i(1280,1024)]:
		tree.root.content_scale_size=Vector2i(1280,960)
		tree.root.content_scale_mode=Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
		tree.root.size=resolution
		await tree.process_frame
		opening._fit_stage()
		var margin := Vector2.ZERO
		var extent:Vector2=tree.root.get_visible_rect().size
		margin=((extent-controller.DESIGN)*.5).max(Vector2.ZERO)
		var drawing:Control=stage.displays[0]
		var model=panel.get_global_transform_with_canvas()
		checks["canvas_"+str(resolution)]=stage.size==controller.DESIGN and drawing.position==Vector2.ZERO and drawing.size==controller.DESIGN and panel.position==Vector2.ZERO and panel.scale*panel.size==controller.DESIGN and tree.root.global_canvas_transform.origin.is_equal_approx(margin)
		frames.append([str(resolution),str(extent),str(margin),str(model.origin),str(drawing.position),str(panel.position)])
	opening.free()
	layer.free()
	controller.free()
	return {"ok":not checks.values().has(false),"frames":frames,"line":id,"length":body.length(),"pages":count,"offset":offset,"reflow":str(span),"checks":checks}
