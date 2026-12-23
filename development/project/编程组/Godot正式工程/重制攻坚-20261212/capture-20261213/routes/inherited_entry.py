"""Choose a real predecessor early enough to satisfy OT inherited stage tails."""
from catalog import DATA, GAME, read, digest

SEALS = DATA / "presentation-ot-inherited-owner-tail-seals-v1.json"
PROGRAM = DATA / "presentation-ot-inherited-owner-program-v1.json"
SEALS_SHA = "823a92c368f97c6a75cd5f11f0c11d1893fd9ea6e41d06cdff29eb7734292c55"
PROGRAM_SHA = "60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6"


def check(value, detail):
    if not value:
        raise ValueError("继承演出前驱不符 " + str(detail))


def contracts():
    check(digest(SEALS) == SEALS_SHA and digest(PROGRAM) == PROGRAM_SHA, "合同版本")
    rows = read(SEALS)["rows"]
    programs = {r["scene"]:r for r in read(PROGRAM)["scenes"]}
    result = {}
    for row in rows:
        pair = row["previous_scene"], row["scene"]
        first = programs[row["scene"]]["actions"][0]
        pins = {p["id"]:p["pc"] for p in row["tail_program_pins"]}
        check(first["anchor"] == row["entry_step"] and pair not in result, pair)
        result[pair] = (min(pins[k] for k in row["required_actual_complete_ids"]), first["id"])
    return result


def allow_preroll(job, extra):
    cap = job["max_bytes"] + extra * 17_000_000
    seconds = job["max_raster_seconds"] + extra * 21
    check(seconds <= 10800, job["id"])
    job.update(max_bytes=cap, scratch_cap_bytes=cap, max_raster_seconds=seconds,
               max_wall_seconds=12 * seconds + 300)


def amend_tails(jobs, cat):
    edges = contracts()
    plans = {}
    # Inspect immutable old edges first. Several choice forks share a checkpoint.
    for name, job in jobs.items():
        ref = job["entry"].get("expected_reference")
        if not ref or ref[0] != "OT" or job["capture_start"][0] != "OT":
            continue
        edge = ref[1], job["capture_start"][1]
        if edge not in edges:
            continue
        pc, first_step = edges[edge]
        source = cat["nodes"]["OT:" + ref[1]]
        check(source["age"] == "normal" or (source["id"] == "common-010"
              and source["age"] == "partial" and source["last"] == ref[2]), name)
        plans[name] = (edge, pc, first_step, source)
    check(len(plans) == 23 and len({v[0] for v in plans.values()}) == 10, "共通图边")
    visited = {}
    for name, (edge, pc, first_step, source) in plans.items():
        job = jobs[name]
        parent = jobs[job["predecessor"]]
        entry = dict(job["entry"])
        if edge[0] not in visited:
            path = GAME / source["program"]
            check(digest(path) == source["sha256"], edge)
            lines = [s for s in read(path)["steps"] if s["kind"] == "line"]
            eligible = [s for s in lines if s["origin"]["site"]["source_address"] < pc]
            visited[edge[0]] = (eligible[-1]["id"] if eligible else None, len(lines) - len(eligible))
        start, additional = visited[edge[0]]
        check(job["prerequisite"] == parent["id"], name)
        if start:
            # The slot alone has no live tail ledger. Re-enter exactly this
            # confirmed line via the original log, preserving the actual visit.
            entry["replay_confirmed_log_page"] = True
            if start != entry["expected_reference"][2]:
                check(source["id"] == "common-198" and start == "line-1198", edge)
                parent["checkpoint_at"] = dict(parent["checkpoint_at"], step=start)
                entry["expected_reference"] = ["OT", edge[0], start]
                allow_preroll(job, additional)
            # A different choice has no same-target exit in the base take.
            # Use the pinned alternate entry, never a free choice of start.
            if parent["stop"].get("scene") != edge[1]:
                check(job.get("lead_choice") and source["id"] == "common-198", edge)
                job["expected_first_steps"] = {"OT:" + edge[1]:first_step}
        else:
            # 144's first two required actions precede its very first line.
            # Reuse 143's actual final save, keeping 144 as mandatory witness.
            check(source["id"] == "common-144" and additional == 52, name)
            if parent["entry"]["kind"] == "slot":
                base = jobs[parent["predecessor"]]
                check(base["capture_start"] == ["OT", "s03c_05a.sob"], name)
                job["predecessor"] = base["id"]
                entry = dict(parent["entry"])
                job["preroll_witness"] = parent["id"]
            else:
                # The Naru route reaches 144 from its own chapter-49 lead.
                # Quick-save the real final pre-roll page, before 144 starts.
                origin = parent["entry"]["chapter_id"]
                lead = cat["nodes"][origin]
                check(lead["id"] == "naru-049" and lead["age"] == "normal" and lead["last"], name)
                src, scene = origin.split(":", 1)
                parent["checkpoint_at"] = dict(source=src, scene=scene, step=lead["last"])
                entry["expected_reference"] = [src, scene, lead["last"]]
            allow_preroll(job, additional)
        job["entry"] = entry
    return jobs

