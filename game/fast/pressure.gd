extends RefCounted
## Windows Godot 4.7 reports the total commit limit under "available".
## Use an instantaneous, process-aware estimate to gate optional speculation.
## No pooling: capture clients release and claim buffers independently.
const SERVICE:=&"WinglessRaster"
const METHOD:=&"memory_budget"


static func headroom()->int:
	if ClassDB.class_exists(SERVICE) and ClassDB.class_has_method(SERVICE,METHOD):
		var current:Variant=ClassDB.class_call_static(SERVICE,METHOD)
		if current is int and current>=0:return current
	return fallback(OS.get_memory_info())


static func fallback(info:Dictionary)->int:
	var resident:=int(info.get("free",-1))
	var quota:=int(info.get("available",-1))
	if resident>=0 and quota>=0:return mini(resident,quota)
	return maxi(resident,quota)
