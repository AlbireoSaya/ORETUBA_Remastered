"""Submit fixed ready work to one on-demand Windows batch worker."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import ctypes
import hashlib
import importlib.util
import json
import math
import math
import os
from pathlib import Path
import re
import subprocess
import threading
import sys
import time
import uuid

import psutil

STORAGE = Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114")
LEGACY_SPOOLS = (STORAGE / "sol-3127-async-batch/ready",
                 STORAGE / "sol-3127-async-batch/ready-production-r02")
PRODUCTION_SPOOL = STORAGE / "sol-3127-async-batch/production-r03"
SPOOL_FORMAT = "apeiria-five-source-ready/r03"
ROOT = Path(r"X:\ZCode Workspace\Galgame")
PROGRAM = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组"
UNIFIED = PROGRAM / "统一运行底座/tools/unified.py"
READY = PROGRAM / "工具/run_authorized_ready_task.py"
ADMISSION = STORAGE / "network-20261121/run_heavy_when_admitted_r02.py"
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
SHA = re.compile(r"[a-fA-F0-9]{64}\Z")
SOURCES = ("ot", "ota", "otv", "otr", "np")
KEY = re.compile(r"(ot|ota|otv|otr|np)-[a-f0-9]{24}\Z")
KNOWN_FINAL = {"completed", "completed_with_blocks", "failed", "blocked_input", "not_started", "wait_timeout", "execution_timeout"}
FLAGS = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


admission = load_module(ADMISSION, "async_admission")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def maybe_read(path):
    try:
        return read(path)
    except FileNotFoundError:
        return None


def publish(path, value):
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def pin(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": digest(path)}


def argv(value):
    if not isinstance(value, list) or not value or not all(isinstance(x, str) and x for x in value):
        raise ValueError("argv must be a nonempty string array")
    return value


class FixedArguments(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("unified argument error: " + message)


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if hasattr(namespace, self.dest):
            parser.error(f"repeated option: {option_string}")
        setattr(namespace, self.dest, values)


def unified_arguments(args, pins, *, pin_implicit_selection=False):
    if args[0] not in ("run", "batch"):
        raise ValueError("unified accepts private run/batch")
    parser = FixedArguments(add_help=False, allow_abbrev=False, argument_default=argparse.SUPPRESS)
    parser.add_argument("--sources", nargs="+", choices=SOURCES, action=Once)
    for key in ("profile", "request", "selection"):
        parser.add_argument("--" + key, type=Path, action=Once)
    parser.add_argument("--max-light", type=int, choices=range(1, 5), action=Once)
    parser.add_argument("--output-location", choices=("workspace", "borrowed"), action=Once)
    parsed = vars(parser.parse_args(args[1:]))
    if parsed.get("output_location") != "borrowed":
        raise ValueError("unified requests use --output-location borrowed")
    if not any(key in parsed for key in ("profile", "selection")):
        raise ValueError("supply a fixed profile or selection")

    formal = load_module(UNIFIED, "async_formal_input_paths")
    default_selection = "selection" not in parsed
    if default_selection:
        parsed["selection"] = formal.U / "jobs/five-source-r01.json"
    fixed_paths = {Path(entry["path"]) for entry in pins}
    effective = [args[0], "--output-location", "borrowed"]
    if "sources" in parsed:
        effective.extend(["--sources", *parsed["sources"]])
    if "max_light" in parsed:
        effective.extend(["--max-light", str(parsed["max_light"])])
    for key in ("profile", "request", "selection"):
        if key not in parsed:
            continue
        path = (formal.ROOT / formal.migrated_path(parsed[key])).resolve()
        if path not in fixed_paths:
            if key == "selection" and default_selection and pin_implicit_selection:
                pins.append(pin(path))
            else:
                raise ValueError(f"pin the effective unified --{key} input: {path}")
        effective.extend(["--" + key, str(path)])
    return effective


def verified_pin(pins, actual, enroll=False):
    for known in pins:
        if Path(known["path"]) == Path(actual["path"]):
            if known["sha256"] != actual["sha256"]:
                raise ValueError("fixed input drift: " + actual["path"])
            return
    if not enroll:
        raise ValueError("missing effective formal pin: " + actual["path"])
    pins.append(actual)


def named_request(value, source, where):
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be a request object")
    if "source" in value and value["source"] != source:
        raise ValueError(f"{where} source must be {source}")


def source_binding(args, pins, source, enroll, request_binding):
    """Reproduce only the source and profile choices of private unified run/batch."""
    formal = load_module(UNIFIED, "async_formal_source")
    selection, fixed = formal.fixed_json_input(Path(args[args.index("--selection") + 1]))
    verified_pin(pins, fixed)
    declared = selection.get("sources") if isinstance(selection, dict) else None
    if not isinstance(declared, list) or source not in declared:
        raise ValueError(f"selection must declare source {source}")
    if "--sources" in args:
        start = args.index("--sources") + 1
        end = next((i for i in range(start, len(args)) if args[i].startswith("--")), len(args))
        effective = args[start:end]
    elif "--profile" in args:
        effective = [source]
    elif args[0] == "run":
        effective = ["ot"]
    else:
        effective = declared
    if effective != [source]:
        raise ValueError(f"async request for {source} must resolve to just that source, got {effective!r}")

    if "--profile" in args:
        profile_path = Path(args[args.index("--profile") + 1])
    else:
        registry, fixed = formal.fixed_json_input(formal.REGISTRY)
        verified_pin(pins, fixed, enroll)
        profiles = {row["id"]: row["profile"] for row in registry}
        overrides = selection.get("profiles", {})
        if not isinstance(overrides, dict) or source not in profiles:
            raise ValueError(f"selection lacks a valid profile for {source}")
        profile_path = formal.U / formal.migrated_path(overrides.get(source, profiles[source]))
    profile = formal.resolve_profile(profile_path)
    verified_pin(pins, profile["profilePin"], enroll)
    if profile["source"] != source:
        raise ValueError(f"profile source {profile['source']} does not match {source}")
    actual_request = profile.get("request", {})
    if args[0] == "batch":
        overrides = selection.get("requests", {})
        if not isinstance(overrides, dict):
            raise ValueError("selection.requests must be an object")
        actual_request = overrides.get(source, actual_request)
    named_request(actual_request, source, "effective profile or selection request")
    if "--request" in args:
        external, fixed = formal.fixed_json_input(Path(args[args.index("--request") + 1]))
        verified_pin(pins, fixed)
        named_request(external, source, "standalone request")
        declared_binding = {"source": source, **fixed}
        same_request = json.dumps(external, sort_keys=True) == json.dumps(actual_request, sort_keys=True)
        if request_binding is not None and request_binding != declared_binding:
            raise ValueError("request_binding must match the effective source, path and SHA-256")
        if "source" not in external and not same_request and request_binding is None:
            raise ValueError("standalone request needs matching source or fixed request_binding")
    elif request_binding is not None:
        raise ValueError("request_binding requires a standalone --request")
    version = profile.get("version")
    if not isinstance(version, str) or not version:
        raise ValueError("effective profile requires a version")
    return {"path": profile["profilePath"], "version": version}


def identity_fields(item):
    source, business, version = (item.get(name) for name in ("source", "id", "version"))
    if source not in SOURCES or not all(isinstance(x, str) and TOKEN.fullmatch(x) for x in (business, version)):
        raise ValueError("source / business id / version required")
    return source, business, version


def normalize(item, *, pin_implicit_selection=True):
    source, business, version = identity_fields(item)
    kind = item.get("kind")
    job = {"source": source, "id": business, "version": version, "kind": kind}
    pins = item.get("pins")
    if not isinstance(pins, list) or not pins:
        raise ValueError("explicit fixed input pins required")
    checked_pins = []
    for entry in pins:
        path = Path(entry["path"])
        sha = entry["sha256"]
        if not path.is_absolute() or not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise ValueError("each pin requires an absolute path and SHA-256")
        checked_pins.append({"path": str(path.resolve()), "sha256": sha.lower()})
    job["pins"] = checked_pins
    if kind == "unified":
        args = unified_arguments(argv(item["argv"]), checked_pins,
                                 pin_implicit_selection=pin_implicit_selection)
        seconds = float(item.get("wait_seconds", 900))
        if not 0 < seconds <= 3600:
            raise ValueError("wait_seconds must be >0 and <=3600")
        request_binding = item.get("request_binding")
        formal_profile = source_binding(args, checked_pins, source, pin_implicit_selection, request_binding)
        job.update(argv=args, wait_seconds=seconds, unified_binding="fixed-source-v3",
                   formal_profile=formal_profile)
        if request_binding is not None:
            job["request_binding"] = request_binding
    else:
        if kind == "ready-check":
            state_dir = Path(item["state_dir"]).resolve()
            queue_path = state_dir / "queue.json"
            if not any(Path(fixed["path"]) == queue_path for fixed in checked_pins):
                raise ValueError("pin the ready queue snapshot")
            job.update(state_dir=str(state_dir), queue_id=item["queue_id"])
        elif kind == "light":
            command = argv(item["argv"])
            if any(Path(value).name.casefold() == "unified.py" and next_value in ("run", "batch", "open")
                   for value, next_value in zip(command, command[1:])):
                raise ValueError("formal unified game commands require kind=unified")
            job.update(argv=command, cwd=str(Path(item.get("cwd", ROOT)).resolve()))
        else:
            raise ValueError("use light, ready-check or unified")
        seconds = float(item.get("timeout_seconds", 60))
        if not 0 < seconds <= 3600:
            raise ValueError("timeout_seconds must be >0 and <=3600")
        job["timeout_seconds"] = seconds
    return job


def request_key(job):
    name = "\0".join(job[field] for field in ("source", "id", "version"))
    return job["source"] + "-" + hashlib.sha256(name.encode("utf-8")).hexdigest()[:24]


def lock_name(spool, kind):
    name = os.path.normcase(str(spool))
    key = hashlib.sha256(name.encode("utf-8")).hexdigest()[:24]
    return rf"Local\Apeiria-AsyncReady-{key}-{kind}"


def lock(spool, kind, seconds=5):
    return admission.named_mutex(lock_name(spool, kind), time.monotonic() + seconds)


def records(spool):
    return spool / "_records"


def ticket(spool, key):
    return spool / "_pending" / key


def assert_spool_format(spool, create=False):
    if spool in LEGACY_SPOOLS or next(spool.glob("*/request.json"), None) is not None:
        raise ValueError("legacy queue is for reconciliation; use its original status command")
    marker = spool / "_format.json"
    prior = maybe_read(marker)
    if prior is None and create:
        folders = ("_records", "_pending", "_runs")
        if any(path.name not in folders or not path.is_dir() or any(path.iterdir())
               for path in spool.iterdir()):
            raise ValueError("unmarked queue directory is not empty")
        for child in folders:
            (spool / child).mkdir(exist_ok=True)
        publish(marker, {"format": SPOOL_FORMAT})
    elif prior != {"format": SPOOL_FORMAT}:
        raise ValueError("this queue does not belong to the current worker version")


def requests(spool):
    return sorted(records(spool).glob("*/request.json"), key=lambda path: (path.stat().st_mtime_ns, path.parent.name))


def held(directory):
    return (directory / "hold.json").exists() and not (directory / "release.json").exists()


def pending(spool):
    available = []
    for item in (spool / "_pending").iterdir():
        if not KEY.fullmatch(item.name):
            continue
        path = records(spool) / item.name / "request.json"
        claim = path.parent / "claim.json"
        if not path.is_file() or held(path.parent) or claim.exists():
            continue
        try:
            timestamp = item.stat().st_mtime_ns
        except FileNotFoundError:
            # The worker publishes the claim before unlinking this ticket.
            if claim.is_file():
                continue
            raise
        available.append((timestamp, path))
    return [path for _, path in sorted(available)]


def mark_pending(spool, key):
    ticket(spool, key).touch(exist_ok=True)


def clean_pending(spool):
    """Caller holds intake. Uncommitted or already-claimed tickets are inert."""
    keep = {path.parent.name for path in pending(spool)}
    for item in (spool / "_pending").iterdir():
        if KEY.fullmatch(item.name) and item.name not in keep:
            item.unlink(missing_ok=True)


def status_identity(job, key):
    return {"key": key, **{field: job.get(field) for field in ("source", "id", "version")}}


def legacy_conflict(job, key):
    for old in LEGACY_SPOOLS:
        directory = old / key
        if any((directory / name).exists() for name in ("request.json", "claim.json", "terminal.json")):
            final = maybe_read(directory / "terminal.json")
            return {"legacy_directory": str(directory), "legacy_status": (final or {}).get("status", "needs_reconciliation")}
        for previous in old.glob("*/request.json"):
            existing = read(previous)
            if (existing.get("source"), existing.get("id")) != (job["source"], job["id"]):
                continue
            final = maybe_read(previous.parent / "terminal.json")
            if final is None or final.get("status") not in KNOWN_FINAL:
                return {"legacy_directory": str(previous.parent), "legacy_status": (final or {}).get("status", "needs_reconciliation")}
    return None


def worker_kick(spool, max_light):
    with lock(spool, "worker", 0.05) as free:
        if not free:
            return
    with (spool / "worker.log").open("ab") as log:
        subprocess.Popen([sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
                          "--spool", str(spool), "drain", "--max-light", str(max_light)],
                         cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         creationflags=FLAGS, close_fds=True)


def same_request(previous, job):
    if previous == job:
        return True
    if previous.get("kind") == "unified" and job["kind"] == "unified":
        try:
            return normalize(previous, pin_implicit_selection=False) == job
        except (OSError, ValueError):
            return False
    return False


def submit(spool, document, max_light, launch):
    if document.get("schema") != "apeiria-async-ready/1" or not isinstance(document.get("jobs"), list) or not document["jobs"]:
        raise ValueError("use an apeiria-async-ready/1 document with nonempty jobs")
    spool.mkdir(parents=True, exist_ok=True)
    result = []
    with lock(spool, "intake") as admitted:
        if not admitted:
            raise RuntimeError("intake lock timed out")
        assert_spool_format(spool, create=True)
        for item in document["jobs"]:
            try:
                identity_fields(item)
                key = request_key(item)
                prior = legacy_conflict(item, key)
                if prior:
                    result.append({**status_identity(item, key), "decision": "legacy_reconciliation", **prior})
                    continue
                job = normalize(item)
                directory = records(spool) / key
                directory.mkdir(exist_ok=True)
                path = directory / "request.json"
                previous = maybe_read(path)
                if previous is None:
                    if (directory / "claim.json").exists() or (directory / "terminal.json").exists():
                        result.append({**status_identity(job, key), "decision": "identity_conflict",
                                       "reason": "previous execution evidence without request"})
                        continue
                    hold = directory / "hold.json"
                    if not launch:
                        publish(hold, {"held_unix": time.time()})
                    elif hold.exists():
                        archived = directory / ("orphan-hold-" + uuid.uuid4().hex + ".json")
                        os.replace(hold, archived)
                    if launch:
                        mark_pending(spool, key)
                    publish(path, job)
                    decision = "queued" if launch else "held"
                elif not same_request(previous, job):
                    decision = "identity_conflict"
                elif launch and held(directory):
                    mark_pending(spool, key)
                    publish(directory / "release.json", {"released_unix": time.time()})
                    decision = "released"
                else:
                    decision = "duplicate"
                result.append({"key": key, "source": job["source"], "id": job["id"],
                               "version": job["version"], "decision": decision})
            except (AttributeError, TypeError, KeyError, IndexError, ValueError, OSError) as error:
                named = item if isinstance(item, dict) else {}
                identity = status_identity(named, None)
                if identity["source"] in SOURCES and all(
                        isinstance(identity[k], str) and TOKEN.fullmatch(identity[k]) for k in ("id", "version")):
                    identity["key"] = request_key(named)
                result.append({**identity, "decision": "invalid_request", "reason": str(error)})
        if launch and pending(spool):
            try:
                worker_kick(spool, max_light)
            except OSError as error:
                result.append({"decision": "worker_start_error", "reason": str(error)})
    return result


def identity(pid):
    try:
        proc = psutil.Process(pid)
        return {"pid": pid, "created_unix": proc.create_time()}
    except psutil.Error:
        return None


def alive(facts):
    return facts is not None and identity(facts["pid"]) == facts


def input_errors(job):
    errors = []
    for entry in job["pins"]:
        path = Path(entry["path"])
        try:
            if digest(path) != entry["sha256"]:
                errors.append("pin mismatch: " + str(path))
        except OSError:
            errors.append("missing or unreadable input: " + str(path))
    return errors


def terminal(directory, status, **fields):
    publish(directory / "terminal.json", {"status": status, "ended_unix": time.time(), **fields})


def read_unified(log):
    """Read only the native JSON announcements that identify fresh output."""
    events = {}
    if log.is_file():
        with log.open(encoding="utf-8", errors="replace") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                if all(isinstance(row.get(key), str) for key in ("jobs", "sha256", "runtime_base")):
                    events["jobs"] = Path(row["jobs"])
                    events["jobs_sha256"] = row["sha256"]
                    events["root"] = events["jobs"].parent
                    events["runtime_base"] = Path(row["runtime_base"])
                if row.get("state") in ("queued", "started", "not_started"):
                    events["last_admission"] = row
                if row.get("status") == "refused":
                    events["refusal"] = row.get("reason")
    return events


def unknown_result(reason, **fields):
    return "interrupted_unknown", {"execution_started": None, "reason": reason, **fields}


def read_native_receipt(path):
    try:
        result = read(path)
    except FileNotFoundError:
        return None
    if not isinstance(result, dict):
        raise ValueError("native receipt must be a JSON object")
    return result


def clean_exit(result, code_key):
    if not isinstance(result, dict):
        return False
    code = result.get(code_key)
    return result.get("timed_out") is False and type(code) is int and code == 0


def result_for(job, rows, native_id):
    valid = {"passed", "experimental", "blocked", "failed", "not_started"}
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return unknown_result("expected one native result")
    row = rows[0]
    if row.get("source") != job["source"] or row.get("id") != native_id:
        return unknown_result("native result identity does not match request")
    state = row.get("status")
    started = row.get("execution_started")
    if state not in valid or not isinstance(started, bool):
        return unknown_result("native result has no recognized terminal execution state")
    if (state in ("passed", "experimental", "failed") and not started) or (state == "not_started" and started):
        return unknown_result("native result has inconsistent start state")
    if state in ("passed", "experimental") and not (
            clean_exit(row, "actual_returncode") and clean_exit(row.get("run"), "returncode")):
        return unknown_result("native success conflicts with timeout or exit evidence")
    reason = row.get("reason")
    if state == "failed":
        status = "execution_timeout" if row.get("timed_out") else "failed"
    elif state == "blocked":
        status = "completed_with_blocks" if started else "blocked_input"
    elif state == "not_started":
        status = "wait_timeout" if reason in ("admission_timeout", "existing_heavy_slot_timeout") else "not_started"
    else:
        status = "completed"
    fields = ("id", "source", "status", "reason", "execution_started", "actual_returncode", "timed_out", "accepted")
    return status, {"execution_started": started, "results": [{key: row.get(key) for key in fields}]}


def native_unified_outcome(job, events, receipt, data):
    try:
        if data.get("status") != "completed":
            raise ValueError("native batch has no recognized terminal state")
        jobs_path = events["jobs"]
        raw = jobs_path.read_bytes()
        expected = events["jobs_sha256"]
        native_manifest = data["jobs_manifest"]
        if (hashlib.sha256(raw).hexdigest() != expected or native_manifest["sha256"] != expected
                or native_manifest.get("unchanged_after_run") is not True):
            raise ValueError("native jobs digest does not match unchanged receipt")
        units = json.loads(raw.decode("utf-8-sig"))["jobs"]
        if len(units) != 1 or units[0]["source"] != job["source"]:
            raise ValueError("native jobs declare a different source")
        unit = units[0]
        if Path(unit["entry"]["profile"]) != Path(job["formal_profile"]["path"]):
            raise ValueError("native jobs selected a different profile")
        native_id = unit["id"]
        rows = data.get("results")
        state, fields = result_for(job, rows, native_id)
        source_path = receipt.parent / native_id / "source-receipt.json"
        source = read_native_receipt(source_path)
        if source is not None:
            if source.get("source") != job["source"] or source.get("runId") != native_id:
                raise ValueError("source receipt identity mismatch")
            if fields["execution_started"] is True and (
                    source.get("profileVersion") != job["formal_profile"]["version"]
                    or source.get("status") not in ("observed", "blocked", "failed", "not_started",
                                                     "not_started_capacity", "resource_denied")):
                raise ValueError("source receipt version or state mismatch")
            if state == "completed" and (
                    source.get("status") != "observed" or not clean_exit(source.get("launch"), "returncode")):
                raise ValueError("completed native row conflicts with source launch evidence")
        elif fields["execution_started"] is True:
            raise ValueError("started unified job has no source receipt")
        return state, {"native_receipt": str(receipt), **fields}
    except (AttributeError, OSError, TypeError, KeyError, ValueError) as error:
        return unknown_result(str(error), native_receipt=str(receipt))


def unified_outcome(job, log):
    events = read_unified(log)
    if "root" in events:
        receipt = events["root"] / "pipeline/batch-receipt.json"
        try:
            data = read_native_receipt(receipt)
        except (OSError, ValueError) as error:
            return unknown_result(f"native batch receipt unreadable: {error}", native_receipt=str(receipt))
        if data is not None:
            return native_unified_outcome(job, events, receipt, data)
    last = events.get("last_admission", {})
    if last.get("state") == "not_started":
        status = "wait_timeout" if last.get("reason", "").endswith("timeout") else "not_started"
        return status, {"execution_started": False, "reason": last.get("reason"), "phase": last.get("phase")}
    if events.get("refusal") and "root" not in events:
        return "blocked_input", {"execution_started": False, "reason": events["refusal"]}
    return None


def pin_files(stack, pins):
    """Keep the actual formal inputs readable and deny writes/replacement."""
    kernel = admission.windows()
    for entry in pins:
        path = entry["path"]
        handle = kernel.CreateFileW(path, 0x80000000, 1, None, 3, 0x80, None)
        if not handle or handle == ctypes.c_void_p(-1).value:
            error = ctypes.WinError(ctypes.get_last_error())
            raise OSError(f"could not protect fixed input {path}: {error}")
        stack.callback(kernel.CloseHandle, handle)
    errors = input_errors({"pins": pins})
    if errors:
        raise ValueError("; ".join(errors))


def refuse_input(error):
    emit({"status": "refused", "reason": str(error)})
    return 2


def bound_unified(mode, path, expected_sha):
    try:
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha:
            raise ValueError("fixed asynchronous request changed after claim")
        stored = json.loads(raw.decode("utf-8-sig"))
        job = normalize(stored, pin_implicit_selection=False)
        if job["kind"] != "unified":
            raise ValueError("expected a fixed unified request")
        if stored.get("unified_binding") == "fixed-source-v3" and job != stored:
            raise ValueError("effective unified arguments or pinned paths changed after submission")
    except (OSError, ValueError) as error:
        return refuse_input(error)
    if mode == "_queue-unified":
        if os.environ.get(admission.DEADLINE_ENV) is not None:
            return admission.not_started("nested_admission", code=125, phase="admission")
        command = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
                   "_pinned-unified", str(path), expected_sha]
        return admission.queue_command(command, time.monotonic() + job["wait_seconds"],
                                       guarded_unified=True)
    try:
        deadline = float(os.environ.get(admission.DEADLINE_ENV, "nan"))
    except ValueError:
        deadline = math.nan
    if not math.isfinite(deadline):
        return admission.not_started("missing_admission", code=125, phase="unified_child")
    with ExitStack() as leases:
        try:
            pin_files(leases, job["pins"])
        except (OSError, ValueError) as error:
            return refuse_input(error)
        # Keep the handles in the actual consumer even if either parent exits.
        return admission.run_unified(job["argv"], deadline)


def run_unified(directory, job):
    log_path = directory / "unified.log"
    command = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()),
               "_queue-unified", str(directory / "request.json"), job["request_sha256"]]
    with log_path.open("wb") as log:
        try:
            child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                     stdout=log, stderr=log, creationflags=FLAGS)
        except OSError as error:
            terminal(directory, "not_started", execution_started=False, reason=str(error))
            return
        try:
            publish(directory / "launcher.json", identity(child.pid))
        finally:
            code = child.wait()
    outcome = unified_outcome(job, log_path)
    state, fields = outcome or ("interrupted_unknown", {"execution_started": None})
    terminal(directory, state, launcher_returncode=code, log=str(log_path), **fields)


def light_spec(job, key):
    if job["kind"] == "ready-check":
        reader = load_module(READY, "async_ready_reader")
        row = reader.source_from_queue(Path(job["state_dir"]), str(job["queue_id"]), True)
        command, cwd = row["command"], row.get("cwd") or str(ROOT)
    else:
        command, cwd = job["argv"], job["cwd"]
    return {"id": key, "source": job["source"], "task": job["id"], "version": job["version"],
            "kind": "light", "mode": "stable", "timeout_seconds": job["timeout_seconds"],
            "entry": {"type": "argv", "command": command, "cwd": cwd},
            "pins": job["pins"], "acceptance": {"type": "exit_code"}}


def light_core(spool):
    unified = load_module(UNIFIED, "async_unified_core")
    core = unified.pipeline()
    native_run_argv = core.run_argv

    def run_argv(job, job_dir):
        publish(records(spool) / job["id"] / "running.json", {"phase": "native_command_entered"})
        return native_run_argv(job, job_dir)

    core.run_argv = run_argv
    return core


def run_light(core, directory, job, run_root):
    try:
        specification = light_spec(job, directory.name)
    except Exception as error:
        terminal(directory, "blocked_input", execution_started=False, reason=str(error))
        return
    run_root.mkdir()
    receipt = run_root / directory.name / "job-result.json"
    # Keep the same validated vendor execution, timeouts, and result writer.
    row = core.run_job(specification, receipt.parent, run_root, False, time.time())
    state, fields = result_for(job, [row], directory.name)
    terminal(directory, state, native_receipt=str(receipt), **fields)


def claim(path, spool, worker, lane):
    raw = path.read_bytes()
    job = json.loads(raw.decode("utf-8-sig"))
    directory = path.parent
    root = spool / "_runs" / ("light-" + directory.name) if lane == "light" else None
    job["request_sha256"] = hashlib.sha256(raw).hexdigest()
    publish(directory / "claim.json", {"worker": worker, "claim_unix": time.time(),
                                      "native_root": str(root) if root else None,
                                      "request_sha256": job["request_sha256"]})
    ticket(spool, directory.name).unlink(missing_ok=True)
    errors = input_errors(job)
    if errors:
        terminal(directory, "blocked_input", execution_started=False, reasons=errors)
        return None
    return directory, job, root


def drain(spool, max_light):
    if not spool.exists():
        return
    worker = identity(os.getpid())
    with ExitStack() as lease:
        if not lease.enter_context(lock(spool, "worker", 0.2)):
            return
        assert_spool_format(spool)
        with ThreadPoolExecutor(max_workers=max_light + 1) as pool:
            active = {}
            core = None
            wake = threading.Event()
            limits = {"light": max_light, "unified": 1}
            while True:
                wake.clear()
                for future, (_lane, directory) in list(active.items()):
                    if not future.done():
                        continue
                    error = future.exception()
                    if error and not (directory / "terminal.json").exists():
                        terminal(directory, "interrupted_unknown", execution_started=None,
                                 reason=f"{type(error).__name__}: {error}")
                    del active[future]
                available = {lane: limit - sum(current == lane for current, _ in active.values())
                             for lane, limit in limits.items()}
                if any(available.values()):
                    for path in pending(spool):
                        lane = "unified" if read(path)["kind"] == "unified" else "light"
                        if available[lane] <= 0:
                            continue
                        work = claim(path, spool, worker, lane)
                        if work is None:
                            continue
                        directory, job, run_root = work
                        if lane == "light":
                            if core is None:
                                core = light_core(spool)
                            future = pool.submit(run_light, core, directory, job, run_root)
                        else:
                            future = pool.submit(run_unified, directory, job)
                        available[lane] -= 1
                        active[future] = lane, directory
                        future.add_done_callback(lambda _: wake.set())
                        if not any(available.values()):
                            break
                if not active:
                    with lock(spool, "intake") as admitted:
                        if admitted and not pending(spool):
                            clean_pending(spool)
                            lease.close()
                            return
                wake.wait(0.15)


def visible_state(path):
    directory = path.parent
    job = read(path)
    result = {"key": directory.name, **{field: job[field] for field in ("id", "source", "version", "kind")}}
    terminal_result = maybe_read(directory / "terminal.json")
    if terminal_result:
        return {**result, **terminal_result}
    claim = maybe_read(directory / "claim.json")
    if not claim:
        return dict(result, status="held" if held(directory) else "queued")
    if claim["native_root"]:
        receipt = Path(claim["native_root"]) / directory.name / "job-result.json"
        try:
            native = read_native_receipt(receipt)
        except (OSError, ValueError) as error:
            state, fields = unknown_result(f"native job receipt unreadable: {error}")
            return dict(result, status=state, native_receipt=str(receipt), **fields)
        if native is not None:
            state, fields = result_for(job, [native], directory.name)
            return dict(result, status=state, native_receipt=str(receipt), **fields)
        if alive(claim["worker"]):
            phase = "native_command_entered" if (directory / "running.json").exists() else "native_light_queue"
            return dict(result, status="running" if phase == "native_command_entered" else "queued", phase=phase)
    else:
        log = directory / "unified.log"
        outcome = unified_outcome(job, log)
        if outcome:
            state, fields = outcome
            return dict(result, status=state, **fields)
        if alive(claim["worker"]) or alive(maybe_read(directory / "launcher.json")):
            events = read_unified(log)
            runtime = events.get("runtime_base")
            running = runtime is not None and runtime.is_dir() and any(runtime.iterdir())
            return dict(result, status="running" if running else "queued",
                        phase="native_runtime" if running else "waiting_for_native_guard", log=str(log))
    return dict(result, status="interrupted_unknown", execution_started=None, reason="claim_without_terminal_or_live_worker")


def find_status(spool, key):
    fresh = records(spool) / key / "request.json"
    if fresh.is_file():
        return [visible_state(fresh)]
    history = []
    for old in LEGACY_SPOOLS:
        path = old / key / "request.json"
        if path.is_file():
            history.append({**status_identity(read(path), key), "status": "legacy_reconciliation",
                            "legacy_directory": str(path.parent),
                            "legacy_terminal": maybe_read(path.parent / "terminal.json")})
    return history


def main():
    if len(sys.argv) == 4 and sys.argv[1] in ("_queue-unified", "_pinned-unified"):
        return bound_unified(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spool", type=Path, default=PRODUCTION_SPOOL)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("submit")
    add.add_argument("request", type=Path)
    add.add_argument("--max-light", type=int, choices=range(1, 5), default=2)
    add.add_argument("--hold", action="store_true", help="register work without starting a worker")
    run = commands.add_parser("drain")
    run.add_argument("--max-light", type=int, choices=range(1, 5), default=2)
    status = commands.add_parser("status")
    status.add_argument("--key")
    status.add_argument("--source", choices=SOURCES)
    status.add_argument("--id")
    status.add_argument("--version")
    args = parser.parse_args()
    spool = args.spool.resolve()
    try:
        if args.command == "submit":
            rows = submit(spool, read(args.request), args.max_light, not args.hold)
            emit(rows)
            errors = {"identity_conflict", "invalid_request", "worker_start_error", "legacy_reconciliation"}
            return 2 if any(row["decision"] in errors for row in rows) else 0
        if args.command == "drain":
            drain(spool, args.max_light)
            return 0
        if spool.exists():
            assert_spool_format(spool)
        key = args.key
        identity_values = (args.source, args.id, args.version)
        if any(identity_values):
            if key or not all(identity_values) or not TOKEN.fullmatch(args.id) or not TOKEN.fullmatch(args.version):
                parser.error("use --key or all of --source, --id and --version")
            key = request_key(dict(zip(("source", "id", "version"), identity_values)))
        if key and not KEY.fullmatch(key):
            parser.error("invalid queue key")
        emit(find_status(spool, key) if key else [visible_state(path) for path in requests(spool)])
        return 0
    except (OSError, ValueError) as error:
        emit({"status": "refused", "reason": str(error)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
