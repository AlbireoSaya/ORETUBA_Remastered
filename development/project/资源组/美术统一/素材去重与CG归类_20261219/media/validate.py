"""Independent readback of the frozen table relationships. Use media.py verify."""
from argparse import Namespace
from collections import Counter, defaultdict
import json
import os
from pathlib import Path

from fingerprints import (ROOT, HERE, F, S, D, DB, read, digest, measure, stamp,
                          require, catalog, CATALOG_SHA, PLAN)
from sources import EXACT, POLICY, AUDIO, lookup
from ota_binding import check as movie_check
from media import show, uses, table, resolve
from build import aggregate
from conditions import (CANDIDATE_FIELDS, POLICY_FIELDS, OWNER_KEYS, check_code, candidate, policy_context)


def sample_cases():
    fields = dict(source="OTR", scene="s03c_06a.tob", use=None, role=None, asset=None, pc=2352, limit=10)
    rows = uses(Namespace(**fields))["results"]
    pairs = {(r["role"], r["use_id"], r["parts"][0]["object_sha256"]) for r in rows}
    require(pairs == {
        ("bgm_number_intro", "699812", "ea09e8203484a06b4268e97e4951ecb8c5d97c317998c8cbed8d41e2255df1f7"),
        ("bgm_number_loop", "699813", "dbf7cdfe993b3fab468be3d05c5aac5d4dd11a1a0efe87a331d25c396ce3d9eb")
    }, "intro and loop must remain independent")
    fields.update(use="699812", source="OTV")
    require(not uses(Namespace(**fields))["results"], "source collision")
    fields.update(use="598892", source="OTV", scene="S02_15C", pc=None)
    films = uses(Namespace(**fields))["matching_release_movies"]
    require(len(films) == 1 and films[0]["subtitle_carriage"] == "original_japanese_credits_no_bilingual_lyrics",
            "release-only film")
    voice = show("2fa7d2e18d8bb0527e9fd4572b0ba0d7ac779251f7fb53c95b1704d342ede996")
    require(voice["evidence"]["r05"]["items"][0]["display"]["voice_hint"] == "KUR1255", "speaker")
    require(resolve(voice["aliases"][0]["key"])[0] == voice["object"]["sha256"], "key lookup")
    alias = read(EXACT)["aliases"][0]
    require(resolve(alias["old_uri"])[0] == alias["sha256"], "declared alias")
    policy = read(POLICY)["entries"][0]
    sha, resolved = resolve(policy["old_uri"], policy["owner"])
    require(sha == policy["read_sha256"] != policy["old_sha256"]
            and resolved["kind"] == "different_bytes_policy", "nonidentical audio policy")
    try:
        resolve("res://media/bad/" + sha + ".ogg")
    except ValueError:
        pass
    else:
        raise ValueError("URI matched by filename alone")
    # A hard link and a second full copy consume two allocations, never three.
    a = {"path": "x/a.ogg", "bytes": 10, "links": 2, "allocated_bytes": 4096,
         "physical_id": "1:1", "role": "audio", "keys": ["r05"]}
    records = [a, dict(a, path="x/b.ogg"), dict(a, path="y/c.ogg", physical_id="1:2", links=1)]
    _, totals = aggregate({"a": records})
    require((totals["logical_bytes"], totals["physical_bytes"], totals["unique_bytes"],
             totals["allocated_bytes"], totals["theoretical_allocated_difference"]) ==
            (30, 20, 10, 8192, 4096), "hard-link fixture")
    return ["OTR intro and loop", "wrong source", "OTV film language", "OT voice and display", "m: key",
            "exact redirect", "distinct byte policy", "unknown URI", "hard link plus copy"]


def check_conditions(candidates, contexts, policies):
    require(candidates == sorted(table("candidates"), key=lambda x: (x["doc"], x["pointer"])),
            "candidate completeness")
    require(contexts == sorted(table("policy-contexts"), key=lambda x: (x["doc"], x["pointer"])),
            "policy context completeness")
    groups = defaultdict(list)
    for entry in candidates:
        groups[entry["uri"]].append(entry)
    old = {u for u in groups if u.startswith("res://media/r04/objects/")}
    require(len(old) == 188 and len(groups) == 192 and len(candidates) == 382, "candidate denominator")
    for uri, markers in groups.items():
        sha, match = resolve(uri)
        require(sha == markers[0]["sha256"] and match["runtime_admission"] == "not_tested"
                and sorted(match["references"], key=lambda x: (x["doc"], x["pointer"])) == markers, uri)
        if uri in old:
            require(len(markers) == 2 and match["relation"] == "static_association", uri)
    item = next(x for x in candidates if x["kind"] == "candidate_r05_physical")
    result = show(item["uri"])
    require({x["doc"] for x in result["match"]["references"]} == {21, 22}
            and any(x["path"] == (D / item["alternate"][6:]).as_posix() for x in result["aliases"]),
            "r04 location and alternate")
    fake = item["uri"].replace("/r04/", "/unexpected-r04/")
    try:
        resolve(fake)
    except ValueError:
        pass
    else:
        raise ValueError("unregistered old address is searchable")
    checks = 0
    for i, policy in enumerate(policies):
        uri = policy["old_uri"]
        owner = policy["owner"]
        expected = policy["old_sha256"] if i == 0 else None
        for who in [None, {}, *[{k: v for k, v in owner.items() if k != missing}
                                for missing in OWNER_KEYS],
                    *[dict(owner, **{k: v + 1 if type(v) is int else v + "_wrong"})
                      for k, v in owner.items()]]:
            sha, match = resolve(uri, who)
            require(sha == expected and not match["owner_identity_match"] and
                    match["selection"] == ("physical_original" if i == 0 else "unbound"), (i, who))
            checks += 1
        for kw in ({"supplied_sha": "0"*64}, {"supplied_bytes": policy["old_bytes"]+1}):
            sha, match = resolve(uri, owner, **kw)
            require(sha == expected and not match["supplied_metadata_match"], (i, kw))
            checks += 1
        sha, match = resolve(uri, owner, supplied_sha=policy["old_sha256"],
                             supplied_bytes=policy["old_bytes"])
        require(sha == policy["read_sha256"] and match["selection"] == "conditional_target"
                and match["runtime_admission"] == "not_tested", i)
        checks += 1
        display = show(uri)
        require((display["object"] or {}).get("sha256") == expected
                and display["conditional_rule"]["target"]["sha256"] == policy["read_sha256"], i)
    require(Counter((r["index"] == 0, r["identity_match"]) for r in contexts) ==
            Counter({(True, True): 2, (True, False): 86, (False, True): 9}), "owner denominator")
    counterexample, = [r for r in contexts if r["doc"] == 25 and r["pointer"] ==
                       "/scenes/36/before/0/actions/0/args/intro"]
    require(counterexample["owner"]["scene"] == "s01_06b.sob" and
            counterexample["owner"]["site"] == 652 and not counterexample["identity_match"],
            "counterexample for OT")
    require(read(HERE / "code-checks.json") == check_code(), "runtime code differs")
    return {"old_r04_uris": len(old), "candidate_uris": len(groups),
            "candidate_pointers": len(candidates), "rule_cases": checks,
            "ot_owner_matches": 2, "ot_other_contexts": 86, "ota_owner_matches": 9,
            "guarded_replay_bgm": 4, "retained_replay_metadata": 1}


def verify(full=False, *, check_freeze=True):
    os.chdir(ROOT)
    summary = read(HERE / "summary.json")
    frozen = HERE / "freeze.json"
    if check_freeze:
        require(read(frozen)["version"] == "WINGS-ART-01/media/r02", frozen)
        for name, expected in read(frozen)["sha256"].items():
            require(Path(name).name == name and digest(HERE / name) == expected, name)
    objects = {o["sha256"]: o for o in table("objects")}
    paths, counts, physical, refs = {}, Counter(), {}, set()
    uris = {}
    for a in table("aliases"):
        p, code = a["path"], a["sha256"]
        require(p not in paths and a["key"] == "m:" + p and Path(p).stem == code, p)
        require(objects[code]["bytes"] == a["bytes"] and Path(p).is_relative_to(
                (D / "media") if "release" in a["keys"] else (S / "objects")), p)
        paths[p] = a
        counts[code] += 1
        require(physical.setdefault(a["physical_id"], a)["sha256"] == code, p)
        if "release" in a["keys"]:
            uri = "res://" + Path(p).relative_to(D).as_posix()
            uris[uri] = code
    require((len(paths), len(objects), len(physical), len(uris)) == (77801, 38901, 77801, 38901),
            "unexpected release scope")
    for sha, o in objects.items():
        require(o["physical_count"] == o["path_count"] == counts[sha] and
                paths[o["canonical_path"]]["sha256"] == sha, sha)
    for field, count in {
        "path_count": len(paths), "object_count": len(objects), "physical_count": len(physical),
        "duplicate_groups": sum(v > 1 for v in counts.values()),
        "logical_bytes": sum(a["bytes"] for a in paths.values()),
        "physical_bytes": sum(a["bytes"] for a in physical.values()),
        "allocated_bytes": sum(a["allocated_bytes"] for a in physical.values()),
        "unique_bytes": sum(o["bytes"] for o in objects.values()),
        "theoretical_duplicate_bytes": sum(o["bytes"] * (counts[h] - 1) for h, o in objects.items())
    }.items():
        require(summary[field] == count, field)

    if full:
        seen = set()

        class CheckStream:
            def write(self, line):
                path, labels, pid, size, mtime, links, sha, alloc = json.loads(line)
                a = paths[path]
                require((pid, size, mtime, links, sha, alloc, labels) == (
                    a["physical_id"], a["bytes"], a["mtime_ns"], a["links"], a["sha256"],
                    a["allocated_bytes"], a["keys"]), path)
                seen.add(path)

            def flush(self):
                pass

        measure(CheckStream())
        require(seen == set(paths), "missing media file")
    else:
        seen = set()
        for ext in (".ogg", ".wav"):
            for scope in ("release", "library"):
                subset = sorted(p for p in paths if p.endswith(ext) and paths[p]["bytes"] < 256*1024
                                and ("release" in paths[p]["keys"]) == (scope == "release"))
                for p in subset[::max(1, len(subset) // 6)][:6]:
                    path, a = Path(p), paths[p]
                    require(stamp(path.stat()) == (a["physical_id"], a["bytes"], a["mtime_ns"])
                            and digest(path) == a["sha256"], path)
                    seen.add(p)
    docs = read(HERE / "inputs.json")
    for i, d in enumerate(docs):
        require(i == d["id"] and digest(Path(d["path"])) == d["sha256"], d["path"])
    require(digest(DB) == CATALOG_SHA, DB)
    redirects = list(table("redirects"))
    declared = read(EXACT)["aliases"]
    policies = read(POLICY)["entries"]
    require(len(redirects) == len(declared) + len(policies), "redirects")
    exact, targets, rule_by_uri = {}, {}, {}
    for row in redirects:
        old, i = row["old_uri"], row["index"]
        if row["kind"] == "declared_exact":
            ref = declared[i]
            require(old == ref["old_uri"] and uris[row["chosen_uri"]] == row["sha256"]
                    == ref["sha256"] and old not in uris and old not in exact, old)
            exact[old] = ref["sha256"]
        else:
            ref = policies[i]
            require(old == ref["old_uri"] and uris[row["read_uri"]] == ref["read_sha256"]
                    != ref["old_sha256"] and old not in targets and
                    row["owner"] == ref["owner"] and row["requires_owner"] and
                    row["read_bytes"] == ref["read_bytes"] == objects[ref["read_sha256"]]["bytes"]
                    and row["old_bytes"] == ref["old_bytes"], old)
            targets[old] = ref["read_sha256"]
            rule_by_uri[old] = row

    db = catalog()
    sites = {(n, slot): sha for n, slot, sha in db.execute(
        "SELECT id,slot,object_sha256 FROM original_use JOIN recipe_part USING(recipe_id) "
        "WHERE kind IN ('audio','video')")}
    assets = {(src, key): sha for src, key, sha in db.execute(
        "SELECT source,asset_key,raw_sha256 FROM original_asset WHERE kind IN ('audio','video')")
              if sha in objects}
    unused = {n for n, in db.execute(
        "SELECT id FROM original_use WHERE recipe_id IS NULL AND kind IN ('audio','video')")}
    db.close()
    exceptions = list(table("unbound"))
    require(Counter(a["kind"] for a in exceptions) == summary["exceptions"], "unbound counts")
    require({r["id"] for r in exceptions if r["kind"] == "r05_no_recipe"} == unused, "absent recipes")
    pending = defaultdict(list)
    amt = Counter()
    program = {}
    binding_choices = defaultdict(set)
    plan = read(PLAN)["objects"]
    for row in table("references"):
        sha = row.pop("sha256")
        require(sha in objects and sha not in refs and row, sha)
        refs.add(sha)
        for k, data in row.items():
            amt[k] += len(data)
            for marker in data:
                if k == "r05":
                    require(sites.pop(tuple(marker)) == sha, marker)
                elif k == "raw_asset":
                    require(assets.pop(tuple(marker)) == sha, marker)
                elif k == "permanent_plan":
                    require(plan[marker]["sha256"] == sha, marker)
                elif k == "old_uri_alias":
                    require(declared[marker]["sha256"] == sha, marker)
                elif k in ("policy_original", "policy_target"):
                    require(policies[marker]["old_sha256" if k == "policy_original" else "read_sha256"] == sha,
                            marker)
                elif k in ("prelude_program", "prelude_program_different_bytes"):
                    require(tuple(marker) not in program, marker)
                    program[tuple(marker)] = (sha, k)
                else:
                    pending[marker[0]].append((marker[1], k, sha))
    require(refs == set(objects) and not sites and not assets, "object or source coverage")
    require(all(summary["bindings"][k] == n for k, n in amt.items()), "binding counts")
    contexts, candidates = [], []
    for doc, locs in pending.items():
        data = read(Path(docs[doc]["path"]))
        for ptr, k, sha in locs:
            if k == "prelude_binding":
                rec = data["bindings"][ptr]
                require(rec["catalog_byte_sha256"] == sha, ptr)
                for key in rec.get("source_asset_keys", [rec.get("source_asset_key")]):
                    binding_choices[(key, rec["source_original_sha256"])].add(sha)
                continue
            uri = lookup(data, ptr)
            if k in CANDIDATE_FIELDS:
                candidates.append(candidate(data, doc, ptr, uri, k, sha))
            if k in POLICY_FIELDS:
                contexts.append(policy_context(data, doc, ptr, rule_by_uri[uri], lookup))
            if k == "direct":
                require(uris[uri] == sha and uri not in rule_by_uri and
                        not docs[doc]["path"].endswith("replay-prefix-plan.candidate.json"), ptr)
            elif k in ("policy_original_reference", "replay_prefix_command", "replay_prefix_retained"):
                require(uris[uri] == sha, ptr)
            elif k == "via_exact_alias":
                require(exact[uri] == sha, ptr)
            elif k == "policy_reference":
                require(targets[uri] == sha, ptr)
            elif k.startswith("candidate_r05_"):
                require("/host_candidate_rows/" in ptr and uri not in uris, uri)
                alt = uri.replace("/r04/", "/r05/")
                require((uris if k == "candidate_r05_physical" else exact)[alt] == sha, ptr)
            else:
                require(k == "ota_film_separate_binding" and uri not in uris and Path(uri).stem == sha, ptr)
        del data
    no_match = {(m["line"], m["media"]) for m in exceptions if m["kind"] == "program_no_unique_binding"}
    with AUDIO.open(encoding="utf-8-sig") as stream:
        for i, line in enumerate(stream, 1):
            item = json.loads(line)
            for j, member in enumerate(item.get("media") or []):
                choice = binding_choices[(member["source_asset_key"], member["sha256"])]
                if not choice:
                    no_match.remove((i, j))
                    continue
                sha, k = program.pop((i, j))
                require(choice == {sha} and (k == "prelude_program") == (sha == member["sha256"]), (i, j))
    require(not program and not no_match, "Prelude locations")
    require(movie_check() == read(HERE / "ota-movie.json"), "movie static binding")
    conditions = check_conditions(sorted(candidates, key=lambda x: (x["doc"], x["pointer"])),
                                  sorted(contexts, key=lambda x: (x["doc"], x["pointer"])), policies)
    return {"media_byte_checks": len(seen), "inputs_hashed": len(docs), "object_count": len(objects),
            "paths": len(paths), "pointers": dict(sorted(amt.items())), "cases": sample_cases(),
            "conditions": conditions, "movie_static_binding": True, "game_started": False, "pass": True}


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
