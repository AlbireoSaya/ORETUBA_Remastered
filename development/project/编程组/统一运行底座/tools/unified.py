#!/usr/bin/env python3
"""U2807: thin common-host consumer of the frozen E2723 pipeline.

Scheduling, pins, failure isolation, heavy mutex and preflight stay in the
reviewed pipeline. Only its engine_game call is connected to U/game here.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
import uuid

sys.dont_write_bytecode = True
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
U = Path(__file__).resolve().parents[1]
ROOT = U.parents[3]
G = U.parent
CONTROL_RUNS = ROOT / "临时/统一运行底座"
BORROWED_STORAGE = Path(r"X:\E盘暂存\codex借用")
RUNTIME = BORROWED_STORAGE / "临时/unified-foundation-20261114/executor2807"
BORROWED_ROOT = BORROWED_STORAGE / "临时/unified-semantics-20261114/unified-startup-2807"
MIGRATED_ROOTS = {
    Path(r"E:\ZCode Workspace\Galgame"): ROOT,
    Path(r"D:\E盘暂存\codex借用"): BORROWED_STORAGE,
}
VENDOR = U / "tools/vendor"
PIPELINE = VENDOR / "dev_pipeline_v2.py"
PIPELINE_SHA = "f9b6a1f11c870ed358ea7794fdd4da2b7f5612eb0227b224438e7bd4367f2eae"
GUARD_BRIDGE = VENDOR / "pipeline_guard_bridge.py"
GUARD_BRIDGE_SHA = "7cf7f6ef24b0071b0f105626205021a8e6116aeb3689539babd90cdb8ac5ff05"
MEMORY_GUARD = VENDOR / "private_runner_guard_r02.py"
MEMORY_GUARD_SHA = "fdb492dccfba4cdede669692352f25ba72f5108184bccffadffbc629459cfbe4"
PRIVATE_RUNNER = G / "工具/r_private_desktop_process.py"
PRIVATE_RUNNER_SHA = "2083c726b4a94943d88bc41d4825225c4e7a65915b884a3e2d60baae37419426"
FIXED_RUNTIME_PINS = {
    PIPELINE: PIPELINE_SHA,
    GUARD_BRIDGE: GUARD_BRIDGE_SHA,
    MEMORY_GUARD: MEMORY_GUARD_SHA,
    PRIVATE_RUNNER: PRIVATE_RUNNER_SHA,
}
ENGINE = ROOT / "工具/krkrz/krkrz_20171225/tvpwin32.exe"
REGISTRY = U / "catalog/sources-r01.json"
VERSION = "U2807-assembly-r03-paths-20261121"
ENTRY_BINDING = None


def output_roots(location):
    if location == "workspace":
        return CONTROL_RUNS, RUNTIME
    if location == "borrowed":
        return BORROWED_ROOT / "runs", BORROWED_ROOT / "runtime"
    raise ValueError("unknown output location")


@contextlib.contextmanager
def output_environment(location, invocation):
    if location == "workspace":
        yield
        return
    temporary = invocation / "tmp"
    temporary.mkdir()
    keys = ("TEMP", "TMP", "TMPDIR", "PYTHONDONTWRITEBYTECODE")
    previous = {key: os.environ.get(key) for key in keys}
    previous_tempdir = tempfile.tempdir
    os.environ.update(TEMP=str(temporary), TMP=str(temporary), TMPDIR=str(temporary), PYTHONDONTWRITEBYTECODE="1")
    tempfile.tempdir = str(temporary)
    try:
        yield
    finally:
        tempfile.tempdir = previous_tempdir
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def migrated_path(path):
    path = Path(path)
    for old_root, current_root in MIGRATED_ROOTS.items():
        if path.is_relative_to(old_root):
            return current_root / path.relative_to(old_root)
    return path


def decode_json(raw):
    return json.loads(raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"))


def load_json(path):
    return decode_json(Path(path).read_bytes())


def fixed_json_input(path):
    path = migrated_path(path).resolve()
    raw = path.read_bytes()
    return decode_json(raw), {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest()}


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError("cannot load " + str(path))
    obj = importlib.util.module_from_spec(spec)
    sys.modules[name] = obj
    spec.loader.exec_module(obj)
    return obj


def pipeline(output_location="workspace"):
    for path, expected in FIXED_RUNTIME_PINS.items():
        if digest(path) != expected:
            raise ValueError("frozen pipeline dependency drift: " + str(path))
    core = module(PIPELINE, "unified_frozen_pipeline")
    helper = module(GUARD_BRIDGE, "unified_formal_guard_bridge")
    helper.ROOT = ROOT
    helper.PRIVATE_RUNNER = PRIVATE_RUNNER
    helper.MEMORY_GUARD = MEMORY_GUARD
    original_load = core.load_module

    def formal_load(path, name):
        return helper if Path(path) == GUARD_BRIDGE else original_load(path, name)

    # Relocation bindings only. The three vendored files retain exact reviewed bytes.
    core.ROOT = ROOT
    core.HELPER = GUARD_BRIDGE
    core.PRIVATE_RUNNER = PRIVATE_RUNNER
    core.MEMORY_GUARD = MEMORY_GUARD
    core.HEAVY_RUNTIME_PINS = [
        {"path": str(path), "sha256": expected} for path, expected in FIXED_RUNTIME_PINS.items()
    ]
    core.load_module = formal_load
    if output_location == "borrowed":
        def borrowed_output_path(path):
            resolved = Path(path).resolve()
            resolved.relative_to(output_roots("borrowed")[0].resolve())
            return resolved
        # Only this invocation's output binding changes; the reviewed vendor,
        # resource guards and cross-process heavy_slot remain unchanged.
        core.assert_output_path = borrowed_output_path
    elif output_location != "workspace":
        raise ValueError("unknown output location")
    original_classify = core.classify

    def classify(job, run, job_dir):
        if run.get("desktop_mode") == "current":
            # Existing user desktop must stay open; release only our read handle.
            policy_view = dict(run, desktop_closed=run.get("desktop_handle_closed"))
            result = original_classify(job, policy_view, job_dir)
            result["desktop_release_policy"] = "current desktop retained; owned handle released"
            return result
        return original_classify(job, run, job_dir)

    core.classify = classify
    original_run_job = core.run_job

    def run_job(job, job_dir, run_root, allow_experimental, batch_start):
        result = original_run_job(job, job_dir, run_root, allow_experimental, batch_start)
        if job.get("preparation_error"):
            if result.get("execution_started"):
                raise RuntimeError("invalid preparation job unexpectedly executed")
            receipt_path = job_dir / "source-receipt.json"
            receipt = {"schema": "unified-source-preparation/1", "producer": "unified_cli_prepare",
                       "status": "blocked", "phase": "prepare", "source": job["source"], "runId": job["id"],
                       "profile": job["entry"].get("profile"), "preparation_error": job["preparation_error"],
                       "execution_started": False, "accepted": False}
            write_json(receipt_path, receipt)
            result.update(status="blocked", reason="source_preparation_failed", preparation_error=job["preparation_error"],
                          source_receipt={"path": str(receipt_path), "sha256": digest(receipt_path), "observed_status": "blocked"})
            write_json(job_dir / "job-result.json", result)
        return result

    core.run_job = run_job
    return core


def storage(path, directory=False):
    value = str(Path(path).resolve()).replace("\\", "/")
    # KRKR storage syntax deliberately differs from percent-encoded file URIs.
    value = "file://./" + value[0].lower() + value[2:] if len(value) > 2 and value[1] == ":" else value
    return value.rstrip("/") + "/" if directory else value


def resolve_roots(roots, profile_path):
    result = {}
    for key, raw in roots.items():
        if raw.startswith("file:"):
            result[key] = raw
            if raw.startswith("file://./") and len(raw) > 11 and raw[10] == "/":
                path = Path(raw[9] + ":" + raw[10:])
                current = migrated_path(path)
                if current != path:
                    result[key] = storage(current, raw.endswith("/"))
        else:
            path = migrated_path(raw)
            path = path if path.is_absolute() else Path(profile_path).parent / path
            result[key] = storage(path, not path.is_file())
    return result


def tjs(value):
    if value is None:
        return "void"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("non-finite TJS value")
        return repr(value)
    if isinstance(value, list):
        return "[" + ",".join(tjs(x) for x in value) + "]"
    if isinstance(value, dict):
        return "%[" + ",".join(tjs(str(k)) + "=>" + tjs(v) for k, v in value.items()) + "]"
    raise ValueError("unsupported TJS value " + type(value).__name__)


def resolve_profile(path):
    path = migrated_path(path).resolve()
    path.relative_to(U / "adapters")
    profile, profile_pin = fixed_json_input(path)
    source = profile.get("source")
    if source not in ("ot", "ota", "otv", "otr", "np"):
        raise ValueError("unknown profile source")
    if not isinstance(profile.get("request", {}), dict):
        raise ValueError("profile.request must be a Dictionary")
    adapter = migrated_path(profile.get("adapter", "adapter.tjs"))
    if not adapter.is_absolute():
        adapter = path.parent / adapter
    adapter = adapter.resolve()
    adapter.relative_to(U / "adapters" / source)
    if not adapter.is_file():
        raise ValueError("missing adapter " + str(adapter))
    for field, default in (("width", 800), ("height", 600), ("timeoutMs", 30000)):
        n = profile.get(field, default)
        if isinstance(n, bool) or not isinstance(n, int) or not 0 < n <= (1800000 if field == "timeoutMs" else 8192):
            raise ValueError("invalid profile " + field)
        profile[field] = n
    profile["adapter"] = str(adapter)
    profile["profilePath"] = str(path)
    profile["profilePin"] = profile_pin
    return profile


def registry():
    return load_json(REGISTRY)["sources"]


def preparation_profile(source, path, exc):
    return {"source": source, "profilePath": str(Path(path).resolve()), "version": "unresolved",
            "preparation_error": {"phase": "profile", "type": type(exc).__name__, "message": str(exc)}}


def selected_profiles(sources, overrides=None):
    rows = {row["id"]: row for row in registry()}
    result = []
    for source in sources:
        if source not in rows:
            raise ValueError("invalid source in selection: " + str(source))
        path = migrated_path((overrides or {}).get(source, rows[source]["profile"]))
        path = path if path.is_absolute() else U / path
        try:
            profile = resolve_profile(path)
            if profile["source"] != source:
                raise ValueError("selection profile source mismatch")
            result.append(profile)
        except Exception as exc:
            result.append(preparation_profile(source, path, exc))
    return result


def code_pins(profile, input_pins=()):
    # Only this formal host and selected adapter, never the repository/assets.
    paths = [Path(__file__).resolve(), REGISTRY, ENGINE, U / "game/startup.tjs", U / "game/unified_host.tjs",
             G / "工具/r_lpk_reader_verify.py", ROOT / ".codex/agents/run-editor-easy.py", Path(profile["adapter"])]
    expected = {path.resolve(): want for path, want in FIXED_RUNTIME_PINS.items()}
    for pin in (profile["profilePin"], *input_pins):
        path = Path(pin["path"])
        if expected.setdefault(path, pin["sha256"]) != pin["sha256"]:
            raise ValueError("conflicting JSON input pin: " + str(path))
    paths.extend(expected)
    if ENTRY_BINDING is not None:
        paths.append(Path(ENTRY_BINDING).resolve())
    paths += list((ENGINE.parent / "plugin").glob("*.dll"))
    base = Path(profile["profilePath"]).parent
    for parent, dirs, files in os.walk(base, followlinks=False):
        dirs[:] = [name for name in dirs if name != "__pycache__" and not Path(parent, name).is_symlink() and not (hasattr(Path(parent, name), "is_junction") and Path(parent, name).is_junction())]
        paths += [Path(parent, name) for name in files if Path(name).suffix.lower() in (".tjs", ".py", ".json", ".dll", ".exe", ".bin", ".txt", ".dat", ".tob", ".sob", ".bcs", ".png", ".ogg", ".ttf")]
    for raw in profile.get("sourcePins", []):
        path = migrated_path(raw["path"] if isinstance(raw, dict) else raw)
        path = (path if path.is_absolute() else base / path).resolve()
        if isinstance(raw, dict) and raw.get("sha256"):
            want = raw["sha256"].lower()
            if expected.setdefault(path, want) != want:
                raise ValueError("conflicting declared source pin: " + str(path))
        paths.append(path)
    result = []
    for path in sorted(set(p.resolve() for p in paths), key=str):
        actual = digest(path)
        if path in expected and actual != expected[path]:
            raise ValueError("fixed input pin drift: " + str(path))
        result.append({"path": str(path), "sha256": actual})
    return result


def config_for(profile, runtime, run_id):
    roots = resolve_roots(profile.get("resourceRoots", {}), profile["profilePath"])
    return {
        "runId": run_id, "source": profile["source"], "adapter": storage(profile["adapter"]),
        "request": copy.deepcopy(profile.get("request", {})), "resourceRoots": roots,
        "width": profile["width"], "height": profile["height"], "visible": True,
        "timeoutMs": profile["timeoutMs"], "exitOnTerminal": True,
        "resultPath": storage(runtime / "host-result.tjs"),
        "jsonResultPath": storage(runtime / "host-result.json"),
    }


def discover_logs(runtime):
    result = []
    # KRKR may ignore -logdir and write the console under fresh savedata.
    for path in sorted(runtime.rglob("*.log")):
        if path.is_file():
            result.append({"path": str(path), "sha256": digest(path), "bytes": path.stat().st_size})
    return result


def unified_engine_game(job, job_dir, helper):
    """Called only inside frozen pipeline.run_job's guarded heavy slot."""
    import psutil
    entry = job["entry"]
    profile = resolve_profile(entry["profile"])
    if "request_override" in entry:
        profile["request"] = copy.deepcopy(entry["request_override"])
    if "timeout_override" in entry:
        profile["timeoutMs"] = entry["timeout_override"]
    runtime = Path(entry["runtime_root"]).resolve()
    output_location = entry.get("output_location", "workspace")
    runtime.relative_to(output_roots(output_location)[1].resolve())
    runtime.mkdir(parents=True, exist_ok=False)
    for name in ("savedata", "logs", "tmp"):
        (runtime / name).mkdir()
    config = config_for(profile, runtime, job["id"])
    hook = None
    sidecar = None
    sidecar_result = None
    sidecar_error = None
    launch = None
    samples = []
    peak_owned_rss = 0
    resource_abort = None
    started = time.time()
    try:
        preflight = helper.resource_sample()
        before = helper.live_tvp_processes()
        source_capacity = preflight["physical_available_mib"] >= profile.get("minAvailableMiB", 0) and preflight["commit_headroom_mib"] >= profile.get("minCommitHeadroomMiB", 0)
        if before or preflight["decision"] != "allow" or not source_capacity:
            return {"type": "engine_game", "control_state": "blocked_existing_tvp" if before else "resource_denied", "preflight": preflight, "live_tvp_before": before}
        if profile.get("prepareHook"):
            declared = profile["prepareHook"]
            hook_path = (Path(profile["profilePath"]).parent / declared["path"]).resolve()
            hook_path.relative_to(Path(profile["profilePath"]).parent)
            hook = module(hook_path, "unified_prepare_" + profile["source"])
            prepared = getattr(hook, declared.get("function", "prepare"))(runtime, copy.deepcopy(config["request"]))
            sidecar = prepared.get("sidecar")
            for key in ("request", "width", "height", "timeoutMs"):
                if key in prepared:
                    config[key] = prepared[key]
            if "resourceRoots" in prepared:
                config["resourceRoots"].update(resolve_roots(prepared["resourceRoots"], profile["profilePath"]))
            if config["request"].get("runId", job["id"]) != job["id"]:
                raise ValueError("prepareHook runId must preserve fresh pipeline job identity")
        if "timeout_override" in entry:
            config["timeoutMs"] = entry["timeout_override"]
        config_path = runtime / "unified-config.tjs"
        config_path.write_text("UHConfig = " + tjs(config) + ";\n", encoding="utf-8")
        write_json(runtime / "resolved-config.json", config)
        argv = [str(ENGINE), str(U / "game"), "-readencoding=UTF-8", "-userconf=no",
                "-datapath=" + str(runtime / "savedata") + os.sep,
                "-logdir=" + str(runtime / "logs") + os.sep,
                "-unified-config=" + str(config_path)]
        private = module(PRIVATE_RUNNER, "unified_private_process")
        env = os.environ.copy()
        env.update(TEMP=str(runtime / "tmp"), TMP=str(runtime / "tmp"), PYTHONDONTWRITEBYTECODE="1")
        if output_location == "borrowed":
            env["TMPDIR"] = str(runtime / "tmp")

        def observe(identity):
            nonlocal peak_owned_rss, resource_abort
            if sidecar is not None:
                sidecar.poll()
            if samples and identity["elapsed_seconds"] < samples[-1]["elapsed_seconds"] + 1:
                return
            sample = helper.resource_sample()
            sample["elapsed_seconds"] = identity["elapsed_seconds"]
            rss = 0
            try:
                proc = psutil.Process(identity["pid"])
                expected = identity["creation_time"] / 10000000 - 11644473600
                if abs(proc.create_time() - expected) > 0.02:
                    raise RuntimeError("owned PID creation identity mismatch")
                for p in [proc] + proc.children(recursive=True):
                    try:
                        rss += p.memory_info().rss
                    except psutil.NoSuchProcess:
                        pass
                if sample["physical_available_mib"] < profile.get("runMinAvailableMiB", 0):
                    resource_abort = "source runMinAvailableMiB crossed"
                    proc.terminate()  # exact owned PID and creation identity above
            except psutil.NoSuchProcess:
                pass
            peak_owned_rss = max(peak_owned_rss, rss)
            sample["owned_tree_rss_bytes"] = rss
            samples.append(sample)

        timeout = config["timeoutMs"] / 1000 + 10
        if entry.get("desktop") == "current":
            launch = private.run_current_observed(argv, cwd=U / "game", env=env, timeout=timeout, observer=observe, poll_interval=0.05)
        else:
            launch = private.run_private_observed(argv, cwd=U / "game", env=env, timeout=timeout, observer=observe, poll_interval=0.05)
    finally:
        if sidecar is not None:
            try:
                sidecar.finish_after_source(grace_seconds=8)
                sidecar_result = hook.sidecar_result(sidecar)
            except Exception as exc:
                sidecar_error = type(exc).__name__ + ": " + str(exc)
        write_json(runtime / "sidecar-result.json", {"result": sidecar_result, "error": sidecar_error})
    ended = time.time()
    if sidecar_result:
        if sidecar_result.get("protocol_errors") or sidecar_result.get("cleanup_ok") is False:
            sidecar_error = sidecar_error or "sidecar reported protocol/cleanup failure"
        for process in sidecar_result.get("backend_processes", []):
            if not process.get("server_exited_after_close") or process.get("transport_error") or process.get("return_code") != 0:
                sidecar_error = sidecar_error or "retained backend exit/transport not clean"
    logs = discover_logs(runtime)
    consoles = [info for info in logs if "console" in Path(info["path"]).name.lower()]
    host_path = runtime / "host-result.json"
    host = load_json(host_path) if host_path.is_file() else None
    desktop_released = bool(launch and (launch.get("desktop_closed") if launch.get("desktop_mode") == "private" else launch.get("desktop_handle_closed")))
    owned_stopped = bool(launch and launch.get("cleanup_ok") and desktop_released)
    cleanup_ok = owned_stopped and not sidecar_error
    state = host.get("state") if isinstance(host, dict) else None
    status = "observed" if state in ("completed", "stopped") else "blocked" if state == "blocked" else "failed"
    if not host or host.get("runId") != job["id"] or host.get("source") != profile["source"]:
        status = "failed"
    if not cleanup_ok or resource_abort or (launch or {}).get("observer_errors") or (host or {}).get("ownedRemaining") != 0 or (host or {}).get("stopError") or (host or {}).get("cleanupErrorCount", 0) != 0:
        status = "failed"
    receipt = {"schema": "unified-source-receipt/1", "version": VERSION, "status": status,
               "output_location": output_location,
               "source": profile["source"], "profileVersion": profile.get("version"), "runId": job["id"],
               "host": host, "runtime_root": str(runtime), "launch": launch,
               "owned_process_stopped": owned_stopped, "cleanup_ok": cleanup_ok,
               "sidecar": sidecar_result, "sidecar_error": sidecar_error, "logs": logs,
               "resource_abort": resource_abort,
               "same_formal_game": str(U / "game"), "accepted": False,
               "sampled_owned_tree_peak_rss_bytes": peak_owned_rss,
               "resource_samples": samples, "non_claims": ["not scene/route/AV acceptance", "not Win7/Win10 validation"]}
    write_json(job_dir / "source-receipt.json", receipt)
    write_json(runtime / "run-receipt.json", receipt)
    return {"type": "engine_game", "control_state": "timeout" if launch.get("timed_out") else "exited",
            "argv": argv, "game_root": str(U / "game"), "startup": "startup.tjs", "launch": launch,
            "returncode": launch.get("returncode"), "timed_out": launch.get("timed_out"),
            "cleanup_ok": cleanup_ok, "desktop_closed": launch.get("desktop_closed"),
            "desktop_mode": launch.get("desktop_mode"), "desktop_handle_closed": launch.get("desktop_handle_closed"),
            "console": consoles[0] if consoles else None, "logs": logs,
            "source_terminal": host,
            "started_unix": started, "ended_unix": ended, "duration_seconds": round(ended-started, 3),
            "live_tvp_after": helper.live_tvp_processes(), "source_receipt": str(job_dir / "source-receipt.json")}


def make_jobs(profiles, invocation, output_location="workspace", input_pins=()):
    jobs = []
    for i, profile in enumerate(profiles):
        job_id = f"{profile['source']}-{i:02d}-{invocation.name[-8:]}"
        error = profile.get("preparation_error")
        pins = None
        if not error:
            try:
                pins = code_pins(profile, input_pins)
            except Exception as exc:
                error = {"phase": "input_pins", "type": type(exc).__name__, "message": str(exc)}
        if error:
            jobs.append({"id": job_id, "source": profile["source"], "task": "unified-source-preparation",
                         "version": VERSION, "kind": "heavy", "mode": "experimental", "timeout_seconds": 1,
                         "pins": [{"path": str(Path(__file__).resolve()), "sha256": digest(__file__)},
                                  {"path": str(REGISTRY), "sha256": digest(REGISTRY)}],
                         "entry": {"type": "engine_game", "game_root": str(U / "game"), "executable": str(ENGINE), "profile": profile["profilePath"]},
                         "disabled": True, "disabled_reason": "source preparation failed: " + error["message"],
                         "preparation_error": error, "acceptance": {"type": "exit_code", "equals": 0}})
            continue
        jobs.append({"id": job_id, "source": profile["source"], "task": "unified-host-source-execution", "version": VERSION,
                     "kind": "heavy", "mode": "experimental", "timeout_seconds": profile["timeoutMs"] / 1000 + 30,
                     "pins": pins,
                     "entry": {"type": "engine_game", "game_root": str(U / "game"), "executable": str(ENGINE),
                               "profile": profile["profilePath"], "runtime_root": str(output_roots(output_location)[1] / invocation.name / job_id),
                               "output_location": output_location},
                     "acceptance": {"type": "receipt", "path": "{job_dir}/source-receipt.json",
                                    "status_field": "status", "allowed_statuses": ["observed"],
                                    "required_fields": {"cleanup_ok": True, "owned_process_stopped": True}}})
    return {"schema": "galgame-dev-pipeline-jobs/2", "assemblyVersion": VERSION, "jobs": jobs}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Unified KRKR developer entry; run/batch executes the same U/game through the reviewed pipeline.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="list versioned source profiles")
    commands.add_parser("diagnose", help="offline input and resource diagnosis; no game")
    for name in ("prepare", "run", "batch", "open"):
        command = commands.add_parser(name)
        command.add_argument("--sources", nargs="+", choices=("ot", "ota", "otv", "otr", "np"), default=None)
        command.add_argument("--selection", type=Path, default=U / "jobs/five-source-r01.json", help="versioned source order and per-source request overrides")
        command.add_argument("--profile", type=Path, help="one formal source profile override")
        command.add_argument("--request", type=Path, help="JSON Dictionary replaces request for this invocation")
        command.add_argument("--max-light", type=int, choices=range(1, 5), default=2)
        command.add_argument("--output-location", choices=("workspace", "borrowed"), default="workspace",
                             help="workspace puts control output in the checkout and runtime in migrated storage; borrowed puts both under the authorized X: borrowed root")
        if name == "open":
            command.add_argument("--duration", type=int, default=600, choices=range(1, 1801), help="bounded interactive session seconds (Esc stops)")
    args = parser.parse_args(argv)
    if args.command in ("list", "diagnose"):
        rows = []
        for row in registry():
            path = U / row["profile"]
            info = dict(row, profile=str(path), exists=path.is_file())
            if path.is_file():
                try:
                    profile = resolve_profile(path)
                    info.update(version=profile.get("version"), request=profile.get("request"), adapter=profile["adapter"],
                                interactiveRequest=profile.get("interactiveRequest"), inputCapabilities=profile.get("inputCapabilities"), unsupported=profile.get("unsupported"))
                except Exception as exc:
                    info["error"] = str(exc)
            rows.append(info)
        result = {"version": VERSION, "entry": str(U / "game/startup.tjs"), "sources": rows}
        if args.command == "diagnose":
            core = pipeline()
            helper = core.load_module(core.HELPER, "unified_diagnostic_helper")
            result.update(pipeline_sha256=digest(PIPELINE), resource=helper.resource_sample(), live_tvp=helper.live_tvp_processes())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    selection, selection_pin = fixed_json_input(args.selection)
    input_pins = [selection_pin]
    if not isinstance(selection, dict) or not isinstance(selection.get("sources"), list):
        raise ValueError("selection requires a sources list")
    if args.profile:
        try:
            profiles = [resolve_profile(args.profile)]
        except Exception as exc:
            source = (args.sources or [args.profile.parent.name])[0]
            if source not in {row["id"] for row in registry()}:
                raise ValueError("missing profile requires one explicit --sources identity") from exc
            profiles = [preparation_profile(source, args.profile, exc)]
    else:
        profiles = selected_profiles(args.sources or (["ot"] if args.command in ("run", "open") else selection["sources"]), selection.get("profiles"))
    if args.command not in ("run", "open"):
        for profile in profiles:
            if profile["source"] in selection.get("requests", {}):
                profile["request"] = copy.deepcopy(selection["requests"][profile["source"]])
    if args.command in ("run", "open") and len(profiles) != 1:
        raise ValueError("run/open requires exactly one source; use batch")
    if args.command == "open":
        profiles[0]["request"] = copy.deepcopy(profiles[0].get("interactiveRequest", profiles[0].get("request", {})))
        profiles[0]["timeoutMs"] = args.duration * 1000
    if args.request:
        if len(profiles) != 1:
            raise ValueError("request override requires one source")
        request, request_pin = fixed_json_input(args.request)
        input_pins.append(request_pin)
        if not isinstance(request, dict):
            raise ValueError("request override must be a Dictionary")
        # A fresh profile is part of this invocation, never an edit to owner files.
        profiles[0]["request"] = request
    invocation = output_roots(args.output_location)[0] / (time.strftime("unified-%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    invocation.mkdir(parents=True, exist_ok=False)
    with output_environment(args.output_location, invocation):
        return execute(args, profiles, invocation, input_pins)


def execute(args, profiles, invocation, input_pins=()):
    write_json(invocation / "output-policy.json", {"schema": "unified-output-policy/1", "version": VERSION,
               "location": args.output_location, "control_root": str(invocation),
               "runtime_base": str(output_roots(args.output_location)[1] / invocation.name),
               "formal_game": str(U / "game"), "cli": str(Path(__file__).resolve()),
               "entry_binding": str(ENTRY_BINDING) if ENTRY_BINDING is not None else None,
               "heavy_mutex": r"Local\Galgame-DevPipeline-Heavy-v2"})
    jobs = make_jobs(profiles, invocation, args.output_location, input_pins)
    # Request overrides belong to fixed job data and are applied by engine binding.
    for profile, job in zip(profiles, jobs["jobs"]):
        job["entry"]["request_override"] = profile.get("request", {})
        if args.command == "open":
            job["entry"]["desktop"] = "current"
            job["entry"]["timeout_override"] = profile["timeoutMs"]
    path = invocation / "jobs.json"
    write_json(path, jobs)
    print(json.dumps({"jobs": str(path), "sha256": digest(path), "output_location": args.output_location,
                      "runtime_base": str(output_roots(args.output_location)[1] / invocation.name)}, ensure_ascii=False), flush=True)
    if args.command == "prepare":
        errors = [{"source": job["source"], "error": job["preparation_error"]} for job in jobs["jobs"] if job.get("preparation_error")]
        if errors:
            write_json(invocation / "preparation-errors.json", errors)
            print(json.dumps({"preparation_errors": errors}, ensure_ascii=False), flush=True)
        return 2 if errors else 0
    core = pipeline(args.output_location)
    core.run_engine_game = unified_engine_game
    saved_argv = sys.argv
    try:
        sys.argv = [str(PIPELINE), "--jobs", str(path), "--jobs-sha256", digest(path), "--out-root", str(invocation / "pipeline"), "--allow-experimental", "--max-light", str(args.max_light)]
        code = core.main()
        receipt_path = invocation / "pipeline/batch-receipt.json"
        if receipt_path.is_file():
            receipt = load_json(receipt_path)
            rows = []
            for result in receipt["results"]:
                path = invocation / "pipeline" / result["id"] / "source-receipt.json"
                source = load_json(path) if path.is_file() else {}
                terminal = source.get("host") or ({"state": "blocked", "reason": (source.get("preparation_error") or {}).get("message")} if source.get("phase") == "prepare" else {})
                row = {"id": result["id"], "source": result.get("source"), "status": result["status"],
                       "state": terminal.get("state"), "reason": terminal.get("reason", result.get("reason")),
                       "position": terminal.get("position"), "adapterVersion": terminal.get("adapterVersion"),
                       "hostVersion": terminal.get("hostVersion"), "cleanup_ok": source.get("cleanup_ok"),
                       "pid": (source.get("launch") or {}).get("pid"), "receipt": str(path) if path.is_file() else None}
                rows.append(row)
                print(json.dumps(row, ensure_ascii=False), flush=True)
            write_json(invocation / "unified-summary.json", {"schema": "unified-batch-summary/1", "version": VERSION,
                       "pipeline_receipt": str(receipt_path), "exit_code": code, "accepted": False, "results": rows})
        return code
    finally:
        sys.argv = saved_argv


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"status": "refused", "reason": type(exc).__name__ + ": " + str(exc)}, ensure_ascii=False))
        raise SystemExit(2)
