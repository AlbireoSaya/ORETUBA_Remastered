extends Node
# Frame convention follows the 2026-12-11 Movie Maker worker. The next
# displayed frame is Engine.get_frames_drawn() at process_frame.
const PLANS={
	"A":{"scene":"s01_08b.sob","steps":["line-13","line-15","line-19"],"minimum":[152,188,240]},
	"B":{"scene":"s01_04c.sob","steps":["line-10","line-12","line-22"],"minimum":[228,190,180]}}
var out=OS.get_environment("J1_OUT").replace("\\","/").simplify_path()
var take=OS.get_environment("J1_TAKE")
var plan=PLANS[take]
var node_id="OT:"+plan.scene
var player
var title
var events
var start=-1
var end=-1
var completed=false
var playing=false
var last=""
var shown=-1
var entered=-1
var last_voice=-100
var last_input=-100
var passes=[]
var tracks=[]
var open_tracks={}
var status="opening"

func frame():return Engine.get_frames_drawn()

func log_event(tag,props={}):
	events.store_line(JSON.stringify(props.merged({"event":tag,"frame":frame()})))
	events.flush()

func _enter_tree():
	events=FileAccess.open(out.path_join("timeline.jsonl"),FileAccess.WRITE)
	if OS.get_user_data_dir().replace("\\","/").simplify_path()!=out.path_join("roaming/Wingless/Candidate-20261212-RC02") or DisplayServer.get_name()!="Windows" or AudioServer.get_driver_name()!="Dummy":
		finish("isolation",10)
		return
	log_event("boot",{"title":ProjectSettings.get_setting("application/config/name"),"mix_rate":AudioServer.get_mix_rate(),"user":OS.get_user_data_dir(),"driver":AudioServer.get_driver_name(),"task":take,"pid":OS.get_process_id()})
	get_tree().node_added.connect(added)
	get_tree().process_frame.connect(sample)
	prepare.call_deferred()

func added(node):
	if node.scene_file_path=="res://formal/title_startup.tscn":title=node.get_node("Title")
	if node.scene_file_path=="res://formal/player.tscn":player=node

func prepare():
	while not is_instance_valid(player) or not player.is_node_ready() or not player._title_data_initialized or player._progress_modes.busy or title.startup_notice_active():
		await get_tree().process_frame
	if not player.all_ages_enabled() or get_viewport().size!=Vector2i(1280,960):
		finish("startup profile or raster",11)
		return
	status="cleared"
	player.request_progress_mode("cleared")
	while player.progress_mode_state().busy:await get_tree().process_frame
	await get_tree().process_frame
	if player.progress_mode_state().active!="cleared" or not player.request_age_mode(true) or not player.all_ages_enabled():
		finish("all ages chapter domain",12)
		return
	var offer=player.chapter_offer(node_id)
	log_event("chapter_offer",{"chapter":node_id,"available":offer.get("available",false),"reason":offer.get("reason","")})
	if not offer.get("available",false):
		finish("chapter unavailable",13)
		return
	status="request"
	var result=await player.chapter_requested(node_id)
	log_event("chapter",{"result":result,"all_ages":player.all_ages_enabled()})
	if not result.get("ok",false):
		finish("chapter entry",14)
		return
	playing=true
	status="game"

func confirm():
	last_input=frame()
	for pressed in [true,false]:
		var key=InputEventKey.new()
		key.keycode=KEY_ENTER
		key.physical_keycode=KEY_ENTER
		key.pressed=pressed
		get_viewport().push_input(key,true)
	log_event("confirm")

func audio(ref):
	var pres=player._presentation
	var active={}
	for ch in pres._audio:
		var s=pres._audio[ch]
		if not is_instance_valid(s) or not s.playing or s.stream==null:continue
		var uid=str(s.get_instance_id())
		active[uid]=true
		if ch=="voice":last_voice=frame()
		if not open_tracks.has(uid):
			var rec={"channel":ch,"lane":str(s.bus),"start":frame(),"end":frame()+1,"step":ref.get("step",""),"path":pres._audio_paths.get(ch,""),"stream":s.stream.resource_path,"stream_seconds":s.stream.get_length(),"offset":s.get_playback_position(),"volume_db":s.volume_db}
			tracks.append(rec)
			open_tracks[uid]=rec
			log_event("audio_start",rec)
		open_tracks[uid].end=frame()+1
	for uid in open_tracks.keys():
		if not active.has(uid):
			log_event("audio_end",open_tracks[uid])
			open_tracks.erase(uid)

func sample():
	if completed:return
	if frame()>2200 or (frame()%10==0 and FileAccess.file_exists(out.path_join("STOP"))):
		finish("stop or limit: "+status,15)
		return
	if not playing:return
	if not player.all_ages_enabled():finish("age flag",16);return
	var state=player.current_state()
	var ref=player._reference(state)
	var kind=state.get("kind","")
	var step=str(ref.get("step",""))
	if ref.get("scene","")!=plan.scene or ref.get("source","")!="OT" or kind not in ["line","action"]:
		log_event("unexpected",{"ref":ref,"kind":kind})
		finish("scene range",17)
		return
	audio(ref)
	if start>=0 and frame()>=end+12:
		finish("recorded",0)
		return
	if player._h12_chapter.visible:
		if frame()-last_input>24:confirm()
		return
	if kind!="line":return
	var idx=plan.steps.find(step)
	if idx<0:
		log_event("unexpected",{"ref":ref,"kind":kind})
		finish("line range",18)
		return
	var msg=player._message
	if not msg.is_visible_in_tree() or msg.get_total_character_count()<1:return
	if step!=last:
		if start<0:
			start=maxi(0,frame()-1)
			end=start+690
		shown=-1
		entered=frame()
		last=step
		var line={"step":step,"start":entered,"speaker":player._raw_speaker,"text_sha256":msg.get_parsed_text().sha256_text()}
		passes.append(line)
		log_event("line",line)
	if msg.visible_characters>=0 and msg.visible_characters<msg.get_total_character_count():return
	if shown<0:
		shown=frame()
		passes.back()["fully_drawn"]=shown
		log_event("glyphs",{"step":step})
	if idx<plan.steps.size()-1 and frame()-entered>=plan.minimum[idx] and frame()-shown>=38 and frame()-last_voice>13 and frame()-last_input>18 and frame()+90<end:
		confirm()

func finish(reason,code):
	if completed:return
	completed=true
	var record={"reason":reason,"code":code,"chapter":node_id,"start":start,"end":end,"closed_frame":frame(),"fps":60,"take":take,"lines":passes,"tracks":tracks,"all_ages":is_instance_valid(player) and player.all_ages_enabled()}
	log_event("finish",{"reason":reason,"code":code})
	var terminal=FileAccess.open(out.path_join("terminal.json"),FileAccess.WRITE)
	terminal.store_string(JSON.stringify(record,"  "))
	terminal.close()
	get_tree().quit.call_deferred(code)
