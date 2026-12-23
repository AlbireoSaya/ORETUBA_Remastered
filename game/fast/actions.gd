extends RefCounted
## Local membership only. Never replace the ordered list, its length checks
## or comparisons of the actual action rows and entry sites.
static func index(ids:Variant)->Variant:
	if not ids is Array or ids.size()<24:return ids
	var map:={}
	for key:Variant in ids:
		if not key is String:return ids
		map[key]=true
	return map
