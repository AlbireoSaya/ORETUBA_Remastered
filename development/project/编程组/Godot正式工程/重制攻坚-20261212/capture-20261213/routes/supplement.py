"""Independent pre-rolls for common chapters, using only the release's chapter UI."""
from pathlib import Path
from catalog import HERE, read, digest

EVIDENCE = HERE / "supplement-pool-r03.json"
PROOF = "bbcb71b4bf48f18fabc68e121796f273230b49e53abc27bbf4b9fe03508ad19c"


def check(ok, message):
    if not ok:
        raise ValueError("补位计划校验失败 " + message)


def install(jobs, cat):
    check(digest(EVIDENCE) == PROOF, "章卡静态证据变化")
    pool = read(EVIDENCE)
    check(pool["package"] == cat["release_pck_sha256"]
          and pool["source"] == cat["inputs"]["chapter-entry/chapter-entry-r01.bin"], "正式版本变化")
    added = {}
    owners = {}
    for ordinal, group in enumerate(pool["groups"]):
        origin = group["entry"]
        lead = cat["nodes"][origin]
        check(lead["id"] == group["id"] and lead["age"] == "normal"
              and lead["static_safe_lines"] == group["lead_lines"]
              and group["first_flag_delta"] == [] and group["epoch"], origin)
        previous = None
        prior = jobs[group["id"]]
        for idx, evidence in enumerate(group["chain"]):
            name = evidence["job"]
            current = jobs[name]
            node = evidence["scene"]
            final = idx == len(group["chain"]) - 1
            after = group["exit"] if final else group["chain"][idx + 1]["scene"]
            check(current["predecessor"] == current["prerequisite"] == prior["id"]
                  and prior["stop"]["kind"] == current["stop"]["kind"] == "before_scene"
                  and prior["stop"]["source"] + ":" + prior["stop"]["scene"] == node
                  and current["stop"]["source"] + ":" + current["stop"]["scene"] == after
                  and current["capture_start"] == node.split(":", 1)
                  and current["expected_scenes"] == [current["capture_start"]]
                  and current["delivers"] == [name] and current["route_arc"] == evidence["arc"]
                  and current["min_dialogue"] == evidence["lines"]
                  and cat["nodes"][node]["age"] == "normal" and cat["nodes"][node]["route"] == "common"
                  and int(evidence["visit"]) == int(group["visit"]) + idx + 1
                  and not any(current.get(k) for k in ("choices", "age_replacements", "inline_scenes"))
                  and name not in owners, name)
            key = "common-surge-" + group["id"][-3:] + "-" + name[-3:]
            check(key not in jobs and key not in added, key)
            copy = dict(current, id=key, job_id=key, natural_lead=origin, surge_entry=not previous,
                        priority=1000 + ordinal, compare_natural=name)
            copy.pop("route_state")
            copy["reference_arc"] = copy.pop("route_arc")
            if not previous:
                copy.pop("predecessor")
                copy["prerequisite"] = "common-002"
                copy["entry"] = dict(kind="chapter", chapter_id=origin)
                total = group["lead_lines"] + current["min_dialogue"]
                cap = 1_500_000_000 + total * 17_000_000
                seconds = 540 + total * 21
                check(seconds <= 10800, key)
                copy.update(max_bytes=cap, scratch_cap_bytes=cap,
                            max_raster_seconds=seconds, max_wall_seconds=12 * seconds + 300)
            else:
                copy["predecessor"] = copy["prerequisite"] = previous["id"]
                check(previous.get("checkpoint_at") and current["entry"]["kind"] == "slot", key)
            # This chain has no further consumers. Never let a supplemental
            # checkpoint replace an unverified natural history beyond its block.
            if final:
                copy.pop("checkpoint_at", None)
            added[key] = previous = copy
            owners[name] = key
            prior = current
    # The natural chain is still authoritative for all later choices. Keep the
    # original scene boundaries and checkpoint evidence, with a single encoder
    # owner for each delivered chapter. No automatic reuse on event match alone.
    for name, key in owners.items():
        natural = jobs[name]
        jobs[name] = dict(natural, output_segments=[], delivers=[], compare_with=key,
                          title=natural["title"] + "（自然前史比对）", priority=10000 + natural["route_arc"])
    for job in jobs.values():
        if job.get("compare_with") in owners:
            job["compare_with"] = owners[job["compare_with"]]
    jobs.update(added)
    return jobs
