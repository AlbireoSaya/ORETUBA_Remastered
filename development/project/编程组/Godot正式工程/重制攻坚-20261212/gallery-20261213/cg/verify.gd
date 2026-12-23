extends SceneTree
## Metadata and actual controls only. No picture or recall asset is decoded.
const Gallery=preload("res://formal/ui/gallery.gd")
const Cleared=preload("res://formal/cleared_progress.gd")
class Probe extends Gallery:
	var favorites:={}
	var placeholder:=GradientTexture2D.new()
	var requested:=0
	func configure_catalog(rows:Array,_texture_for:Callable,unlocked:Callable) -> void:
		super(rows,_placeholder,unlocked)
	func _placeholder(_row:Dictionary) -> Texture2D:
		requested+=1
		return placeholder
	func _favorite(key:String) -> bool:
		return favorites.has(key)

var g:Probe
var mode:="cleared"
var safe:=false
var proof:={}
var errors:=[]
var marks:={}
var records:=[]
var widths:={}
var profile:=Cleared.apply_to({})
var filter_counts:={}
var count:=0
var folder:=""

func _initialize() -> void:call_deferred("_run")
func check(name:String,success:bool) -> void:
	count+=1
	if not success:
		errors.append(name)
		if errors.size()<10:print("FAIL ",name)

func button(slot:int):
	var v:=Vector2(192+315*(slot%3),245+230*floori(slot/3.))
	for child in g._content.get_children():
		if child is Button and child.visible and not child.is_queued_for_deletion() and child.get_rect().has_point(v):return child
	return null

func caption(parent:Control,text:String) -> Label:
	for label in parent.get_children():
		if label is Label and not label.is_queued_for_deletion() and label.visible and label.text==text:return label
	return null

func inspect_cards() -> void:
	for page in ceili(g._items.size()/9.0):
		g._step_page(page-g._view().page)
		await process_frame
		for i in 9:
			if page*9+i>=g._items.size():break
			var item:Dictionary=g._items[page*9+i]
			var card=button(i)
			if card==null:
				check("button_%d_%d"%[page,i],false)
				continue
			var label:=caption(card,item.title)
			check("tile_"+item.title,card.accessibility_name==item.title and label!=null)
			if label==null:continue
			var px:=label.get_theme_font_size("font_size")
			var extent:=label.get_theme_font("font").get_string_size(label.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px)
			check("width_"+item.title,extent.x<=143 and extent.y<=41)
			if "·" in item.title or item.title in ["小鸠-1","明日香-1","切入图-161","背景-276"]:
				widths[item.title]=[px,extent.x,extent.y]
			elif px!=20:check("single_font_"+item.title,false)

func inspect_viewer() -> void:
	g._select(0)
	await process_frame
	var viewer=g._viewer
	var batches:=0
	for i in viewer._items.size():
		var item:Dictionary=viewer._items[i]
		for j in item.variants.size():
			viewer._show(i,j)
			check("viewer_"+item.title,viewer._picture.accessibility_name==item.title and caption(viewer._bar,item.title)!=null and viewer._picture.texture==g.placeholder and viewer._group==i and viewer._variant==j)
			batches+=1
			if batches%12==0:await process_frame
	proof["viewer_variants"]=batches
	viewer.returned.emit()
	await process_frame

func _run() -> void:
	folder=OS.get_environment("APPDATA").get_base_dir().replace(String.chr(92),"/")
	if DisplayServer.get_name()!="headless" or not folder.contains("/翼重制攻坚-20261212/E5/cg/light/") or not ProjectSettings.globalize_path("user://").replace(String.chr(92),"/").begins_with(folder+"/"):
		quit(6)
		return
	g=Probe.new()
	root.add_child(g)
	g.bind_profile(func():return profile if mode=="cleared" else {},func():return mode)
	g.bind_age_mode(func():return safe)
	g.open_gallery()
	await process_frame
	check("full_count",g._items.size()==750)
	var titles:={}
	for item:Dictionary in g._items:
		if item.variants.is_empty() or not item.has("title"):
			check("missing_open_item",false)
			continue
		var names:Array=[]
		var ids:Array=[]
		for row:Dictionary in item.variants:
			ids.append(row.id)
			names.append(row.label)
		records.append([item.id,item.title,names,ids])
		check("unique_"+item.title,not titles.has(item.title))
		titles[item.title]=true
		marks[item.id]=item.title
		if item.title in ["小鸠-1","明日香-2","明日香·日和子-1","背景-276","切入图-161","其他-1"]:g.favorites[item.id]=true
	check("six_favorites",g.favorites.size()==6)
	await inspect_cards()
	await inspect_viewer()
	for route:String in ["asuka","kyo","misaki","hiyoko","naru","ai","kobato","other","background","cutin","all"]:
		g._filter(route)
		await process_frame
		filter_counts[route]=g._items.size()
		for item:Dictionary in g._items:
			check("filter_"+route,item.title==marks[item.id])
		if route in ["asuka","hiyoko"]:
			check("paired_"+route,g._items.any(func(x):return x.title=="明日香·日和子-1"))
		g._only_favorites()
		for item:Dictionary in g._items:
			check("fav_"+route,g.favorites.has(item.id) and item.title==marks[item.id])
		if route=="all":check("favorites",g._items.size()==6)
		g._only_favorites()
		await process_frame
	safe=true
	g.age_mode_changed()
	await process_frame
	check("safe_groups",g._items.size()==688)
	for item:Dictionary in g._items:check("stable_safe",marks[item.id]==item.title)
	safe=false
	g.age_mode_changed()
	for item:Dictionary in g._items:check("stable_full",marks[item.id]==item.title)
	g._tab_click("recall")
	check("recall_count",g._items.size()==27)
	for item:Dictionary in g._items:check("recall",item.title==item.variants[0].label)
	g.close()
	await process_frame
	mode="personal"
	var prior:=g.requested
	g.open_gallery()
	await process_frame
	check("all_locked",g._items.size()==750 and g._items.all(func(item):return item.variants.is_empty() and not item.has("title")))
	for i in 9:
		var card=button(i)
		check("locked_"+str(i),card!=null and card.disabled and card.accessibility_name=="未解锁" and not card.has_node("Crop"))
	g._only_favorites()
	check("favorites_hidden",g._items.is_empty() and prior==g.requested)
	g.close()
	await process_frame
	mode="cleared"
	safe=true
	g.open_gallery()
	await process_frame
	for item:Dictionary in g._items:check("mode_switch",marks[item.id]==item.title)
	proof.merge({"checks":count,"groups":marks.size(),"filters":filter_counts,"widths":widths,"errors":errors,"placeholder_calls":g.requested})
	var file:=FileAccess.open(folder.path_join("groups.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(records))
	file.close()
	print("CG_LABELS ",JSON.stringify(proof))
	g.queue_free()
	await process_frame
	await process_frame
	quit(0 if errors.is_empty() else 2)
