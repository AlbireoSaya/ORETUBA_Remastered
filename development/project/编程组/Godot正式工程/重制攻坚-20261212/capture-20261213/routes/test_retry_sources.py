"""Exercise real planner and host checkpoint transfer, with opaque test bytes only."""
from pathlib import Path
import json
import sys
from uuid import uuid4

from supply import BASE, HERE, digest, make_jobs, plan, read

sys.path.insert(0, str(HERE.parent / "take"))
import worker


def save(path, value):
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, ensure_ascii=False)


def copy_to_profile(take, job):
    worker.validate_job(job)
    profile = take / "roaming" / worker.PROFILE
    worker.seed_profile(profile, job["entry"])
    for item in job["entry"].get("seed_files", []):
        target = profile / item["relative"]
        assert target != Path(item["path"])
        assert digest(target) == item["sha256"]
    return profile


def simulate(take, job, catalog, slot=None, fault=None):
    take.mkdir(parents=True)
    profile = copy_to_profile(take, job)
    save(take / "assignment.json", job)
    save(take / "job.json", worker.effective_job(job))
    terminal = dict(code=0, all_ages=True, scenes=job["expected_scenes"],
                    checkpoint_written=bool(slot), checkpoint_key=slot,
                    end_reference={**job["stop"], "step":"test-" + job["id"]})
    save(take / "terminal.json", terminal)
    files = []
    if slot:
        marker = profile / "formal-saves" / (slot + ".a.save")
        marker.parent.mkdir(exist_ok=True, parents=True)
        with marker.open("xb") as stream:
            stream.write(("SIMULATION - NO GAME DATA " + take.name).encode())
        files = worker.checkpoint_files(profile, slot)
        seed = files[0]
        if fault == "missing":
            seed.update(path=str(marker.with_name(slot + ".b.save")),
                        relative="formal-saves/" + slot + ".b.save")
        elif fault == "damaged":
            with marker.open("ab") as stream:
                stream.write(b"changed")
        elif fault == "path":
            seed.update(relative="../" + seed["relative"])
        elif fault == "hash":
            seed.update(sha256="malformed")
        else:
            assert fault is None
    save(take / "receipt.json", dict(synthetic=True, job_id=job["id"], closed=True,
         status="recorded_review_pending", package=worker.IDENTITY, release_assets=catalog["inputs"],
         terminal=terminal, terminal_sha256=digest(take / "terminal.json"), checkpoint_files=files))
    return take


def check():
    root = BASE / "routes-dev" / ("q2-" + uuid4().hex[:10])
    root.mkdir()
    save(root / "simulation.json", {"offline": True, "contains_game_saves": False})
    cat = read(HERE / "catalog.json")
    jobs = make_jobs(cat)
    a, b, c, d, e, f = ("common-%03d" % n for n in range(2, 8))
    external = root / "first-r01"
    central = root / "production" / "takes"
    opening = simulate(external / "opening", jobs["opening"], cat)
    parent = simulate(external / a, jobs[a], cat, "quick")
    sources = [opening, parent]

    def scan(name, inputs, expected=None, errors=None):
        out = root / name
        index = plan([str(path) for path in inputs], out)
        assert index == read(out / "index.json")
        assert index["retry_sources"] == (expected or {}), index
        assert index["runtime_errors"] == (errors or {}), index
        ready = {job["id"]: job for job in (read(out / p) for p in index["jobs"])}
        assert not ready.keys() & index["runtime_errors"].keys()
        return ready

    for fault, error in (("missing","Missing seed"), ("damaged","Bad seed"),
                         ("hash","Bad seed digest field"), ("path","Bad seed path")):
        bad = simulate(root / fault / a, jobs[a], cat, "quick", fault)
        retry = {b: a} if fault in ("missing", "damaged") else {}
        ready = scan("plan-" + fault, [opening, bad], retry, {b: error})
        assert not set((b, c, d, e, f)).intersection(ready)

    for name, slot in ((b, "quick-02"), (c, "quick-03"), (d, "quick-04")):
        ready = scan("plan-" + name, sources)
        job = ready[name]
        previous = read(sources[-1] / "receipt.json")
        assert job["entry"]["seed_files"] == previous["checkpoint_files"]
        first = previous["terminal"]["end_reference"]
        assert job["expected_first_steps"] == {":".join(job["capture_start"]):first["step"]}
        if name == b:
            assert job["entry"]["replay_confirmed_log_page"]
        if name == d:
            bad = simulate(root / "fork" / d, job, cat, slot, "damaged")
            scan("plan-fork", sources + [bad], {e:d, f:d}, {e:"Bad seed", f:"Bad seed"})
        sources.append(simulate(central / (name + "-" + uuid4().hex[:10]), job, cat, slot))

    ready = scan("plan-branches", sources)
    assert ready[e]["entry"]["seed_files"] == ready[f]["entry"]["seed_files"]
    for branch in (e, f):
        copy_to_profile(root / "branches" / branch, ready[branch])

    new_parent = simulate(central / (a + "-" + uuid4().hex[:10]), jobs[a], cat, "quick")
    mixed = [opening, new_parent] + sources[2:]
    ready = scan("plan-stale", mixed, {b:b}, {b:"取件档源与本轮前驱不符"})
    assert not set((c, d, e, f)).intersection(ready)
    restored = scan("plan-retry", mixed[:2])[b]
    assert restored["entry"]["seed_files"] == read(new_parent / "receipt.json")["checkpoint_files"]
    new_child = simulate(central / (b + "-" + uuid4().hex[:10]), restored, cat, "quick-02")
    assert c in scan("plan-restored", [opening, new_parent, new_child])
    print(json.dumps(dict(test=root.name, imported="synthetic external 002",
                          copied=["003","004","005","006","007","003-retry"],
                          blocked=["missing","damaged","hash","path","stale","fork"],
                          resumed="004"), ensure_ascii=False))


if __name__ == "__main__":
    check()
