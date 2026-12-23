extends RefCounted
## Single companion API for a future stage-host adapter. No implicit stage
## mutation; caller executes returned logical/physical swap and release
## events and binds the native ordinary pages for the current owner.
const Clock=preload("res://ot_transition_clock.gd")
const Kernel=preload("res://ot_transition_kernel.gd")
const RULE_SHADER=preload("res://ot_transition_rule.gdshader")
const ROWS_SHADER=preload("res://ot_transition_rows.gdshader")
const CROSS_SHADER_CANDIDATE=preload("res://ot_transition_cross_candidate.gdshader")
var clock:=Clock.new()
var old_page:Image
var new_page:Image
var index_mask:Image
var bound_owner:=-1

func begin_source(helper:int,stack:Array,gates:Dictionary,input:Dictionary)->Dictionary:
	var recipe:=Clock.resolve_recipe(helper,stack)
	var result:=clock.submit(recipe,gates,input)
	# Restore-early and blocked calls must not disturb the bound active pages.
	if result.status in ["submitted","immediate"]:
		old_page=null
		new_page=null
		index_mask=null
		bound_owner=-1
	result["recipe"]=recipe
	return result

func bind_native_pages(owner:int,old_image:Image,new_image:Image,mask:Image=null,expected_index_hash:String="")->bool:
	if clock.active.is_empty() or int(clock.active.owner)!=owner:
		return false
	if not Kernel.valid_inputs(old_image,new_image,mask) or old_image.get_size()!=Vector2i(800,600):
		return false
	if clock.active.recipe.kind=="rule":
		if mask==null or expected_index_hash.length()!=64:
			return false
		var ctx:=HashingContext.new()
		ctx.start(HashingContext.HASH_SHA256)
		ctx.update(mask.get_data())
		if ctx.finish().hex_encode()!=expected_index_hash:
			return false
	elif mask!=null:
		return false
	old_page=old_image
	new_page=new_image
	index_mask=mask
	bound_owner=owner
	return true

func draw_reference(now_ms:int,proven_counts:Dictionary={})->Dictionary:
	# Only begin the first-draw clock after the caller has supplied both pages
	# and a supported rendering recipe. The source waits for actual first frame.
	if clock.active.is_empty() or bound_owner!=int(clock.active.owner):
		return {"status":"blocked_unbound_pages"}
	var recipe:Dictionary=clock.active.recipe
	if recipe.kind=="strips86" and not proven_counts.has("edge_rows"):
		return {"status":"blocked_native_strip_count_unbound"}
	if recipe.kind=="scroll" and not proven_counts.has("new_columns"):
		return {"status":"blocked_native_scroll_count_unbound"}
	if recipe.kind=="cross" and not bool(proven_counts.get("allow_bounded_cross_candidate",false)):
		return {"status":"blocked_exact_cross_kernel_not_bundled"}
	var sample:=clock.draw_sample(now_ms)
	var image:Image
	match recipe.kind:
		"cross":
			image=Kernel.cross_frame_candidate(old_page,new_page,int(sample.progress))
			sample["pixel_grade"]="midpoint and endpoints only; bounded scalar cross candidate"
		"rule":
			image=Kernel.rule_frame(old_page,new_page,index_mask,int(recipe.extent),int(sample.progress))
		"strips86":
			image=Kernel.strips_frame(old_page,new_page,int(proven_counts.edge_rows),bool(recipe.from_center))
		"scroll":
			image=Kernel.scroll_frame(old_page,new_page,int(proven_counts.new_columns),int(recipe.direction))
	if image==null:
		return {"status":"blocked_invalid_render_inputs"}
	sample["image"]=image
	return sample

func make_gpu_candidate_material(old_tex:Texture2D,new_tex:Texture2D,mask_tex:Texture2D=null)->ShaderMaterial:
	# Candidate only: the current CI display driver is dummy and cannot test
	# actual color space or shader rendering. Native pixel shader is isolated
	# for full rendered cross-check before activation.
	if clock.active.is_empty() or old_tex==null or new_tex==null or old_tex.get_size()!=Vector2(800,600) or new_tex.get_size()!=Vector2(800,600):
		return null
	var recipe:Dictionary=clock.active.recipe
	if recipe.kind not in ["rule","strips86","scroll","cross"]:
		return null
	var mat:=ShaderMaterial.new()
	mat.shader=RULE_SHADER if recipe.kind=="rule" else CROSS_SHADER_CANDIDATE if recipe.kind=="cross" else ROWS_SHADER
	mat.set_shader_parameter("old_page",old_tex)
	mat.set_shader_parameter("new_page",new_tex)
	if recipe.kind=="rule":
		if mask_tex==null or mask_tex.get_size()!=Vector2(800,600):
			return null
		mat.set_shader_parameter("index_mask",mask_tex)
		mat.set_shader_parameter("extent",recipe.extent)
	elif recipe.kind!="cross":
		mat.set_shader_parameter("scroll_enabled",recipe.kind=="scroll")
		if recipe.kind=="scroll":
			mat.set_shader_parameter("scroll_direction",recipe.direction)
		else:
			mat.set_shader_parameter("from_center",recipe.from_center)
	return mat

func after_draw(owner:int)->Array:
	# Call only once the final frame was actually written, not merely sampled.
	var events:=clock.after_draw(owner)
	if not events.is_empty():
		old_page=null
		new_page=null
		index_mask=null
		bound_owner=-1
	return events

func begin_wait(stack:Array,g905:int)->Dictionary:
	return clock.begin_wait(Clock.resolve_recipe(105816,stack),g905)

func poll_wait(stack:Array,input:Dictionary)->Dictionary:
	return clock.poll_wait(Clock.resolve_recipe(105816,stack),input)

func normal_or_nonzero_dialogue_return(normal:bool)->Array:
	return clock.dialogue_return(normal)

func save_clock(now_ms:int)->Dictionary:
	# Stage host separately persists exact ordinary pages / descriptor identities.
	return clock.snapshot(now_ms)

func load_clock(data:Dictionary,now_ms:int)->void:
	clock.restore(data,now_ms)
	old_page=null
	new_page=null
	index_mask=null
	bound_owner=-1
