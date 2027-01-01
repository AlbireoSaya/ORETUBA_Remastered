extends RefCounted
## Read-only bridge to Navigation. Slot ids and source ids are never interchangeable.
const H := preload("res://formal/ui/h12.gd")
const GEO := preload("res://flowchart/flow_geometry.gd")
const SHORT := {"asuka":"明日香","kyo":"京","hiyoko":"日和子","naru":"鸣","ai":"亚衣","kobato":"小鸠","misaki":"美咲"}
const SOURCES := {"OT":"ot","OTV":"otv","OTR":"otr","OTA":"ota","Prelude":"prelude","NP":"np"}
const GLYPHS := {"required":"推荐","cg":"新 CG","branch_cg":"分支 CG","story_score":"得分建议","story_required":"唯一必选"}
const BUNDLE := "folded-common"
const JOINT := "OT:s04_05i.sob"
const ORIGIN := {"OT":"本篇","OTR":"R 版","OTV":"PSV","OTA":"后日谈","NP":"NavelPlus","Prelude":"前奏诗"}
const GREEN := Color("#297361")
const GOLD := Color("#94560a")
const BLUE := Color("#236399")

var nav
var host

func bind(provider: Object) -> void:
	nav = provider
	host = nav.get_parent() if nav is Node else null

static func art(key: String, _portrait := false) -> Texture2D:
	return H.sticker(key)

static func source(node_id: String) -> String:
	return SOURCES.get(node_id.get_slice(":",0),"common")

static func sticker(card: Dictionary) -> String:
	if card.get("locked",true):
		return ""
	var key := source(card.get("node_id",""))
	return card.get("chapter_sticker","common" if key == "ot" else key)

static func chapter_no(card: Dictionary) -> String:
	return "%03d" % int(card.number) if card.has("number") else ""

func player_available() -> bool:
	return is_instance_valid(host) and host.has_method("request_progress_mode")

func cg_label() -> String:
	return GLYPHS["branch_cg" if cleared() else "cg"]

func cleared() -> bool:
	return nav.cleared_catalog_available()

func expanded() -> bool:
	return nav.cleared_catalog_expanded()

func ready() -> bool:
	return nav != null and nav._flow_can_locate() and nav._route_atlas != null

func allowed(node: String) -> bool:
	if node.is_empty() or nav._age_chapter_locked(node):
		return false
	var item: Dictionary = nav._history.route_slot(node)
	if nav._age_chapter_locked(str(item.get("entry_id",""))):
		return false
	return cleared() or not item.locked or nav.mapped_entry(node)

func entry(page: String) -> Dictionary:
	if not ready():
		return {}
	var atlas = nav._route_atlas
	var node: String = atlas._entry_nodes.get(page,"")
	if node.is_empty():
		return {}
	for placement: Dictionary in atlas._views[page].placements:
		if placement.node_id == node and placement.section_kind == "main":
			return {"page":page,"node_id":node,"slot_id":placement.slot_id,
				"title":nav._history.chapter_title(node) if allowed(node) else "尚未解锁", "number":placement.number}
	return {}

# The legacy chapter directory's first view need not contain this exact node
# in the route atlas. Never send a bookmark to a different scene as a substitute.
func page_for(page: String, node: String) -> String:
	var atlas = nav._route_atlas
	if not page.is_empty() and atlas.contains_chapter(page,node):
		return page
	var suggested: String = nav._history.route_canonical_page(node)
	if not page.is_empty() and page!=suggested:
		return ""
	if atlas.contains_chapter(suggested,node):
		return suggested
	var owner: String = atlas._chapter_stickers.get(node,"")
	if atlas.contains_chapter(owner,node):
		return owner
	for tab: Dictionary in atlas.pages:
		if atlas.contains_chapter(tab.id,node):
			return tab.id
	return ""

func locate(page: String, node: String) -> Dictionary:
	if not ready() or not allowed(node):
		return {}
	var atlas = nav._route_atlas
	page = page_for(page,node)
	if page.is_empty():
		return {}
	var slot: String = atlas.current_slot(page,node,nav._choice_proof,true)
	if slot.is_empty():
		# This operation can discard incompatible graph-only drafts. Never redirects live gameplay.
		slot = atlas.locate_chapter(page,node,nav._choice_proof)
	if slot.is_empty():
		return {}
	return {"page":page,"slot_id":slot}

func section_list(projection: Dictionary) -> Array[Dictionary]:
	var by_id := {}
	for placement: Dictionary in projection.get("placements",[]):
		by_id.get_or_add(placement.get("section_id","main"),[]).append(placement)
	var result: Array[Dictionary] = []
	for s: Dictionary in projection.get("sections",[{"id":"main","kind":"main","label":"本篇"}]):
		var items: Array = by_id.get(s.id,[])
		var unlocked := items.filter(func(card: Dictionary) -> bool: return not card.locked)
		var main: bool = s.kind == "main"
		# Neither title, source illustration nor chapter count is exposed for a locked side story.
		var open: bool = main or not unlocked.is_empty()
		var key := ""
		if open:
			key = projection.id if main else source(str(unlocked[0].get("node_id","")))
		var caption := "本篇" if main else str(s.label) if open else "尚未解锁"
		result.append({"id":s.id,"kind":s.kind,"locked":not open,"label":caption,"key":key,
			"count":unlocked.size(),"items":items})
	return result

func projection_for(view: Dictionary, section: Dictionary) -> Dictionary:
	var all_edges := {}
	var slots: Array[Dictionary] = []
	var drafts := {}
	var seen := {}
	for raw: Dictionary in section.items:
		if raw.locked:
			slots.append({"slot_id":raw.slot_id,"locked":true,"row":raw.row,"column":raw.column,
				"number":raw.get("number",0),"age_locked":raw.get("age_locked",false)})
			continue
		var slot := raw.duplicate(false)
		var targets: Array[Dictionary] = []
		if view.id=="common" and section.id=="main" and int(slot.get("number",0))>166:
			for dst: Dictionary in slot.get("route_targets",[]):
				if dst.view not in SHORT or dst.node_id!=slot.get("node_id",""):continue
				var entrance:Dictionary=entry(dst.view)
				var id:String=entrance.get("node_id","")
				if not id.is_empty() and allowed(id):
					targets.append({"view":dst.view,"node_id":id,"slot_id":entrance.slot_id})
				elif allowed(dst.node_id):
					targets.append(dst)


		slot["route_targets"] = targets
		for option: Dictionary in slot.get("choice_options",[]):
			if option.get("trial",false):
				drafts[option.menu_id] = option.id
		seen[slot.node_id] = slot
		slots.append(slot)
	for slot: Dictionary in slots:
		for option: Dictionary in slot.get("choice_options",[]):
			var target: String = option.get("display_target","")
			if drafts.has(option.menu_id) and seen.has(target) and target != slot.node_id:
				var other: Dictionary = seen[target]
				if other.get("trial_state","") != "test":
					other["trial_state"] = "test" if option.get("trial",false) else "bypass"
	slots.sort_custom(func(a: Dictionary,b: Dictionary) -> bool:
		return a.row < b.row if a.row != b.row else a.column < b.column)
	var chart := view.duplicate(false)
	chart.placements = slots
	# Keep every branch, including those with no traversal. The card projection
	# above has removed all identifying data from locked nodes.
	for kind: String in ["links","frontier_links","catalog_links"]:
		chart[kind] = view.get(kind,[]).duplicate(false)
		for link: Dictionary in chart[kind]:
			all_edges[[link.from_slot,link.to_slot]] = true
	if nav._route_atlas != null:
		for link: Dictionary in nav._route_atlas._views[view.id].edges:
			if link.from.section_id != section.id or all_edges.has([link.from.slot_id,link.to.slot_id]):
				continue
			chart.frontier_links.append({"from_slot":link.from.slot_id,"to_slot":link.to.slot_id})
	return chart

# A projection omits choices hidden by temporary drafts. Rank the actual read
# records against the unfiltered atlas, then locate only the winning chapter.
func latest_read(page: String, section: Dictionary) -> String:
	if nav._route_atlas==null or not nav._route_atlas._views.has(page):
		return ""
	var local := {}
	var other := {}
	var wanted: String = section.get("id","")
	var placements: Array = nav._route_atlas._views[page].placements
	if section.get("kind")=="history" and not section.items.is_empty():
		for card: Dictionary in placements:
			if card.slot_id==section.items[0].slot_id:
				wanted=card.section_id
				break
	for card: Dictionary in placements:
		if card.section_id==wanted:
			local[card.node_id]=true
		else:
			other[card.node_id]=true
	# Prefer this part per the original chapter selector. If it has no admitted
	# history, retain the route-wide fallback (including attached side stories).
	for candidates: Dictionary in [local,other]:
		while not candidates.is_empty():
			var node: String = nav._history.latest_read_chapter(candidates)
			if node.is_empty():
				break
			if allowed(node):
				return node
			candidates.erase(node)
	return ""

func nearest_read(section: Dictionary) -> String:
	var candidates := {}
	for c: Dictionary in section.items:
		if not c.locked and c.get("preview_read",false):
			candidates[c.node_id] = c.slot_id
	if candidates.is_empty():
		return ""
	return candidates.get(nav._history.latest_read_chapter(candidates),"")

func story_flags(state: Dictionary, index: int, menu_hints: Variant=null) -> Dictionary:
	var result := {"visited":false, "recommended":false, "guide_kind":""}
	var options: Array = state.get("options",[])
	if nav == null or index < 0 or index >= options.size() or (player_available() and host._replay_projection_active()):
		return result
	var reference: Dictionary = host._reference(state) if player_available() else state.get("reference",state)
	var item: Dictionary = options[index]
	var native: String = item.get("id","")
	var id := "%s:%s@%s" % [reference.get("source",""),reference.get("scene",""),reference.get("step","")]
	var row := native.replace("row:", "row-") if id.begins_with("Prelude:") else native
	if native.is_empty() or (player_available() and host.age_reference_locked(reference)):
		return result
	result.visited = nav._choice_proof.was_chosen(id,row)
	var last: String = nav._choice_proof.selected_row(id)
	result["selected"] = (last==row) if not last.is_empty() else result.visited
	if nav.flow_guide_hero().is_empty():return result
	if not item.get("enabled",true):
		return result
	var hints: Dictionary = menu_hints if menu_hints is Dictionary else nav.story_choice_recommendations(reference)
	var kind: String = hints.get(row,"")
	result["route_hint"] = kind
	if kind=="required" and nav._route_atlas!=null:
		for page:Dictionary in nav._route_atlas.pages:
			if page.id==nav.flow_guide_hero():
				result["target"]=page.label
				break
	result.recommended = kind in ["required","story_score","story_required"]
	if not nav.flow_guide_hero().is_empty() and nav._guide_cg != null and nav._guide_profile.is_valid() and nav._guide_progress_mode.is_valid() and nav._guide_visited.is_valid():
		var mode: String=nav._guide_progress_mode.call()
		if mode==nav._history.progress_mode:
			var flags: Dictionary = nav._guide_profile.call() if nav._guide_cg.needs_flags(id, row, mode) else {}
			var mark: String = nav._guide_cg.choice_hint(id, row, flags, mode, nav._guide_visited, host, result)
			if not mark.is_empty():kind=mark
	if GLYPHS.has(kind):
		result.guide_kind = kind
	return result

func boundary(page: String, section: String) -> Dictionary:
	if not ready() or nav.guide_state.display_mode(page,section) == "none":
		return {}
	var cut := 0
	var start := 0
	var at := ""
	var origin: String = nav._route_atlas._entry_nodes.get(page,"")
	for placement: Dictionary in nav._route_atlas._views[page].placements:
		if placement.section_id != section:
			continue
		if placement.node_id == JOINT:
			cut = placement.number
			at = placement.slot_id
		if placement.node_id == origin:
			start = placement.number
	if page == "common":
		start = cut+1
	if cut < 1 or start <= cut:
		return {}
	return {"cut":cut,"start":start,"at":at,"bridge":start-cut-1}

func fold_graph(chart: Dictionary, section: Dictionary, destination: String) -> String:
	var page: String = chart.id
	var span := boundary(page,section.id)
	if span.is_empty():
		return "none"
	var mode: String = nav.guide_state.display_mode(page,section.id)
	for slot: Dictionary in chart.placements:
		if slot.slot_id == span.at:
			slot["joint"] = page != "common"
		if slot.slot_id == destination and mode != "expanded":
			if slot.number <= span.cut:
				mode = "expanded"
			elif slot.number < span.start:
				mode = "middle"
			nav.guide_state.fold(page,mode)
	if mode == "expanded":
		return mode
	var hidden := {}
	var group := {"slot_id":BUNDLE,"node_id":"","locked":false,"bundle":true,"column":0,"row":-1,
		"bridge":span.bridge,"middle":mode=="middle","inside":false,"title":"共通线","passed":nav.guide_state.phase==2}
	var visible: Array[Dictionary] = [group]
	for slot: Dictionary in chart.placements:
		if slot.number <= span.cut or (mode != "middle" and slot.number < span.start):
			hidden[slot.slot_id] = true
			if slot.get("current",false):
				group.inside = true
		else:
			visible.append(slot)
	chart.placements = visible
	var seen := {}
	for kind: String in ["links","frontier_links","catalog_links"]:
		var reduced: Array[Dictionary] = []
		for link: Dictionary in chart[kind]:
			if hidden.has(link.to_slot):
				continue
			if hidden.has(link.from_slot):
				if seen.has(link.to_slot):
					continue
				seen[link.to_slot] = true
				reduced.append({"from_slot":BUNDLE,"to_slot":link.to_slot})
			else:
				reduced.append(link)
		chart[kind] = reduced
	return mode
