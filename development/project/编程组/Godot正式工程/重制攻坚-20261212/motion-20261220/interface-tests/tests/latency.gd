extends RefCounted
## Passive trace, only on the stable fifteen-scene gallery run. Do not call
## Motion.service(), request resources, wait in a signal, or keep layers alive.
const COLUMNS := [
	"us","phase","post_count","process_count","draw_count","selection","generation","title_id",
	"mode","scope","bridge_paused","requested","ticket","shown","paused","unfocused",
	"layer","step","priming","primed","visible","visible_id","previous_alive","previous_visible",
	"art","pressed","menu","settings","base","busy","decoded","worker","held","pending",
	"callback_us","clock"
]
const TAIL_SECONDS := {"asu20":1.30, "kob28a":1.05, "hiy09":2.70}
var p
var runs:Array=[]
var item:Dictionary={}
var old_layer:WeakRef
var active:=false
var selected:=false
var input_edge:=""

func _init(owner) -> void:
	p=owner
	p.get_tree().process_frame.connect(on_process)
	RenderingServer.frame_pre_draw.connect(on_pre)
	RenderingServer.frame_post_draw.connect(on_post)
	p.prefs.visibility_changed.connect(settings_visibility)

func begin(id:String) -> bool:
	if active or not p.settings_open() or p.sheet()==null:return false
	var button:Button=p.sheet().card.get_node_or_null("Title_"+id)
	if button==null:return false
	var choices:Array=[]
	for row:Dictionary in p.bridge_source.title_choices(p.game):
		choices.append(row.id)
	if choices!=p.spec.expected or (id!="auto" and id not in choices):return false
	var layer=p.game.get_node_or_null("Title/MotionPainting")
	old_layer=weakref(layer) if is_instance_valid(layer) else null
	item={"id":id,"allowed":choices,"previous":p.painting(),
		"previous_layer":str(layer.get_instance_id()) if is_instance_valid(layer) else "",
		"rows":[],"first_post_us":0,"additional_posts":0,"tail_seconds":TAIL_SECONDS.get(id,0.0)}
	runs.append(item)
	selected=false
	button.pressed.connect(picked,CONNECT_ONE_SHOT)
	active=true
	sample("armed")
	return true

func picked() -> void:
	if active:
		selected=true
		sample("picked")

func settings_visibility() -> void:
	if active and not p.prefs.is_visible_in_tree():sample("hidden")

func before_input(kind:String,code:int,down:bool) -> void:
	input_edge=""
	if not active:return
	if kind=="key" and code not in [KEY_ESCAPE,KEY_ENTER]:return
	if kind=="mouse" and code!=MOUSE_BUTTON_LEFT:return
	var at:="pick" if p.current_target.ends_with("_pick") else "leave" if p.current_target.ends_with("_leave") else ""
	if at.is_empty():return
	item[at+"_method"]=[kind,code]
	input_edge=at+("_down" if down else "_up")
	sample(input_edge)
	item[input_edge+"_send_us"]=Time.get_ticks_usec()

func after_input() -> void:
	if not input_edge.is_empty():
		item[input_edge+"_return_us"]=Time.get_ticks_usec()
		input_edge=""

func on_process() -> void:
	if active:sample("process")

func on_pre() -> void:
	if active:sample("pre")

func on_post() -> void:
	if active:sample("post")

func sample(phase:String) -> void:
	var stamp:=Time.get_ticks_usec()
	var br=p.bridge
	var t=br.get_node_or_null("title")
	var r=br.get_node_or_null("resources")
	var layer=t._painting if is_instance_valid(t) else null
	var previous:Variant=old_layer.get_ref() if old_layer!=null else null
	var visible:bool=is_instance_valid(layer) and layer.is_visible_in_tree()
	var id:String=str(layer.get_meta("title_id","")) if visible else ""
	var menu:bool=p.menu()
	var base:bool=p.art.get_node("TwinCity").is_visible_in_tree()
	var empty:=not is_instance_valid(layer)
	var no_service:=not is_instance_valid(t)
	var no_resources:=not is_instance_valid(r)
	var record:Array=[
		stamp,phase,p.frames,Engine.get_process_frames(),Engine.get_frames_drawn(),
		p.game._ui.values.motion_title,br._generation,br._title_id,br._mode,br._scope,br._paused,
		"" if no_service else t._requested,-1 if no_service else t._ticket,
		"" if no_service else t._shown,false if no_service else t._paused,false if no_service else t._unfocused,
		"" if empty else str(layer.get_instance_id()),-1 if empty else layer._step,
		false if empty else layer._priming,false if empty else layer._primed,visible,id,
		is_instance_valid(previous),is_instance_valid(previous) and previous.is_visible_in_tree(),
		p.art.is_visible_in_tree(),p.art.has_pressed_button(),menu,p.settings_open(),base,p.game._progress_modes.busy,
		-1 if no_resources else r._decoded_count,not no_resources and r._job!=null,
		0 if no_resources else r._out.size(),0 if no_resources else r._queue.size(),0,
		-1.0 if empty else layer.time_seconds()]
	item.rows.append(record)
	if phase=="post" and selected:
		if item.first_post_us>0:
			item.additional_posts+=1
			if item.additional_posts>=3 and (item.tail_seconds==0.0 or record[-1]>=item.tail_seconds):active=false
		elif menu and (id==item.id or (item.id=="auto" and not visible and base)):
			item.first_post_us=stamp
	record[-2]=Time.get_ticks_usec()-stamp

func complete() -> bool:
	var result:=not active and not item.is_empty() and item.first_post_us>0 and item.additional_posts>=3
	active=false
	if result:
		var current=item.rows[-1]
		result=current[COLUMNS.find("previous_alive")]==false and not current[COLUMNS.find("busy")]
	item={}
	old_layer=null
	return result

func finish() -> Dictionary:
	active=false
	p.get_tree().process_frame.disconnect(on_process)
	RenderingServer.frame_pre_draw.disconnect(on_pre)
	RenderingServer.frame_post_draw.disconnect(on_post)
	p.prefs.visibility_changed.disconnect(settings_visibility)
	return {"columns":COLUMNS,"runs":runs,"timebase":"Time.get_ticks_usec"}
