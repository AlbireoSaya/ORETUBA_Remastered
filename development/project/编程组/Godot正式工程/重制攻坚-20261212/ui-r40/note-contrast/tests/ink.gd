extends Node
const H=preload("res://formal/ui/h12.gd")
var folder:=OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
func _ready()->void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02"):
		get_tree().quit(10)
		return
	probe.call_deferred()
func probe()->void:
	var data:={}
	for folio in [false,true]:
		var vp:=SubViewport.new()
		vp.size=Vector2i(650,32*41)
		vp.transparent_bg=true
		vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
		add_child(vp)
		for i in 41:
			var l:=Label.new()
			var font:=FontVariation.new()
			font.base_font=H.roman() if folio else H.sans()
			font.variation_embolden=i*.025
			l.add_theme_font_override("font",font if i>0 else font.base_font)
			l.add_theme_font_size_override("font_size",16 if folio else 20)
			l.text="1 / 2   2 / 2   3 / 4   5 / 6    7 / 8    9 / 10" if folio else "「僕」和「俺」都能译成“我”。鹰志小时候，伙伴们觉得用「僕」"
			l.position=Vector2(8,32*i)
			vp.add_child(l)
		await RenderingServer.frame_post_draw
		var img:=vp.get_texture().get_image()
		var values:=[]
		for i in 41:
			var ink:=0.
			for y in range(i*32,i*32+32):
				for x in 650:ink+=img.get_pixel(x,y).a
			values.append(ink)
		data[str(folio)]=values
		vp.queue_free()
	var file:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	data.ok=data["true"][0]>0 and data["false"][0]>0 and absf(data["false"][25]/data["false"][11]-1.25)<.02 and absf(data["true"][23]/data["true"][10]-1.25)<.02
	file.store_string(JSON.stringify(data))
	file.close()
	get_tree().quit()
