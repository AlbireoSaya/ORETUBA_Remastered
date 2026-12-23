extends RefCounted
## Present the source replay and skip rows without changing their controller,
## slot order, keyboard targets, or source confirmation codes.
const H := preload("res://formal/ui/h12.gd")
const DataPaths := preload("res://formal/data_paths.gd")

static func replay_caption(gallery, slot: Dictionary) -> String:
	if not slot.get("unlocked",false):
		return "未解锁"
	if not slot.get("enabled",false):
		return "暂不可播放"
	# The source offers raw scene IDs. Only obtain the reader-facing title for
	# admitted slots whose gallery gate, scene and original menu action agree.
	if gallery._originals.configure(DataPaths.root()):
		var scene := str(slot.label).to_lower()+".sob"
		var row: Dictionary = gallery.recall_entry("recall:OT:"+scene)
		var gate: Array = row.get("title_gate",[])
		if gate.size()==3 and int(gate[0])==slot.page and int(gate[1])==slot.index and int(gate[2])==slot.H699_action:
			return row.label
	return "场景回想"

static func layout(panel: Panel, scroll: ScrollContainer, prompt: Label, rows: Container, gallery_page: int) -> void:
	var gallery := gallery_page >= 0
	var top := 94. if gallery else 155.
	var content := minf(rows.get_minimum_size().y+10.,780.)
	var height := top+content+30.
	H.rect(panel,292,(960.-height)*.5,696,height)
	H.rect(scroll,45,top,632,content)
	var veil := ColorRect.new()
	veil.name = "StoryPaper"
	panel.add_child(veil)
	panel.move_child(veil,0)
	H.rect(veil,-panel.position.x,-panel.position.y,1280,960)
	veil.mouse_filter = Control.MOUSE_FILTER_STOP
	H.veil(veil)
	var paper := ColorRect.new()
	veil.add_child(paper)
	paper.position = panel.position
	paper.size = panel.size
	H.sheet(paper,2,H.PAPER,8,19,45)
	H.pic(paper,H.icon("quill",62),Rect2(40,29,33,33),H.RED)
	var title := "本篇回想" if gallery else "已读场景"
	H.label(paper,title,Rect2(85,19,169,54),32,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,3).name="Heading"
	H.label(paper,"Memories" if gallery else "Skip scene",Rect2(251,26,220,44),20,H.RED,"roman",HORIZONTAL_ALIGNMENT_LEFT,1)
	var rule := ColorRect.new()
	paper.add_child(rule)
	rule.color=H.RULE
	rule.mouse_filter=Control.MOUSE_FILTER_IGNORE
	H.rect(rule,42,79,612,1)
	if gallery:
		H.rect(prompt,462,23,188,46)
		prompt.text = "%02d  /  02" % (gallery_page+1)
		prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		H.font(prompt,22,H.MUTED,"georgia")
	else:
		H.rect(prompt,45,85,606,60)
		prompt.text = "跳过已经读过的本场剧情？"
		prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		H.font(prompt,25,H.INK)
	prompt.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	for b: Button in rows.get_children():
		b.alignment = HORIZONTAL_ALIGNMENT_CENTER
		b.accessibility_name = b.text
		if b.disabled:
			b.mouse_default_cursor_shape=Control.CURSOR_ARROW
			b.focus_mode=Control.FOCUS_NONE
