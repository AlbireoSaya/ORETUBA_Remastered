extends SceneTree
const Session=preload("res://formal/session.gd")
const Slots=preload("res://formal/ot_gallery_replay_table.gd")
const Storage=preload("res://formal/player_storage.gd")
const Age=preload("res://formal/age_rating.gd")
const Data=preload("res://formal/data_paths.gd")
class Probe extends Session:
	var reject := false
	func _seek(target: Dictionary, native: Dictionary = {}, edge_id: String = "", enter_cues := true, verified_source_navigation := false, actual_source_edge:Dictionary={}) -> bool:
		if reject and _reference.get("scene")!=target.get("scene"):
			_block("test target rejection")
			return false
		return super._seek(target,native,edge_id,enter_cues,verified_source_navigation,actual_source_edge)
var s=Probe.new()
var age=Age.new()
var bad=[]
var signals=[]
func _initialize():
	call_deferred("run")

const Proof=preload("res://formal/ot_recall_completion.gd")
func chk(value,label):
	if not value:
		print("FAIL ",label)
		bad.append(label)
func position(r,at):
	s._event={}
	s._resume={}
	chk(s._seek({"source":"OT","scene":r.scene,"step":at},{},"",false,true),"seek "+at)
func start_fixture(r):
	s.reject=false
	s.set_age_rating(age,false)
	var q=s.cleared_chapter_selection("OT:"+r.scene,"cleared")
	var result=s.restore(q.bookmark.runtime,true)
	s.load_profile({})
	signals.clear()
	chk(result.kind=="line" and s._state.ot.flags[str(r.G_flag)]==0,"seed "+r.scene)
func read(r,line):
	position(r,line)
	var event=s._pump()
	chk(event.kind=="line" and event.step==line,"line "+r.scene+" "+line)
	return s.advance({},true)
func bank(r):
	return s.profile().get("ot_flags",{}).get(str(r.G_flag),0)
func tail(r,mode="normal"):
	start_fixture(r)
	if Proof.BEFORE_TAIL.has(r.scene) and mode!="no_witness":
		read(r,Proof.BEFORE_TAIL[r.scene])
	if mode=="age":s.set_age_rating(age,true)
	if mode=="reject":s.reject=true
	if mode=="replay":s._state.ot.flags["892"]=1
	if mode=="unknown":s._normal_source_origin_known=false
	if mode=="wrong_parent":s._state.ot.parent.offset=1364
	if mode!="incomplete" and mode!="age":read(r,r.return.last_line)
	if s._reference.scene==r.scene and s._event.get("kind")!="blocked":
		position(r,r.return.terminal_step)
		s._pump()
	var expected=1 if mode=="normal" else 0
	var matched=bank(r)==expected and s._state.ot.flags[str(r.G_flag)]==expected and signals==([r.G_flag] if expected else [])
	chk(matched,r.scene+" "+mode+" state + progress + signal")
	if expected:chk(s._reference.scene!=r.scene,"left "+r.scene)
	if mode=="reject":chk(s._reference.scene==r.scene and s._event.get("reason")=="test target rejection","reject "+r.scene)
	print(r.scene," ",mode," ",bank(r)," ",s._reference.scene," ",s._event.get("kind")," ",s._event.get("reason",""))

const History=preload("res://formal/navigation_history.gd")
var history=History.new("personal")
func after_read(r):
	if s._reference.scene==r.scene and s._event.get("kind")!="blocked":
		position(r,r.return.terminal_step)
		s._pump()
const HF2=preload("res://formal/gate_hf2_testonly.gd")
var old=HF2.new()
func exact_restore(r,with_line,variant="twice"):
	start_fixture(r)
	var protected_id=Proof.BEFORE_TAIL[r.scene]
	position(r,protected_id)
	var line=s._pump()
	chk(line.kind=="line" and line.step==protected_id,"read protected line")
	if with_line:
		chk(history.begin_epoch(s._epoch),"history epoch")
		chk(history.note_line(s._epoch,line,{"runtime":s.snapshot(),"presentation":{}}),"history capture")
	s.advance({},true)
	position(r,r.return.last_line)
	chk(s._pump().kind=="line","last offered")
	var saved=s.snapshot()
	chk(s.validate_snapshot(saved),"valid saved mark")
	var res=s.restore(saved,false)
	chk(res.kind=="line" and res.step==r.return.last_line and s._epoch!=saved.epoch,"restore new epoch")
	s.note_flow_restored_bookmark(saved,history)
	chk(bank(r)==0 and signals.is_empty(),"restore does not grant")
	if with_line and variant!="once":
		var second=s.snapshot()
		chk(second.has(Proof.ORIGIN) and second[Proof.ORIGIN].recorded_epoch==saved.epoch,"anchored true origin")
		if variant=="tampered":second[Proof.ORIGIN].recorded_epoch="00000000000000000000000000000000"
		if variant=="malformed":second[Proof.ORIGIN]=42
		chk(history.begin_epoch(s._epoch) and history.note_line(s._epoch,res,{"runtime":second,"presentation":{}}),"history B")
		chk(s.validate_snapshot(second),"second valid")
		if variant=="twice":
			var key="gate_"+str(r.G_flag)
			var payload={"runtime":second}
			chk(Storage.write(key,payload,{},"personal"),"disk temporary checkpoint")
			var loaded=Storage.read(key,"personal")
			chk(loaded==payload,"checkpoint round trip")
			second=loaded.runtime
			chk(old.validate_snapshot(second) and old.restore(second,false).kind=="line","HF2 baseline old loader")
			print("HF2_DISK ",r.scene," ",old._reference.get("step"))
		res=s.restore(second,false)
		chk(res.kind=="line" and res.step==r.return.last_line and s._epoch!=second.epoch,"second new epoch")
		s.note_flow_restored_bookmark(second,history)
		chk(bank(r)==0 and signals.is_empty(),"restore twice does not grant")
	s.advance({},true)
	after_read(r)
	var expected=int(with_line and variant in ["once","twice"])
	chk(bank(r)==expected and signals.size()==expected,"matching history "+r.scene+" "+str(with_line))
	print("RESTORE ",r.scene," match=",with_line," mode=",variant," bank=",bank(r))
func age_resume(r):
	start_fixture(r)
	s.set_age_rating(age,true)
	var protected_id=Proof.BEFORE_TAIL.get(r.scene,r.return.last_line)
	position(r,protected_id)
	var event=s._pump()
	chk(event.kind=="age_intermission",r.scene+" intermission")
	if event.kind!="age_intermission":return
	s.confirm_age_intermission(event.token)
	s.set_age_rating(age,false)
	if Proof.BEFORE_TAIL.has(r.scene):
		read(r,r.return.last_line)
		after_read(r)
	chk(bank(r)==0 and signals.is_empty(),r.scene+" age resume")
	print("INTERMISSION ",r.scene," bank=",bank(r)," ",s._reference.scene)
func guard_path(r,score):
	start_fixture(r)
	s._state.ot.flags["799"]=score
	var plan=s._ot_host.enter(s._reference,s._state,s._epoch,s._visit_id)
	s._adopt_state(plan)
	var selector=s._state.ot.guard.selector
	read(r,r.return.last_line)
	after_read(r)
	var dest="s01_13d.sob" if score>=2 else "s01_14a.sob"
	chk(s._reference.scene==dest and bank(r)==1 and signals==[457],"guard target "+dest)
	print("GUARD score=",score," selector=",selector," destination=",s._reference.scene," bank=",bank(r))

func run():
	if DisplayServer.get_name()!="headless" or not "/E5/gate/" in OS.get_user_data_dir().replace("\\","/"):
		quit(42)
		return
	chk(old._prepare() and s._prepare() and age.configure(Data.root()),"prepare")
	s.persistent_gallery_changed.connect(func(id):signals.append(id))
	chk(history.configure(Data.flow_dir()),"history configuration")
	var all_flags={}
	for r in Slots.TABLE:
		if r.G_flag==681:continue
		tail(r)
		all_flags[str(r.G_flag)]=bank(r)
		if r.G_flag in [377,457]:
			for mode in ["incomplete","reject","age","replay","unknown","wrong_parent"]:
				tail(r,mode)
		age_resume(r)
		if r.G_flag==457:
			guard_path(r,0)
			guard_path(r,2)
		if Proof.BEFORE_TAIL.has(r.scene):
			tail(r,"no_witness")
			for variant in ["once","twice","tampered","malformed"]:exact_restore(r,true,variant)
			exact_restore(r,false)
	var payload={"schema":"wingless-formal-profile/1","history":{},"progress":{"ot_flags":all_flags}}
	chk(Storage.write("profile",payload,{},"personal"),"storage write")
	var disk=Storage.read("profile","personal")
	chk(disk==payload and all_flags.size()==13,"storage roundtrip")
	print("RESULT ",bad.size()," ",all_flags)
	quit(0 if bad.is_empty() else 7)
