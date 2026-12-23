
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path


BASELINE_SHA = "c56399778c5b5ce4fa037e80f2188c5e688e130f0e393b4c31f5cff0338a3398"


def replace_once(source: str, before: str, after: str) -> str:
    if source.count(before) != 1:
        raise ValueError(f"Unexpected predecessor occurrence count: {before[:60]}")
    return source.replace(before, after, 1)


def adapt(source: str) -> str:
    source = replace_once(source, 'const GAME := preload("res://formal/player.tscn")',
                          'const GAME := "res://formal/player.tscn"')
    source = replace_once(source, '\tplayer = GAME.instantiate()', '''	var allowed := OS.get_environment("SYS_UI_REVIEW_APPDATA").simplify_path().replace("\\\\", "/").trim_suffix("/") + "/"
	var actual := ProjectSettings.globalize_path("user://").simplify_path().replace("\\\\", "/")
	if allowed.length() <= 3 or not actual.to_lower().begins_with(allowed.to_lower()):
		_finish("user_directory_not_isolated")
		return
	results["user_directory"] = actual
	player = (load(GAME) as PackedScene).instantiate()''')
    source = replace_once(source, 'nav.get_node_or_null("Card/Pages/" + id)',
                          'nav._flow_screen.get_node_or_null("Routes/Route_" + id)')
    if source.count("nav._close_button") != 4:
        raise ValueError("Unexpected count of old flow return-button references")
    source = source.replace("nav._close_button", 'nav._flow_screen.get_node("ReturnButton")')
    source = replace_once(source, '\twheel.position = where\n\twheel.button_index = MOUSE_BUTTON_WHEEL_UP',
                          '\twheel.position = _native_point(where)\n\twheel.global_position = wheel.position\n'
                          '\twheel.ctrl_pressed = true\n\twheel.button_index = MOUSE_BUTTON_WHEEL_UP')
    source = replace_once(source,
                          '\tvar mouse := InputEventMouseMotion.new()\n\tmouse.position = point\n'
                          '\troot.push_input(mouse)\n\tawait process_frame\n\treturn point.is_finite()',
                          '\tawait _mouse_move(point)\n\treturn point.is_finite()')
    source = replace_once(source,
                          '\tvar recalled := _slot(page, id)\n\tif not recalled.get("can_jump", false)',
                          '''	var recalled := _slot(page, id)
	if not await _select_page("common") or not await _click(nav._flow_screen.get_node("LocateCurrentButton")) \\
			or nav._page_id != page:
		_finish("legacy_locate_current")
		return
	if not await _aim(recalled):
		_finish("legacy_preview_unreachable")
		return
	var preview: Control = nav._preview
	var frames: Array = nav._history.preview_frames(id)
	var active_preview := bool(preview.visible and not preview._locked.visible and not frames.is_empty())
	var actual_text: bool = not frames.is_empty() and preview._message.text == frames[0].get("text")
	var muted: bool = preview._stage == null or bool(preview._stage._muted)
	var return_button: Control = nav._flow_screen.get_node("ReturnButton")
	await _mouse_move(return_button.get_global_rect().get_center())
	var released: bool = not preview.visible and preview._stage == null and preview._held_prelude_picture.texture == null
	results["legacy_preview"] = {"visible": active_preview, "actual_text": actual_text, "muted": muted,
		"released": released, "player_reference_unchanged": player.current_state().get("reference") == reference}
	if not results["legacy_preview"].values().all(func(value: bool) -> bool: return value):
		_finish("legacy_preview_state_or_release")
		return
	var camera: Dictionary = nav._graph.camera()
	if not await _graph_click(recalled) or not await _click(nav._cancel) \\
			or nav.has_confirmation() or player.current_state().get("reference") != reference:
		_finish("legacy_cancel_changed_story")
		return
	results["legacy_cancel_camera_kept"] = camera == nav._graph.camera()
	if not results["legacy_cancel_camera_kept"]:
		_finish("legacy_cancel_moved_camera")
		return
	if not recalled.get("can_jump", false)''')
    return source.replace("nav._page_id", "nav._flow_screen.active_page_id()").replace(
        "nav._graph_scroll", 'nav._flow_screen.get_node("GraphVerticalScroll")')


def main() -> None:
    parser = argparse.ArgumentParser(description="Adapt the pinned product probe to the shared flow screen.")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.source.read_bytes()
    if sha256(raw).hexdigest() != BASELINE_SHA:
        raise ValueError("The original nine-page probe does not match its frozen fingerprint")
    output = adapt(raw.decode("utf-8")).encode("utf-8")
    with args.output.open("xb") as handle:
        handle.write(output)
    print(f"{sha256(output).hexdigest()} {args.output}")


if __name__ == "__main__":
    main()
