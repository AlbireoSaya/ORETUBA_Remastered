"""Compile explicitly selected TJS entries without executing their bodies.

Uses the shared private-desktop launcher and the existing target engine's
Scripts.compileStorage. No U/game, Window, resource walk or production install.
Only successful results are reused, keyed by source/engine/checker bytes.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
import uuid

VERSION = "unified-tjs-preflight/1"
ROOT = Path(r"E:\ZCode Workspace\Galgame")
BORROWED = Path(r"D:\E盘暂存\codex借用")
TASK = BORROWED / "临时/unified-semantics-20261114/unified-startup-2807/helper-selfcheck-r01"
RUNS = TASK / "syntax-runs-r01"
CACHE = TASK / "syntax-cache-r01"
TOOLS = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具"
HELPER = TOOLS / "r_private_desktop_borrowed_tasks_r01.py"
HELPER_SHA = "fe38d75c29b9e4adddabeb9eb97e67631d85d57705440e1e41d79a04df9e4751"
SELF = Path(__file__).resolve()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", "utf-8")


def decode(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw.decode("utf-8-sig", errors="replace")
    if raw.count(b"\0") > max(1, len(raw) // 4):
        return raw.decode("utf-16-le", errors="replace")
    return raw.decode("utf-8", errors="replace")


def literal_input(path, helper):
    value = Path(path)
    if not value.is_absolute() or value.suffix.lower() != ".tjs":
        raise ValueError("input must be an absolute .tjs path")
    value = Path(os.path.abspath(str(value)))
    allowed = next((r for r in (ROOT, BORROWED) if value.is_relative_to(r)), None)
    if allowed is None:
        raise ValueError("input is outside the project/authorized borrowed root")
    runner, _ = helper._legacy_for_task(TASK, TASK)
    runner._load_base().reject_reparse_ancestors(allowed, value)
    if value.resolve() != value or not value.is_file():
        raise ValueError("input must be an existing non-aliased file")
    if value.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("entry preflight is limited to 2 MiB per explicit file")
    return value


def cached_success(key, identity):
    path = CACHE / (key + ".json")
    try:
        record = json.loads(path.read_text("utf-8"))
        if record["identity"] != identity:
            return None
        proof = record["proof"]
        receipt = Path(proof["receipt"])
        if sha(receipt) != proof["sha256"]:
            return None
        doc = json.loads(receipt.read_text("utf-8"))
        row = doc["inputs"][proof["index"]]
        if not doc["process_valid"] or not row["passed"] or row["identity"] != identity:
            return None
        return proof
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None


def check_inputs(items, arch=32, use_cache=True, profile=None):
    if sha(HELPER) != HELPER_SHA:
        raise ValueError("shared borrowed helper drift")
    helper = load("_tjs_preflight_helper_" + uuid.uuid4().hex, HELPER)
    TASK.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    engine = ROOT / f"工具/krkrz/krkrz_20171225/tvpwin{arch}.exe"
    fixed = {"engine_sha256": sha(engine), "checker_sha256": sha(SELF),
             "helper_sha256": HELPER_SHA, "contract": VERSION,
             "method": "Scripts.compileStorage(input,output,false,false,false)",
             "readencoding": "UTF-8"}
    profile_pin = None
    if profile is not None:
        profile = Path(profile)
        if not profile.is_absolute():
            raise ValueError("profile must be an absolute existing input")
        profile_pin = {"path": str(profile), "sha256": sha(profile)}
        data = json.loads(profile.read_text("utf-8-sig"))
        adapter = Path(data["adapter"])
        if not adapter.is_absolute():
            adapter = profile.parent / adapter
        items = [{"path": str(adapter)}] + list(items)
    rows = []
    pending = []
    for item in items:
        path = literal_input(item["path"], helper)
        source_sha = sha(path)
        if item.get("sha256") and source_sha != item["sha256"].lower():
            raise ValueError("declared input pin mismatch: " + str(path))
        if any(row["path"] == str(path) for row in rows):
            continue
        identity = dict(fixed, source_sha256=source_sha)
        key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        proof = cached_success(key, identity) if use_cache else None
        row = {"path": str(path), "sha256": source_sha, "identity": identity,
               "cache_key": key, "cache_hit": proof is not None,
               "passed": proof is not None, "proof": proof}
        rows.append(row)
        if proof is None:
            pending.append(len(rows) - 1)
    if not rows:
        raise ValueError("select at least one entry; no implicit resource walk")
    out = RUNS / (time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    out.mkdir()
    process = None
    observations = []
    process_valid = True
    if pending:
        game = out / "game"
        savedata = out / "savedata"
        temporary = out / "tmp"
        for directory in (game, savedata, temporary):
            directory.mkdir()
        nonce = uuid.uuid4().hex
        lines = ["Debug.startLogToFile();", 'Debug.message("TJS_BEGIN ' + nonce + '");']
        for index in pending:
            source = Path(rows[index]["path"]).as_posix()
            # Keep native storage decoding; compile the exact original bytes.
            storage = "file://./" + source[0].lower() + source[2:]
            output = f"compiled-{index}.tjsbc"
            lines += ["try {", " Scripts.compileStorage(" + json.dumps(storage, ensure_ascii=False) + "," +
                      json.dumps(output) + ",false,false,false);",
                      f' Debug.message("TJS_PASS {nonce} {index}");',
                      "} catch(e) {", " var errorText=e;",
                      " try { errorText=e.message; } catch(ignored) { }",
                      f' Debug.message("TJS_FAIL {nonce} {index} "+errorText);', "}"]
        lines += [f'Debug.message("TJS_END {nonce}");', "System.exit();"]
        startup = game / "startup.tjs"
        startup.write_text("\n".join(lines) + "\n", "utf-8")
        argv = [str(engine), str(game), "-datapath=" + str(savedata) + os.sep,
                "-readencoding=UTF-8", "-startup=startup.tjs", "-userconf=no"]

        def observe(ctx):
            row = {k: ctx[k] for k in ("desktop_name", "desktop_mode", "pid", "creation_time")}
            if not observations or observations[-1] != row:
                observations.append(row)

        started = time.time_ns()
        process = helper.run_private_observed(argv, cwd=str(game), task_root=str(TASK),
            env={"TMP": str(temporary), "TEMP": str(temporary), "TMPDIR": str(temporary)},
            timeout=20, observer=observe)
        log = savedata / "krkr.console.log"
        raw = log.read_bytes() if log.exists() else b""
        console = decode(raw)
        (out / "console.utf8.txt").write_text(console, "utf-8")
        identity_ok = bool(observations and observations[0]["pid"] == process.get("pid") and
                           observations[0]["creation_time"] == process.get("creation_time"))
        fresh = log.exists() and log.stat().st_mtime_ns >= started
        process_valid = bool(identity_ok and fresh and process.get("returncode") == 0 and
            process.get("cleanup_ok") and process.get("desktop_closed") and
            f"TJS_BEGIN {nonce}" in console and f"TJS_END {nonce}" in console)
        for index in pending:
            bytecode = game / f"compiled-{index}.tjsbc"
            error = re.search(r"TJS_FAIL " + nonce + " " + str(index) + r" ([^\r\n]*)", console)
            valid = process_valid and f"TJS_PASS {nonce} {index}" in console and error is None
            valid = valid and bytecode.is_file() and bytecode.stat().st_size > 8
            unchanged = sha(rows[index]["path"]) == rows[index]["sha256"]
            rows[index].update(passed=bool(valid and unchanged), source_unchanged=unchanged,
                error=error.group(1) if error else None,
                bytecode={"path": str(bytecode), "sha256": sha(bytecode)} if valid else None)
        (out / "invocation.json").write_text(json.dumps({"argv": argv, "nonce": nonce,
            "started_ns": started, "fresh_log": fresh, "identity_observed": identity_ok,
            "startup_sha256": sha(startup)}, ensure_ascii=False, indent=2), "utf-8")
    for row in rows:
        row["source_unchanged"] = sha(row["path"]) == row["sha256"]
        row["passed"] = row["passed"] and row["source_unchanged"]
    profile_unchanged = profile_pin is None or sha(profile_pin["path"]) == profile_pin["sha256"]
    doc = {"schema": VERSION, "passed": all(r["passed"] for r in rows) and profile_unchanged,
           "arch": arch, "engine": str(engine), "process_valid": process_valid,
           "engine_launched": bool(pending), "source_bodies_executed": False,
           "profile": profile_pin, "profile_unchanged": profile_unchanged,
           "inputs": rows, "process": process, "observations": observations,
           "scope": "explicit entries only; syntax/bytecode generation, not runtime linkage or semantics"}
    receipt = out / "receipt.json"
    write_json(receipt, doc)
    receipt_sha = sha(receipt)
    for index in pending:
        if rows[index]["passed"]:
            # Atomic replace supports duplicate successful callers; no partial cache file is consumed.
            cache_path = CACHE / (rows[index]["cache_key"] + ".json")
            tmp = CACHE / (uuid.uuid4().hex + ".tmp")
            write_json(tmp, {"identity": rows[index]["identity"], "proof": {
                "receipt": str(receipt), "sha256": receipt_sha, "index": index}})
            os.replace(tmp, cache_path)
    return dict(doc, receipt=str(receipt), receipt_sha256=receipt_sha)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", default=[], help="one new/changed absolute .tjs entry")
    parser.add_argument("--manifest", type=Path, help="JSON with inputs:[{path,sha256}] selected by the owner")
    parser.add_argument("--profile", type=Path, help="bind profile hash and always select its adapter; add changed transitive entries explicitly")
    parser.add_argument("--arch", type=int, choices=(32, 64), default=32)
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args()
    items = [{"path": p} for p in args.input]
    if args.manifest:
        data = json.loads(args.manifest.read_text("utf-8-sig"))
        items += data["inputs"]
    doc = check_inputs(items, args.arch, not args.no_cache, args.profile)
    print(json.dumps({"passed": doc["passed"], "receipt": doc["receipt"],
        "engine_launched": doc["engine_launched"], "inputs": [{"path": r["path"],
        "passed": r["passed"], "cache_hit": r["cache_hit"], "error": r.get("error")} for r in doc["inputs"]]},
        ensure_ascii=False))
    return 0 if doc["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
