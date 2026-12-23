"""Recompute the pinned code chains over existing manifest overlays, without touching game media."""
import json
import sys
from diagnose import I, INDEX, sha
from recheck import CHAIN_KEYS, CHAINS, identities
from timeline import BASE, read_case


def audit():
    originals = identities()
    expected = json.loads((I / "performance/chains01.json").read_bytes())
    index = {r["path"]:r["sha256"] for r in map(json.loads, INDEX.read_bytes().splitlines())}
    cases = {}
    for path in [
        "performance/experiment02/diagnostic",
        "startup/r01/diagnostic", "startup/r02/diagnostic", "startup/r03/diagnostic",
        "release/combined01", "release/combined02", "release/combined03",
    ]:
        raw = (I / path / "delta.json").read_bytes()
        spec = json.loads(raw)
        assert spec["base"] == BASE and spec["diagnostic"] and not spec["publishable"]
        changes = {k:(v["sha256"] if isinstance(v,dict) else v) for k,v in spec["overlay"].items()}
        assert not {name for name in CHAIN_KEYS if name in changes}
        chains = {}
        for name in CHAIN_KEYS:
            paths = expected[name]["code"]
            actual = sha("\n".join(changes.get(k,index[k]) for k in paths).encode())
            alternate = [key for k in paths for key in (k+"c",k+".remap") if key in changes]
            changed = [k for k in paths if k in changes and changes[k] != index[k]]
            chains[name] = dict(actual=actual, changed=changed, redirected=alternate,
                                match=not alternate and actual==originals[name]["raw"])
        misses = {k for k,v in chains.items() if not v["match"]}
        if path.startswith("performance/"):
            assert misses == set(CHAIN_KEYS[:2])
            assert all(chains[k]["changed"]==["formal/ot_approx_program.gd"] for k in misses)
        else:
            assert not misses
        cases[path] = {"delta_sha":sha(raw),"pck":spec["pck"],"results":chains}
    # The A/B/A case is historical. The excluded B measurement must never serve as
    # a comparison point for the unrelated startup queue and Continue experiment.
    profile = []
    for n in (1,2,3):
        item = read_case("aba0%d-trip" % n)
        assert item["case"] == "trip"
        assert item["launch"]["sha256"] == (BASE if n!=2 else cases["performance/experiment02/diagnostic"]["pck"])
        ticks = item["marks_us"]
        profile.append(dict(tag=item["tag"], launch=item["launch"], files=item["hashes"],
            ready_ms=item["process_ms"]["full_menu"], first_menu_ms=item["process_ms"]["menu_draw"],
            title_work_to_attach_ms=round((ticks["player_added"]-ticks["title_work"])/1000,3),
            staged_to_attach_ms=round((ticks["player_added"]-ticks["staged_player"])/1000,3) if "staged_player" in ticks else None))
    for key in ("probe","seed","low","runner","seat","warm_from"):
        assert all(q["launch"][key]==profile[0]["launch"][key] for q in profile)
    return dict(chains_file=CHAINS, settings02=BASE, originals=originals, manifest_checks=cases, aba=profile)


if __name__=="__main__":
    if not __debug__ or not sys.dont_write_bytecode:
        raise SystemExit("Use python -B without -O")
    obj = audit()
    raw = (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2)+"\n").encode()
    print(sha(raw), [(q["tag"],q["title_work_to_attach_ms"],q["staged_to_attach_ms"]) for q in obj["aba"]])
    if "--record" in sys.argv:
        with (I / "startup/eligibility-r01.json").open("xb") as out:
            out.write(raw)
