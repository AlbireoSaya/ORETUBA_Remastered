"""Keep opening and title admission independent of interval length."""
from overlay import edit,read

def install(src,new):
    k='formal/main_opening_player.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'for path in [SESSION_PATH, PREPARE_PATH, CATALOG_PATH, PRESENTATION_PATH]:',
          'for path in [Witness.PROGRAM, SESSION_PATH, PREPARE_PATH, CATALOG_PATH, PRESENTATION_PATH]:')
    new[k]=t.encode()
    k='formal/age_rating.gd'
    t=new.get(k,src[k]).decode().replace('\r\n','\n')
    # Each step gets the very same record, and start is always included.
    # Conflicting assignments still fail in the original per-step loop.
    # Check every source interval's destination AFTER all sources are built.
    t=edit(t,'\tvar scenes: Dictionary = {}\n\tfor id:', '''	var scenes: Dictionary = {}
	var destinations: Array[Dictionary] = []
	for id:''')
    t=edit(t,'\t\t\tfor step: Variant in paths + [item.start]:','''			destinations.append(resume)
			for step: Variant in paths + [item.start]:''')
    t=edit(t,'''	for scene: Dictionary in scenes.values():
		for item: Dictionary in scene.by_step.values():
			if not _protected_interval(scenes,item.resume).is_empty():
				return false''','''	# A destination belongs to a range. A long range has many step
	# keys, all pointing to its single, already validated record.
	for destination: Dictionary in destinations:
		if not _protected_interval(scenes,destination).is_empty():
			return false''')
    new[k]=t.encode()
    new['fast/caption_batch.gd']=read('fast/caption_batch.gd').encode()
    k='formal/unified_picture_store.gd'
    t=new[k].decode()
    t=edit(t,'func _decoded_part(part: Dictionary) -> Image:\n','''const OpeningCaptions:=preload("res://fast/caption_batch.gd")
var _opening_batch:OpeningCaptions


func start_caption_reads(directory:String)->bool:
	if _opening_batch!=null or not Thread.is_main_thread():return false
	var work:=OpeningCaptions.new()
	if not work.begin(directory):return false
	_opening_batch=work
	return true


func finish_caption_reads()->void:
	if _opening_batch!=null:
		_opening_batch.finish()
		_opening_batch=null


func _decoded_part(part: Dictionary) -> Image:
	if Thread.is_main_thread() and _opening_batch!=null:
		var prepared:=_opening_batch.verified_image(part)
		if prepared!=null:return prepared
''')
    new[k]=t.encode()
    k='formal/ot_opening_source_wait.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'\tvar approved := Pictures.opening_plan(catalog, plan, true, true)','''	var store:Variant=catalog.get("_pictures") if catalog is Object and Pictures.enabled(catalog) else null
	var queued:bool=store is Object and store.has_method("start_caption_reads") and store.start_caption_reads(catalog.root)
	var approved := Pictures.opening_plan(catalog, plan, true, true)
	if queued:store.finish_caption_reads()''')
    new[k]=t.encode()

def add_initial_reads(new):
    import opening_art
    if not opening_art.PROOF.is_file():return
    import json
    from pathlib import Path
    keys=sorted(Path(n).stem for n in opening_art.ready())
    k='formal/ot_opening_background_decode.gd'
    t=new[k].decode()
    t=edit(t,'static func start(root: String, selections: Dictionary)', 'static func start(root: String, selections: Dictionary, initial:Dictionary={})')
    t=edit(t,'\t# Leave a smaller input for the caller,','''	if _adopt(jobs,initial):
		return {"backgrounds":by_group,"joined":true}
	# Leave a smaller input for the caller,''')
    t=edit(t,'\tif text_ok:\n\t\tbatch["main_job"].decode()', '''	if batch.get("joined",false):
		return batch["backgrounds"] if text_ok else {}
	if text_ok:
		batch["main_job"].decode()''')
    new[k]=(t+'\n\n'+edit(read('early_sheets.gdpart'),'@OPENING_KEYS@',json.dumps(keys))).encode()
    k='formal/unified_picture_store.gd'
    t=new[k].decode()
    t=edit(t,'func start_opening_backgrounds(selections: Dictionary) -> Dictionary:\n\treturn OpeningBackgrounds.start(_root, selections)', '''var _first_images:Dictionary={}


func start_opening_backgrounds(selections: Dictionary) -> Dictionary:
	var once:=_first_images
	_first_images={}
	return OpeningBackgrounds.start(_root,selections,once)''')
    new[k]=t.encode()

def stage(t):
    # The title needs the program only after intent. Keep the same script
    # validator closure and start loading the graph at _enter_tree.
    t=edit(t,'func prepare_opening(root: String) -> void:', '''const PROGRAM:="res://formal/ot_approx_program.gd"


func prepare_opening(root: String) -> void:''')
    t=edit(t,'\tvar program = preload("res://formal/ot_approx_program.gd").new()', '''	var library:=ResourceLoader.load(PROGRAM,"Script") as Script
	if library==null or library.resource_path!=PROGRAM or not library.can_instantiate():return
	var program=library.new()''')
    import opening_art
    if opening_art.PROOF.is_file():
        t=edit(t,'\t\t_result = {"program": program, "stage_match": _data_matches(root)}','''		_result = {"program": program, "stage_match": _data_matches(root)}
		if _result.stage_match:
			_result["first_images"]=program.Pictures.OpeningBackgrounds.initial_pictures(root)''')
        t=edit(t,'\t\towned.catalog = _catalog','''		if owned.stage_match and owned.has("first_images"):
			_catalog._pictures._first_images=owned.first_images
		owned.catalog = _catalog''')
        t=edit(t,'\treturn owned\n','\towned.erase("first_images")\n\treturn owned\n')
    return t
