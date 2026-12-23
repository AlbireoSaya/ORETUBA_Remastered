"""Incremental native data compilation over fixed product-unit inventories.

Reuse Scripts.compileStorage and the original private launcher/heavy mutex.
No source body, asset conversion, source omission or product acceptance.
"""
from pathlib import Path
import argparse, concurrent.futures, hashlib, importlib.util, json, os
import re, shutil, sys, time, uuid

sys.dont_write_bytecode = True
VERSION = "native-product-data-batch/1"
ROOT = Path(r"E:\ZCode Workspace\Galgame")
BORROWED = Path(r"D:\E盘暂存\codex借用")
U = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/统一运行底座"
BASE = BORROWED / "临时/unified-semantics-20261114/coverage/native-data-compile-r01"
TASK = BORROWED / "临时/unified-semantics-20261114/unified-startup-2807/helper-selfcheck-r01"
PARSER = U / "tools/unified_tjs_preflight.py"
PARSER_SHA = "129a3c3ff7919964be81fe098da025335208ba57118951dc001bc8dd38d33754"
VENDOR = U / "tools/vendor"
PIPELINE_SHA = "f9b6a1f11c870ed358ea7794fdd4da2b7f5612eb0227b224438e7bd4367f2eae"
BRIDGE_SHA = "7cf7f6ef24b0071b0f105626205021a8e6116aeb3689539babd90cdb8ac5ff05"


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def pin(path):
    path = Path(path)
    return {"path": str(path), "sha256": sha(path), "bytes": path.stat().st_size}


def load(path):
    spec = importlib.util.spec_from_file_location("_data_compile_" + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def save(path, value):
    path = Path(path)
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def resolve_artifact(item, base_guard, max_bytes):
    path = Path(item["path"])
    if not path.is_absolute() or path.suffix.lower() != ".tjs":
        raise ValueError("absolute generated .tjs artifact required")
    physical = path.resolve(strict=True)
    root = next((p for p in (ROOT, BORROWED) if physical.is_relative_to(p)), None)
    if root is None or not physical.is_file():
        raise ValueError("resolved source is outside the project/borrowed roots")
    # Shared read-only library junctions are recorded by both logical and
    # physical paths; the actual target ancestry must itself be non-reparse.
    base_guard.reject_reparse_ancestors(root, physical)
    if physical.stat().st_size > max_bytes:
        raise OverflowError("artifact exceeds this chunk's declared byte budget")
    if sha(physical) != item["sha256"].lower():
        raise ValueError("declared artifact SHA mismatch")
    return physical


def cache_lookup(key, identity):
    path = BASE / "index" / (key + ".json")
    try:
        item = json.loads(path.read_text("utf-8"))
        if item["identity"] != identity:
            return None
        proof = item["proof"]
        if sha(proof["path"]) != proof["sha256"]:
            return None
        doc = json.loads(Path(proof["path"]).read_text("utf-8"))
        if doc["status"] != "compiled_data" or doc["identity"] != identity:
            return None
        if sha(doc["bytecode"]["path"]) != doc["bytecode"]["sha256"]:
            return None
        doc["proof"] = proof
        return doc
    except (OSError, ValueError, KeyError, TypeError):
        return None


def compile_one(path, identity, key, parser, helper, engine, timeout):
    out = TASK / "bulk-native-runs-r01" / uuid.uuid4().hex
    out.mkdir(parents=True)
    game, data, temporary = (out / n for n in ("game", "savedata", "tmp"))
    for p in (game, data, temporary):
        p.mkdir()
    nonce = uuid.uuid4().hex
    name = path.as_posix()
    storage = "file://./" + name[0].lower() + name[2:]
    startup = '\n'.join([
        'Debug.startLogToFile();', f'Debug.message("BULK_BEGIN {nonce}");',
        'try {', ' Scripts.compileStorage(' + json.dumps(storage, ensure_ascii=False) + ',"compiled.tjsbc",false,false,false);',
        f' Debug.message("BULK_PASS {nonce}");', '} catch(e) {',
        ' var message=e; try { message=e.message; } catch(ignored) { }',
        f' Debug.message("BULK_FAIL {nonce} "+message);', '}',
        f'Debug.message("BULK_END {nonce}");', 'System.exit();', ''])
    (game / "startup.tjs").write_text(startup, "utf-8")
    argv = [str(engine), str(game), "-datapath=" + str(data) + os.sep,
            "-readencoding=UTF-8", "-startup=startup.tjs", "-userconf=no"]
    observations = []

    def observe(ctx):
        row = {k: ctx[k] for k in ("pid", "creation_time", "desktop_name", "desktop_mode")}
        if not observations or observations[-1] != row:
            observations.append(row)

    start = time.time_ns()
    proc = helper.run_private_observed(argv, cwd=str(game), task_root=str(TASK),
        env={"TMP": str(temporary), "TEMP": str(temporary), "TMPDIR": str(temporary)},
        timeout=timeout, observer=observe)
    log = data / "krkr.console.log"
    console = parser.decode(log.read_bytes() if log.exists() else b"")
    (out / "console.utf8.txt").write_text(console, "utf-8")
    fresh = log.exists() and log.stat().st_mtime_ns >= start
    observed = bool(observations and observations[0]["pid"] == proc.get("pid") and
        observations[0]["creation_time"] == proc.get("creation_time"))
    control = bool(fresh and observed and proc.get("returncode") == 0 and
        proc.get("cleanup_ok") and proc.get("desktop_closed") and
        f"BULK_BEGIN {nonce}" in console and f"BULK_END {nonce}" in console)
    error = re.search(r"BULK_FAIL " + nonce + r" ([^\r\n]*)", console)
    compiled = game / "compiled.tjsbc"
    unchanged = sha(path) == identity["source_sha256"]
    passed = bool(control and unchanged and error is None and f"BULK_PASS {nonce}" in console
                  and compiled.is_file() and compiled.stat().st_size > 8)
    obj = None
    if passed:
        digest = sha(compiled)
        target = BASE / "objects" / (digest + ".tjsbc")
        try:
            # Only this fresh owned output is linked; no engine/source/media
            # file is copied or linked. The CAS never overwrites an object.
            os.link(compiled, target)
        except FileExistsError:
            if sha(target) != digest:
                raise RuntimeError("content-addressed bytecode object conflict")
        obj = pin(target)
        if not compiled.resolve().is_relative_to(TASK.resolve()):
            raise ValueError("fresh temporary output escaped its task root")
        compiled.unlink()  # normal lifecycle of this invocation's new temp link
    code = "compiled_data" if passed else "compile_error"
    if proc.get("timed_out"):
        code = "compiler_timeout"
    elif not control:
        code = "compiler_control_failed"
    elif not unchanged:
        code = "source_changed_during_compile"
    doc = {"schema": VERSION, "status": code, "identity": identity, "key": key,
        "source_path": str(path), "source_unchanged": unchanged, "bytecode": obj,
        "source_bodies_executed": False, "process": proc, "observations": observations,
        "fresh_log": fresh, "identity_observed": observed, "error": error.group(1) if error else None,
        "argv": argv, "startup_sha256": sha(game / "startup.tjs"),
        "console": pin(out / "console.utf8.txt"), "duration_seconds": (time.time_ns() - start) / 1e9}
    receipt = out / "receipt.json"
    save(receipt, doc)
    doc["proof"] = pin(receipt)
    if passed:
        index = BASE / "index" / (key + ".json")
        if not index.exists():
            try:
                save(index, {"identity": identity, "proof": pin(receipt)})
            except FileExistsError:
                pass
    return doc


def run(args):
    for path, expected in [(PARSER, PARSER_SHA), (VENDOR / "dev_pipeline_v2.py", PIPELINE_SHA),
                           (VENDOR / "pipeline_guard_bridge.py", BRIDGE_SHA)]:
        if sha(path) != expected:
            raise ValueError("fixed shared tool drift: " + str(path))
    parser = load(PARSER)
    if sha(parser.HELPER) != parser.HELPER_SHA:
        raise ValueError("fixed borrowed-task helper drift")
    helper = load(parser.HELPER)
    pipeline = load(VENDOR / "dev_pipeline_v2.py")
    bridge = load(VENDOR / "pipeline_guard_bridge.py")
    for p in (BASE / "index", BASE / "objects", BASE / "batches", TASK):
        p.mkdir(parents=True, exist_ok=True)
    old, _ = helper._legacy_for_task(TASK, TASK)
    base_guard = old._load_base()
    base_guard.reject_reparse_ancestors(BORROWED, BASE)
    input_raw = args.input.read_bytes()
    input_sha = hashlib.sha256(input_raw).hexdigest()
    if input_sha != args.input_sha256.lower():
        raise ValueError("fixed batch input SHA mismatch; no compiler launched")
    batch = json.loads(input_raw.decode("utf-8-sig"))
    if batch.get("schema") != "product-data-batch-input/1":
        raise ValueError("product-data-batch-input/1 inventory required")
    units = batch["units"]
    if len({u["id"] for u in units}) != len(units):
        raise ValueError("unit IDs must be unique; no implicit omission/deduplication of rows")
    engine = ROOT / f"工具/krkrz/krkrz_20171225/tvpwin{args.arch}.exe"
    fixed = {"version": VERSION, "engine_sha256": sha(engine), "compiler_tool_sha256": sha(Path(__file__)),
        "helper_sha256": parser.HELPER_SHA, "readencoding": "UTF-8",
        "method": "fresh process per unique input; Scripts.compileStorage(...,false,false,false)"}
    out = BASE / "batches" / (time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    out.mkdir()
    (out / "input-snapshot.json").write_bytes(input_raw)
    rows, work = [], {}
    for unit in units:
        row = {"unit": unit, "status": "deferred", "code": "NOT_SCHEDULED", "cache_hit": False}
        rows.append(row)
        if unit.get("status") != "ready_data" or not unit.get("artifact"):
            row.update(status="input_not_ready", code=unit.get("status", "MISSING_DECLARED_STATUS"))
            continue
        try:
            path = resolve_artifact(unit["artifact"], base_guard, args.max_file_mib * 1024 * 1024)
            identity = dict(fixed, source_sha256=unit["artifact"]["sha256"].lower())
            key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
            cached = cache_lookup(key, identity)
            row.update(physical_source=str(path), key=key)
            if cached:
                row.update(status="compiled_data", code="CACHE_HIT", cache_hit=True,
                           bytecode=cached["bytecode"], proof=cached.get("proof"))
            else:
                item = work.setdefault(key, {"path": path, "identity": identity, "rows": []})
                item["rows"].append(row)
        except (OSError, ValueError, OverflowError) as exc:
            row.update(status="input_refused", code=type(exc).__name__, error=str(exc))
    # A cache-only retry does not take a resource token or launch any engine.
    lock_owned, before, samples = None, [], []
    if work:
        with pipeline.heavy_slot() as owned:
            lock_owned = bool(owned)
            if not owned:
                for item in work.values():
                    for row in item["rows"]: row["code"] = "SHARED_HEAVY_SLOT_BUSY"
            else:
                before = bridge.live_tvp_processes()
                if before:
                    for item in work.values():
                        for row in item["rows"]: row["code"] = "EXISTING_TVP_NOT_INTERRUPTED"
                else:
                    deadline = time.monotonic() + args.launch_window
                    pending = list(work.items())
                    active = {}
                    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
                        while pending or active:
                            while pending and len(active) < args.workers and time.monotonic() < deadline:
                                key, item = pending[0]
                                sample = bridge.resource_sample();samples.append(sample)
                                reserve = sum(x["estimate"] for x in active.values())
                                estimate = 256 + item["path"].stat().st_size * 30 // (1024 * 1024)
                                if sample["decision"] != "allow" or sample["physical_available_mib"] - reserve - estimate < 2048:
                                    if active: break
                                    for _, waiting in pending:
                                        for row in waiting["rows"]: row["code"] = "RESOURCE_BUDGET_DEFERRED"
                                    pending.clear();break
                                pending.pop(0)
                                future = pool.submit(compile_one, item["path"], item["identity"], key,
                                                     parser, helper, engine, args.file_timeout)
                                active[future] = dict(item, estimate=estimate)
                            if not active:
                                break
                            done, _ = concurrent.futures.wait(active, timeout=1,
                                return_when=concurrent.futures.FIRST_COMPLETED)
                            for future in done:
                                item = active.pop(future)
                                try:
                                    result = future.result()
                                    for row in item["rows"]:
                                        row.update(status=result["status"], code=result["status"],
                                            proof=result["proof"], bytecode=result["bytecode"], error=result["error"])
                                    print(json.dumps({"progress": item["rows"][0]["unit"]["id"],
                                        "status": result["status"], "pid": result["process"].get("pid"),
                                        "cleanup_ok": result["process"].get("cleanup_ok")}, ensure_ascii=False), flush=True)
                                except Exception as exc:
                                    for row in item["rows"]:
                                        row.update(status="compiler_harness_error", code=type(exc).__name__, error=str(exc))
                            if pending and time.monotonic() >= deadline:
                                for _, waiting in pending:
                                    for row in waiting["rows"]: row["code"] = "CHUNK_WINDOW_DEFERRED"
                                pending.clear()
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    input_unchanged = sha(args.input) == input_sha
    result = {"schema": VERSION, "input": {"path": str(args.input), "sha256": input_sha},
        "input_snapshot": pin(out / "input-snapshot.json"), "input_unchanged": input_unchanged,
        "input_version": batch.get("version"),
        "engine": pin(engine), "compiler": pin(Path(__file__)), "units": rows, "counts": counts,
        "unit_count_conserved": len(rows) == len(units), "shared_heavy_mutex": r"Local\Galgame-DevPipeline-Heavy-v2",
        "mutex_owned": lock_owned, "foreign_TVP_before": before, "resource_samples": samples,
        "unique_uncached_inputs": len(work),
        "source_bodies_executed": False, "assets_or_engine_copied": 0,
        "whole_product_compiled": False, "unified_product_game_verified": False,
        "limits": "data bytecode only; unit selection evidence/unknown control and runtime/product gates are retained, not adjudicated"}
    save(out / "result.json", result)
    print(json.dumps({"result": str(out / "result.json"), "counts": counts,
                      "unit_count": len(rows), "whole_product_compiled": False}, ensure_ascii=False), flush=True)
    return 0 if input_unchanged and all(r["status"] == "compiled_data" for r in rows) else 2


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--input-sha256", required=True)
    p.add_argument("--arch", type=int, choices=(32, 64), default=32)
    p.add_argument("--workers", type=int, choices=(1, 2), default=2)
    p.add_argument("--launch-window", type=float, default=15)
    p.add_argument("--file-timeout", type=float, default=15)
    p.add_argument("--max-file-mib", type=int, default=32)
    args = p.parse_args()
    if not 0 < args.launch_window <= 60 or not 0 < args.file_timeout <= 120 or not 1 <= args.max_file_mib <= 64:
        p.error("explicit bounded chunk/resource values required")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
