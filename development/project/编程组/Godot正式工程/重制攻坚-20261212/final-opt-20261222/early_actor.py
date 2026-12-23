"""Keep inert script resources for the first animated line. No actor instance."""
from overlay import block,edit,read

def install(new):
    k='motion/asset_io.gd'
    src=new[k].decode()
    # After configure/clear, re-read and authenticate the mounted index before
    # using the prior immutable mapping. Never reuse an art admission, header,
    # actor instance or a scene's LRU cache across the transition.
    src=edit(src,'static var _attempted := false','''static var _attempted := false
static var _verified_catalog: Dictionary = {}''')
    src=block(src,'static func _sha(bytes: PackedByteArray) -> String:', 'static func _ready_table() -> bool:', '''static func _sha(bytes: PackedByteArray) -> String:
	return preload("res://fast/integrity.gd").digest(bytes)


''')
    src=edit(src,'\tvar value: Variant = JSON.parse_string(data.get_string_from_utf8())','''	if not _verified_catalog.is_empty():
		_table=_verified_catalog
		return true
	var value: Variant = JSON.parse_string(data.get_string_from_utf8())''')
    src=edit(src,'\t_table = value\n\treturn true','''	_seal_index(value)
	_verified_catalog=value
	_table=value
	return true


static func _seal_index(row:Variant)->void:
	if row is Dictionary:
		for k:Variant in row:_seal_index(row[k])
		row.make_read_only()
	elif row is Array:
		for child:Variant in row:_seal_index(child)
		row.make_read_only()''')
    new[k]=src.encode()
    k='fast/geometry.gd'
    code=new[k].decode()
    code=edit(code,'static func _find(key:String) -> Array:', '''static func warm_index()->void:
	if _directory.is_empty() and Thread.is_main_thread() and Data.Pins.TABLES.has("geometry"):
		_directory=Data.table("geometry")


static func _find(key:String) -> Array:''')
    new[k]=code.encode()
    k='fast/prepare.gd'
    code=new[k].decode()
    code=edit(code,'var _pending := false\nvar _actors: Script','''var _pending := false
var _hold:Dictionary={}
var _next:=0
var _path:=""
const SCRIPTS:=[ACTORS,"res://motion/resources.gd","res://motion/voice.gd","res://motion/events.gd",
	"res://motion/asset_io.gd","res://motion/identity.gd","res://fast/geometry.gd",
	"res://motion/faces/companion.gd","res://fast/portraits.gd"]''')
    code=block(code,'\tif OS.get_processor_count()>=4','func _exit_tree() -> void:',read('early_actor.gdpart')+'\n\n')
    code=edit(code,'\tif _pending:\n\t\t_finish()','\tif _pending:\n\t\t_finish(false)')
    new[k]=code.encode()
