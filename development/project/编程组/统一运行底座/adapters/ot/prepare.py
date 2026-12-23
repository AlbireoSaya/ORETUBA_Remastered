"""Explicit OT demand-service lifecycle around the existing one-token tool."""
from pathlib import Path
import json
import hashlib
import subprocess
import sys
import time
import psutil

HERE = Path(__file__).resolve().parent
G = HERE.parents[2]
ROOT = G.parents[2]
TOOLS = G / "工具"
SERVICE = TOOLS / "ot_source_audio_service.py"
CACHE = Path(r"D:\E盘暂存\codex借用\临时\unified-foundation-20261114\executor2803\cache\voice")
READ = Path(r"D:\E盘暂存\codex借用\临时\ready-story-families-production-20261101-62\cache\voice")

class DemandLifecycle:
    def __init__(self, cache, started):
        self.cache = Path(cache).resolve()
        self.started = started
        self.processes = {}
        self.forced = []

    def poll(self):
        # Existing one-shot pythonw processes retain their service-side pid
        # records, locks and receipts. Capture an exact process identity before
        # waiting/terminating; never treat a bare reusable PID as ownership.
        for proc in psutil.process_iter(["pid", "create_time", "cmdline"]):
            try:
                info = proc.info
                argv = info["cmdline"] or []
                if info["create_time"] < self.started - 1 or len(argv) < 4:
                    continue
                if not any(Path(x).resolve() == SERVICE.resolve() for x in argv[1:2]):
                    continue
                index = argv.index("--cache-root")
                if Path(argv[index + 1]).resolve() != self.cache:
                    continue
                identity = (proc.pid, info["create_time"])
                self.processes[identity] = proc
            except (psutil.Error, ValueError, OSError, IndexError):
                continue

    def finish_after_source(self, grace_seconds=8):
        self.poll()
        deadline = time.monotonic() + grace_seconds
        for identity, proc in list(self.processes.items()):
            try:
                if proc.create_time() != identity[1]:
                    continue
                proc.wait(timeout=max(0.01, deadline-time.monotonic()))
            except psutil.TimeoutExpired:
                # This exact request-scoped process exceeded the normal
                # one-shot lifecycle; report failure after bounded cleanup.
                proc.terminate()
                proc.wait(timeout=3)
                self.forced.append(list(identity))
            except psutil.NoSuchProcess:
                pass
        self.poll()
        live = []
        for identity, proc in self.processes.items():
            try:
                if proc.create_time() == identity[1] and proc.is_running():
                    live.append(list(identity))
            except psutil.NoSuchProcess:
                pass
        if live or self.forced:
            raise RuntimeError("OT_DEMAND_LIFECYCLE_FAILED:" + json.dumps(dict(live=live, forced=self.forced)))

def eyecatch_image_root(storage, assets):
    root = storage / "sol-3111-ot-eyecatch/eye-image-r04"
    pins = (root / "pins.json").read_bytes()
    expected = "354de8f41a117397edcecceb0807db41ba1ed804acf1889bfd150a3f566c5b07"
    if hashlib.sha256(pins).hexdigest() != expected:
        raise ValueError("OT EyeCatch image manifest changed")
    manifest = json.loads(pins)
    files = {root / "catalog.tjs": manifest["catalog_sha256"]}
    for row in manifest["rows"].values():
        files[root / row["file"]] = row["binary"]
        files[assets / row["image"]] = row["png"]
    for file, expected in files.items():
        if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError("OT EyeCatch image input changed: " + str(file))
    return root


def named_image_roots(request):
    # The OT adapter and local development media are on the same workspace volume.
    storage = Path(HERE.anchor) / "E盘暂存/codex借用/临时/unified-semantics-20261114"
    pack = storage / "astra-3107-ot-image"
    roots = {
        "ot.named-data": pack / "pack",
        "ot.named-reviewed": storage / "astra-3017-ot-image/r02/data",
        "ot.named-assets": G.parent / "资源组/krkr素材库/ot",
    }
    if request.get("mode") in ("first-scene-seam", "interactive", "voice-demand-probe", "input-probe") and "imageSemantics" not in request:
        # The fixed pack reuses the three large reviewed payloads without copying them.
        pins = (pack / "pack-pins.json").read_bytes()
        if hashlib.sha256(pins).hexdigest() != "6c81447b607ec3cc51cc7d688d33f66cb14c845547f934a1aa71c9dbda0a3043":
            raise ValueError("OT named image manifest changed")
        manifest = json.loads(pins)
        files = {roots["ot.named-data"] / "catalog.tjs": manifest["catalog_sha256"]}
        for row in manifest["rows"].values():
            base = roots["ot.named-reviewed" if row["shared"] else "ot.named-data"]
            files[base / row["file"]] = row["binary"]
            files[roots["ot.named-assets"] / row["image"]] = row["png"]
        for file, expected in files.items():
            if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
                raise ValueError("OT named image input changed: " + str(file))
    if request.get("mode", "interactive") in ("first-scene-seam", "interactive"):
        roots["ot.eyecatch-data"] = eyecatch_image_root(storage, roots["ot.named-assets"])
        stage = storage / "sol-3115-ot-stage-init"
        fixed = (stage / "manifest-packed-r01.json").read_bytes()
        if hashlib.sha256(fixed).hexdigest() != "ed6fb060ebde6d699467678ea2ea23b5048487cc12f876d3e0973884bd1c05b4":
            raise ValueError("OT packed primary manifest changed")
        pins = {row["file"]: row["sha256"] for row in json.loads(fixed)["files"]}
        for name in ("ot_draw_semantics_2913_r01.tjs", "ot_draw_semantics_2913_primary_r02.tjs"):
            path = stage / "packed-r01" / name
            if hashlib.sha256(path.read_bytes()).hexdigest() != pins["packed-r01/" + name]:
                raise ValueError("OT packed primary input changed: " + name)
        roots["ot.packed-primary"] = stage / "packed-r01"
        roots["ot.eyecatch-manager"] = G / "原作忠实层/OT"
    return {name: str(path) for name, path in roots.items()}

def eyecatch_renderer_host_mask(runtime):
    storage = Path(HERE.anchor) / "E盘暂存/codex借用/临时/unified-semantics-20261114"
    stage = storage / "sol-3115-ot-stage-init"
    manifest_raw = (stage / "manifest-stage-r01.json").read_bytes()
    if hashlib.sha256(manifest_raw).hexdigest() != "6da7e0af99e78930b9af0490795f3995fac5ad084b6a6afa3da943191cbb7697":
        raise ValueError("OT EyeCatch stage CPU manifest changed")
    manifest = json.loads(manifest_raw)
    files = {row["file"]: row for row in manifest["files"]}
    checks = ("host-cpu-input.json", "source-cpu-result.json", "read_cpu.ps1")
    for filename in checks:
        record = files[filename]
        if hashlib.sha256((stage / filename).read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("OT EyeCatch stage CPU dependency changed: " + filename)
    current = runtime / "ot-eyecatch-cpu.json"
    subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(stage / "read_cpu.ps1"),
                    "-OutFile", str(current)], check=True, timeout=8,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    def stable_rows(data):
        rows = data["rows"]
        for row in rows:
            if row["leaf"] == 1:
                # Leaf 1 EBX[31:24] is per-logical-CPU APIC ID.
                row["registers"][1] &= 0xFFFFFF
        return rows
    reference = json.loads((stage / "host-cpu-input.json").read_bytes())
    if stable_rows(json.loads(current.read_bytes())) != stable_rows(reference):
        raise ValueError("OT EyeCatch requires a source-verified CPU packet for this host")
    probe = json.loads((stage / "source-cpu-result.json").read_bytes())
    return probe["library_mask"]


def prepare(fresh_runtime_dir, request):
    if request.get("mode", "interactive") in ("first-scene-seam", "interactive"):
        request["eyeCatchRendererCpuMask"] = eyecatch_renderer_host_mask(Path(fresh_runtime_dir))
    config = request.get("audioDemand", {})
    if not config.get("enabled", False):
        return {"request": request, "resourceRoots": named_image_roots(request)}
    run = Path(fresh_runtime_dir).resolve()
    receipts = run / "ot-demand-receipts"
    receipts.mkdir()
    CACHE.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-X", "utf8", str(SERVICE), "--preflight",
            "--cache-root", str(CACHE), "--read-root", str(READ),
            "--write-sentinel", "--json"]
    preflight = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", timeout=20,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    (run / "ot-demand-preflight.json").write_text(preflight.stdout, encoding="utf-8")
    if preflight.returncode != 0:
        raise RuntimeError("OT_DEMAND_PREFLIGHT_FAILED:" + preflight.stdout[:400])
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.is_file():
        raise RuntimeError("OT_DEMAND_PYTHONW_MISSING")
    request["audioDemand"] = dict(enabled=True, python=pythonw.as_posix(), service=SERVICE.as_posix(),
                                  cacheRoot=CACHE.as_posix(), readRoot=READ.as_posix(), receiptRoot=receipts.as_posix(),
                                  controlRoot=(CACHE / ".control").as_posix(), waitMs=4000)
    return {"request": request, "resourceRoots": named_image_roots(request), "sidecar": DemandLifecycle(CACHE, time.time())}

def sidecar_result(sidecar):
    return dict(schema="ot-demand-lifecycle/1", cacheRoot=str(sidecar.cache),
                owned=[dict(pid=pid, creation=created) for pid, created in sidecar.processes],
                forced=sidecar.forced, cleanup_ok=not sidecar.forced)
