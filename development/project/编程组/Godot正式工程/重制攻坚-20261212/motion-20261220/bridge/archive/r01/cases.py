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
            ast.Eq, ast.NotEq, ast.In, ast.NotIn, ast.Gt)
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

    text = fn(bridge, "_domain").replace("\\\n", " ")
    parts = re.findall(r"^\tif (.+?):\n\t\treturn \"\"", text, re.M)
    require(len(parts) == 2, "expected two domain guards")
    guards = list(map(_expression, parts))
    samples = valid = 0
    for flags in itertools.product((False, True), repeat=8):
        ready, available, busy, old, loading, restoring, pending, missing_history = flags
        for requested, restored, history in itertools.product(("personal", "cleared", ""), repeat=3):
            values = dict(_host___title_data_initialized=ready, _host___available=available,
                          _host___progress_modes__busy=busy, _profile_domain=restored,
                          _host___progress_epoch=7, _profile_epoch=6 if old else 7,
                          _transition="restore" if loading else "", _host___restoring=restoring,
                          _host___prelude_restore_pending=pending, domain=requested,
                          _host___navigation___history=None if missing_history else True,
                          _host___navigation___history__progress_mode=history)
            actual = not any(guard(**values) for guard in guards)
            expected = (flags == (True, True, False, False, False, False, False, False)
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
    return stats
