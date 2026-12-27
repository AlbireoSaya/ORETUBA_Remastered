"""Open the real settings and history dropdowns in an isolated Linux release player."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import pack

# The editor doesn't reproduce the release template's embedded Popup signal leak.
PROBE = r'''extends Control

func _ready() -> void:
	_run.call_deferred()


func _exercise(button: OptionButton, select: bool) -> bool:
	var window := get_window()
	var popup := button.get_popup()
	var focus := window.focus_entered.get_connections().size()
	var exit := window.tree_exited.get_connections().size()
	button.grab_focus()
	for i in 4:
		button.show_popup()
		await get_tree().create_timer(0.15).timeout
		if not popup.visible or popup.is_embedded() or popup.size.x <= 0 or popup.size.y <= 0:
			printerr("menu did not open as a separate window ", i, " ", popup.visible, " ", popup.is_embedded(), " ", popup.size)
			return false
		if select and i % 2 == 0:
			var index := 1 if i == 0 else 0
			var key := InputEventKey.new()
			key.keycode = KEY_F8 if index == 1 else KEY_F9
			key.pressed = true
			popup.set_item_accelerator(index, key.keycode)
			if not popup.activate_item_by_event(key):
				printerr("FAILED activate ", index)
				return false
			await get_tree().process_frame
			if button.selected != index:
				printerr("selection ", i, " expected ", index, " got ", button.selected)
				return false
		else:
			popup.hide()
		await get_tree().create_timer(0.1).timeout
		if popup.visible or window.focus_entered.get_connections().size() != focus \
				or window.tree_exited.get_connections().size() != exit:
			printerr("close state ", i, " visible ", popup.visible, " focus ", focus, " to ",
				window.focus_entered.get_connections().size(), " exit ", exit, " to ",
				window.tree_exited.get_connections().size())
			return false
	return true


func _run() -> void:
	if not DisplayServer.has_feature(DisplayServer.FEATURE_SUBWINDOWS):
		printerr("A graphical desktop with subwindow support is required")
		get_tree().quit(2)
		return
	var settings: Control = load("res://settings_overlay.tscn").instantiate()
	add_child(settings)
	settings.show()
	await get_tree().create_timer(0.5).timeout
	for name in ["WindowMode", "WindowSize"]:
		if not await _exercise(settings.get_node("Card/" + name), false):
			printerr("FAILED settings ", name)
			get_tree().quit(1)
			return
	settings.hide()
	var history: Control = load("res://formal/ui/speech_log.tscn").instantiate()
	add_child(history)
	history.show()
	var people: OptionButton = history.get_node("SpeakerFilter")
	people.clear()
	people.add_item("All")
	people.add_item("Test")
	await get_tree().create_timer(0.3).timeout
	if not await _exercise(people, true):
		printerr("FAILED speaker menu")
		get_tree().quit(1)
		return
	print("PASS 12 popup cycles, 3 menus, 2 selections, no retained parent signal connections")
	get_tree().quit()
'''


def test(base, root, driver):
    for f in [base / 'Wingless', *base.glob('lib*.so*')]:
        shutil.copy2(f, root / f.name)
    members = pack.read((base / 'Wingless.pck').read_bytes())
    members['ports/start.gd'] = PROBE.encode()
    (root / 'Wingless.pck').write_bytes(pack.encode(members))
    env = dict(os.environ, HOME=str(root), XDG_DATA_HOME=str(root / 'data'),
               XDG_CONFIG_HOME=str(root / 'config'), XDG_CACHE_HOME=str(root / 'cache'))
    result = subprocess.run([root / 'Wingless', '--display-driver', driver, '--audio-driver', 'Dummy',
                             '--rendering-method', 'gl_compatibility', '--windowed'],
                            cwd=root, env=env, timeout=75, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode or 'ERROR:' in result.stdout or 'PASS 12 popup cycles' not in result.stdout:
        raise ValueError(result.stdout[-1700:])
    print(next(row for row in result.stdout.splitlines() if row.startswith('PASS 12')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--linux', type=Path, required=True, help='unpacked Linux player folder')
    parser.add_argument('--driver', choices=('x11', 'wayland'), default='x11')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='wingless-menu-') as directory:
        test(args.linux.resolve(), Path(directory).resolve(), args.driver)
