"""Recheck cleared chapter entries and walk all new chains without launching Godot."""
import json
import struct
from uuid import uuid4

from catalog import DATA, HERE, digest, read
from supplement import EVIDENCE
from supply import BASE, frontier, make_jobs, load_take
from test_retry_sources import worker, simulate, save, copy_to_profile


# Read the release chapter bank's Godot 4 Variant records, never a player file.
from compression import zstd


def unpack(data, offset):
    def take(fmt):
        nonlocal offset
        result = struct.unpack_from("<" + fmt, data, offset)[0]
        offset += struct.calcsize("<" + fmt)
        return result

    def payload():
        nonlocal offset
        size = take("I")
        raw = data[offset:offset + size]
        offset += (size + 3) & ~3
        return raw

    tag = take("I")
    kind, flags = tag & 65535, tag >> 16
    if kind == 0:
        result = None
    elif kind == 1:
        result = bool(take("i"))
    elif kind == 2:
        result = take("q" if flags else "i")
    elif kind == 3:
        result = take("d" if flags else "f")
    elif kind in (4, 21, 29):
        result = payload()
        if kind != 29:
            result = result.decode()
    elif 5 <= kind <= 20:
        width = (2,2,4,4,3,3,6,4,4,4,4,6,9,12,16,4)[kind - 5]
        # Skip numeric vector fields. Only the named flags and visit IDs are used.
        offset += width * 4
        result = None
    elif kind in (27, 28):
        if flags & 3:
            take("I")
        if kind == 27 and (flags >> 2) & 3:
            take("I")
        count = take("I") & 0x7fffffff
        result = {} if kind == 27 else []
        for _ in range(count):
            if kind == 27:
                key, offset = unpack(data, offset)
            value, offset = unpack(data, offset)
            if kind == 27:
                result[key] = value
            else:
                result.append(value)
    elif 30 <= kind <= 34:
        count = take("I")
        result = [payload() if kind == 34 else take(("i","q","f","d")[kind - 30]) for _ in range(count)]
    else:
        raise ValueError((tag, offset))
    return result, offset


def readmark(bank, chapter):
    key = chapter.encode()
    field = struct.pack("<II", 4, len(key)) + key.ljust((len(key) + 3) & ~3, b"\0")
    record, _ = unpack(bank, bank.index(field) + len(field))
    raw = zstd.decompress(record["data"])
    assert len(raw) == record["size"]
    value, end = unpack(raw, 0)
    assert end == len(raw)
    return value["runtime"]


def verify_cards(catalog):
    proof = read(EVIDENCE)
    path = DATA/"chapter-entry/chapter-entry-r01.bin"
    assert digest(path) == proof["source"]
    bank = path.read_bytes()
    for group in proof["groups"]:
        keys = [group["entry"]] + [s["scene"] for s in group["chain"]] + [group["exit"]]
        marks = [readmark(bank, key) for key in keys]
        for i, (mark, key) in enumerate(zip(marks, keys, strict=True)):
            entry = mark["reference"]
            assert entry["source"] + ":" + entry["scene"] == key
            assert mark["epoch"] == group["epoch"]
            assert int(mark["visit_id"]) == int(group["visit"]) + i
            if i == 0:
                assert entry["step"] == group["step"]
                assert catalog["nodes"][key]["age"] == "normal"
        a, b = (mark["state"]["ot"]["flags"] for mark in marks[:2])
        assert not {key for key in a.keys() | b.keys() if a.get(key,0) != b.get(key,0)}
    return len(proof["groups"])


def recorded(take, job, cat, step):
    # The real host checks active domain, side files and rolling quick-save names.
    # Supply tiny opaque sentinel bytes. No capture, encoder, game or real save.
    take.mkdir(parents=True)
    profile = copy_to_profile(take, job)
    save(take / "assignment.json", job)
    save(take / "job.json", worker.effective_job(job))
    quick = None
    files = []
    if job.get("checkpoint_at"):
        mode = profile / "formal-save-mode" / "active.a.dat"
        if step == 0:
            mode.parent.mkdir(parents=True)
            value = "formal-save-mode/1\ncleared\n1"
            from hashlib import sha256
            mode.write_text(value + "\n" + sha256(value.encode()).hexdigest(), encoding="utf8")
        else:
            assert mode.is_file()
        quick = "quick" if not step % 12 else "quick-%02d" % (1 + step % 12)
        path = profile / "formal-saves-cleared" / (quick + ".a.save")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(("SIMULATION " + job["id"]).encode())
        files = worker.checkpoint_files(profile, quick)
        assert len(files) == 2 and files[0]["relative"].startswith("formal-saves-cleared/")
    terminal = dict(code=0, scenes=job["expected_scenes"], all_ages=True, checkpoint_key=quick,
                    checkpoint_written=bool(files), end_reference=dict(job["stop"],step="mock-" + job["id"]))
    if job.get("required_line_steps"):
        terminal.update(line_order_verified=True, matched_line_counts={
            node:len(seq) for node,seq in job["required_line_steps"].items()})
    save(take / "terminal.json", terminal)
    timeline = take / "timeline.jsonl"
    with timeline.open("x", encoding="utf8") as stream:
        if job["id"] == "common-surge-210-219":
            for scene, step, kept in (("s01_11a.sob", "line-246", False),
                                      ("s01_11a.sob", "ot.source.line:s01_11a.sob:11380", False),
                                      ("s01_11b2.sob", "ot.source.line:s01_11b2.sob:632", True)):
                record = dict(event="line_complete", kept=kept, reference=dict(source="OT", scene=scene, step=step))
                stream.write(json.dumps(record) + "\n")
    save(take / "receipt.json", dict(synthetic=True, closed=True, job_id=job["id"], package=worker.IDENTITY,
         status="recorded_review_pending", terminal=terminal, terminal_sha256=digest(take / "terminal.json"),
         timeline_sha256=digest(timeline),
         release_assets=cat["inputs"], checkpoint_files=files))


def check():
    cat = read(HERE/"catalog.json")
    groups = verify_cards(cat)
    jobs, base = make_jobs(cat), make_jobs(cat, supplemental=False)
    pool = {k:v for k,v in jobs.items() if k not in base}
    assert groups == 7 and len(pool) == 62
    assert sorted(d for v in jobs.values() for d in v["delivers"]) == sorted(
           d for v in base.values() for d in v["delivers"])
    for key in ("opening","common-002","common-003","common-233-return-1"):
        assert jobs[key] == base[key]
    key, node = "common-215-234-1", "OT:s03_23a.sob"
    revised = jobs[key]
    assert {field for field in revised if revised[field] != base[key].get(field)} == {
        "required_completed_lines", "required_line_steps", "min_dialogue"}
    assert revised["min_dialogue"] == 51 and revised["required_completed_lines"][node] == 27
    assert [step for step in revised["required_line_steps"][node] if step.startswith("ot.source.line:")] == [
        "ot.source.line:s03_23a.sob:1420", "ot.source.line:s03_23a.sob:3260"]
    root = BASE / "routes-dev" / ("pool-" + uuid4().hex[:10])
    root.mkdir()
    save(root / "simulation.json", {"offline": True, "contains_game_saves": False})
    takes = {}
    for name, slot in (("opening",None), ("common-002","quick")):
        path = simulate(root / "first-r01" / name, jobs[name], cat, slot)
        ident, record = load_take(path, jobs, cat)
        takes[ident] = record
    layers = []
    for depth in range(len(pool)+1):
        ready, waiting, valid, failed = frontier(jobs, takes)
        assert len(valid) == len(takes) and not failed
        batch = [j for j in ready if j["id"] in pool]
        if not batch:
            break
        layers.append(len(batch))
        for job in batch:
            name = job["id"]
            assert job["surge_entry"] == (depth == 0)
            cause = job["compare_natural"]
            assert jobs[cause]["compare_with"] == name and not jobs[cause]["delivers"]
            assert job["delivers"] == [cause]
            if depth == 0:
                assert job["entry"]["kind"] == "chapter" and job["entry"]["chapter_id"] == job["natural_lead"]
                assert "predecessor" not in job and job["natural_lead"] != ":".join(job["capture_start"])
            else:
                parent = job["predecessor"]
                assert job["entry"]["kind"] == "slot" and parent in pool
                assert job["entry"]["seed_files"] == takes[parent][1]["checkpoint_files"]
                witness = job.get("preroll_witness", parent)
                if witness != parent:
                    assert name == "common-surge-139-145" and witness == "common-surge-139-144"
                    assert parent == "common-surge-139-143" and job["prerequisite"] == witness
                    assert job["expected_preroll_first_steps"] == {"OT:s04_01a.sob":"mock-" + parent}
                assert job["expected_first_steps"] == {":".join(job["capture_start"]):"mock-" + witness}
            path = root / "surge-r01" / name if not depth else root / "production" / "takes" / name
            recorded(path, job, cat, depth)
            ident, record = load_take(path, jobs, cat)
            takes[ident] = record
    assert set(pool) <= set(valid) and layers[0] == groups and sum(layers) == len(pool)
    assert all(j["compare_natural"] in waiting for j in pool.values())
    print(json.dumps(dict(run=root.name, groups=groups, added=sum(layers), layers=layers,
                          delivered=len([d for j in jobs.values() for d in j["delivers"]]),
                          natural_waiting=len(pool), game_launched=False)))


if __name__ == "__main__":
    check()
