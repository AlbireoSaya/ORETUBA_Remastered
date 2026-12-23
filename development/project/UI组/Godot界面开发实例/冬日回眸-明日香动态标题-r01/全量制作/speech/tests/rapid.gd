extends RefCounted
# Key-repeat while frozen, explicit selection, and the actual panel transform.
const A := "portrait:hiy_c14x"
const B := "portrait:hiy_c12x"
const C := "portrait:hiy_c10x"
const DEMO := "portrait:hiy07c"
var rows := {}
var g
var h
var preview:PackedByteArray
func check(value:bool,what:String)->void:
	h.check(value,"Arm control "+what)
func record(name:String,selected:String,shown:String,keep:=false)->String:
	var s:Dictionary=h.state()
	var f:Dictionary=s.stage
	check(s.paused and s.id==selected and f.ready and f.id==shown,name+" selection")
	check(f.target==selected and f.pose_pending==(selected!=shown),name+" pending")
	var img:Image=h.root.get_texture().get_image()
	check(img.get_size()==Vector2i(1080,810),name+" client")
	var box:=Rect2i(285,87,774,580)
	var piece:=img.get_region(box)
	piece.convert(Image.FORMAT_RGB8)
	var ctx:=HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	preview=piece.get_data()
	ctx.update(preview)
	var pixels:=ctx.finish().hex_encode()
	var rec:={"state":s,"preview":pixels,"rect":[285,87,774,580],"full":h.stamp()}
	if keep:h.snap("arm-"+name,rec,img)
	rows[name]=rec
	return pixels
func click(logical:Vector2)->void:
	var point:Vector2=h.root.get_final_transform()*logical
	var move:=InputEventMouseMotion.new()
	move.position=point
	move.global_position=point
	Input.parse_input_event(move)
	await h._frames()
	for flag in [true,false]:
		var event:=InputEventMouseButton.new()
		event.button_index=MOUSE_BUTTON_LEFT
		event.pressed=flag
		event.position=point
		event.global_position=point
		Input.parse_input_event(event)
		await h._frames(2)
func reset(id:String)->void:
	check(h.main.gallery_choose("portrait:ban01"),"neutral")
	await h._frames()
	check(h.main.gallery_choose(id),id)
	await h._frames(2)
func expression_delta(before:PackedByteArray,after:PackedByteArray,mixed:PackedByteArray)->Dictionary:
	var hist:={}
	var strong:=0
	var wrong:=0
	var maximum:=0
	for i in range(0,before.size(),3):
		var tone:=0
		var contrast:=0
		for j in range(i,i+3):
			tone=maxi(tone,absi(before[j]-mixed[j]))
			contrast=maxi(contrast,absi(before[j]-after[j]))
		hist[tone]=hist.get(tone,0)+1
		maximum=maxi(maximum,tone)
		if contrast>=48:
			strong+=1
			if tone*2>=contrast:wrong+=1
	return {"max_abs":maximum,"histogram":hist,"strong":strong,"wrong_side":wrong}
func pure_steps(id:String,start:int,stop:int)->Array:
	await reset(id)
	var images:Array=[]
	for i in range(1,stop+1):
		await h.key(KEY_PERIOD,1)
		if i>=start:images.append(record("pure-"+id.trim_prefix("portrait:")+"-"+str(i),id,id))
	return images
func run(host)->Dictionary:
	h=host
	h.main.action("gallery")
	g=h.main.get_node("Gallery")
	await h._frames(4)
	await h.key(KEY_F4)
	await reset(DEMO)
	var base:=record("open",DEMO,DEMO,true)
	await h.key(KEY_H)
	record("full",DEMO,DEMO,true)
	check(h.state().full and g._surface.position==Vector2.ZERO,"H expands")
	await h.key(KEY_H)
	check(base==record("returned",DEMO,DEMO),"H restores every preview byte")
	check(not h.state().full,"panel shown")
	var direct_refs:=await pure_steps(A,1,8)
	direct_refs.append_array(await pure_steps(C,9,9))
	await reset(B)
	record("pure12",B,B,true)
	var neutral:=preview
	await reset(C)
	var pure_c:=record("pure10",C,C)
	await reset(A)
	var pure_a:=record("pure14",A,A,true)
	var first:=preview
	await h.key(KEY_LEFT,1)
	var one:=record("left1",B,B,true)
	var residual:=expression_delta(first,neutral,preview)
	# Expression-only mode deliberately keeps the new drawing outside the registered box.
	# Count every changed shade and check the dark strokes still belong to the initial face.
	check(rows.left1.state.stage.expression_mix<0.001 and residual.strong>0 and residual.wrong_side==0,"paused first expression")
	check(residual.max_abs<=5,"feathered margin exceeded the measured 1080x810 envelope")
	await h.key(KEY_LEFT,1)
	var two:=record("left2",C,C,true)
	check(two==pure_c and two!=pure_a,"third selection is whole")
	await reset(A)
	await click(Vector2(211,385))
	var choices: Array=[]
	var chosen := -1
	for item:Dictionary in g.book.choices:
		if item.id==C:chosen=choices.size()-int(g.book.start)
		choices.append(item.id)
	check(g.book.level==4 and chosen>=0 and chosen<6,"C10X in expression list")
	if chosen>=0 and chosen<6:
		await click(Vector2(173,517+73*chosen))
		var direct:=record("direct",C,A,true)
		check(direct==pure_a and absf(float(rows.direct.state.stage.pose_wait)-0.150)<0.00001,"150ms fresh wait")
		for step in range(1,10):
			await h.key(KEY_PERIOD,1)
			var tag:="step%d"%step
			var step_pixels:=record(tag,C,C if step==9 else A,step>=8)
			check(step_pixels==direct_refs[step-1],tag+" byte-exact direct selection")
			var wait_left:=maxf(0.0,0.15-float(step)/60.0)
			check(absf(float(rows[tag].state.stage.pose_wait)-wait_left)<0.00001,tag+" delay")
			check(absf(float(rows[tag].state.t)-float(step)/60.0)<0.00001,tag+" clock")
			check(rows[tag].state.stage.expression_mix>=0.999,tag+" no expression mix")
	h.main.gallery_command("back")
	await h._frames(4)
	check(h.state().is_empty(),"left")
	return {"choices":choices,"selected_slot":chosen,"steps":rows,"ok":h.errors.is_empty(),"expression_delta":residual,"first_step_exact":one==pure_a}

