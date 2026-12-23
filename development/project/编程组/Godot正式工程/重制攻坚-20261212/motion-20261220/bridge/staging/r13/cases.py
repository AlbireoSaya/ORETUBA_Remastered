"""Extract the actual r13 GDScript guards for failed second reads. No engine or I/O writes."""
import itertools
import json
import re
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
from check import functions
sys.path.insert(0, str(HERE.parents[1]))
from cases import _expression


def clauses(fn, *rename):
    compact = re.sub(r"\\\n\s*", " ", fn)
    guards = re.findall(r"^\s*if (.+?):\s*$", compact, re.M)
    out = []
    for guard in guards:
        for source, target in rename:
            guard = guard.replace(source, target)
        out.append(_expression(guard))
    return out


def main():
    seal = (HERE/"seal.json").read_bytes()
    assert sha256(seal).hexdigest() == "4a954e9fcf9441063cb094f82c46d4888a4406b9b387ae5c66058dd6439bb5f2"
    result = {}
    for path, meta in json.loads(seal)["files"].items():
        content = (HERE/"project"/path).read_bytes()
        assert sha256(content).hexdigest() == meta["sha256"]
        result[path] = functions(content.decode())
    g = result["motion/bridge.gd"]
    player = result["formal/player.gd"]["_restore_bookmark"]
    reject, domain, no_prev, cancelled, rebase, mismatch = clauses(g["_rollback_voice_check"],
        ("is_instance_valid(_host)", "host"), ("is_instance_valid(_host._presentation)", "present"),
        ("_host._presentation.get_instance_id()", "node"), ('state.get("kind")', "kind"),
        ("valid_reference(ref)", "valid"), ('ref.get("source")', "source"),
        ("_host._age_rating.protected_interval(ref).is_empty()", "safe"),
        ("is_same(ticket.state,state)", "same"), ('prior.get("kind")', "kind"),
        ("_host._reference(prior)", "prior_ref"), ('previous.get("epoch")', "prev_epoch"),
        ('previous.get("visit_id")', "prev_visit"), ('ticket.ref.get("epoch")', "old_epoch"),
        ('ticket.ref.get("visit_id")', "old_visit"), ('ref.has("epoch")', "has_epoch"),
        ('ref.has("visit_id")', "has_visit"), ('ref.get("epoch")', "new_epoch"),
        ('previous.get("reference",{}).get(field)', "previous_field"),
        ("ticket.ref.get(field)", "old_field"), ("state.get(field)", "current_field"),
        ("ref.get(field)", "new_field"))
    current, invalid, swapped = clauses(g["recover_slot_voice"],
        ("is_same(_accepted_state,_host._state)", "same"), ("check.is_valid()", "valid"),
        ("p._portrait_player_matches()", "matches"))
    incoming, permit = clauses(g["rebuilt_voice_check"],
        ('visual.get("sounds",{}).has("voice")', "voice"), ("check.is_valid()", "valid"),
        ('sound.get("path")', "path"), ('sound.get("position")', "offset"), ('sound.get("loop")', "loop"),
        ("false", "False"))
    def bits(n):
        return itertools.product((False,True), repeat=n)
    host_cases = rebases = activity = media = stages = 0
    for b in bits(10):
        blank, blocked, missing, stopped, obsolete, moved, busy, absent, foreign, unrated = b
        for kind in ("line", "action", "choice", "blocked"):
            bad = reject(ticket=not blank, _recovery_blocked=blocked, host=not missing,
                         _host___playing=not stopped, ticket__turn=7, _portrait_turn=7+obsolete,
                         ticket__domain=3, _host___progress_epoch=3+moved, _host___progress_modes__busy=busy,
                         present=not absent, node=1+foreign, ticket__host=1, kind=kind,
                         _host___age_rating__ready=not unrated)
            assert bad == (any(b) or kind!="line")
            host_cases+=1
    for invalid_ref, other, unsafe in bits(3):
        assert domain(valid=not invalid_ref, source="OTA" if other else "OT",safe=not unsafe)==(invalid_ref or other or unsafe)
    assert no_prev(previous=False) and not no_prev(previous=True)
    for moved, other in bits(2):
        assert cancelled(same=not moved, ref=1+other,ticket__ref=1)==(moved or other)
    for b in bits(8):
        wrong, foreign, older, next_visit, no_epoch, stale, missing_id, changed = b
        denied = rebase(kind="choice" if wrong else "line",prior_ref=1+foreign,ticket__ref=1,
                        prev_epoch=2+older,old_epoch=2,prev_visit=8+next_visit,old_visit=8,
                        has_epoch=not no_epoch, new_epoch=2 if stale else 3,has_visit=not missing_id,
                        ref__visit_id=8+changed)
        assert denied == any(b)
        rebases+=1
    assert 'for field: String in ["source","scene","step"]:' in g["_rollback_voice_check"]
    for field in ("OT","s03_03e.sob","line-415"):
        for a,b,c in bits(3):
            assert mismatch(old_field=field,new_field=field+"!"*a,current_field=field+"!"*b,
                            previous_field=field+"!"*c)==(a or b or c)
    for b in bits(6):
        absent, p, s, gen, track, offset = b
        assert swapped(matches=not absent,held__player=2+p,ticket__player=2,held__stream=3+s,ticket__stream=3,
                       held__generation=4+gen,ticket__generation=4,held__path=5+track,ticket__path=5,
                       held__offset=0.7459410429000854+offset,ticket__offset=0.7459410429000854)==any(b)
        activity+=1
    for b in bits(7):
        blank, absent, nocopy, expired, foreign, rewound, loop = b
        admitted = not incoming(ticket=not blank,voice=not absent) and permit(previous=not nocopy,valid=not expired,
                 path="original" if not foreign else "replacement", ticket__path="original",
                 offset=0.0 if rewound else 0.7459410429000854,ticket__offset=0.7459410429000854,loop=loop)
        assert admitted == (not any(b))
        media+=1
    prior = g["rebuilt_voice_check"]
    assert prior.index("visual.sounds = visual.sounds.duplicate(false)") < prior.index('visual.sounds.erase("voice")')
    steps = ['var previous_visual: Dictionary = _presentation.snapshot()', '_motion_bridge.retire("restore")',
             'var prior: Dictionary = _session.restore(previous)', 'var prior_check := _motion_bridge.rebuilt_voice_check(',
             '_presentation.restore(previous_visual, false, {}, previous_reference, Callable(), {}, Callable(), prior_check)',
             '_motion_bridge.reject_recovery()', '_present(prior, true)', '_motion_bridge.recover_previous(not _playing)']
    positions = [player.index(step) for step in steps]
    assert positions == sorted(positions)
    failure = _expression(re.search(r"if (not motion_stage_ok.+):\n\s*_motion_bridge.reject_recovery\(\)",player)[1])
    for b in bits(3):
        stage, chapter, aya = b
        assert failure(motion_stage_ok=stage,motion_06c_ok=chapter,motion_aya_ok=aya)==(not all(b))
        stages+=1
    assert '_recovery_blocked = true' in g["reject_recovery"]
    assert 'or _recovery_blocked or not _transition.is_empty()' in g["_restored_voice_status"]
    print("r13 scalar rejection checks passed", dict(host=host_cases, rebases=rebases,
          player_ownership=activity, late_sound=media, late_stage=stages))


if __name__ == "__main__":
    main()
