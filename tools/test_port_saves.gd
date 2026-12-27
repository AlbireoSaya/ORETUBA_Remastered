extends SceneTree
## Run through test_port_saves.py only. Write to an isolated temporary profile.
const Domain := preload("res://formal/progress_domain.gd")
const Receipt := preload("res://formal/profile_progress_receipt.gd")
const FILE := "user://formal-saves/portable-test.data"
const FORMAT := 0x54455354
const LIMIT := 8192


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2 or ProjectSettings.get_setting("application/config/name") != "Wingless storage test" \
			or not OS.get_user_data_dir().begins_with(args[0] + "/"):
		quit(2)
		return
	var ok := _test(args[1])
	if ok:
		print("PASS isolated saves ", args[1])
	quit(0 if ok else 1)


func _test(stage: String) -> bool:
	var prior := {"session": "0123456789abcdef0123456789abcdef"}
	var current := {"session": "ffeeddccbbaa99887766554433221100"}
	if not Domain._previous_mobile_session(current, prior) or Domain._previous_mobile_session(current, current):
		return false
	for invalid in [{}, {"session": 0}, {"session": "x".repeat(32)}, {"session": "abcdef"}]:
		if Domain._previous_mobile_session(current, invalid):
			return false
	var payload := "synthetic save / 第 1 页".to_utf8_buffer()
	var lease := Domain.acquire_write_lease(Domain.PERSONAL_ROOT)
	if lease.is_empty():
		printerr("Could not acquire isolated write lease: ", stage)
		return false
	if not Domain.acquire_write_lease(Domain.PERSONAL_ROOT).is_empty():
		printerr("Overlapping owner")
		return false
	if stage == "first":
		if not Receipt.write_authenticated(FILE, payload, FORMAT, LIMIT):
			return false
		# This process intentionally leaves a complete owner marker behind.
		return Receipt.read_authenticated(FILE, FORMAT, LIMIT) == payload
	Domain.release_write_lease(lease)
	if Receipt.read_authenticated(FILE, FORMAT, LIMIT) != payload:
		return false
	var inspect := func(_root: String): return {"ok": true, "files": {}}
	var ticket := Domain.prepare_mode_switch(Domain.CLEARED, inspect)
	if ticket.is_empty() or not Domain.commit_mode_switch(ticket, inspect):
		return false
	if Domain.save_root() != Domain.CLEARED_ROOT or Receipt.write_authenticated(FILE, payload, FORMAT, LIMIT):
		return false
	ticket = Domain.prepare_mode_switch(Domain.PERSONAL, inspect)
	if ticket.is_empty() or not Domain.commit_mode_switch(ticket, inspect):
		return false
	return Domain.save_root() == Domain.PERSONAL_ROOT and Receipt.read_authenticated(FILE, FORMAT, LIMIT) == payload
