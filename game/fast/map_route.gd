extends RefCounted
## A guide plan has no bookmarks, play-history receipts, gallery flags or visit ids.
## Check it against the actual player's opening flags before projecting any card.
const JOINT_MENU := "OT:s04_05i.sob@native-choice-21940"

static func reachable(nav,hero:String) -> bool:
	if nav._guide==null or not nav._guide_context.is_valid():return false
	var guide=nav._guide
	var route:int=guide._routes.find(hero)
	var root:int=guide._root(nav._guide_context.call())
	return route>=0 and root>=0 and root<guide._endings.size() and (guide._endings[root] & (1<<route))!=0

static func trace_plan(atlas, guide, hero: String, flags: Dictionary, rows: Dictionary) -> Dictionary:
	if not rows.has(JOINT_MENU) or atlas==null or guide==null or not atlas._entry_nodes.has(hero):
		return {}
	var graph=atlas._reachability
	if graph==null or hero not in graph._routes or rows.size()>graph.menus.size():return {}
	var root: int = guide._root(flags)
	var bit: int = 1 << graph._routes.find(hero)
	if root < 0 or root >=graph._states.size() or (guide._endings[root] & bit)==0:return {}
	var target: String = atlas._entry_nodes[hero]
	var consumed := {}
	var nodes := {}
	var at := root
	# The source model is topologically ordered. Every chosen arc decreases at.
	while true:
		var state: Array = graph._states[at]
		var node: String = graph._chapters[int(state[0])]
		nodes[node]=true
		if node==target:
			if consumed!=rows or (guide._endings[at] & bit)==0:return {}
			return {"hero":hero,"entry":target,"rows":consumed,"nodes":nodes,"root":root,"state":at}
		var next := -1
		for arc: Array in state[2]:
			var index:=int(arc[1])
			if index>=0:
				var menu: String = graph.menus[index]
				var option: String = "row-%d" % int(arc[2])
				if rows.get(menu)!=option:continue
				consumed[menu]=option
			if next!=-1 and next!=int(arc[0]):return {}
			next=int(arc[0])
		if next<0 or next>=at or (guide._endings[next] & bit)==0:return {}
		at=next
	return {}

static func project(nav) -> void:
	var atlas=nav._route_atlas
	var saved=nav.guide_state
	var hero:String=nav.flow_guide_hero()
	if atlas==null:return
	if saved.mapped.is_empty() or nav._guide==null or not nav.can_apply_guide(hero) or not nav._guide_context.is_valid():
		atlas.itinerary={}
		return
	var flags:Dictionary=nav._guide_context.call()
	var prior:Dictionary=atlas.itinerary
	if not prior.is_empty() and prior.hero==hero and prior.rows==saved.mapped and nav._guide._root(flags)==prior.root:
		return
	atlas.itinerary=trace_plan(atlas,nav._guide,hero,flags,saved.mapped)

static func mark_branches(states: Dictionary, proof, rows: Dictionary) -> void:
	var positive := {}
	for menu: String in rows:
		var options: Dictionary = proof._group_options(menu)
		if not options.has(rows[menu]):continue
		for key: String in options:
			var opt: Dictionary = options[key]
			var dst: String = opt.get("display_target",opt.get("target",""))
			if dst.is_empty() or dst==opt.get("display_node",menu.get_slice("@",0)):continue
			if key==rows[menu]:
				positive[dst]="chosen"
			else:
				states[dst]="not_chosen"
	states.merge(positive,true)

# A chapter's recommendation is about reaching the selected good ending from
# the start. An incompatible earlier playthrough must not erase later hints.
# In-story prompts keep their original, position-dependent classifier.
static func map_hints(nav) -> Dictionary:
	var hero:String=nav.flow_guide_hero()
	var guide=nav._guide
	var atlas=nav._route_atlas
	if guide==null or hero.is_empty() or atlas==null or not atlas._entry_nodes.has(hero) or not nav._guide_context.is_valid():return {}
	var flags:Dictionary=nav._guide_context.call()
	var root:int=guide._root(flags)
	var route:int=guide._routes.find(hero)
	if root < 0 or route < 0 or (guide._endings[root] & (1 << route))==0:return {}
	var result:Dictionary=guide.recommend(hero,{},"",flags,{}).duplicate(false)
	# A menu can be forced under the present flags and still be the decisive
	# route split. Use the route's unique source option, never a neutral detour.
	var required:Dictionary=atlas._views[hero].allowed
	for menu: String in required:
		if not menu in atlas._reachability.menus or required[menu].size()!=1 or guide._neutral_menus.has(menu):continue
		var option: String = str(required[menu][0])
		if result.has(menu) and not result[menu].has(option):continue
		result[menu]={option:"required"}
	return result
