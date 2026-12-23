extends RefCounted
## Original Title, Extra and cold-start control words for already admitted entries.

const SCENE_MODE := "255"
const MENU_MODE := "282"
const MENU_FIRST := "284"


static func enter_title_story(flags: Dictionary, scene: String) -> void:
	flags[SCENE_MODE] = 0
	flags[MENU_MODE] = 0
	if scene == "14_1a":
		flags["3"] = 2


static func enter_extra_story(flags: Dictionary, hidden: bool) -> void:
	flags[SCENE_MODE] = int(hidden)
	flags[MENU_MODE] = 1


static func open_extra(flags: Dictionary) -> void:
	flags[MENU_MODE] = 3


static func close_extra(flags: Dictionary) -> void:
	flags[MENU_MODE] = 0
	flags[MENU_FIRST] = 1


static func cold_open(flags: Dictionary) -> void:
	flags[SCENE_MODE] = -1
