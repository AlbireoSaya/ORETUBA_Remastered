"""Bounded scheduling checks, fixed-byte order change and optional diagnostic packing."""
from collections import Counter
from itertools import permutations, product
import argparse
import json
import os
import re
import sys
from pathlib import Path
from diagnose import B, F, HERE, I, overlay, sha

PREP = "formal/main_opening_preparation.gd"
OLD = "d1bebc50c18d1e33808159354366c4a61f33540f6b5aa45963fe6da546aa2aef"
NEW = "4907b899c644ddc32b75155f560d30f99c882cc9eb7acf420f84634502952575"
PAIR = "17ba1b1c9dd4aea72a5f2e4fa16c555e3e9ab6b5b73cb80584f60521f244e734"
WORK = ["stage_and_owners", "np_index", "ot_visual", "media_index", "story"]
A = tuple(range(5))
B3 = (0,4,2,3,1)
ORIGINAL = "\t_task = WorkerThreadPool.add_group_task(work, count, count)\n"


def checked_sources():
    a = (B / PREP).read_bytes()
    b = (HERE / "project" / PREP).read_bytes()
    assert sha(a) == OLD and sha(b) == NEW
    a, b = a.decode(), b.decode()
    # Prove the task bodies, failure handling, no-pool fallback and cancellation are unchanged.
    head, tail = a.split(ORIGINAL)
    assert b.startswith(head) and b.count(tail) == 1
    queue, extra = b[len(head):].split(tail)
    assert 'var queued := _admit_title.bind(root) if count == 5 else work' in queue
    assert '_task = WorkerThreadPool.add_group_task(queued, count, count)' in queue
    assert 'var count := 3 if title_root.is_empty() else 5' in head
    assert 'if _task < 0:\n\t\tfor index in count:\n\t\t\twork.call(index)' in tail
    assert 'WorkerThreadPool.wait_for_group_task_completion(_task)' in tail
    assert a.count('_admit_title') == 0 and b.count('_admit_title') == 2
    # Read back the actual mapping in the typed wrapper. No dynamic evaluator.
    names = re.search(r'enum Part \{ ([A-Z_, ]+) \}', head)[1].split(', ')
    tests = re.findall(r'(?:if|elif) index == Part\.(\w+):\n\t\tindex = Part\.(\w+)', extra)
    order = list(A)
    for x,y in tests:
        order[names.index(x)] = names.index(y)
    assert tuple(order) == B3 and extra.strip().endswith('_admit(index, root)')
    trace = overlay(True)
    assert trace[PREP].decode().count(ORIGINAL) == 1
    trace[PREP] = (trace[PREP].decode().replace(ORIGINAL,queue)+extra).encode()
    # Strip instrumentation and confirm equality with the entire uninstrumented candidate.
    stripped = ''.join(line for line in trace[PREP].decode().splitlines(keepends=True)
                       if "STARTUP01 " not in line and "var qa_started :=" not in line)
    assert stripped == b
    return trace


def time_group(durations, order, workers):
    free = [0] * workers
    for part in order:
        i = free.index(min(free))
        free[i] += durations[part]
    return max(free)


def compare(rows, count):
    flags = Counter()
    slowest = None
    largest_ratio = None
    best = 0
    for durations in rows:
        old = time_group(durations,A,count)
        new = time_group(durations,B3,count)
        worst = (new-old,durations,old,new)
        worst_ratio = (round(new/old,5),durations,old,new)
        slowest = worst if slowest is None else max(slowest,worst)
        largest_ratio = worst_ratio if largest_ratio is None else max(largest_ratio,worst_ratio)
        flags["gain" if new<old else "loss" if new>old else "equal"] += 1
        best = min(best,new-old)
    return dict(count=sum(flags.values()), outcomes=flags, worst_delta=slowest, worst_ratio=largest_ratio, best_delta=best)


def analyze():
    perturbations = list(product([1,2,4,8,16],repeat=5))
    raw = (I / "startup/pair-r01.json").read_bytes()
    assert sha(raw) == PAIR
    pair = json.loads(raw)
    variants = []
    actual = []
    for d in pair:
        # Group completion cannot hand off before PLAYER_SCENE is available.
        worker = [round(d["workers_ms"][k]["elapsed"] * 1000) for k in WORK]
        gate = round((d["engine_ms"]["staged"][0] - d["engine_ms"]["dispatch"][0]) * 1000)
        stats = {}
        for w in range(1,6):
            a = time_group(worker,A,w)
            b = time_group(worker,B3,w)
            stats[w] = dict(original=a, candidate=b, saving_if_same_scene_time=max(gate,a)-max(gate,b))
        actual.append(dict(tag=d["tag"],durations_us=worker,scene_staged_us=gate,workers=stats))
        variants.extend(tuple(round(a*b) for a,b in zip(worker,mults))
                        for mults in product([.5,.75,1,1.25,2],repeat=5))
    # All possible observed completed part orders remain reachable with five workers.
    # The check covers ordering and identity, not Godot scheduling or CPU affinities.
    for arrival in permutations(A):
        assert sorted(B3[i] for i in arrival) == list(A)
    grid = {w:compare(perturbations,w) for w in range(1,6)}
    scaled = {w:compare(variants,w) for w in range(1,6)}
    for w in (1,5):
        assert grid[w]["outcomes"]["equal"] == len(perturbations)
        assert scaled[w]["outcomes"]["equal"] == len(variants)
    return dict(source=OLD,candidate=NEW,worker_ids=WORK,baseline=A,revision=B3,
                pairs_sha=PAIR,observed_work_costs=actual,
                model="Independent fixed costs, first available worker. Concurrent workers, not logical cores.",
                all_cost_vectors_units=grid,scaled_measured_vectors_us=scaled,
                simultaneous_completion_orders=120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    parser.add_argument("--pack",action="store_true")
    args = parser.parse_args()
    if not __debug__ or not sys.dont_write_bytecode:
        raise SystemExit("Use python -B without -O")
    assert all(Path(os.environ[k]).resolve() == I / "startup" for k in ["TEMP","TMP","TMPDIR"])
    trace = checked_sources()
    result = analyze()
    encoded = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    if args.record:
        with (I / "startup/order-r03.json").open("xb") as out:
            out.write(encoded)
    print("schedule",sha(encoded))
    if args.pack:
        sys.path.insert(0,str(F/"release"))
        from motion_pack import diagnostic
        packed = diagnostic("startup","r03",trace)
        print(packed.relative_to(I),sha(packed.read_bytes()))
