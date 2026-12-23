"""Evaluate the bridge's pure guards exactly as written, with controlled scalar inputs."""
import ast
import itertools
import re


def _expression(raw):
    # Keep operators and order. Replace Godot predicates by fixture inputs.
    raw = re.sub(r"\\\n\s*", " ", raw.strip())
    raw = re.sub(r"([_a-zA-Z][._a-zA-Z]+)\.is_empty\(\)", r"(not \1)", raw)
    raw = re.sub(r"\bnull\b", "None", raw)
    raw = raw.replace("_fast()", "is_fast")
    raw = re.sub(r"(?<=\w)\.(?=\w)", "__", raw)
    tree = ast.parse(raw, mode="eval")
    safe = (ast.Expression, ast.Name, ast.Load, ast.BoolOp, ast.UnaryOp, ast.IfExp,
            ast.And, ast.Or, ast.Not, ast.List, ast.Constant, ast.Compare,
            ast.Eq, ast.NotEq, ast.In, ast.NotIn, ast.Gt, ast.Lt, ast.GtE)
    if not all(isinstance(n, safe) for n in ast.walk(tree)):
        raise ValueError(raw)
    code = compile(tree, "bridge scalar predicate", "eval")

    def run(**values):
        return eval(code, {"__builtins__": {}}, values)
    return run


def _return(source):
    return _expression(source.split("\n\treturn ", 1)[1].strip())


def checks(bridge, fn, require):
    stats = {}
    quality = _return(fn(bridge, "automatic_mode"))
    samples = 0
    for cores, memory in itertools.product((-1, 0, 2, 4, 5, 8, 16), (-1, 0, 2**32-1, 2**32, 2**32+1, 2**33)):
        expected = "low" if cores <= 4 or memory <= 4 * 1024**3 else "standard"
        require(quality(threads=cores, physical=memory) == expected, ("auto", cores, memory))
        samples += 1
    stats["auto"] = samples

    text = (fn(bridge, "_domain") + fn(bridge, "_committed_domain")).replace("\\\n", " ")
    parts = re.findall(r"^\tif (.+?):\n\t\treturn \"\"", text, re.M)
    require(len(parts) == 3, "expected admission guard and two committed-domain guards")
    guards = list(map(_expression, parts))
    samples = valid = 0
    for flags in itertools.product((False, True), repeat=11):
        ready, available, busy, old, loading, restoring, pending, missing_history, owner, ticket, blocked = flags
        for requested, restored, history in itertools.product(("personal", "cleared", ""), repeat=3):
            values = dict(_host___title_data_initialized=ready, _host___available=available,
                          _host___progress_modes__busy=busy, _profile_domain=restored,
                          _host___progress_epoch=7, _profile_epoch=6 if old else 7,
                          _transition="restore" if loading else "", _host___restoring=restoring, _recovery_blocked=blocked,
                          _host___quick_load_owner=1 if owner else 0, _host___ui__pending_quick_load=7 if ticket else None,
                          _host___prelude_restore_pending=pending, domain=requested,
                          _host___navigation___history=None if missing_history else True,
                          _host___navigation___history__progress_mode=history)
            actual = not any(guard(**values) for guard in guards)
            expected = (flags == (True, True) + (False,) * 9
                        and requested == restored == history and requested != "")
            require(actual == expected, ("domain", values))
            samples += 1
            valid += int(actual)
    stats.update(domain=samples, admissible_domains=valid)

    fast = _return(fn(bridge, "_fast"))
    live = _return(fn(bridge, "_story_live"))
    samples = 0
    for flags in itertools.product((False, True), repeat=8):
        restore, route, prelude, quick, queued, force, modifier, np_input = flags
        for mode in ["", "自动", "快进"]:
            result = fast(_host___restoring=restore, _host___applying_route=route,
                          _host___prelude_restore_pending=prelude, _host___quick_load_owner=int(quick),
                          _host___ui__pending_quick_load=0 if queued else None, _host___ui__mode=mode,
                          _host___force_skip_keys=force, _host___chapter_modifier_keys=modifier,
                          _host___np_fast_input=np_input)
            require(result == (any(flags) or mode == "快进"), ("fast", flags, mode))
            samples += 1
    stats["fast"] = samples

    samples = live_count = 0
    for scope in ["idle", "gallery", "title", "story"]:
        for flags in itertools.product((False, True), repeat=9):
            reset, paused, seek, stopped, overlay, visible, busy, is_fast, empty = flags
            result = live(_scope=scope, _resetting=reset, _paused=paused, _seeking=seek, _host___playing=not stopped,
                          _host___overlay=1 if overlay else None, _host___confirm__visible=visible,
                          _host___progress_modes__busy=busy, is_fast=is_fast, _row=not empty)
            require(result == (scope == "story" and not any(flags)), ("story", flags, scope))
            samples += 1
            live_count += int(result)
    stats.update(story=samples, admissible_story=live_count)
    hold = fn(bridge, "_sync_pause").split("var value: bool = ", 1)[1].split("\n\tvar changed := value != _paused", 1)[0]
    pause = _expression(hold)
    samples = 0
    for scope in ["idle", "gallery", "title", "story"]:
        for flags in itertools.product((False, True), repeat=10):
            confirm, nav, sheet, shown, quick, queued, card, visible, overlay, previous = flags
            result = pause(_scope=scope, _host___confirm__visible=confirm, _host___navigation__visible=nav,
                           _sheet=1 if sheet else None, _sheet__visible=shown,
                           _host___quick_load_owner=int(quick), _host___ui__pending_quick_load=7 if queued else None,
                           _card=1 if card else None, _card__visible=visible,
                           _host___overlay=42 if overlay else None, _story_paused=previous)
            expected = (confirm or nav or (sheet and shown) or quick or queued
                        or (scope == "title" and card and visible) or (scope != "gallery" and overlay)
                        or (scope == "story" and previous))
            require(result == expected, ("pause", flags, scope))
            samples += 1
    stats["pause"] = samples
    return stats


def rollback(player, fn, require):
    condition = re.search(r"if (not motion_stage_ok.+):\n\s*_motion_bridge\.reject_recovery\(\)",
                          fn(player, "_restore_bookmark"))[1]
    refused = _expression(condition)
    for stage, otc, aya in itertools.product((False, True), repeat=3):
        actual = refused(motion_stage_ok=stage, motion_06c_ok=otc, motion_aya_ok=aya)
        require(actual == (not all((stage, otc, aya))), ("rollback", stage, otc, aya))
    return 8


def _compact(raw):
    return re.sub(r"\\\n\s*", " ", raw.strip())


def stock(bridge, fn, require):
    test = _compact(fn(bridge, "_page_context"))
    condition = re.search(r"if (not _accepted or [^\n]+):\n\t\treturn \{\}", test)[1]
    condition = condition.replace("is_same(_accepted_state, _host._state)", "same_state")
    condition = condition.replace("_domain().is_empty()", "missing_domain")
    blocked = _expression(condition)
    samples = allowed = 0
    for flags in itertools.product((False, True), repeat=14):
        old, changing, reset, seek, pause, held, idle, modal, confirm, quick, switched, changed, unknown, denied = flags
        result = blocked(reading=False, _accepted=not old, _transition="restore" if changing else "", _resetting=reset,
                         _seeking=seek, _paused=pause, _story_paused=held, _host___playing=not idle,
                         _host___overlay=None if not modal else 12, _host___confirm__visible=confirm,
                         is_fast=quick, _accepted_epoch=7, _host___progress_epoch=8 if switched else 7,
                         same_state=not changed, _host___age_rating__ready=not unknown, missing_domain=denied)
        require(result == any(flags), ("stock", flags))
        allowed += int(not result)
        samples += 1
    age = re.search(r"if (not valid_reference\(ref\)[^\n]+):", test)[1]
    age = age.replace("valid_reference(ref)", "valid").replace("_host._age_rating.protected_interval(ref).is_empty()", "ordinary")
    deny_age = _expression(age)
    for valid, ordinary in itertools.product((False, True), repeat=2):
        require(deny_age(valid=valid, ordinary=ordinary) == (not valid or not ordinary), "stock guard")
    return {"stock": samples, "admissible_stock": allowed, "stock_age": 4}


def _vary(raw, substitutions, inputs, expected, require, name):
    for before, after in substitutions.items():
        require(before in raw, (name, before))
        raw = raw.replace(before, after)
    predicate = _expression(raw)
    args = {k: pair[0] for k, pair in inputs.items()}
    require(predicate(**args) == expected, (name, args))
    count = 1
    for key, pair in inputs.items():
        for alternate in pair[1:]:
            require(predicate(**{**args, key: alternate}) != expected, (name, key, alternate))
            count += 1
    return count


def choices(bridge, fn, require):
    same = _compact(fn(bridge, "_same_choice_owner"))
    calls = _compact(fn(bridge, "_choice_published"))
    count = _vary(same.split("\n\treturn ", 1)[1], {
        "Engine.get_process_frames()": "frame", "_committed_domain()": "domain",
        "opening.get_instance_id()": "owner", "is_instance_valid(opening._stage)": "valid",
        "opening._stage.is_queued_for_deletion()": "retired",
        "opening._stage.is_visible_in_tree()": "visible",
        "opening._stage.get_parent()": "parent",
    }, {
        "receipt__frame": (31, 30), "frame": (31, 32),
        "receipt__domain": ("personal", "cleared"), "domain": ("personal", "", "cleared"),
        "opening___progress_mode": ("personal", "cleared"),
        "receipt__progress": (3, 2), "_host___progress_epoch": (3, 4),
        "receipt__owner": (47, 48), "owner": (47, 48),
        "receipt__session": (4, 3), "opening___generation": (4, 5),
        "receipt__epoch": ("P", ""), "opening___epoch": ("P", "Q"),
        "valid": (True, False), "retired": (False, True), "visible": (True, False),
        "parent": (18, 19), "_host___stage_canvas": (18, 17),
    }, True, require, "same jump")
    first = re.search(r"if (receipt\.calls[^\n]+):\n\t\treturn false", calls)[1]
    count += _vary(first, {
        'is_same(receipt.get("seen"), row)': "observed", "is_same(receipt.before, row)": "previous",
        "opening._stage.get_instance_id()": "stage", 'row.get("kind")': "kind",
        'row.get("prelude_source_choice") is int': "source_choice",
        'row.get("options") is Array': "typed", 'row.get("prelude_operation")': "op",
        'opening._held_context.get("operation_id")': "active_op",
        'opening._held_context.get("visit_id")': "active_visit",
        '_host._navigation.reached_choices.cursor()': "cursor",
    }, {
        "receipt__calls": (1, 0, 2), "observed": (True, False), "previous": (False, True),
        "stage": (12, 11), "receipt__stage": (11, 12), "kind": ("choice", "line"),
        "source_choice": (True, False), "typed": (True, False), "row__options": (True, False),
        "op": ("p/3", "p/2", None), "active_op": ("p/3", "p/2"), "receipt__operation": ("p/3", "p/1"),
        "opening___visit": ("p/9", "p/8"), "active_visit": ("p/9", "p/8"), "receipt__visit": ("p/9", ""),
        "opening___cursor": ("r", "other"), "receipt__mark__reference": ("r", "other"),
        "cursor": ("b", None), "receipt__cursor": ("b", "a"),
    }, False, require, "new publication")
    count += _vary(calls.split("\n\treturn ", 1)[1], {
        'ref.get("epoch")': "epoch", 'row.get("epoch")': "actual_epoch",
        'ref.get("visit_id")': "visit", 'row.get("visit_id")': "actual_visit",
        '_host._age_rating.protected_interval(ref).is_empty()': "ordinary",
    }, {
        "epoch": ("p", "q"), "actual_epoch": ("p", "q"), "receipt__epoch": ("p", "q"),
        "visit": ("p/2", "p/1"), "actual_visit": ("p/2", "p/1"), "receipt__visit": ("p/2", "p/3"),
        "_host___age_rating__ready": (True, False), "ordinary": (True, False),
    }, True, require, "age and visit")
    condition = re.search(r"if (reached\._position[^\n]+):\n\t\treturn false", calls)[1]
    count += _vary(condition.replace("reached._path.size()", "size"),
                   {"reached._path[reached._position]": "lease"},
                   {"reached___position": (0, -1, 2), "size": (2, 0), "lease": ("A", "B"), "receipt__mark__lease": ("A", "B"),
                    "reached___last_operation": ("op", "earlier"), "receipt__operation": ("op", "other")},
                   False, require, "original lease")
    field_check = re.search(r"if (row\.get\(field\)[^\n]+):\n\t\t\treturn false", calls)[1]
    for name, value in [("source", "Prelude"), ("scene", "scene1"), ("step", "step20")]:
        count += _vary(field_check, {"row.get(field)": "given", "receipt.mark.reference.get(field)": "wanted",
                                     "ref.get(field)": "ref"},
                       {"given": (value, None, "other"), "wanted": (value, None, "other"),
                        "ref": (value, None, "other")}, False, require, name)
    final = _compact(fn(bridge, "finish_reached_choice"))
    stale = re.search(r"if (token != _generation[^\n]+):", final)[1]
    count += _vary(stale, {}, {"token": (15, 14), "_generation": (15, 16),
                              "_choice_receipt": (True, False)}, False, require, "one-shot token")
    return count


def layer_clock(bridge, fn, require):
    """Active temporary layer only. Check invalidation before suspension."""
    test = _compact(fn(bridge, "_stock_clock"))
    bad = re.search(r"if ([^\n]+):\n\t\treturn -1", test)[1].replace(
        "is_same(_accepted_state, _host._state)", "same_state")
    paused = re.search(r"if ([^\n]+):\n\t\treturn 0", test)[1]
    revoked, stopped = _expression(bad), _expression(paused)
    counts = {-1: 0, 0: 0, 1: 0}
    for flags in itertools.product((False, True), repeat=15):
        reset, seek, old, changing, blocked, idle, busy, changed, missing, stale, fast, pause, held, overlay, confirm = flags
        clear = revoked(_resetting=reset, _seeking=seek, _accepted=not old, _transition="restore" if changing else "",
                        _recovery_blocked=blocked, _host___playing=not idle, _host___progress_modes__busy=busy,
                        _accepted_epoch=11, _host___progress_epoch=12 if changed else 11, _host___age_rating__ready=not missing,
                        same_state=not stale, is_fast=fast)
        stop = stopped(_paused=pause, _story_paused=held, _host___overlay=1 if overlay else None,
                       _host___confirm__visible=confirm)
        actual = -1 if clear else 0 if stop else 1
        expected = -1 if any(flags[:11]) else 0 if any(flags[11:]) else 1
        require(actual == expected, ("layer", flags))
        counts[actual] += 1
    require(counts == {-1: 32752, 0: 15, 1: 1}, counts)
    page = fn(bridge, "_stock_changed")
    keys = re.search(r'for field: String in (\[.*\]):', page)[1]
    keys = ast.literal_eval(keys)
    require(keys == ["source", "scene", "epoch", "visit_id"], "scope identity changed")
    require('current.get(field) != _stock_page.get(field)' in page, "identity test")
    count = 0
    for flags in itertools.product((False, True), repeat=6):
        previous = {"source": "OT", "scene": "a", "epoch": "epoch", "visit_id": "1", "step": "line-1"}
        current = previous.copy()
        for key, change in zip(previous, flags):
            if change:
                current[key] += "-changed"
        actual = flags[5] or any(current.get(key) != previous[key] for key in keys)
        require(actual == (any(flags[:4]) or flags[5]), ("row transition", flags))
        count += 1
    return {"layer_clock": sum(counts.values()), "layer_transition": count}


def fast_cut(bridge, fn, require):
    """The read-only OT fast case has no effect on stock/service decisions."""
    test = _compact(fn(bridge, "_page_context"))
    stage_valid = _expression(re.search(r"if (cut and \(not is_instance_valid\(stage\)[^\n]+):", test)[1]
                              .replace("is_instance_valid(stage)", "valid").replace("_live_cut(stage)", "live"))
    select = _expression(re.search(r"var reading := (.+)", test)[1].replace("_reading_cut()", "eligible"))
    visit = _compact(fn(bridge, "visit"))
    entered = _expression(re.search(r"if (published and [^\n]+):", visit)[1]
                          .replace("is_same(_accepted_state, state)", "repeated")
                          .replace('state.get("kind")', "kind")
                          .replace('state.get("token") is String', "typed")
                          .replace('state.get("action") is Dictionary', "dictionary")
                          .replace('state.action.get("command") in ["ot.stage_approx", "otr.aya06_program"]', 'approx')
                          .replace('_reading_cut()', 'origin_allowed'))
    admissible = _expression(re.search(r"if (cut and not reading):", test)[1])
    reading = _return(fn(bridge, "_reading_cut"))
    raw = re.search(r"if (not _accepted or [^\n]+):\n\t\treturn \{\}", test)[1]
    blocked = _expression(raw.replace("is_same(_accepted_state, _host._state)", "same_state")
                          .replace("_domain().is_empty()", "missing_domain"))
    raw = re.search(r"if (cut and \(ref\.source[^\n]+):\n\t\treturn \{\}", test)[1]
    reject = _expression(raw.replace('state.get("kind")', "kind")
                         .replace('state.get("action") is Dictionary', "has_command")
                         .replace('state.action.get("command")', "command").replace('"ot.stage_approx"', 'wanted'))
    publish = modes = triggers = references = stages = 0
    for flags in itertools.product((False, True), repeat=9):
        published, restored, previous, repeated, action, typed, dictionary, approx, source_ok = flags
        allowed = entered(published=published, restored=restored, _transition="restore" if previous else "",
                          repeated=repeated, kind="action" if action else "line", typed=typed, dictionary=dictionary,
                          approx=approx, origin_allowed=source_ok)
        require(allowed == (published and not any(flags[1:4]) and all(flags[4:])), ("page", flags))
        publish += 1
    for ask, valid, live in itertools.product((False, True), repeat=3):
        require(stage_valid(cut=ask, valid=valid, live=live) == (ask and not (valid and live)), "owner")
        stages += 1
    token = _compact(fn(bridge, "_live_cut")).split("\n\treturn ", 1)[1]
    stages += _vary(token, {
        "is_instance_valid(_host)": "host",
        "_host._state.get(\"token\")": "stamp",
        "is_instance_valid(_host._presentation)": "shown",
        "node.get_parent()": "parent",
        "node.is_inside_tree()": "inside",
        "node.is_queued_for_deletion()": "closing",
    }, {"host": (True, False), "_cut_token": ("t/17", "", "t/18"),
        "_host___action_token": ("t/17", None, "t/18"), "stamp": ("t/17", None, "t/18"),
        "shown": (True, False), "node": ("stage", "other"), "_host___presentation___stage": ("stage", "other"),
        "parent": ("present", "other"), "_host___presentation": ("present", "other"),
        "inside": (True, False), "closing": (False, True)}, True, require, "stage identity")
    for mode, flags in itertools.product(("", "自动", "快进", "other"), itertools.product((False, True), repeat=9)):
        restore, route, prelude, owner, quick, chapter, np, meter, menu = flags
        eligible = reading(_host___ui__mode=mode, _host___restoring=restore, _host___applying_route=route,
                           _host___prelude_restore_pending=prelude, _host___quick_load_owner=int(owner),
                           _host___ui__pending_quick_load=1 if quick else None,
                           _host___chapter_modifier_keys=chapter, _host___np_fast_input=np,
                           _host___chapter_line=meter, _host___chapter_skip_menu=menu)
        for ask in (False, True):
            actual = select(cut=ask, eligible=eligible)
            require(actual == (ask and mode != "other" and not any(flags)), ("mode", mode, flags, ask))
            require(admissible(cut=ask,reading=actual) == (ask and not actual), "native admission")
            modes += 1
    # A still-live OT action may be submitted during any legal input order.
    # No state/token is created by these input flags. Stock is still denied on seek.
    orders = 0
    for mode, held, advanced, seek, ask in itertools.product(
            ("", "自动", "快进"), (False, True), (False, True), (False, True), (False, True)):
        active = mode=="快进" or held
        eligible = reading(_host___ui__mode=mode, _host___restoring=False, _host___applying_route=False,
                           _host___prelude_restore_pending=False, _host___quick_load_owner=0,
                           _host___ui__pending_quick_load=None, _host___chapter_modifier_keys=False,
                           _host___np_fast_input=False, _host___chapter_line=False, _host___chapter_skip_menu=False,
                           _host___force_skip_keys=held, _host___force_skip_advanced=advanced)
        reject_gate = blocked(reading=select(cut=ask,eligible=eligible), _accepted=True, _transition="",
                              _resetting=False, _seeking=seek, _paused=False, _story_paused=False,
                              _host___playing=True, _host___overlay=None, _host___confirm__visible=False,
                              is_fast=active, _accepted_epoch=7, _host___progress_epoch=7, same_state=True,
                              _host___age_rating__ready=True, missing_domain=False)
        require(reject_gate == (not ask and (seek or active)), ("input order", mode, held, advanced, seek, ask))
        orders += 1
    for flags in itertools.product((False, True), repeat=13):
        old, changing, reset, seek, pause, held, idle, modal, confirm, switched, changed, unknown, denied = flags
        result = blocked(reading=True, _accepted=not old, _transition="restore" if changing else "", _resetting=reset,
                         _seeking=seek, _paused=pause, _story_paused=held, _host___playing=not idle,
                         _host___overlay=None if not modal else 12, _host___confirm__visible=confirm, is_fast=True,
                         _accepted_epoch=7, _host___progress_epoch=8 if switched else 7,
                         same_state=not changed, _host___age_rating__ready=not unknown, missing_domain=denied)
        require(result == any(flags[:3] + flags[4:]), ("cut", flags))
        triggers += 1
    for enabled, source, kind, typed, command in itertools.product(
            (False, True), ("OT", "OTA", "OTV", "OTR", "NP", "Prelude", ""),
            ("action", "line", "choice", None), (False, True), ("ot.stage_approx", "ot.stage_visual", None)):
        refused = reject(cut=enabled, ref__source=source, kind=kind, has_command=typed, command=command, wanted="ot.stage_approx")
        expected = enabled and not (source == "OT" and kind == "action" and typed and command == "ot.stage_approx")
        require(refused == expected, ("kind", enabled, source, kind, typed, command))
        references += 1
    return {"input_orders": orders, "cut_entrance": publish, "cut_actual_stage": stages, "cut_modes": modes, "cut_barriers": triggers, "cut_references": references}


def ctrl_trace(bridge, fn, require, temp):
    """Bind the original Ctrl failure and button control to the same combined06."""
    import hashlib
    import json
    raw = (temp / "regression/guard06/duet/result.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == "2f65b0b49ce36c7247405ab0e531bb35f2059930ee33241b42020dfe6f74372a", "input drift")
    trace = json.loads(raw)
    require(trace["pin"] == "4b84f64cb8d2d924f2602aa5750fdac2a164332723049b625e2328a1ad2d3fb1"
            and trace["all_ages"] and not trace["errors"], "combined06")
    selector = _return(fn(bridge, "_reading_cut"))
    live = _compact(fn(bridge, "_live_cut"))
    require("_host._action_token == _cut_token" in live and "_host._state.get(\"token\") == _cut_token" in live, "token")
    def sample(f):
        require(f["where"][:2] == ["OT", "s01_02a.sob"] and not f["paused"] and not f["overlay"], f["frame"])
        return selector(_host___ui__mode=f["mode"], _host___force_skip_keys=f["ctrl"],
                        _host___force_skip_advanced=f["advanced"], _host___restoring=f["restoring"],
                        _host___applying_route=f["applying"], _host___prelude_restore_pending=f["pre_pending"],
                        _host___quick_load_owner=f["quick"], _host___ui__pending_quick_load=None,
                        _host___chapter_modifier_keys=f["chapter_modifier"], _host___np_fast_input=f["np_fast"],
                        _host___chapter_line=False, _host___chapter_skip_menu=False)
    rows = [q for q in trace["input_changes"] if q["kind"] == "action" and q["command"] == "ot.stage_approx"
            and q["where"] == ["OT", "s01_02a.sob", "ot-approx:s01_02a.sob:41348"]]
    control = next(q for q in rows if q["frame"] == 468)
    button = next(q for q in rows if q["mode"] == "快进" and not q["ctrl"])
    # Gate only. The trace does not carry the live stage identity or the command token.
    require(control["ctrl"] == 1 and control["advanced"] and not control["mode"]
            and sample(control) and sample(button), "two real input routes")
    after = trace["inputs"]["ctrl"]["after_release"]
    require(after["kind"] == "line" and not after["ctrl"] and after["advanced"], "released old line")
    check = _compact(fn(bridge, "_page_context"))
    kind = re.search(r"if (cut and \(ref\.source[^\n]+):\n\t\treturn \{\}", check)[1]
    kind = _expression(kind.replace('state.get("kind")', 'kind').replace('state.get("action") is Dictionary', "typed")
                       .replace('state.action.get("command")', "command").replace('"ot.stage_approx"', 'wanted'))
    require(kind(cut=True, ref__source=after["where"][0], kind=after["kind"], typed=False,
                 command=after["command"], wanted="ot.stage_approx"), "held history cannot grant a line")
    actual = [q["clock"] for q in trace["runs"]["ctrl"]["frames"] if q["frame"] in (469,470)]
    require([(x["elapsed"], x["duration"], x["pose"]) for x in actual] == [(142, 300, -1), (262, 300, -1)], "original failure")
    return 3
