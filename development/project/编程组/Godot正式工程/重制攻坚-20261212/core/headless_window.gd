extends SceneTree
## Capability test only. No application scene or display preference code is loaded.
func _initialize() -> void:
	if DisplayServer.get_name()!="headless":
		quit(2)
		return
	call_deferred("_test")

func _test() -> void:
	var results:Array=[]
	for wanted in [false,true,false]:
		root.borderless=wanted
		var immediate:=root.borderless
		await process_frame
		await process_frame
		results.append({"requested":wanted,"immediate":immediate,"after_two_frames":root.borderless,"display":DisplayServer.window_get_flag(DisplayServer.WINDOW_FLAG_BORDERLESS)})
	print("DISPLAY_CAPABILITY ",DisplayServer.get_name()," ",JSON.stringify(results))
	quit()
