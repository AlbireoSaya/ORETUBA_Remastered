"""Viewer-local resume. Never ask the gallery to open or resolve a different row."""
from build import replace_once

VALIDATE='''
func _event_valid(check_access: bool, revision: int, key: String, digest: String) -> bool:
	if _event_revision!=revision or not is_visible_in_tree() or is_queued_for_deletion():
		return false
	var owner_page: Variant=get_parent()
	if not is_instance_valid(owner_page) or owner_page.is_queued_for_deletion() or owner_page.get("_viewer")!=self:
		return false
	if _picture==null or _picture.texture==null or _warning.visible or _group<0 or _group>=_items.size():
		return false
	var variants: Array=_items[_group].variants
	if _variant<0 or _variant>=variants.size():
		return false
	var current: Dictionary=variants[_variant]
	if current.get("id")!=key or current.get("image",{}).get("sha256")!=digest:
		return false
	if not check_access:
		return true
	return owner_page.has_method("_allowed_card") and owner_page.has_method("_resource_present") \\
		and owner_page._allowed_card(current)==true and owner_page._resource_present(current)==true

'''

def viewer(old):
    text=replace_once(old.decode(),'var _variant:=0','var _variant:=0\nvar _event_revision:=0')
    text=replace_once(text,'func _show(group:int,variant:int) -> void:\n',
                     VALIDATE+'func _show(group:int,variant:int) -> void:\n\t_event_revision+=1\n')
    return replace_once(text,'events.gallery(_picture,variants[_variant])',
        'var current: Dictionary=variants[_variant]\n\t\t\tevents.gallery(_picture,current,_event_valid.bind(_event_revision,current.id,current.image.sha256))').encode()

PAUSE='''func set_paused(value: bool) -> void:
	if _paused == value:
		return
	_paused = value
	for key: int in _live.keys():
		var record: Dictionary = _live[key]
		var node: Variant = record.node.get_ref()
		if not record.marker.is_empty() or not _same_view(node,record,not value):
			_drop(key)
			continue
		if value:
			var layer: Variant = record.layer.get_ref()
			if is_instance_valid(layer):
				layer.hide()
		elif not _open() or not _current(node,record):
			_drop(key)
	set_process(not value and not _live.is_empty())

static func _same_view(node: Variant, record: Dictionary, check_access: bool) -> bool:
	if not is_instance_valid(node) or not node.is_inside_tree() or node.is_queued_for_deletion() or not node.is_visible_in_tree():
		return false
	if not node is TextureRect or node.texture == null or node.texture.get_instance_id() != record.image:
		return false
	var verify: Callable = record.verify
	return verify.is_valid() and verify.call(check_access) == true
'''

def service(old):
    code=old.decode()
    code=replace_once(code,code[code.index('func set_paused('):code.index('func set_seeking(')],PAUSE+'\n')
    code=replace_once(code,'func gallery(node: TextureRect, row: Dictionary) -> void:',
                      'func gallery(node: TextureRect, row: Dictionary, verify: Callable) -> void:')
    code=replace_once(code,'_watch(node,node.texture,entry,{},{})','_watch(node,node.texture,entry,{},{},verify)')
    code=replace_once(code,'entry: Dictionary, ref: Dictionary, marker: Dictionary) -> void:',
                      'entry: Dictionary, ref: Dictionary, marker: Dictionary, verify: Callable = Callable()) -> void:')
    code=replace_once(code,'"entry":entry,"marker":marker,','"entry":entry,"marker":marker,"verify":verify,')
    code=replace_once(code,'\tif record.marker.is_empty():\n\t\treturn true',
                      '\tif record.marker.is_empty():\n\t\treturn _same_view(node,record,false)')
    code=replace_once(code,'\t\tif not _open() or not _current(node,record):\n\t\t\t_drop(key)\n\t\t\tcontinue',
                      '''		if _paused:
			if not _same_view(node,record,false):
				_drop(key)
			continue
		if not _open() or not _current(node,record):
			_drop(key)
			continue''')
    return code.encode()
