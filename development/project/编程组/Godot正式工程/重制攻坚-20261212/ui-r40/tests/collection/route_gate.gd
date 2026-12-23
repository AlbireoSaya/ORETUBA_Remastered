extends SceneTree
## Run immediately after verify.gd in the same isolated res://, with the same arguments.
const ENTRY:="OT:s04_06j2.sob"
var checks:=0
var failures:Array=[]
var roots:={}
var flags:={}
var _route_atlas
var _history
var _session
var _navigation
var blocked:=false

func profile() -> Dictionary:return {"ot_flags":flags.duplicate()}
func age_chapter_locked(id:String) -> bool:return blocked and id==ENTRY
func entry_by_id(id:String) -> Dictionary:return _history.entry_by_id(id)
func _flow_entry_available(_row:Dictionary) -> bool:return false

func check(ok:bool,label:String) -> void:
	checks+=1
	if not ok:
		failures.append(label)
		push_error(label)

func _initialize() -> void:
	var args:=OS.get_cmdline_user_args()
	var pack:=ProjectSettings.globalize_path("res://gallery-test.pck")
	if not ProjectSettings.load_resource_pack(args[0]) or not ProjectSettings.load_resource_pack(pack):
		quit(1)
		return
	var path:="formal/ui/story_completion.gd"
	check(FileAccess.get_sha256("res://"+path)==FileAccess.get_sha256(args[1].path_join(path)),"pinned script")
	run.call_deferred()

func run() -> void:
	var dir:String=load("res://formal/data_paths.gd").flow_dir()
	var atlas_path:=dir.path_join("route-atlas-r01.json")
	var real=load("res://formal/ui/story_completion.gd").new()
	_history=load("res://formal/navigation_history.gd").new("personal")
	_route_atlas=load("res://formal/flow_route_atlas.gd").new()
	var guide=load("res://formal/flow_guide_recommendation.gd").new()
	check(_history.configure(dir,Callable(),dir.path_join("chapter-directory-r01.json")),"chapter directory")
	check(_route_atlas.load_file(atlas_path,_history._chapter_directory.chapters,_history.pages),"route atlas")
	check(guide.configure_path(atlas_path),"context hash and roots")
	check(_route_atlas._entry_nodes.get("kobato")==ENTRY,"formal entry")
	_navigation=self
	_session=self
	real._host=self
	var graph=_route_atlas._reachability
	var reaches:=PackedByteArray()
	reaches.resize(graph._states.size())
	for i in graph._states.size():
		var state:Array=graph._states[i]
		if graph._chapters[int(state[0])]==ENTRY:reaches[i]=1
		for edge:Array in state[2]:
			if reaches[int(edge[0])]==1:reaches[i]=1
	for key:String in guide._root_by_flags:
		flags={"1":int(key[0]),"2":int(key[1]),"3":int(key[2]),"681":int(key[3])}
		var reachable:=reaches[guide._root(flags)]==1
		roots[key]=reachable
		check(real._gates().get(ENTRY)==reachable,"formal root "+key)
	check(roots.size()==9 and not roots["1100"] and roots["1110"] and roots["1111"],"root count and controls")
	var initial:Dictionary=_history.route_slot(ENTRY)
	check(initial.locked and not initial.get("can_jump",false),"unread entry")
	flags={"1":1,"2":1}
	real._before_gates=real._gates()
	flags["3"]=1
	var prior:=profile()
	real._update_openings(real._gates())
	check(real._opened.get(ENTRY)==true,"1100 to 1110 before reading")
	check(_history.route_slot(ENTRY)==initial and profile()==prior,"no jump or profile write")
	_history._frames[ENTRY]={}
	check(not _history.route_slot(ENTRY).locked,"history can distinguish first read")
	real._update_openings(real._gates())
	check(not real._opened.has(ENTRY),"first read cannot unlock twice")
	flags["681"]=1
	real._update_openings(real._gates())
	check(not real._opened.has(ENTRY),"1110 to 1111 unchanged")
	_history._frames.erase(ENTRY)
	for bad in [{},{"1":1,"2":1,"3":1,"681":2},{"1":1,"2":1,"3":true},{"1":1,"2":"1","3":1}]:
		flags=bad
		check(not real._gates()[ENTRY],"bad or incomplete "+str(bad))
	flags={"1":1,"2":1,"3":1}
	blocked=true
	check(not real._gates().has(ENTRY),"rating blocks disclosure")
	real.free()
	print(JSON.stringify({"checks":checks,"failures":failures,"reachable_by_root":roots,"unread":initial}))
	quit(0 if failures.is_empty() else 1)
