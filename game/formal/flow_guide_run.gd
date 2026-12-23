extends RefCounted
## Evaluate the original main-story choice and guard instructions against a
## private state. The chapter bank supplies the first displayed frame only.
const Paths := preload("res://formal/data_paths.gd")
const Controls := preload("res://formal/controls.gd")
const Navigation := preload("res://formal/vendor/flow_navigation.gd")
const Execution := preload("res://formal/vendor/execution_store.gd")
const Joint := "OT:s04_05i.sob"
const R_MENU := "OTR:s03c_01d.tob@host-otr.ai_choice_01d"

# enter, resolve, choose and _jump read the same immutable scene several times.
# Keep one scene, never the entire execution tree or another player's state.
class BranchStore extends Execution:
	var last := {}
	func load_scene(source: String, scene: String, revision := "") -> Dictionary:
		if not revision.is_empty():
			return super.load_scene(source,scene,revision)
		if last.get("source") != source or last.get("scene") != scene:
			last = super.load_scene(source,scene)
		return last

var _store := BranchStore.new()
var _flow := Navigation.new()
var _control := Controls.new()
var _accepted: Array[Dictionary] = []
var _choices := {}
var _source := {}
var _epoch := ""
var _clock := 0

func plan(atlas, guide, hero: String, profile: Dictionary, ticket: Dictionary, previous: Dictionary) -> Dictionary:
	if atlas == null or guide == null or not atlas._entry_nodes.has(hero):
		return _fail("无法核对个人线入口。")
	var goal: String = atlas._entry_nodes[hero]
	var runtime: Dictionary = ticket.get("bookmark",{}).get("runtime",{})
	if ticket.get("id") != goal or ticket.get("kind") != "bookmark" or not ticket.get("available",false) \
			or runtime.get("product_id") != "main" or _node(runtime.get("reference",{})) != goal:
		return _fail("无法读取该路线的正式章首。")
	if not _store.open_manifest(Paths.manifest_path(),Paths.text_root()) or not _flow.load_catalog(Paths.flow_dir()) \
			or not _control.configure(_store,_flow,Paths.flow_dir()).get("ok",false):
		return _fail("正式剧本或分支表无法核对。")
	_epoch = runtime.epoch
	_flow.begin_epoch(_epoch)
	var initial := _control.initial_state(profile)
	var root: int = guide._root(initial.ot.flags)
	var model = atlas._reachability
	if model == null or root < 0 or model._states != guide._states:
		return _fail("当前进度与攻略资料不一致。")
	var path := _solve(model,guide,root,hero,goal,previous)
	if path.is_empty():
		return _fail("小鸠线须先满足本篇三线的开放条件。" if hero=="kobato" else "当前进度下无法进入目标路线。")
	_source = runtime.state
	_clock = 0
	_accepted.clear()
	_choices.clear()
	var state := initial.duplicate(true)
	for edge: Dictionary in path:
		_clock += 1
		var check := _advance(edge,state)
		if check.get("kind") != "jump" or _node(check.get("target",{})) != edge.to:
			return _fail("原分支核验失败，保留当前剧情。", [edge.from,edge.to,check.get("target",{}),check.get("reason","")])
		state = check.get("state",state)
	if not _choices.has(Joint+"@native-choice-21940") or _accepted.is_empty():
		return _fail("共通线选择记录不全。")
	var clean := _bind_entry(runtime,state,initial)
	if clean.is_empty():
		return _fail("无法核对目标路线的章节状态。")
	var prepared := ticket.duplicate(true)
	prepared.bookmark.runtime.state = clean
	return {"ok":true,"hero":hero,"id":goal,"row":prepared,"choices":_choices.duplicate(),
		"proofs":_accepted.duplicate(true),"steps":path.size()}

# First cover the most compatible menus in a winning prefix. Break ties
# by keeping existing choices, then by the shortest transition count. The
# next state index always decreases and the graph has no cycles.
static func _solve(graph, guide, root: int, hero: String, goal: String, previous: Dictionary) -> Array:
	var cost := {}
	var paths := {}
	var bit: int = 1 << graph._routes.find(hero)
	for i in range(root+1):
		if (guide._endings[i] & bit) == 0:
			continue
		var record: Array = graph._states[i]
		var node: String = graph._chapters[int(record[0])]
		if node == goal:
			cost[i] = 0
			continue
		for arc: Array in record[2]:
			var j := int(arc[0])
			if not cost.has(j):
				continue
			var menu: String = graph.menus[int(arc[1])] if arc[1] >= 0 else ""
			if menu == R_MENU and hero != "ai":
				continue
			var row := "row-%d" % int(arc[2]) if arc[1] >= 0 else ""
			var score: int = cost[j]+1
			if not menu.is_empty():
				score -= (graph.menus.size()+1)*graph._states.size()
			if not menu.is_empty() and previous.has(menu) and previous[menu] != row:
				score += graph._states.size()
			if cost.has(i) and cost[i] <= score:
				continue
			cost[i] = score
			paths[i] = {"from":node,"to":graph._chapters[int(graph._states[j][0])],"next":j,"menu":menu,"row":row}
	var path: Array = []
	while paths.has(root):
		path.append(paths[root])
		root = paths[root].next
	return path

func _advance(edge: Dictionary, state: Dictionary) -> Dictionary:
	var scene := str(edge.from).trim_prefix("OT:")
	var module := _store.load_scene("OT",scene)
	if module.is_empty():
		return {}
	var ref := {"source":"OT","scene":scene,"step":module.entry}
	var visit := str(_clock)
	var entry := _control.enter(ref,state,_epoch,visit)
	if entry.get("kind") != "continue":
		return entry
	state = entry.get("state",state)
	var tail: Dictionary = module.steps[-1]
	ref.step = tail.id
	if edge.menu == R_MENU:
		return _aya_menu(edge,state,ref,tail)
	if not edge.menu.is_empty():
		if edge.menu != edge.from+"@"+tail.id or tail.get("resolver") != "ot.plan_choice":
			return {}
		return _submit(edge,ref,tail,state,visit)
	if tail.get("resolver") == "ot.opening_movie":
		# Validate the normal source continuation without manufacturing a movie receipt.
		return _control._jump(ref,tail,tail.args.resumed_source.target,state)
	if Controls.PRE_MENU_GATES.has(scene):
		var at: String = Controls.PRE_MENU_GATES[scene].branch_line
		ref.step = at
		return _control.after_line(ref,_store.step_at(module,at),state,_epoch,visit)
	if scene == "s03c_04b.sob" and _control._is_r_active(state,_epoch):
		# These shared bodies were captured by the signed R-side chapter
		# ticket. Do not fabricate a presentation or normal wait receipt.
		if state.otr.r_01d != _source.otr.r_01d:
			return {}
		for key: String in ["active_04b1","active_04c"]:
			state.otr[key] = _source.otr[key]
	if scene == "s04_06j1.sob" and _control._is_r_active(state,_epoch):
		var capture := _store.step_at(module,"r-aya-capture-06j1-104")
		var head := _control.resolve(ref,capture,state,_epoch,visit)
		if head.get("kind") != "continue":
			return head
		state = head.state
	var result := _control.resolve(ref,tail,state,_epoch,visit)
	if result.get("kind") == "jump" and result.target.scene == "s03c_04c.tob" and state.otr.has("active_04c"):
		var r_scene := _store.load_scene("OTR",result.target.scene)
		var bridge := _store.step_at(r_scene,r_scene.entry)
		if bridge.get("resolver") != "otr.ai_04c_canonical_body" or bridge.args.native_entry_at != state.otr.active_04c.offset:
			return {}
		return _control._jump(result.target,bridge,bridge.args.shared_body,state)
	if result.get("kind") == "unhandled" and tail.kind == "jump":
		return _control._jump(ref,tail,tail.target,state)
	return result

func _submit(edge: Dictionary, ref: Dictionary, step: Dictionary, state: Dictionary, visit: String) -> Dictionary:
	var menu := _control.resolve(ref,step,state,_epoch,visit)
	if menu.get("kind") != "choice":
		return menu
	var offered: Array[String] = []
	for row: Dictionary in menu.options:
		if row.enabled:
			offered.append(row.id)
	if not edge.row in offered:
		return {}
	var result := _control.choose(ref,step,edge.row,state,_epoch,visit)
	if result.get("kind") == "jump":
		_choices[edge.menu] = edge.row
		_accepted.append({"group":edge.menu,"offered":offered,"selected":edge.row,
			"target":_node(result.target),"edge_id":result.get("edge_id","")})
	return result

func _aya_menu(edge: Dictionary, state: Dictionary, ref: Dictionary, tail: Dictionary) -> Dictionary:
	# R owns its normal wait handoff. Admit the signed bank's handoff only
	# after proving this exact three-choice prefix with the original controls.
	if not _control._eligible_01d(state,_epoch) or not _source.otr.has("r_01d"):
		return {}
	var r: Dictionary = _source.otr
	var scene := _store.load_scene("OTR","s03c_01d.tob")
	var step := _store.step_at(scene,"host-otr.ai_choice_01d")
	var at := {"source":"OTR","scene":scene.scene,"step":step.id}
	var input := state.duplicate(true)
	for key: String in ["owner","handoff","common_choices"]:
		input.otr[key] = r[key]
	for key: String in ["756","757","758","763","764"]:
		input.otr.flags[key] = r.flags[key]
	var submit := _submit(edge,at,step,input,r.r_01d.visit)
	if submit.get("kind") != "jump" or submit.state.otr.r_01d != r.r_01d or submit.target.scene != "s03c_01d1.tob":
		return {}
	var donor := _store.load_scene("OTR",submit.target.scene)
	var end: Dictionary = donor.steps[-1]
	return _control._r_rejoin({"source":"OTR","scene":donor.scene},end,submit.state)

func _bind_entry(runtime: Dictionary, state: Dictionary, initial: Dictionary) -> Dictionary:
	# No donor gallery, completion, visit or read flags, and no "seen" writes
	# from the simulated prefix. Retain only the profile's admitted flags.
	var source: Dictionary = runtime.state
	var clean := source.duplicate(true)
	for key: String in clean.ot.flags.keys():
		if _control._persistent_flag(key):
			clean.ot.flags[key] = initial.ot.flags.get(key,0)
		elif key.begins_with("807:"):
			clean.ot.flags.erase(key)
	for key: String in state.ot.flags:
		if _control._persistent_flag(key):
			clean.ot.flags[key] = initial.ot.flags.get(key,0)
		elif key.to_int() in range(791,803) or key in ["807","913"] or key.begins_with("807:"):
			clean.ot.flags[key] = state.ot.flags[key]
	clean.ot.settings = initial.ot.settings
	for key: String in ["last_choice","guard","pre_menu"]:
		clean.ot.erase(key)
		if state.ot.has(key):
			clean.ot[key] = state.ot[key]
	clean.side = state.side
	if runtime.reference.source == "OTR":
		if state.otr.get("r_01d") != source.otr.get("r_01d") or state.otr.get("r_05i",{}).get("row") != source.otr.get("r_05i",{}).get("row") \
				or state.otr.flags.get("718") != source.otr.flags.get("718"):
			return {}
		for key: String in clean.otr.flags:
			if key=="10:5" or key.to_int()<=714:
				clean.otr.flags[key] = initial.otr.flags.get(key,0)
	else:
		clean.otr = initial.otr
	return clean

static func _node(ref: Dictionary) -> String:
	return str(ref.get("source",""))+":"+str(ref.get("scene",""))

static func _fail(reason: String, evidence := []) -> Dictionary:
	return {"ok":false,"message":reason,"evidence":evidence}




# The guide and the atlas are bound to the same source table. A preview
# cannot enter the story. Run the expensive command interpreter only for
# a player-confirmed start, then require an exact match with this path.
static func project_choices(atlas,guide,hero:String,flags:Dictionary,previous:Dictionary)->Dictionary:
	var failure:={"ok":false,"message":"这条路线在当前进度下不可用。"}
	var root:int=guide._root(flags)
	var model=atlas._reachability
	var goal:String=atlas._entry_nodes.get(hero,"")
	if root<0 or model==null or goal.is_empty() or model._states!=guide._states:return failure
	var path:=_solve(model,guide,root,hero,goal,previous)
	if path.is_empty() or path[-1].to!=goal:return failure
	var choices:={}
	for edge:Dictionary in path:
		if edge.menu=="":continue
		if choices.has(edge.menu):return failure
		choices[edge.menu]=edge.row
	return {"ok":true,"hero":hero,"id":goal,"choices":choices,"steps":path.size()}
