"""B fixed overlay. Preserve portrait02 admissions, registration and delivered raster size."""
from profile import *
assert len(sys.argv)==2
rev=sys.argv[1]
stock=base()
f='formal/portrait_reuse.gd';t=stock[f].decode()
def sub(old,new):
 global t
 assert t.count(old)==1,old
 t=t.replace(old,new)
def cut(start,stop,replacement):
 global t
 at=t.index(start);end=t.index(stop,at+1)
 t=t[:at]+replacement+t[end:]
# LRU keeps at most the same four results. Hits maintain priority for active actors.
sub('\t\t\treturn cached\n','\t\t\tif _recent.back() != cached:\n\t\t\t\t_recent.erase(cached)\n\t\t\t\t_touch(cached)\n\t\t\treturn cached\n')
sub('\t_recent.push_back(result)\n','\t_touch(result)\n\treturn result\n\n\nstatic func _touch(result: Texture2D) -> void:\n\t_recent.push_back(result)\n')
sub('\t\t_recent.pop_front()\n\treturn result','\t\t_recent.pop_front()')
sub('if _recent.back() != cached:', 'if _recent.is_empty() or _recent.back() != cached:')
sub('static func _read(store: Variant, part: Dictionary) -> Texture2D:', '''static func _read(store: Variant, part: Dictionary, mixing: bool) -> Variant:''')
sub('var loaded: Texture2D','var loaded: Variant')
sub('loaded = ImageTexture.create_from_image(png)','loaded = png if mixing else ImageTexture.create_from_image(png)')
sub('''\t\tif part.has("patch"):
''','''\t\tif mixing:
\t\t\t# These inputs were formerly uploaded and immediately read back.
\t\t\t# Resolve the very same validated raster while it is still on the CPU.
\t\t\tloaded = store._composition_source(main)
\t\t\tif loaded == null:
\t\t\t\treturn null
\t\t\tif part.has("patch"):
\t\t\t\tvar patch: Dictionary = store.canonical_part(part.patch.sha256)
\t\t\t\tif patch.is_empty():
\t\t\t\t\treturn null
\t\t\t\tvar tile: Image = store._decoded_part(patch)
\t\t\t\tvar r: Array = part.patch_rect
\t\t\t\tvar start := Vector2i(r[0],r[1])
\t\t\t\tvar size := Vector2i(r[2],r[3])-start
\t\t\t\tif tile == null or tile.get_size() != size or not Rect2i(Vector2i.ZERO,loaded.get_size()).encloses(Rect2i(start,size)):
\t\t\t\t\treturn null
\t\t\t\tloaded = loaded.duplicate()
\t\t\t\tloaded.convert(Image.FORMAT_RGBA8)
\t\t\t\ttile.convert(Image.FORMAT_RGBA8)
\t\t\t\tloaded.blit_rect(tile,Rect2i(Vector2i.ZERO,size),start)
\t\telif part.has("patch"):
''')
sub('loaded.get_size() == Vector2(part.size[0]', 'Vector2(loaded.get_size()) == Vector2(part.size[0]')
sub('''\t\tif not donors.has(token):
\t\t\tdonors[token] = _read(store,part)
\t\tvar tex: Texture2D = donors[token]''','''\t\tvar mixing: bool = part.feather > 0 or part.get("keep_alpha",false) or part.has("protect") or part.has("bands")
\t\tif mixing:
\t\t\ttoken += "/mix"
\t\tif not donors.has(token):
\t\t\tdonors[token] = _read(store,part,mixing)
\t\tvar donor: Variant = donors[token]
\t\tvar tex: Texture2D''')
sub('if tex == null or not Rect2(Vector2.ZERO,tex.get_size()).encloses(source)','if donor == null or not Rect2(Vector2.ZERO,Vector2(donor.get_size())).encloses(source)')
sub('if part.feather > 0 or part.get("keep_alpha",false) or part.has("protect") or part.has("bands"):', 'if mixing:')
sub('_join(result._pieces,pixels,tex,box','_join(result._pieces,pixels,donor,box')
sub('\t\tvar keep: Array[Dictionary] = []','\t\telse:\n\t\t\ttex = donor\n\t\tvar keep: Array[Dictionary] = []')
sub('_join(pieces: Array[Dictionary], pixels: Dictionary, tex: Texture2D','_join(pieces: Array[Dictionary], pixels: Dictionary, tex: Image')
sub('\tvar top := _cut(pixels,tex,source)\n\tif top == null:\n\t\treturn null','\tvar top := tex.get_region(Rect2i(source))\n\tif top == null or top.is_empty():\n\t\treturn null\n\ttop.convert(Image.FORMAT_RGBA8)')
# All GPU work remains on the caller. A worker only modifies private Image regions.
pos=t.index('\tvar original := under.get_data()')
stop=t.index('\treturn ImageTexture.create_from_image(under)',pos)
worker=t[pos:stop]
worker=worker.replace('for y in wh.y:', 'for y in range(y0,y0+count):')
worker=worker.replace('var at := 4*(y*wh.x+x)+3','var at := 4*((y-y0)*wh.x+x)+3')
worker=worker.replace('var holes: Array[Rect2i] = []','var holes: Array[Rect2i] = []\n\tvar stripe := Rect2i(0,y0,wh.x,count)')
worker=worker.replace('center = center.intersection(Rect2i(Vector2i.ZERO,wh))','center = center.intersection(stripe)')
worker=worker.replace('for y in range(lo.y,hi.y):','for y in range(maxi(y0,lo.y),mini(y0+count,hi.y)):')
worker=worker.replace('top.fill_rect(hole,','top.fill_rect(Rect2i(hole.position-Vector2i(0,y0),hole.size),')
worker=worker.replace('top.set_data(wh.x,wh.y','top.set_data(wh.x,count').replace('under.set_data(wh.x,wh.y','under.set_data(wh.x,count')
worker=worker.replace('under.blend_rect(top,Rect2i(Vector2i.ZERO,wh),','under.blend_rect(top,Rect2i(0,0,wh.x,count),')
worker=worker.replace('if opacity < 255:', 'if opacity <= 241:\n\t\t\t\tdata[at] = 0\n\t\t\telif opacity < 255:')
worker=worker.replace('''\t\tfor y in range(y0,y0+count):
\t\t\tvar v := minf((y+0.5)/above,(wh.y-y-0.5)/below)
\t\t\tvar side := ceili(left)''','''\t\tvar curve := PackedFloat64Array()
\t\tcurve.resize(wh.x)
\t\tfor x in wh.x:
\t\t\tcurve[x] = smoothstep(0.0,1.0,minf((x+0.5)/left,(wh.x-x-0.5)/right))
\t\tvar side := ceili(left)
\t\tfor y in range(y0,y0+count):
\t\t\tvar v := minf((y+0.5)/above,(wh.y-y-0.5)/below)
\t\t\tvar vy := smoothstep(0.0,1.0,v)''')
worker=worker.replace('\t\t\t\tvar u := minf((x+0.5)/left,(wh.x-x-0.5)/right)\n','')
worker=worker.replace('data[at] = roundi(data[at]*smoothstep(0.0,1.0,minf(u,v)))','if data[at] != 0:\n\t\t\t\t\tdata[at] = roundi(data[at]*minf(curve[x],vy))')
t=t[:pos]+'''	var workers := 1
	if Thread.is_main_thread() and not OS.has_feature("nothreads") and wh.x*wh.y >= 196608:
		workers = clampi(OS.get_processor_count()-1,1,4)
	if workers <= 1:
		_stripe(top,under,0,wh,part,dst,scale,keep)
	else:
		var strips := mini(wh.y,workers*3)
		var blocks: Array[Dictionary] = []
		for i in strips:
			var y := floori(float(i*wh.y)/strips)
			var end := floori(float((i+1)*wh.y)/strips)
			var band := Rect2i(0,y,wh.x,end-y)
			blocks.append({"top":top.get_region(band),"base":under.get_region(band),"y":y,"done":false})
		var task := WorkerThreadPool.add_group_task(_block.bind(blocks,wh,part,dst,scale,keep),strips,workers,true,"Portrait rows")
		if task < 0 or WorkerThreadPool.wait_for_group_task_completion(task) != OK:
			return null
		for block: Dictionary in blocks:
			if not block.done:
				return null
			var segment: Image = block.base
			under.blit_rect(segment,Rect2i(Vector2i.ZERO,segment.get_size()),Vector2i(0,block.y))
	var result := ImageTexture.create_from_image(under)
	if result != null:
		pixels[result] = under
	return result


static func _block(index: int, blocks: Array[Dictionary], wh: Vector2i, part: Dictionary, dst: Rect2, scale: Vector2, keep: bool) -> void:
	var block: Dictionary = blocks[index]
	_stripe(block.top,block.base,block.y,wh,part,dst,scale,keep)
	block.done = true


static func _stripe(top: Image, under: Image, y0: int, wh: Vector2i, part: Dictionary, dst: Rect2, scale: Vector2, keep: bool) -> void:
	var count := top.get_height()
'''+worker
# Godot wait_for_group_task_completion is void. Completion is independently checked per stripe.
sub('if task < 0 or WorkerThreadPool.wait_for_group_task_completion(task) != OK:\n\t\t\treturn null','if task < 0:\n\t\t\treturn null\n\t\tWorkerThreadPool.wait_for_group_task_completion(task)')
assert t.split('static var _live')[0]==stock[f].decode().split('static var _live')[0]
result=t.encode()
put(h/rev/'project'/f,result)
record=dict(version=rev,story=pin,scripts={f:dict(prior=sha(stock[f]),result=sha(result))})
put(h/rev/(rev+'.json'),(json.dumps(record,indent=2)+'\n').encode())
print(record)
