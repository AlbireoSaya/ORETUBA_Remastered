"""Read the picture lookup and the story program concurrently for chapter loads."""
from overlay import read,edit

def install(new):
    k='formal/unified_picture_store.gd'
    t=new[k].decode()
    t=edit(t,'\tvar pin: Dictionary = _scene_pins[key]\n\tvar doc := _read_pinned_json(pin)', '''	var pin: Dictionary = _scene_pins[key]
	if (_pass!=null and _pass.key==key) or _ahead!=null:
		var accelerated:=_take_scene_index(key,pin)
		if not accelerated.is_empty():return _publish_scene(key,accelerated)
	var doc := _read_pinned_json(pin)''')
    t=edit(t,'\t_index_calls(key, calls)\n\t_loaded_scenes[key] = calls','''	_index_calls(key, calls)
	return _publish_scene(key,calls)


func _publish_scene(key:String,calls:Dictionary)->Dictionary:
	_loaded_scenes[key] = calls''')
    # The canonical spelling of a string needs no intermediate decode.
    t=edit(t,'if site is String and not site.is_empty() or site is Dictionary and not site.is_empty():',
             'if site is String and not site.is_empty():return JSON.stringify(site)\n\tif site is Dictionary and not site.is_empty():')
    new[k]=(t+'\n\n'+read('stage_rows.gdpart')).encode()
    k='formal/player.gd'
    # No untrusted restoration can turn a reference into a filesystem path.
    t=edit(new[k].decode(),
            '\tif not _valid_bookmark(bookmark) or not _restore_bookmark(bookmark, true, Callable(), {}, {}, true, false, chapter_restart, true):',
            '''	var pictures=_presentation._catalog._pictures if _presentation!=null and _presentation._catalog!=null else null
	var planned=null
	if pictures!=null and bookmark is Dictionary and bookmark.get("runtime") is Dictionary:
		var origin:Variant=bookmark.runtime.get("reference")
		if origin is Dictionary and origin.get("source") in ["OTV","OTR","NP"]:
			planned=pictures.start_scene_index(origin)
	var accepted:=_valid_bookmark(bookmark) and _restore_bookmark(bookmark, true, Callable(), {}, {}, true, false, chapter_restart, true)
	if planned!=null:pictures.finish_scene_index(planned)
	if not accepted:''')
    new[k]=t.encode()
