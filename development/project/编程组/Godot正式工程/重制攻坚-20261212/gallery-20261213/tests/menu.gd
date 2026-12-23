var fx
var legacy_menu=false

func menu():
	legacy_menu=mode=="menuold"
	while not is_instance_valid(p) or not p.is_node_ready() or not p._title_data_initialized or title.startup_notice_active():await get_tree().process_frame
	await wait_ms(500)
	check("ready",p._available and p._title==title and p._overlay==null)
	fx=p._ui.get_node("InterfaceAudio")
	gallery=p._ui.gallery
	check("safe",p.request_age_mode(true) and p.all_ages_enabled())
	if not checks.safe:return
	var art=title.get_node("Artwork")
	var start=art.get_node("Menu/Button1")
	var flow=art.get_node("Menu/Button4")
	var collection=art.get_node("Menu/Button5")
	var otherwise=art.get_node("Menu/Button6")
	facts.tones=[]
	await over(otherwise)
	await wait_ms(390)
	var before=fx._played.get("hover",-1)
	var edge=InputEventMouseMotion.new()
	edge.position=start.get_global_transform_with_canvas()*Vector2(-10.,start.size.y*.5)
	edge.global_position=edge.position
	edge.relative=Vector2(1.,0.)
	if OS.get_environment("E5_REV")=="r06":get_tree().root.push_input(edge,true)
	if not legacy_menu:mark("move",{"motion":fx._last_motion,"time":Time.get_ticks_msec(),"hover":fx._last_hover})
	await over(start)
	if not legacy_menu:mark("hovered",{"motion":fx._last_motion,"time":Time.get_ticks_msec(),"hover":fx._last_hover,"over":start.is_hovered()})
	check("title_hover",start.is_hovered() and fx._played.get("hover",-1)>before)
	record_tone("hover","story")
	var entering=fx._played.get("hover",-1)
	await wait_ms(305)
	await over(start)
	check("stationary",entering==fx._played.get("hover",-1))
	await wait_ms(205)
	await over(flow)
	await wait_ms(155)
	await choose(flow,"paper","title_flow")
	await wait_ms(600)
	var nav=p._navigation
	var screen=nav._flow_screen
	check("flow_open",p._overlay==nav and screen.is_open())
	if not checks.flow_open:return
	var kyo=screen._route_buttons.kyo
	await choose(kyo,"page","flow_kyo")
	await wait_ms(420)
	check("picked_kyo",screen.active_page_id()=="kyo" and kyo.get_meta("selected",false) and not screen._route_buttons.common.get_meta("selected",false))
	check("kyo_caption",kyo.get_node("Caption").get_theme_color("font_color")==Color.WHITE)
	await flow_edge(kyo)
	await choose(screen.get_node("ReturnButton"),"back","flow_return")
	await wait_ms(390)
	check("closed_flow",p._overlay==null and title.is_visible_in_tree())
	if not checks.closed_flow:return
	p.request_progress_mode("cleared")
	while p.progress_mode_state().busy:await get_tree().process_frame
	await wait_ms(350)
	check("safe_cleared",p._available and p.progress_mode_state().active=="cleared" and p.request_age_mode(true) and p.all_ages_enabled())
	if not checks.safe_cleared:return
	await choose(collection,"paper","title_gallery")
	await wait_ms(510)
	check("cg",gallery.is_visible_in_tree() and p._overlay==gallery and gallery._tab=="cg" and gallery._all_ages)
	if not checks.cg:return
	await art_card("asuka",0,"明日香-1",["ORE01A","ORE01B"])
	if not legacy_menu:await duo_title()
	await art_card("kobato",1,"小鸠-2",["KOB02","KOB02A"])
	await gallery_filter("background")
	check_title("background",0,"背景-1","BG39")
	await gallery_filter("cutin")
	check_title("cutin",0,"切入图-1","CIN058")
	await press(button(gallery._content,"场景回想"))
	check("safe_recall",gallery._tab=="recall" and gallery._items.is_empty() and p.all_ages_enabled())
	await route("other")
	var shared=button(gallery._content,"共通与其他")
	check_rail(shared,"recall")
	await rail_pixels(shared,"recall")
	var ending=button(gallery._content,"结局鉴赏")
	if not ending:ending=button(gallery._content,"结局")
	await press(ending)
	check("shelf",gallery._tab=="shelf" and gallery.visible)
	if checks.shelf:
		if legacy_menu:await press(button(gallery._content,"山科京"))
		else:await choose(button(gallery._content,"山科京"),"page","ending_kyo")
		check("ending_kyo",gallery._shelf=="kyo")
		var selected_end=button(gallery._content,"山科京")
		check_rail(selected_end,"ending")
		await rail_pixels(selected_end,"ending")
	await wait_ms(210)

func over(b):
	var e=InputEventMouseMotion.new()
	e.position=b.get_global_transform_with_canvas()*(b.size*.5)
	e.global_position=e.position
	e.relative=Vector2(1.,0.)
	get_tree().root.push_input(e,true)
	await get_tree().process_frame
	await get_tree().process_frame

func record_tone(key,tag):
	var player=fx._bank.get(key)
	var at=fx._played.get(key,-1)
	var data={"key":key,"at":at,"tag":tag}
	if player:
		var stream=player.stream
		data.merge({"id":player.get_instance_id(),"pitch":player.pitch_scale,"db":player.volume_db,"polyphony":player.max_polyphony,"sample_rate":stream.mix_rate,"length":stream.get_length(),"path":stream.resource_path,"bus":str(player.bus),"playing":player.playing,"stream_sha":gallery._originals._sha(stream.data)})
		check("bus_"+tag,player.bus==&"FormalInterface" and stream.get_length()>0 and player.max_polyphony==1)
	if not legacy_menu:
		var spec={"hover":["hover",.59,-10.],"page":["hover",.71,-5.],"ok":["stamp",.97,-17.5],"paper":["back",1.17,-10.],"back":["back",1.,0.]}[key]
		check("mix_"+tag,player and data.path.ends_with("/"+spec[0]+".wav") and abs(data.pitch-spec[1])<.001 and abs(data.db-spec[2])<.01)
		var active=[]
		for cue in fx._bank:
			if fx._bank[cue].playing:active.append(cue)
		data["active"]=active
		check("single_"+tag,active.size()<=1 and (active.size()==0 or active[0]==key))
	facts.tones.append(data.duplicate())
	mark("tone",data)

func choose(b,key,tag):
	var before=fx._played.get(key,-1)
	tap(b)
	await get_tree().process_frame
	await get_tree().process_frame
	record_tone(key,tag)
	check("cue_"+tag,fx._played.get(key,-1)>before)
	await wait_ms(210)

func flow_edge(b):
	# Only inspect the left edge of the selected route on an empty all-ages profile.
	# No gallery pixels are accessed. Never save an image from this probe.
	if not p.all_ages_enabled() or p.progress_mode_state().active!="personal" or p._overlay!=p._navigation:return
	await RenderingServer.frame_post_draw
	var r=b.get_global_rect()
	var pixels=get_tree().root.get_texture().get_image()
	var found=Rect2i()
	var n=0
	for x in range(-7,11):
		for y in range(-4,int(b.size.y)+4):
			var c=pixels.get_pixel(int(r.position.x)+x,int(r.position.y)+y)
			if c.r>.52 and c.r>c.g*1.5 and c.r>c.b*1.35:
				if n==0:found=Rect2i(x,y,1,1)
				else:found=found.merge(Rect2i(x,y,1,1))
				n+=1
	facts.kyo={"box":rect(b),"stripe":[found.position.x,found.position.y,found.size.x,found.size.y],"pixels":n,"focused":b.has_focus()}
	mark("kyo",facts.kyo.duplicate())
	check("flow_stripe",found==(Rect2i(-4,6,6,48) if legacy_menu else Rect2i(0,0,5,60)) and n==found.get_area())

func check_rail(b,tag):
	if b==null:check("rail_"+tag,false);return
	var stripes=[]
	for c in b.get_children():
		if c is Panel and c.size.x<=8 and c.size.y>20 and c.is_visible_in_tree():
			var color=c.get_theme_stylebox("panel").bg_color
			if color.r>color.g*1.5:stripes.append([c.position.x,c.position.y,c.size.x,c.size.y])
	if not legacy_menu:
		var valid=true
		for k in ["normal","hover","pressed","hover_pressed","disabled"]:
			var style=b.get_theme_stylebox(k)
			valid=valid and style.border_width_left==5 and style.border_width_top==0 and style.border_width_bottom==0 and style.border_width_right==0 and style.border_color.to_html(false)=="bb4653" and style.bg_color.to_html(false)=="193857"
		check("all_states_"+tag,valid)
		var selected=b.get_theme_stylebox("normal")
		stripes.append([0.,0.,float(selected.border_width_left),b.size.y])
	var edge=[0.,0.,5.,b.size.y]
	if legacy_menu and tag!="ending":edge=[-4.,b.size.y*.1,6.,b.size.y*.8]
	var good=stripes.size()==1
	if good:
		for i in 4:
			if abs(stripes[0][i]-edge[i])>.01:good=false
	facts["stripe_"+tag]={"box":rect(b),"stripes":stripes,"focused":b.has_focus(),"fill":b.get_theme_stylebox("normal").bg_color.to_html()}
	mark("stripe_"+tag,facts["stripe_"+tag].duplicate())
	check("rail_"+tag,good and b.get_theme_stylebox("normal").bg_color.a>.9)

func filter_bar(key):
	var buttons=gallery._content.get_children().filter(func(c):return c is Button and c.visible and c.position.x>1000 and c.size.x==203)
	var position=["all","asuka","kyo","misaki","hiyoko","naru","ai","kobato","background","cutin","other"].find(key)
	if buttons.size()!=11:return null
	return buttons[position]

func gallery_filter(key):
	var b=filter_bar(key)
	if not b:check("filter_"+key,false);return
	await choose(b,"page","gallery_"+key)
	check("filter_"+key,gallery._view().filter==key and gallery._view().page==0)
	check_rail(filter_bar(key),key)
	await rail_pixels(filter_bar(key),key)
	if key=="asuka":
		var window=get_tree().root
		var original=window.size
		window.size=Vector2i(1024,768)
		await wait_ms(360)
		facts.scaled_window=[window.size.x,window.size.y]
		await rail_pixels(filter_bar(key),"asuka_80")
		window.size=original
		await wait_ms(360)
		check("scaled_and_restored",facts.scaled_window==[1024,768] and window.size==original)

func check_title(key,slot,expect,original):
	var tile=card(slot)
	if not tile or tile.disabled or gallery._items.size()<=slot or gallery._items[slot].variants.is_empty():
		check("available_"+key,false)
		return
	var item=gallery._items[slot]
	var labels=[]
	for c in tile.get_children():
		if c is Label:labels.append(c.text)
	var match_name=original if legacy_menu else expect
	facts["label_"+key]={"group":item.id,"title":item.get("title",""),"a11y":tile.accessibility_name,"labels":labels,"asset":item.variants[0].label}
	mark("label_"+key,facts["label_"+key].duplicate())
	check("title_"+key,(legacy_menu or item.get("title")==expect) and tile.accessibility_name==match_name and match_name in labels and item.variants[0].label==original)

func art_card(key,slot,expect,assets):
	await gallery_filter(key)
	check_title(key,slot,expect,assets[0])
	if key=="asuka":check_title("asuka_two",1,"明日香-2","ORE05A")
	else:check_title("kobato_one",0,"小鸠-1","KOB01")
	var tile=card(slot)
	if not tile or tile.disabled:return
	var item=gallery._items[slot]
	var group=item.id
	var asset_names=item.variants.map(func(row):return row.label)
	var safe=item.variants.all(func(row):return gallery._rating.allows_gallery_entry(row.id,"picture"))
	check("group_"+key,safe and asset_names==assets and not gallery._favorite(group))
	if not safe:return
	await choose(tile,"ok","open_"+key)
	var view=gallery._viewer
	check("opened_"+key,view and view.is_visible_in_tree() and not view._warning.visible and view._items[view._group].id==group)
	if not checks["opened_"+key]:return
	for i in 2:
		if i:
			send_key(KEY_DOWN)
			await wait_ms(250)
		var title_text=assets[i] if legacy_menu else expect
		var labels=view._bar.get_children().filter(func(n):return n is Label and n.visible).map(func(n):return n.text)
		var current_size=view._picture.texture.get_size()
		var source=item.variants[i].image.size
		facts[key+"_variant_"+str(i)]={"labels":labels,"accessible":view._picture.accessibility_name,"size":[current_size.x,current_size.y],"variant":view._variant}
		mark(key+"_variant_"+str(i),facts[key+"_variant_"+str(i)].duplicate())
		check(key+"_variant_"+str(i),title_text in labels and (legacy_menu or view._picture.accessibility_name==title_text) and view._variant==i and current_size==Vector2(source[0],source[1]) and gallery._highlights[group]==i)
	send_key(KEY_1)
	await wait_ms(240)
	check("source_size_"+key,view._source and is_equal_approx(view._zoom,1.) and view._picture.size==view._picture.texture.get_size())
	var heart=button(view._bar,"收藏原图")
	if not heart:check("heart_"+key,false);return
	heart.grab_focus()
	send_key(KEY_ENTER)
	await wait_ms(240)
	check("favorite_"+key,gallery._favorite(group))
	send_key(KEY_ESCAPE)
	await wait_ms(360)
	check("back_"+key,gallery._viewer==null and gallery.visible and gallery._view().picked==group and gallery._highlights.get(group)==1)
	await press(button(gallery._content,"只看收藏"))
	check("only_"+key,gallery._view().only and ids()==[group] and card(0) and card(0).accessibility_name==(assets[1] if legacy_menu else expect))
	await press(button(gallery._content,"只看收藏"))
	check("normal_"+key,not gallery._view().only and ids()[slot]==group)

func duo_title():
	var i=gallery._items.find_custom(func(item):return item.get("title")=="明日香·日和子-1")
	mark("duo",{"index":i})
	if i<0:
		check("duo",false)
		return
	await page(floori(i/9.))
	var tile=card(i%9)
	if not tile:check("duo",false);return
	for item in tile.get_children():
		if item is Label and item.text=="明日香·日和子-1":
			var px=item.get_theme_font_size("font_size")
			var width=item.get_theme_font("font").get_string_size(item.text,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x
			facts.duo={"slot":i,"font":px,"width":width,"available":item.size.x}
			check("duo",width<=item.size.x and tile.accessibility_name==item.text)
			return
	check("duo",false)
func rail_pixels(b,tag):
	# The checked area contains only paper, the selected marker and its navy fill.
	if b==null or not p.all_ages_enabled() or not gallery._all_ages or gallery._viewer!=null or p._overlay!=gallery:
		check("safe_pixels_"+tag,false)
		return
	await wait_ms(250)
	await RenderingServer.frame_post_draw
	var top_left=b.get_global_transform_with_canvas().origin
	var img=get_tree().root.get_texture().get_image()
	var counts=[]
	var ratio=img.get_width()/1280.
	var xr=roundi(top_left.x*ratio)
	var yr=roundi(top_left.y*ratio)
	var n=0
	var red=[]
	var blue=[]
	var colors={}
	var subpixels=[]
	var mixed=[]
	var bounds=[]
	var effective_height=0.
	var effective_width=0.
	for y in range(yr-4,yr+ceili(b.size.y*ratio)+4):
		var r=0
		var bl=0
		for x in range(-5,12):
			var c=img.get_pixel(xr+x,y)
			if x in [2,6]:
				var rgba=str(x)+"/"+c.to_html()
				colors[rgba]=colors.get(rgba,0)+1
			if c.to_html(false)=="bb4653":
				r+=1
				if x==2:red.append(y)
			if c.to_html(false)=="193857":
				bl+=1
				if x==6:blue.append(y)
		if ratio<1.:
			var sample=[]
			for x in range(-1,7):
				sample.append(img.get_pixel(xr+x,y).to_html(false))
			subpixels.append([y,sample])
			# Compare the two columns at a shared top/bottom edge. Linear blend
			# from their common focus ink (#36729c) toward the two fill colours.
			var red_c=img.get_pixel(xr+2,y)
			var blue_c=img.get_pixel(xr+6,y)
			if red_c.r-blue_c.r>.04:
				var ar=(red_c.r*255.-54.)/(187.-54.)
				var ab=(blue_c.b*255.-156.)/(87.-156.)
				effective_height+=(ar+ab)*.5
				bounds.append([y,ar,ab])
				if ar<.998 or ab<.998:
					mixed.append([y,ar,ab])
			if r>0:
				# Interior rows. The leftmost pixel blends with the external
				# focus line, the rightmost with the selected fill.
				var line_width=0.
				for x in range(5):
					var side=img.get_pixel(xr+x,y)
					var base_r=54. if x==0 else 25.
					line_width+=clampf((side.r*255.-base_r)/(187.-base_r),0.,1.)
				effective_width+=line_width
		counts.append([y,r,bl])
		n+=r
	facts["pixels_"+tag]={"raster":[img.get_width(),img.get_height()],"red_x2":red,"blue_x6":blue,"rgba":colors,"rows":counts,"red_count":n}
	mark("pixels_"+tag,{"x":xr,"y":yr,"red_count":n,"red_rows":red.size(),"blue_rows":blue.size(),"colors":colors})
	if ratio<1.:
		effective_width/=maxi(red.size(),1)
		facts.edges={"subpixels":subpixels,"mixed":mixed,"height":effective_height,"width":effective_width}
		mark("coverage",{"height":effective_height,"width":effective_width,"mixed":mixed,"reference":b.size.y*ratio})
		# Godot snaps the internal border to an integer raster edge.
		# Check the exact snapped right edge separately from its blended left edge.
		var nominal_left=top_left.x*ratio
		var nominal_right=(top_left.x+5.)*ratio
		var observed_left=xr+1.-(img.get_pixel(xr,red[0]).r*255.-54.)/(187.-54.)
		var observed_right=observed_left+effective_width
		facts.edges.nominal=[nominal_left,nominal_right]
		facts.edges.measured=[observed_left,observed_right]
		var measured=abs(nominal_left-observed_left)<.02 and abs(roundf(nominal_right)-observed_right)<.02 and abs(nominal_right-observed_right)<=.5
		var aligned=mixed.all(func(item):return abs(item[1]-item[2])<.024)
		facts.edges.bounds=bounds
		var complete=bounds[-1][0]-bounds[0][0]+1==bounds.size()
		for span in bounds:
			if span[0]!=bounds[0][0] and span[0]!=bounds[-1][0] and (span[1]<.998 or span[2]<.998):complete=false
		check("height_"+tag,red==blue and red.size()>0 and aligned and abs(effective_height-b.size.y*ratio)<.55 and red[-1]-red[0]+1==red.size())
		check("no_gap_"+tag,complete and abs(yr-bounds[0][0])<=1 and abs(yr+b.size.y*ratio-bounds[-1][0]-1.)<=1.)
		check("width_"+tag,measured and counts.all(func(row):return row[1]==0 or row[1]==3))
		mark("raster_bounds",{"first":bounds.front(),"last":bounds.back(),"nominal":facts.edges.nominal,"measured":facts.edges.measured})
	else:
		check("height_"+tag,red==blue and abs(red.size()-b.size.y)<1.01 and red[-1]-red[0]+1==red.size())
		check("width_"+tag,n==red.size()*5 and counts.all(func(row):return row[1]==0 or row[1]==5))


