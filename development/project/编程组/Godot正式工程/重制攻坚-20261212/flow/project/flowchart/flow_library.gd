extends RefCounted
## Read-only bridge to Navigation. Slot ids and source ids are never interchangeable.
const H := preload("res://formal/ui/h12.gd")
const GEO := preload("res://flowchart/flow_geometry.gd")
const SHORT := {"asuka":"明日香","kyo":"京","hiyoko":"日和子","naru":"鸣","ai":"亚衣","kobato":"小鸠","misaki":"美咲"}
const SOURCES := {"OT":"ot","OTV":"otv","OTR":"otr","OTA":"ota","Prelude":"prelude","NP":"np"}
const GLYPHS := {"required":"推荐","cg":"新 CG","story_score":"得分建议","story_required":"唯一必选"}
const PATH := "res://flowchart/art/"
const GREEN := Color("#297361")
const GOLD := Color("#94560a")
const BLUE := Color("#236399")
static var _cache := {}
var nav
var host

func bind(provider: Object) -> void:
	nav = provider
	host = nav.get_parent() if nav is Node else null

static func art(key: String, portrait := false) -> Texture2D:
	# r06/r08 marks are byte-identical to these full-size project imports.
	var folder := "routes/" if portrait else "source_logos/" if key in SOURCES.values() else "chapter_stickers/"
	var path := PATH + folder + key + ".png"
	if not _cache.has(path):
		if ResourceLoader.exists(path):
			_cache[path] = ResourceLoader.load(path, "Texture2D")
		elif OS.has_feature("editor") and FileAccess.file_exists(path):
			_cache[path] = ImageTexture.create_from_image(Image.load_from_file(path))
		else:
			return null
		var asset: Texture2D = _cache[path]
		if asset and not asset.has_mipmaps():
			var image := asset.get_image()
			if image and (not image.is_compressed() or image.decompress()==OK) and image.generate_mipmaps()==OK:
				_cache[path] = ImageTexture.create_from_image(image)
	return _cache[path]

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
	return cleared() or not item.locked

func entry(page: String) -> Dictionary:
	if not ready():
		return {}
	var atlas = nav._route_atlas
	var node: String = atlas._entry_nodes.get(page,"")
	if not allowed(node):
		return {}
	for placement: Dictionary in atlas._views[page].placements:
		if placement.node_id == node and placement.section_kind == "main":
			return {"page":page,"node_id":node,"slot_id":placement.slot_id,
				"title":nav._history.chapter_title(node), "number":placement.number}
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
	var slot: String = atlas.current_slot(page,node,nav._choice_proof,expanded())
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
	var frontier: Array = view.get("frontier_slot_ids",[])
	var slots: Array[Dictionary] = []
	var drafts := {}
	var seen := {}
	for raw: Dictionary in section.items:
		if raw.locked:
			var first: bool = section.kind == "main" and int(raw.row) == 0
			if first or raw.get("keep_visible_when_locked",false) or frontier.has(raw.slot_id):
				slots.append({"slot_id":raw.slot_id,"locked":true,"row":raw.row,"column":raw.column,
					"age_locked":raw.get("age_locked",false)})
			continue
		var slot := raw.duplicate(false)
		# The official provider may expose destination ids only for read or available actions.
		var targets: Array[Dictionary] = []
		for dst: Dictionary in slot.get("route_targets",[]):
			if allowed(dst.node_id):
				targets.append(dst)
		for cross: Dictionary in view.get("cross_links",[]):
			if cross.from_slot == slot.slot_id and allowed(cross.to_node) and not targets.any(
					func(t: Dictionary) -> bool: return t.view == cross.to_page and t.node_id == cross.to_node):
				targets.append({"view":cross.to_page,"node_id":cross.to_node})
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

func story_flags(state: Dictionary, index: int) -> Dictionary:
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
	if not item.get("enabled",true):
		return result
	var kind: String = nav.story_choice_recommendations(reference).get(row,"")
	if kind == "neutral" and nav._guide_cg != null and nav._guide_profile.is_valid() and nav._guide_progress_mode.is_valid() and nav._guide_visited.is_valid():
		if nav._guide_cg.has_new_cg(id,row,nav._guide_profile.call(),nav._guide_progress_mode.call(),nav._guide_visited,host):
			kind = "cg"
	if GLYPHS.has(kind):
		result.guide_kind = kind
		result.recommended = true
	return result

