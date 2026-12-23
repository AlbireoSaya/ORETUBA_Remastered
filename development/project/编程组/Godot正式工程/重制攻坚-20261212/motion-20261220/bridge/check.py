"""Recheck the isolated bridge on X only. No engine, persistent preferences or player data."""
from __future__ import annotations
import argparse
import json
import os
import re
import sys
from cases import checks, rollback, choices, stock, layer_clock, fast_cut, ctrl_trace
from build import production, PRESENTATION, PRESENTATION_BASE, presentation_patch, TRIAL, SITES, roll05c
from build import HERE, TEMP, SOURCE, BRIDGE, TARGET, baseline, patched, delta, digest

RESULTS = TEMP / "bridge"
BASE = TEMP / "base/project"
FILES = [TARGET, BRIDGE, PRESENTATION]


def require(value, message):
    if not value:
        raise AssertionError(message)


def syntax():
    cache = RESULTS / "parse-cache"
    cache.mkdir(parents=True, exist_ok=True)
    require(cache.resolve().drive.upper() == "X:", "X drive required")
    for name in ["TMP", "TEMP", "TMPDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "HOME", "XDG_CACHE_HOME"]:
        os.environ[name] = str(cache)
    sys.path.insert(0, str(TEMP.parent / "gateway/parser"))
    from gdtoolkit.parser import parser
    parser._cache_dirpath = str(cache)
    for path in FILES:
        parser.parse(path.read_text(encoding="utf-8"))


def fn(data, name):
    found = re.search(r"^(?:static )?func " + re.escape(name) + r"\(.*?(?=^(?:static )?func |\Z)", data, re.M | re.S)
    require(found, name)
    return found[0]


def seq(data, *parts):
    pos = 0
    for part in parts:
        index = data.find(part, pos)
        require(index != -1, (part, data[:70]))
        pos = index + len(part)


def structural():
    base, player, bridge = baseline(), TARGET.read_bytes(), BRIDGE.read_text("utf-8")
    regenerated=production()
    for key, original in regenerated.items():
        require((HERE/"project"/key).read_bytes()==original, "candidate drift: "+key)
    diff = delta(base, player).splitlines()
    for n in [1294, 1312, 2643, 2644, 2646, 2834]:
        op = base.decode().splitlines()[n-1].strip()
        if n == 1294:
            op = op.removeprefix("_navigation.finish_restore(").removesuffix(")")
        op = op.removeprefix("return ")
        actual = op if n != 2643 else op[:-1] + ", Callable(), {}, Callable(), prior_check)"
        require(base.decode().count(op) == player.decode().count(actual) == 1, actual)
    data = player.decode()
    seq(fn(data, "_ready"), "_ui.configure(self)", "add_child(_motion_bridge)", "bind_player(self)", "_initialize.call_deferred()")
    seq(fn(data, "_initialize"), "_install_title_profile(", "_title_data_initialized = true", "ready_to_play.emit()")
    seq(fn(data, "_present"), "age_reference_locked(", 'retire("chapter-hold")', "_state = state",
        "_motion_bridge.visit(state, restored)", "_toolbar_input.synchronize", "_np_legacy_visual.update(")
    seq(fn(data, "_install_progress_domain"), "_progress_epoch += 1", "_session = Session.new()",
        "_navigation.configure(", "_install_title_profile(", "state_changed.emit(")
    seq(fn(data, "_restore_bookmark"), 'retire("restore")', "_session.load_profile(", "_restoring = true",
        "_motion_bridge.recover_previous(not _playing or (not previous.is_empty()", "return false",
        "if not installed:", "var prior: Dictionary = _session.restore(previous)",
        'if not prior.is_empty() and prior.get("kind") != "blocked":', "var motion_stage_ok: bool =",
        "var motion_06c_ok: bool =", "var motion_aya_ok := true", "motion_aya_ok = _presentation.",
        "_motion_bridge.reject_recovery()", "_present(prior, true)", "_set_story_paused(paused)",
        "_motion_bridge.recover_previous(not _playing)", "return false", "_motion_bridge.recovery_installed()",
        "_present(restored, was_line)")
    seq(fn(data, "_restore_prelude_flow"), 'retire("restore")', 'restore_chapter_bookmark(', 'if not motion_chapter_ok:',
        "recover_previous()", "_navigation.finish_restore(motion_chapter_ok)")
    seq(fn(data, "_jump_reached_choice"), '_pending_prelude_choice_cursor = target[ChoiceWalk.CURSOR]',
        '_motion_bridge.begin_reached_choice(target[ChoiceWalk.PRELUDE])',
        'var motion_choice_ok: bool = _prelude_opening.call("restore_reached_choice", target[ChoiceWalk.PRELUDE])',
        '_motion_bridge.finish_reached_choice(motion_ticket, motion_choice_ok)', '_pending_prelude_choice_cursor = {}')
    seq(fn(bridge, "begin_reached_choice"), 'retire("restore")', "_committed_domain()", "opening._stage",
        'target.source != "Prelude"', 'mark.get("epoch")', 'cursor.get("on_choice")', "reached_choices.contains(cursor)",
        'opening._visit_number + 1', 'opening._seq + 1')
    seq(fn(bridge, "visit"), "if not _choice_receipt.is_empty():", "_choice_receipt.calls += 1",
        "_choice_receipt.seen = state", "return", "if _recovery_blocked:", "_accepted_state = state")
    seq(fn(bridge, "finish_reached_choice"), 'token != _generation', '_choice_receipt = {}',
        "not _same_choice_owner(", "reject_recovery()", "if not success:", "recover_previous(receipt.calls == 0",
        "if not _choice_published(", "reject_recovery()", "recovery_installed()", "visit(_host._state, true)")
    seq(fn(bridge, "_choice_published"), 'not is_same(receipt.get("seen"), row)', 'receipt.mark.reference',
        'reached._path[reached._position] != receipt.mark.lease', 'reached._last_operation != receipt.operation',
        '["source", "scene", "step"]', 'ref.get(field) != row.get(field)', 'protected_interval(ref).is_empty()')
    prelude = (BASE / "formal/prelude_opening.gd").read_text("utf-8")
    seq(fn(prelude, "restore_reached_choice"), 'BookmarkStage.publish(', '_stage = prepared.stage', '_next_visit()',
        '_seq += 1', '_held_context = prepared.context', '_reached_choices.reopen(', 'publish_reached_menu(', "return true")
    prelude = (BASE / "formal/prelude_reached_choice.gd").read_text("utf-8")
    seq(fn(prelude, "prepare"), 'host._progress_mode != Domain.active_mode()', 'saved.mark != mark',
        'host._visit_number + 1', 'host._seq + 1', 'canvas.add_child(stage)', 'AudioStage.apply_stage(')
    seq(fn(bridge, "_page_context"), "not _accepted", "_accepted_epoch != _host._progress_epoch",
        "not is_same(_accepted_state, _host._state)", "_domain().is_empty()", '["line", "action", "choice"]',
        "_host._reference(state)", "valid_reference(ref)", "protected_interval(ref)", "return result")
    seq(fn(bridge, "_stock_context"), "return _page_context(cut, stage)")
    seq(fn(bridge, "aya06_context"), "_owner(stage)", "not is_instance_valid(runtime)", "render.is_empty()",
        "owner_bridge._page_context(true, stage, runtime, site, render)")
    seq(fn(bridge, "_page_context"), "protected_interval(ref)", "if runtime != null:",
        "not cut or not _aya06_page(state, ref, runtime, site, render)", 'elif cut and (ref.source != "OT"',
        'if state.has(field) and str(state[field]) != str(ref[field])')
    seq(fn(bridge, "_aya06_page"), 'ref.source != "OTR"', 'state.action.get("command") != "otr.aya06_program"',
        "runtime != presentation._otr_aya06", "runtime._active.is_empty()", "runtime._owner.get",
        "not is_same(running", 'running.get("id") != state.action.get("id")', 'running.source_owner',
        '["scene", "epoch", "visit_id"]', 'ref.step != running.get("step")', "runtime._program.scenes.get",
        'is_same(row.get("render"), render)', 'origin.get("start") != site', 'origin.get("native") == "op103"')
    seq(fn(bridge, "cut_context"), "_owner(node)", "owner_bridge._stock_context(true, node)")
    seq(fn(bridge, "stock_context"), "_owner(node)", "owner_bridge._stock_context()")
    seq(fn(bridge, "_page_context"), "if cut and (not is_instance_valid(stage) or not _live_cut(stage)):",
        "cut and _reading_cut()", "not _accepted", "valid_reference(ref)", "protected_interval(ref)",
        "if cut and", 'ref.source != "OT"', 'state.action.get("command") != "ot.stage_approx"', "return result")
    seq(fn(bridge, "visit"), '_cut_token = ""', 'if published and not restored and _transition.is_empty()',
        "not is_same(_accepted_state, state)", '_cut_token = state.token', '_transition = ""', "_accepted = true")
    for name in ["retire", "_state_changed", "recover_previous"]:
        require('_cut_token = ""' in fn(bridge, name), name)
    seq(fn(bridge, "_refresh"), "visit(_host._state, false, false)")
    require(bridge.count("_stock_context(true") == 1, "one isolated fast consumer")
    require("_force_skip_advanced" not in bridge, "a key cannot grant a native action")
    seq(fn(bridge, "_reading_cut"), '_host._ui.mode in ["", "自动", "快进"]', "not _host._restoring",
        "not _host._applying_route", "_host._chapter_modifier_keys.is_empty()", "_host._np_fast_input.is_empty()")
    seq(fn(bridge, "_page_context"), "if cut and not reading:", "not _accepted")
    seq(fn(bridge, "visit"), 'state.action.get("command") in ["ot.stage_approx", "otr.aya06_program"] and _reading_cut()', '_cut_token = state.token')
    seq(fn(data, "_process"), "_ui.tick(delta)", "_force_skip_advanced = true")
    seq(fn(data, "_unhandled_input"), "_reading_click == gesture", "_advance()")
    seq(fn(data, "_play_action"), 'state.get("token")', "_action_token = token", "_presentation.run_action")
    seq(fn(data, "_action_completed"), "token != _action_token", "_action_token = null", "presentation_completed.emit")
    seq(fn(data, "_process"), "if not _force_skip_keys.is_empty() and _chapter_skip_menu.is_empty()",
        "if _chapter_line.is_empty()", "_force_skip_advanced = true", '_advance("fast")')
    seq(fn(data, "_input"), "event.keycode == KEY_CTRL", "_force_skip_advanced = false", "_force_skip_keys[side] = true")
    for method in ["aya06_context", "_aya06_page", "_page_context", "cut_context", "_reading_cut", "_live_cut", "stock_context", "_stock_context", "_domain", "_committed_domain"]:
        require(not re.search(r"(_request\(|_script_for\(|set_process\(|FileAccess|ResourceLoader|\.new\(|_session.profile\()", fn(bridge, method)), method)
    seq(fn(data, "_quick_load"), 'retire("restore")', "if not _prelude_opening.restore_read_checkpoint(payload, false)",
        "recover_previous()", "_quick_load_owner = _quick_request_id", "_motion_bridge.quick_started()", "_finish_quick_prelude_load.call_deferred")
    seq(fn(data, "_restore_prelude_checkpoint"), 'retire("restore")', 'restore_read_checkpoint(mark, replay_voice)',
        'if not motion_read_ok:', 'recover_previous()', 'return motion_read_ok', 'retire("restore")', "await target.prepare_directory_checkpoint",
        "_prelude_restore_pending = false", "target.close()", "recover_previous()", "return false",
        "target.publish_directory_checkpoint()")
    for method, reason in [("_show_age_intermission", "age"), ("_take_cinema_input", "cinema"), ("_show_title", "title")]:
        require(fn(data, method).splitlines()[1].strip() == f'_motion_bridge.retire("{reason}")', method)
    seq(fn(data, "_advance"), 'if input_kind == "fast":', "_motion_bridge.enter_fast()")
    seq(fn(data, "_set_story_paused"), "_motion_bridge.pause_story(paused)", "_presentation.set_paused(paused)")
    ui = (BASE / "formal/ui/player_ui.gd").read_text("utf-8")
    seq(fn(ui,"tick"), 'if elapsed >= interval:', 'host._advance("fast" if mode == "快进" else "auto")')
    seq(ui, "preferences.setting_changed.connect(_setting_changed)", 'host.connect("progress_mode_changed", _progress_mode_changed)')
    seq(fn(ui, "_progress_mode_changed"), "not busy", "_load_preferences(path)")
    seq(fn(data, "_open_title_flow"), "_overlay = _navigation", "_navigation.open_flow(page)")
    seq(fn(data, "_show_title"), "state_changed.emit(", "_open_title_flow.call_deferred(")
    seq(fn(data, "_finish_overlay"), "_overlay = null", "_set_story_paused(false)")
    seq(fn(data, "_finish_quick_input"), "_quick_load_owner = 0", "quick_storage_finished.emit(")
    seq(fn(ui, "_quick_finished"), "pending_quick_load = null", "if _story_has_input():", "host._set_story_paused(false)")
    seq(fn(ui, "show_favorite_history"), "gallery.hide()", "host._overlay=host._navigation", "host._navigation.open_log(")
    nav = (BASE / "formal/navigation.gd").read_text("utf-8")
    seq(fn(nav, "open_flow"), '_open("flow")')
    seq(fn(nav, "open_log"), '_open("log")')
    seq(fn(nav, "_open"), "show()")
    seq(fn(nav, "close"), "hide()", "closed.emit()")
    seq(fn(bridge, "bind_player"), "_navigation.visibility_changed.connect(_sync_pause)",
        "_card.visibility_changed.connect(_sync_pause)", "child_entered_tree.connect(",
        "child_exiting_tree.connect(", "quick_storage_finished.connect(_quick_finished)")
    seq(fn(bridge, "_quick_finished"), '_host._quick_load_owner == 0', '_host._ui.pending_quick_load == null',
        '_refresh("quick-finished")')
    seq(fn(bridge, "reject_recovery"), "_recovery_blocked = true", 'retire("recovery-failed")')
    seq(fn(bridge, "recover_previous"), 'if _transition != "restore"', 'if not proven or _recovery_blocked',
        "reject_recovery()", "_accepted = _host._playing")
    tx = (BASE / "formal/player_progress_mode.gd").read_text("utf-8")
    seq(fn(tx, "_finish"), "busy = false", "host.progress_mode_changed.emit(result)")
    require(re.findall(r'preload\("(.+?)"\)', bridge) == ["res://formal/progress_domain.gd"], "reverse dependencies")
    require(not any(name in bridge for name in ["FileAccess", "save(", "user://", "_session.profile(", "print(", "OS.execute("]), "side effects")
    for name in re.findall(r"_motion_bridge\.(\w+)\(", data):
        fn(bridge, name)
    for script in [bridge, data]:
        require("res://demo/" not in script and "res://speech/" not in script, "demo paths")
    seq(fn(bridge, "visit"), 'if _mode == "static"', "_host._age_rating.ready", "_host._reference(state)",
        "valid_reference(ref)", "_host._age_rating.protected_interval(ref)", '_clear("ambiguous")', "_row = ", "_fast()")
    seq(fn(bridge, "_request"), "not _allowed(key)", '_request("resources")', "code.new()", "instance.setup(_host)",
        "instance.configure(_policy())", "not instance.available()", "_live[key] = true")
    seq(fn(bridge, "_refresh"), "_host._progress_modes.busy", 'next_mode = "static"',
        "next_title = _resolve_title()", "_clear(reason)", '_request("title")')
    seq(fn(bridge, "_quality"), "reduce_motion", 'return "static"', 'motion_quality', '"high"', '"low"', '"auto"', 'return "static"')
    seq(fn(bridge, "_policy"), '"cache_bytes"', '"ambient_hz"', 'policy[key] = _allowed(key)')
    require('_request(' not in fn(bridge, 'snapshot'), "metrics must not instantiate services")
    require('const RESET_ORDER := ["voice", "actors", "events", "title", "resources"]' in bridge, "cleanup order")
    seq(fn(bridge, "watch_stock"), "_owner(origin)", "_owner(receiver) != owner_bridge", "_watch_stock(receiver, context)")
    seq(fn(bridge, "_watch_stock"), "not receiver.is_inside_tree()", "receiver.is_queued_for_deletion()",
        'receiver.has_method(&"stock_status")', "_stock_context() != context", "_stock_nodes.has(key)", "weakref(receiver)",
        "receiver.tree_exiting.connect(_forget_stock.bind(key), CONNECT_ONE_SHOT)")
    seq(fn(bridge, "_stock_signal"), "_stock_nodes.is_empty()", "_stock_nodes.values()", "_stock_nodes.clear()",
        "_stock_page = {}", "weak.get_ref()", "receiver.stock_status(status)")
    seq(fn(bridge, "_stock_changed"), "if restored:", "_stock_signal(-1)", "var current := _stock_context()",
        '["source", "scene", "epoch", "visit_id"]', "_stock_signal(-1)")
    seq(fn(bridge, "visit"), "_accepted_epoch = _host._progress_epoch", "if not _stock_nodes.is_empty()",
        "_stock_changed(restored)", 'if _mode == "static":', "return", 'set_process(true)')
    seq(fn(bridge, "_release"), "_resetting = true", "_stock_signal(-1)", "for key: String in RESET_ORDER:", "instance.reset(reason)")
    seq(fn(bridge, "enter_fast"), "_seek(true)", "_stock_signal(-1)")
    seq(fn(bridge, "_sync_pause"), "_paused = value", "_stock_signal(_stock_clock())", "if not changed:")
    seq(fn(bridge, "_forget_stock"), "_stock_nodes.erase(key)", "_stock_nodes.is_empty()", "_stock_page = {}")
    require("_stock_" not in fn(bridge, "_process"), "stock owners must not add a permanent tick")
    for method in ["watch_stock", "_watch_stock", "stock_state", "_stock_clock", "_stock_signal", "_stock_changed"]:
        require(not re.search(r"(_request\(|_script_for\(|set_process\(|FileAccess|ResourceLoader|_session.profile\()", fn(bridge, method)), method)
    require(not re.search(r'(Domain\.|_domain\(|_reference\(|_stock_context\()', fn(bridge, "_stock_clock")), "hot query walked lookup")
    return {"insertions": sum(line.startswith("+") and not line.startswith("+++") for line in diff),
            "player_hooks": sorted(set(re.findall(r"_motion_bridge\.(\w+)\(", data)))}


def rolling05c():
    """Bind the exact measured three-file overlay to both owners' production scopes."""
    def pin(path, expected):
        data = path.read_bytes()
        require(digest(data) == expected, str(path))
        return json.loads(data)

    anchor = "0205fe70711809d47dba6f9a0190b2769cd53025e57b901e6873f0efe4d9c7ca"
    perf = "d7aaa49ee04ac350100730a4cceff6e71a83f2d1db52e4a07a16764ed4bbe010"
    input_sha = "f56c8aa1abbf51ef99b2ea29b23f44d9c2ae1e74b17415b9cde1cf1bcf8b08b9"
    original = TEMP/"release/combined08/seals"
    last = pin(original/"bridge.json", anchor)
    require(last == pin(HERE/"archive/r09/seals/r09.json", anchor), "r09 provenance")
    mix = pin(original/"performance.json","c23c1defb90d38eae15775660d418a9003c2dbbe03a9f46bf1fec47f27f35613")
    bundle = HERE.parent / "performance"
    current = pin(bundle/"seals/roll05c.json", perf)
    trial = pin(TRIAL/"inputs.json", input_sha)
    scope = (HERE/"production.txt").read_text("utf8").splitlines()
    require(sorted(scope) == sorted(last["files"]) and not set(scope) & set(current["files"]), "ownership drift")
    require(set(current["files"]) - set(mix["files"]) == {"formal/presentation_catalog.gd", "formal/unified_picture_store.gd"},
            "unexpected performance paths")
    for name, item in mix["files"].items():
        require(item == current["files"].get(name), "mix07 was modified")
    for name, item in last["files"].items():
        backup = (HERE/"archive/r09/project"/name).read_bytes()
        require(digest(backup) == item["sha256"], "archive integrity")
        if name != "formal/presentation.gd":
            require(backup == (HERE/"archive/r10/project"/name).read_bytes(), name)
    for name, row in trial["candidate_only"].items():
        own = name == "formal/presentation.gd"
        require(row["owner"] == ("bridge" if own else "performance"), name)
        raw = (TRIAL/"project"/name).read_bytes()
        require(len(raw) == row["bytes"] and digest(raw) == row["to"], name)
        if own:
            require(row["from"] == last["files"][name]["sha256"] and raw == (HERE/"archive/r10/project"/name).read_bytes(), name)
        else:
            pair = current["files"][name]
            require(pair["before"] == row["from"] and pair["sha256"] == row["to"]
                    and raw == (bundle/"archive/roll05c/project"/name).read_bytes(), name)
    a, b = presentation_patch(), (HERE/"archive/r10/project/formal/presentation.gd").read_bytes()
    require(b == roll05c(), "measured route reproduction")
    before, after = a.splitlines(True), b.splitlines(True)
    changed = tuple(n for n,(x,y) in enumerate(zip(before,after),1) if x != y)
    require(len(before) == len(after) and changed == SITES, "changed outside four exact calls")
    for n in SITES:
        require(after[n-1].count(b" if _catalog is Catalog else ") == 1, "catalog fallback missing")
        require(after[n-1] in PRESENTATION.read_bytes().splitlines(True), "changed r13 inherited call")
        after[n-1] = before[n-1]
    require(b"".join(after) == a, "reversibility")
    return {"performance": perf, "measured_inputs": input_sha, "lines": SITES, "r09": anchor,
            "sha256": digest(b), "rollback": digest(a), "byte_delta": len(b) - len(a)}


def legacy_source(actors=False):
    """Check the exact formal calls first. The contract matrix models source and slot types offline."""
    import math
    import zipfile

    raw, current = PRESENTATION_BASE.read_bytes(), presentation_patch()
    require(current == (HERE/"archive/r09/project/formal/presentation.gd").read_bytes(), "legacy scope baseline")
    require((HERE/"archive/r10/project/formal/presentation.gd").read_bytes()==roll05c(), "r10 baseline")
    before, after = [data.splitlines(keepends=True) for data in (raw, current)]
    require(len(before) == len(after), "presentation line count")
    changed = [nr for nr, (a,b) in enumerate(zip(before, after), 1) if a != b]
    require(changed == [1207, 1222], changed)
    suffix = b', ("OT" if location.get("source") is String and location.source == "OT" else ""))\n'
    require(current.count(suffix) == 2 and current.replace(suffix, b")\n") == raw, "only the new argument")
    require(raw.count(b"_stage.apply(") == current.count(b"_stage.apply(") == 18, "stage call count")
    for name in ("motion/bridge.gd","formal/player.gd"):
        require((HERE/"archive/r10/project"/name).read_bytes()==(HERE/"archive/r08/project"/name).read_bytes(), "changed r08 core")
    player = TARGET.read_text("utf8")
    require('_presentation.run_action(_reference(state), action, token, context)' in fn(player,"_play_action")
            and '"source"' in fn(player,"_reference"), "actual player reference")
    code = PRESENTATION.read_text("utf8")
    require("await _execute(location, action, context_provider)" in fn(code,"run_action")
            and "await _execute_with_standard_owners(location, action, context_provider)" in fn(code,"_execute")
            and fn(code,"_execute_with_standard_owners").count(suffix.decode().strip()) == 2, "non-legacy caller")
    report = {"base": digest(raw), "changed": changed, "untouched_stage_calls": 16}
    if not actors:
        return report
    pin = "4edeb95ca69d8fcbaf49c8a1e3e59fb57b7f3e8cd9b16432d4bdb3da1c1a6803"
    folder = HERE.parent / "actors"
    seal = (folder / "seals/r06.json").read_bytes()
    require(digest(seal) == pin, "unverified actor dependency")

    def source(path):
        wanted = json.loads(seal)["files"][path]["sha256"]
        file = folder / "project" / path
        data = file.read_bytes() if file.is_file() else b""
        if digest(data) != wanted:
            with zipfile.ZipFile(TEMP/"actors/versions/r06.zip") as archive:
                data = archive.read("project/"+path)
        require(digest(data) == wanted, path)
        return data.decode("utf8")

    stage = fn(source("formal/presentation_stage.gd"), "apply")
    seq(stage, 'wait_for_end: bool, source: String = "")', 'if source == "OT" and command in [',
        'var index: Variant = args.get("slot")',
        'if index is float and index >= 0.0 and index <= 5.0 and index == floorf(index):',
        'args = args.duplicate()', 'args["slot"] = int(index)', "match command:")
    commands = re.findall(r'"([^"]+)"',stage.split("command in [",1)[1].split("]",1)[0])
    require(commands == ["stage.sprite_show","stage.layer_show","stage.cutin","stage.sprite_place",
                         "stage.sprite_move","stage.sprite_z","stage.sprite_remove","stage.layer_remove"], "slot commands")
    aya = source("formal/otr_aya06_runtime.gd")
    require("_begin_poses(host,before,after,site,render)" in fn(aya,"_submit")
            and ".aya06_context(host._stage,self,site,render)" in fn(aya,"_begin_poses"), "r08 consumer")
    inputs = ["OT","OTR","OTA","OTV","NP","Prelude","ot","OT ","",None,{},False,1]
    kept, changed_slots = 0,0
    for origin in inputs:
        hint = origin if type(origin) is str and origin == "OT" else ""
        for cmd in commands + ["stage.background","transition.cross","stage.fade"]:
            for value in [0.,1.,2.,3.,4.,5.,-1.,6.,0.5,5.1,0,1,False,True,"0","0.0","05","ot.0",None]:
                assigned = value
                if hint == "OT" and cmd in commands and type(value) is float and 0 <= value <= 5 and value == math.floor(value):
                    assigned = int(value)
                expected = origin=="OT" and cmd in commands and type(value) is float and value in range(6)
                require((type(assigned) is not type(value))==expected and assigned==value,"wrong slot handling")
                if expected: changed_slots += 1
                else: kept += 1
    require(changed_slots == 48 and kept == 2669, "slot matrix")
    report.update(actors=pin, modeled_changes=changed_slots, modeled_preserved=kept)
    return report


def linked():
    files = {}
    for role in ("actors", "events", "voice", "resources", "title", "endings", "options", "identity"):
        subpath = "system/settings.gd" if role == "options" else f"motion/{role}.gd"
        path = HERE.parent / role / "project" / subpath
        if not path.is_file():
            files[role] = "pending"
            continue
        data = path.read_bytes()
        text = data.decode("utf-8")
        files[role] = digest(data)
        if role == "options":
            require(".title_choices(" in text, "settings/choices")
        elif role == "endings":
            for name in ("choices", "resolve"):
                fn(text, name)
        elif role == "identity":
            fn(text, "resolve")
        else:
            for name in ("setup", "configure", "set_paused", "reset", "active_count"):
                fn(text, name)
            for name in {"resources": ["available", "cache_bytes"], "voice": ["snapshot"],
                         "actors": ["rebind"], "events": ["rebind"]}.get(role, []):
                fn(text, name)
    return files


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--linked", action="store_true")
    args = opts.parse_args()
    syntax()
    audit = structural()
    result = {"sha256": {str(path.relative_to(HERE)).replace("\\", "/"): digest(path.read_bytes()) for path in FILES},
              "base": digest(SOURCE.read_bytes()), "grammar": "gdtoolkit", "engine": "not run", **audit}
    result["predicate_cases"] = checks(BRIDGE.read_text("utf-8"), fn, require)
    result["predicate_cases"]["rollback"] = rollback(TARGET.read_text("utf-8"), fn, require)
    result["predicate_cases"].update(stock(BRIDGE.read_text("utf-8"), fn, require))
    result["predicate_cases"]["choice"] = choices(BRIDGE.read_text("utf-8"), fn, require)
    result["predicate_cases"].update(layer_clock(BRIDGE.read_text("utf-8"), fn, require))
    result["predicate_cases"].update(fast_cut(BRIDGE.read_text("utf-8"), fn, require))
    result["predicate_cases"]["ctrl_trace"] = ctrl_trace(BRIDGE.read_text("utf-8"), fn, require, TEMP)
    from aya06 import verify_aya06
    result["aya06"] = verify_aya06(BRIDGE.read_text("utf-8"), fn, require, TEMP)
    result["roll05c"] = rolling05c()
    result["legacy_bodies"] = legacy_source(args.linked)
    if args.linked:
        result["links"] = linked()
    from production_r13 import bind_production
    result["coldbridge03"] = bind_production()
    print(json.dumps(result, indent=2))
    name = "linked-r13.json" if args.linked else "checks-r13.json"
    dest = RESULTS / name
    data = (json.dumps(result, indent=2) + "\n").encode()
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(data)
    else:
        require(dest.read_bytes()==data,"linked inputs changed since the recorded production test")


if __name__ == "__main__":
    main()
