extends RefCounted
## Register immutable, freshly decoded chapter data. Scene owners must still
## perform their ordinary identity, step and file checks before publishing it.
const TYPE:=&"WinglessRaster"
const OP:=&"seal_tree"


static func apply(root:Variant,skip_sealed:bool)->bool:
	if not (root is Dictionary or root is Array):return false
	if not ClassDB.class_exists(TYPE) or not ClassDB.class_has_method(TYPE,OP):return false
	return ClassDB.class_call_static(TYPE,OP,root,skip_sealed)==true
