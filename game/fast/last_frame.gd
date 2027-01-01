extends CanvasLayer
## The film and the final picture need not share a parent. Cover the
## entire output (including the widescreen edges) across that handoff.
const SLOT:=&"wingless_end_dissolve"
var _black:ColorRect
var _ticket:=0
var _key:=""
var _tween:Tween
var _window:Window

static func acquire(node:Node,key:String):
	var viewport:=node.get_window()
	if viewport.has_meta(SLOT):
		var old=viewport.get_meta(SLOT)
		if is_instance_valid(old):
			if old._key==key:
				old.cancel_pending()
				return old
			old.release()
	var card:=new()
	card._key=key
	card._window=viewport
	node.get_node("/root/WinglessBoot").add_child(card)
	viewport.set_meta(SLOT,card)
	return card

func _ready()->void:
	layer=122
	_black=ColorRect.new()
	_black.mouse_filter=Control.MOUSE_FILTER_IGNORE
	_black.color=Color(0.,0.,0.,0.)
	add_child(_black)
	_window.size_changed.connect(_fit)
	_fit()

func _fit()->void:
	var extent:=preload("res://formal/hd_frame.gd").bounds(self).size
	_black.position=(Vector2(1280,960)-extent)*.5-Vector2.ONE
	_black.size=extent+Vector2(2,2)

func cover(opacity:float)->void:
	_black.color.a=clampf(opacity,0.,1.)

func cancel_pending()->void:
	_ticket+=1
	if _tween!=null and _tween.is_valid():_tween.kill()

func leave_film(wait_for_fin:bool)->void:
	cancel_pending()
	cover(1.)
	var id:=_ticket
	if wait_for_fin:
		# The original scene can have a post-credit coda or a profile write.
		# Never wait indefinitely for a FIN which the story has not earned.
		await get_tree().create_timer(.30).timeout
		if id!=_ticket or not is_inside_tree():return
	reveal(.42)

func unveil_photo()->void:
	cancel_pending()
	cover(1.)
	var id:=_ticket
	if DisplayServer.get_name()!="headless":await RenderingServer.frame_post_draw
	else:await get_tree().process_frame
	if id==_ticket and is_inside_tree():reveal(.68)

func reveal(seconds:float)->void:
	_tween=create_tween()
	_tween.tween_method(cover,_black.color.a,0.,seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_tween.tween_callback(release)

func release()->void:
	if is_queued_for_deletion():return
	_ticket+=1
	hide()
	if _window.has_meta(SLOT) and _window.get_meta(SLOT)==self:_window.remove_meta(SLOT)
	queue_free()
