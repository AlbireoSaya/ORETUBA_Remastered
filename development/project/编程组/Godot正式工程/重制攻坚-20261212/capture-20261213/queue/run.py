"""Local two-recorder / one-encoder chapter queue. No service or agent required."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

import psutil

from deliver import checked, digest, ident, read, require
from supervise import Child, still_alive
from reclaim import reclaim
from media_path import capture_path, planned_path

HERE = Path(__file__).resolve().parent
J, ROOT = HERE.parent, HERE.parents[6]
BASE = ROOT / "临时/翼重制攻坚-20261212/J1"
PROD = BASE / "production"
NAME = "我们没有翅膀 重制版 - 全年龄分章录制"
OUT, SPILL = ROOT / "成品" / NAME, Path("E:/") / NAME
PLAN, WORKER, RENDER = J / "routes/plan.py", J / "take/worker.py", J / "encode/r04/render.py"
G = 1 << 30
LIMIT = 2  # attempts per stage, including the first
PHASE = dict(capture="待录", encode="待编码", publish="待交付", review="待审", accepted="通过",
             failed="返工", seed="前置已录", rejected="审查返工")
ACTIVE = dict(capture="在录", encode="编码中", publish="交付中")


def now():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def save(path, value):
    tmp = path.with_suffix("." + uuid4().hex + ".tmp")
    with tmp.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    for attempt in range(6):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.1)


def free(path):
    try:
        return shutil.disk_usage(path.anchor).free
    except OSError:
        return 0


def encode_reserve(row):
    return row["seconds"] * 1_200_000 + G


def dependencies(job):
    return sorted({job[field] for field in ("predecessor", "prerequisite") if job.get(field)})


def current(stage, row):
    return row["phase"] == stage and not row.get("running") and not row.get("invalidated_by")


class Queue:
    def __init__(self, root=PROD, out=OUT, spill=SPILL, index=None, lanes=2):
        self.root, self.lanes = root, lanes
        self.index = index
        self.active = {}
        self.cleanup = ThreadPoolExecutor(max_workers=1)
        self.releasing = {}
        self.pending_plan = True
        self.dirty = True
        self.hold = {}
        self.reason = None
        self.plan_error = None
        self.ready = set()
        self.last = 0
        self.state_file = root / "state.json"
        self.state = read(self.state_file) if self.state_file.exists() else {
            "version": 1, "batch": uuid4().hex[:12], "jobs": {}, "blocked": {}, "complete": False}
        self.rows = self.state["jobs"]
        for row in self.rows.values():
            if "depends" not in row:
                row["depends"] = dependencies(read(root / "inputs" / (row["sha"] + ".json")))
        self.spill = spill
        self.folders = {key: path / ("批次-" + self.state["batch"]) for key, path in (("X", out), ("E", spill))}
        for name in ("takes", "inputs", "logs", "reviews", "plans"):
            (root / name).mkdir(exist_ok=True)

    def event(self, event, **details):
        record = dict(time=now(), event=event, **details)
        with (self.root / "events.jsonl").open("a", encoding="utf8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.dirty = True

    def snapshot(self, status="运行中"):
        rows = {}
        movies = []
        for key, row in sorted(self.rows.items(), key=lambda item: item[1]["priority"]):
            phase = row["phase"]
            label = ACTIVE[phase] if row.get("running") else PHASE[phase]
            if row.get("seed_blocked"):
                label = "快档异常，等待重试"
            if row.get("invalidated_by"):
                label = "旧前驱已撤销，等待退出"
            rows[key] = dict(state=label, take=row.get("take"), title=row["title"],
                             pid=row.get("running", {}).get("pid"), master=row.get("capture_volume"),
                             delivery=row.get("volume"),
                             error=row.get("error") or row.get("review_error") or row.get("release_error"))
            if row.get("delivery") and not row.get("invalidated_by"):
                for part in row["delivery"]["segments"]:
                    movies.append(dict(part, state=label, job=key, take=row["take"],
                                       path=str(self.folders[row["volume"]] / row["take"] / part["path"])))
        x, e = free(self.root), free(self.spill)
        report = dict(time=now(), status=status, pid=os.getpid(), holds=self.hold,
                      free_gib=dict(X=round(x/G, 2), E=round(e/G, 2),
                                    ram=round(psutil.virtual_memory().available/G, 2)),
                      counts=dict(Counter(row["state"] for row in rows.values())), jobs=rows,
                      planner_complete=self.state["complete"], frontier=self.state.get("frontier"),
                      blocked=self.state["blocked"], unavailable=self.state.get("unavailable", {}),
                      runtime_errors=self.state.get("runtime_errors", {}),
                      retry_sources=self.state.get("retry_sources", {}),
                      automatic_seed_repairs=self.state.get("automatic_seed_repairs", {}))
        save(self.state_file, self.state)
        save(self.root / "status.json", report)
        if self.dirty:
            save(self.root / "delivery-index.json", movies)
            for folder in self.folders.values():
                if folder.exists():
                    try:
                        self.verify_folder(folder)
                        save(folder / "成片索引.json", movies)
                        playlist = ["#EXTM3U"]
                        for part in movies:
                            if part["state"] == "审查返工":
                                continue
                            playlist.extend([f'#EXTINF:{round(part["frames"]/60)},{part["title"].replace(chr(10), " ")}',
                                             part["path"]])
                        temp = folder / (uuid4().hex + ".tmp")
                        temp.write_text("\n".join(playlist) + "\n", encoding="utf8")
                        temp.replace(folder / "分章播放.m3u8")
                    except (OSError, RuntimeError) as exc:
                        self.event("delivery-index-error", error=str(exc))
        self.dirty = False
        self.last = time.monotonic()

    def verify_folder(self, folder):
        require(folder.resolve() == folder, "Delivery path redirected")
        require((folder / "batch.id").read_text() == self.state["batch"], "Foreign destination")

    def ensure_folder(self, folder):
        if not folder.exists():
            require(folder.resolve() == folder, "Delivery path redirected")
            folder.mkdir(parents=True)
            with (folder / "batch.id").open("x") as file:
                file.write(self.state["batch"])
        self.verify_folder(folder)

    def take(self, row):
        if row.get("external"):
            take = Path(row["external"])
            require(take.parent.parent == self.root.parent and take.resolve() == take, "External path mismatch")
            return take
        return self.root / "takes" / ident(row["take"])

    def archive(self, key, cause):
        row = self.rows.pop(key)
        self.state.setdefault("history", []).append(dict(job=key, row=row, cause=cause, time=now()))
        self.event("archived", job=key, take=row.get("take"), cause=cause)
        self.pending_plan = True
        self.ready.discard(key)

    def invalidate(self, roots):
        """Revoke both quick-save edges and non-save prerequisites before the next dispatch."""
        affected = set(roots)
        if not affected:
            return
        while True:
            children = {key for key, row in self.rows.items() if affected.intersection(row["depends"])}
            if children.issubset(affected):
                break
            affected.update(children)
        for key in affected - set(roots):
            row = self.rows[key]
            cause = "invalid predecessor: " + ", ".join(sorted(affected.intersection(row["depends"])))
            if row.get("running") or key in self.releasing:
                if not row.get("invalidated_by"):
                    self.event("retiring", job=key, take=row.get("take"), cause=cause)
                    row["invalidated_by"] = cause
                    self.pending_plan = True
            else:
                self.archive(key, cause)
        self.ready.difference_update(affected)

    def accepted_chain(self, row):
        pending = set(row["depends"])
        seen = set()
        while pending:
            key = pending.pop()
            parent = self.rows.get(key)
            if not parent or parent["phase"] not in ("accepted", "seed") or parent.get("invalidated_by"):
                return False
            seen.add(key)
            pending.update(set(parent["depends"]) - seen)
        return True

    def repair_seeds(self, allow_repair):
        # Only a trusted planner's explicit child -> different parent mapping
        # proves a corrupt checkpoint. A bad child assignment never rewinds its parent.
        errors = self.state["runtime_errors"]
        broken = {}
        for child, parent in self.state["retry_sources"].items():
            require(child in errors and isinstance(parent, str), "Invalid planner recovery map")
            if parent != child:
                broken.setdefault(parent, []).append(child)
        repairs = self.state.setdefault("automatic_seed_repairs", {})
        changed = False
        for key, row in list(self.rows.items()):
            row.pop("seed_blocked", None)
            if key not in self.rows or key not in broken or not row.get("recorded") or row.get("invalidated_by"):
                continue
            if not allow_repair or key in repairs or key in self.releasing:
                row["seed_blocked"] = broken[key]
                continue
            self.invalidate([key])
            previous = row["take"]
            repairs[key] = dict(previous=previous, children=broken[key], requested=now(), pending=True)
            self.event("seed-retake", job=key, previous=previous, children=broken[key])
            if row.get("running"):
                row["invalidated_by"] = "damaged checkpoint"
            else:
                self.archive(key, "damaged checkpoint")
            changed = True
        if changed:
            # Persist the one-shot claim together with the old take before replanning.
            save(self.state_file, self.state)
        return changed

    def refresh(self, allow_repair=True):
        self.invalidate([k for k, r in self.rows.items() if r["phase"] == "rejected"])
        index = self.index
        if not index and PLAN.exists():
            inputs = [str(self.take(r)) for r in self.rows.values()
                      if r.get("recorded") and r["phase"] != "rejected" and not r.get("invalidated_by")]
            save(self.root / "successful.json", inputs)
            result = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", PLAN, "--takes", self.root / "successful.json",
                 "--out", self.root / "plans"], cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
            if result.returncode:
                raise RuntimeError("plan.py: " + result.stdout.decode("utf8", "replace")[-800:])
            index = self.root / "plans/index.json"
        index = index or J / "routes/index.json"
        plan = read(index)
        self.state.update(complete=plan.get("complete", False), blocked=plan.get("blocked", {}),
                          unavailable=plan.get("unavailable", {}), runtime_errors=plan.get("runtime_errors", {}),
                          retry_sources=plan.get("retry_sources", {}),
                          frontier={k: plan[k] for k in ("received", "total", "normal_root_complete") if k in plan})
        if self.repair_seeds(allow_repair and self.index is None and PLAN.exists()):
            return self.refresh(allow_repair=False)
        seen = set()
        for rel in plan["jobs"]:
            path = (index.parent / rel).resolve()
            require(path.is_relative_to(index.parent.resolve()), "Job outside plan")
            job = read(path)
            key = ident(job["id"])
            require(key == job["job_id"] and key not in seen, "Duplicate job")
            require(job.get("scope") == "common" or key == "opening", "Out of scope: " + key)
            seen.add(key)
            if key in self.rows:
                row = self.rows[key]
                if not current("capture", row) or digest(path) == row["sha"]:
                    continue
                attempts = row["attempts"]
                self.register(path, job)
                self.rows[key]["attempts"] = attempts
                continue
            self.register(path, job)
        self.ready = seen
        self.pending_plan = False
        self.plan_error = None
        self.dirty = True

    def register(self, path, job):
        key = ident(job["id"])
        sha = digest(path)
        frozen = self.root / "inputs" / (sha + ".json")
        if not frozen.exists():
            with frozen.open("xb") as file:
                file.write(path.read_bytes())
        require(digest(frozen) == sha and read(frozen) == job, "Plan changed while reading")
        self.rows[key] = dict(phase="capture", priority=job.get("priority", 999), title=job["title"],
                              depends=dependencies(job),
                              sha=sha, cap=job["max_bytes"], wall=job["max_wall_seconds"],
                              seconds=job["max_raster_seconds"], attempts={})
        repair = self.state.get("automatic_seed_repairs", {}).get(key)
        if repair and repair["pending"]:
            self.rows[key]["seed_repair"] = True
        self.event("planned", job=key, sha=sha)

    def adopt(self, name):
        parent = self.root.parent / ident(name)
        require(parent.resolve() == parent and parent.is_dir() and parent != self.root, "Invalid adoption root")
        takes = sorted(parent.glob("*/assignment.json"))
        require(takes, "No chapter assignments")
        for path in takes:
            take = path.parent
            require(path.resolve() == path and take.resolve() == take, "Redirected assignment")
            job = read(path)
            key = ident(job["job_id"])
            require(key == job["id"] == take.name and (key == "opening" or job.get("scope") == "common"),
                    "Only named common route assignments can be adopted")
            if any(h["row"].get("external") == str(take) for h in self.state.get("history", [])):
                self.event("skip-retired-adoption", job=key, path=str(take))
                continue
            if key in self.rows:
                require(self.rows[key].get("external") == str(take), "Already claimed: " + key)
                continue
            receipt = read(take / "receipt.json")
            if receipt["status"] == "retry_or_review":
                self.event("skip-incomplete", job=key, path=str(take))
                continue
            require(receipt["job_id"] == key and receipt["closed"] and receipt["managed"]
                    and not (take / "STOP").exists() and not job.get("defer_handoff")
                    and receipt["package"]["Wingless.pck"] == job["release_pck_sha256"]
                    and receipt["terminal"]["all_ages"] is True and receipt["terminal"]["code"] == 0,
                    "Adoption requires a successful closed all-ages capture")
            master = capture_path(take, receipt)
            require(digest(master) == receipt["capture_sha256"], "Adopted master changed")
            row_volume = receipt.get("capture_volume", "X")
            for leaf, field in (("timeline.jsonl", "timeline_sha256"),
                                ("terminal.json", "terminal_sha256"), ("desktop.json", "desktop_sha256")):
                require((take / leaf).resolve() == take / leaf and digest(take / leaf) == receipt[field],
                        f"Adopted source changed: {leaf}")
            self.register(path, job)
            row = self.rows[key]
            row.update(external=str(take), take=take.name, capture_volume=row_volume, capture_path=str(master))
            self.valid_result(row)
            if (take / "encode.json").exists() and row["phase"] == "encode":
                if read(take / "encode.json").get("ok"):
                    self.valid_result(row)
                else:
                    row["encoding_started"] = True
            self.event("adopted", job=key, take=str(take), next=row["phase"])
        save(self.state_file, self.state)

    def launch(self, key, row):
        stage = row["phase"]
        if stage == "capture":
            require(not row.get("external"), "Cannot overwrite an adopted recording")
            row["take"] = key + "-" + uuid4().hex[:10]
            row["owner"] = self.state["batch"]
        take = self.take(row)
        if stage == "capture":
            job = self.root / "inputs" / (row["sha"] + ".json")
            require(digest(job) == row["sha"] and not take.exists(), "Invalid input or used take")
            volume = row.setdefault("capture_volume", "X")
            master = planned_path(take, volume)
            require(not master.exists() and (volume == "X" or not master.parent.exists()), "Master path in use")
            row["capture_path"] = str(master)
            args = [WORKER, "--job", job, "--out", take]
        elif stage == "encode":
            args = [RENDER, take]
            if row.get("encoding_started"):
                args.append("--retry")
            row["encoding_started"] = True
        else:
            folder = self.folders[row["volume"]]
            self.ensure_folder(folder)
            args = [HERE / "deliver.py", take, folder / take.name]
        require(args[0].is_file(), f"Missing {args[0]}")
        stop = take / "STOP"
        if stop.is_file() and stop.read_text(errors="replace") == self.state["batch"]:
            stop.rename(take / ("STOP-" + uuid4().hex))
        require(not stop.exists(), f"Local STOP active: {take}")
        log = self.root / "logs" / f"{take.name}-{stage}-{uuid4().hex[:6]}.log"
        if stage == "capture" and row.get("seed_repair"):
            # Claim before creating the worker. An unresolved crash needs an explicit retry.
            self.state["automatic_seed_repairs"][key].update(pending=False, replacement=row["take"])
        row["attempts"][stage] = row["attempts"].get(stage, 0) + 1
        row["running"] = dict(start=now(), log=log.name, script_sha256=digest(args[0]))
        save(self.state_file, self.state)
        child = Child(args, log, ROOT, capture=stage == "capture", volume=row.get("capture_volume", "X"))
        self.active[key] = child
        row["running"].update(pid=child.process.pid, born=child.born)
        self.event("start", stage=stage, job=key, take=take.name, **row["running"])
        save(self.state_file, self.state)

    def valid_result(self, row):
        take, stage = self.take(row), row["phase"]
        if stage == "capture":
            receipt = read(take / "receipt.json")
            master = capture_path(take, receipt)
            require(receipt.get("capture_volume", "X") == row.get("capture_volume", "X")
                    and str(master) == row.get("capture_path", str(take / "record.ogv")), "Unexpected master")
            require(receipt["status"] == "recorded_review_pending" and receipt["closed"] and receipt["managed"]
                    and receipt["terminal"]["all_ages"] is True and receipt["terminal"]["code"] == 0
                    and read(take / "terminal.json") == receipt["terminal"]
                    and master.stat().st_size == receipt["capture_bytes"] > 0,
                    "Capture receipt failed")
            actual = read(take / "assignment.json")
            require(actual == read(self.root / "inputs" / (row["sha"] + ".json"))
                    and actual["job_id"] == receipt["job_id"]
                    and actual["release_pck_sha256"] == receipt["package"]["Wingless.pck"], "Input drift")
            desk = read(take / "desktop.json")
            launch = desk["launch"]
            require(desk["managed"] and launch["cleanup_ok"] and launch["desktop_closed"]
                    and launch["returncode"] == 0 and (take / "terminal.json").is_file(),
                    "Desktop not closed cleanly")
            row.update(desktop=launch["desktop_name"], engine_pid=launch["pid"], recorded=True,
                       receipt_sha256=digest(take / "receipt.json"))
            self.pending_plan = True
            row["phase"] = "encode" if actual["delivers"] else "seed"
        elif stage == "encode":
            segments = checked(take)
            row.update(size=sum(s["bytes"] for s in segments), phase="publish",
                       encode_sha256=digest(take / "encode.json"))
        else:
            dest = self.folders[row["volume"]] / take.name
            meta = read(dest / "delivery.json")
            require(meta["take"] == take.name and meta["encode_sha256"] == row["encode_sha256"]
                    and len(meta["segments"]) == len(checked(take)), "Delivery receipt mismatch")
            row.update(phase="review", delivery=meta, delivery_sha256=digest(dest / "delivery.json"))

    def finish(self, key, code, interruption=None):
        row = self.rows[key]
        stage = row["phase"]
        run = row.pop("running")
        if row.get("invalidated_by"):
            self.event("retired-end", job=key, stage=stage, take=row["take"], code=code, **run)
            self.archive(key, row["invalidated_by"])
            save(self.state_file, self.state)
            return
        try:
            require(code in (None, 0), f"Exit {code}, see {run['log']}")
            self.valid_result(row)
            row.pop("error", None)
        except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
            row["error"] = str(exc)
            if stage == "capture" and row.get("seed_repair"):
                row.update(failed_stage=stage, phase="failed")
            elif interruption:
                row["attempts"][stage] -= 1
            elif row["attempts"][stage] >= LIMIT:
                row.update(failed_stage=stage, phase="failed")
        if stage == "capture" and row.get("seed_repair"):
            self.state["automatic_seed_repairs"][key].update(pending=False, replacement=row["take"])
            row.pop("seed_repair", None)
        self.event("end", job=key, stage=stage, take=row["take"], code=code,
                   next=row["phase"], error=row.get("error"), interruption=interruption,
                   desktop=row.get("desktop"), engine_pid=row.get("engine_pid"), **run)
        save(self.state_file, self.state)

    def recover(self, retries):
        for key, row in list(self.rows.items()):
            run = row.get("running")
            if run:
                require(not run.get("pid") or not still_alive(run["pid"], run["born"]),
                        f"Prior process still alive for {key}")
                self.finish(key, None, "controller-restart")
        self.read_decisions()
        if retries:
            # A controller upgraded from r02 may have errors but no recovery map yet.
            self.refresh(allow_repair=False)
        mapping = dict(self.state.get("retry_sources", {}))
        for parent, repair in self.state.get("automatic_seed_repairs", {}).items():
            row = self.rows.get(parent, {})
            if row.get("phase") == "failed" and row.get("failed_stage") == "capture":
                for child in repair["children"]:
                    if child not in self.rows:
                        mapping.setdefault(child, parent)
        for key in dict.fromkeys(mapping.get(item, item) for item in retries):
            require(key in self.rows, "Unknown --retry job: " + key)
            row = self.rows[key]
            errors = self.state.get("runtime_errors", {})
            if (row["phase"] == "rejected" or key in errors or key in mapping.values()
                    or (row.get("take") and str(self.take(row)) in errors)):
                self.invalidate([key])
                self.archive(key, "retake requested")
                # Do not carry forward an old seed path. The new plan supplies the new assignment.
                self.event("retake", job=key, previous=row["take"])
                continue
            require(row["phase"] == "failed", "Can retry only a failed or rejected stage")
            stage = row.pop("failed_stage")
            row["phase"] = stage
            row["attempts"][stage] = 0
            self.event("retry", job=key, stage=stage)
        save(self.state_file, self.state)

    def poll(self):
        instant = time.monotonic()
        if (self.root / "STOP").exists():
            self.reason = "STOP"
        if free(self.root) < 5*G or psutil.virtual_memory().available < G:
            self.reason = "资源保护"
        if free(self.spill) < 5*G and any(
                (r["phase"] == "capture" and r.get("capture_volume") == "E")
                or (r["phase"] == "publish" and r.get("volume") == "E")
                for r in (self.rows[k] for k in self.active)):
            self.reason = "E 盘资源保护"
        for key, child in list(self.active.items()):
            row = self.rows[key]
            code = child.process.poll()
            if code is None:
                stage = row["phase"]
                timeout = {"capture": max(row["wall"], 12*row["seconds"]+300)+180,
                           "encode": max(3600, 12*row["seconds"]), "publish": 3600}[stage]
                stopping = self.reason or row.get("invalidated_by") or (instant - child.start > timeout and "timeout")
                if not stopping:
                    continue
                if not child.stopping:
                    child.stopping = instant
                    self.event("stop-request", job=key, reason=stopping)
                if stage != "publish" and self.take(row).exists():
                    try:
                        with (self.take(row) / "STOP").open("x") as file:
                            file.write(self.state["batch"])
                    except FileExistsError:
                        pass
                if (instant - child.stopping < 45 and free(self.root) > 3*G
                        and (self.reason != "E 盘资源保护" or free(self.spill) > 3*G)):
                    continue
            child.close()
            del self.active[key]
            self.finish(key, child.process.returncode, self.reason)

    def schedule(self):
        self.hold = {"planner": self.plan_error} if self.plan_error else {}
        # Reserve the remaining native capture cap, and one encoder's projected output.
        room = {"X": free(self.root), "E": free(self.spill)}
        ram = psutil.virtual_memory().available
        slots = self.lanes
        codec = False
        for key in self.active:
            row = self.rows[key]
            if row["phase"] == "capture":
                slots -= 1
                cap = row["cap"]
                volume = row.get("capture_volume", "X")
                movie = Path(row.get("capture_path", self.take(row) / "record.ogv"))
                room[volume] -= max(0, cap - (movie.stat().st_size if movie.exists() else 0))
            else:
                codec = True
                if row["phase"] == "encode":
                    room["X"] -= encode_reserve(row)
                elif row.get("volume"):
                    room[row["volume"]] -= row["size"]
        order = sorted(self.rows, key=lambda k: (self.rows[k]["priority"], self.rows[k]["attempts"].get("capture", 0)))
        for stage in ("publish", "encode", "capture"):
            for key in order:
                if (self.root / "STOP").exists():
                    self.reason = "STOP"
                    return
                row = self.rows[key]
                if not current(stage, row):
                    continue
                if row.get("seed_blocked") or any(self.rows.get(p, {}).get("seed_blocked") for p in row["depends"]):
                    self.hold[key] = "快档已损坏，检查 retry_sources 并重试父任务"
                    continue
                if stage == "capture":
                    if slots <= 0 or self.plan_error:
                        break
                    if key not in self.ready:
                        self.hold[key] = "等待前驱或新计划"
                        continue
                    # Keep space for one two-pass encode on X, even with the master on E.
                    scratch = 6*G + encode_reserve(row)
                    volume = "X" if room["X"] >= max(12*G, row["cap"] + scratch) else "E"
                    if (ram < 4*G or room["X"] < scratch or
                            (volume == "E" and room["E"] < max(12*G, row["cap"] + 6*G))):
                        self.hold[key] = "等待母带空间、X 盘编码空间或内存"
                        continue
                    row["capture_volume"] = volume
                    slots -= 1
                    room[volume] -= row["cap"]
                    ram -= 2*G
                else:
                    if codec:
                        break
                    if stage == "publish":
                        target = row.get("volume")
                        if not target:
                            target = "X" if room["X"] >= row["size"] + 16*G else "E"
                            if target == "E" and room["E"] < row["size"] + 5*G:
                                target = "X"
                        if room[target] < row["size"] + 5*G:
                            self.hold[key] = "等待交付空间"
                            continue
                        row["volume"] = target
                        room[target] -= row["size"]
                    else:
                        required = encode_reserve(row)
                        if room["X"] < required + 5*G or ram < 3*G:
                            self.hold[key] = "等待编码空间或内存"
                            continue
                        room["X"] -= required
                        ram -= G
                    codec = True
                try:
                    self.launch(key, row)
                except (OSError, RuntimeError, ValueError) as exc:
                    if key in self.active:
                        raise
                    row.pop("running", None)
                    row.update(failed_stage=stage, phase="failed", error=str(exc))
                    self.event("launch-failure", job=key, stage=stage, error=str(exc))

    def loop(self, retries):
        self.recover(retries)
        self.event("controller-start", pid=os.getpid(), lanes=self.lanes)
        try:
            while True:
                self.poll()
                if not self.reason:
                    self.read_decisions()
                    if self.pending_plan:
                        try:
                            self.refresh()
                        except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
                            self.plan_error = str(exc)
                            self.pending_plan = False
                            self.event("planner-hold", error=self.plan_error)
                    self.reviews(update=False)
                    self.schedule()
                if not self.active and (not self.releasing or self.reason):
                    if self.reason:
                        status = self.reason
                    elif self.plan_error:
                        status = "路线规划暂停，保留进度"
                    elif self.hold:
                        status = "等待前驱或资源，保留进度"
                    elif any(r["phase"] in ("failed", "rejected") for r in self.rows.values()):
                        status = "有任务需返工"
                    elif self.state.get("runtime_errors"):
                        status = "路线回执异常，需检查"
                    elif self.state["blocked"] or not self.state["complete"]:
                        status = "当前可录任务已清，等待路线"
                    else:
                        status = "录制及交付结束，验收另计"
                    self.event("controller-end", status=status)
                    self.snapshot(status)
                    return 0 if (self.state["complete"] and not self.state["blocked"]
                                 and not self.state.get("runtime_errors") and not self.reason and not self.hold
                                 and all(r["phase"] in ("review", "accepted", "seed") for r in self.rows.values())) else 2
                if self.dirty or time.monotonic() - self.last > 15:
                    self.snapshot(self.reason or "运行中")
                time.sleep(.5)
        except BaseException as exc:
            self.event("controller-error", error=str(exc))
            self.snapshot("异常中止，重启核对回执")
            raise
        finally:
            for child in self.active.values():
                child.close()
            self.cleanup.shutdown(wait=True)

    def read_decisions(self):
        for key, row in self.rows.items():
            if row["phase"] != "review" or row.get("invalidated_by"):
                continue
            path = self.root / "reviews" / (row["take"] + ".json")
            if not path.is_file():
                continue
            try:
                report = read(path)
                require(report["take"] == row["take"] and report["reviewer"] and report["evidence"]
                        and report["delivery_sha256"] == row["delivery_sha256"]
                        and report["verdict"] in ("pass", "rework"), "Unbound review")
                row.pop("review_error", None)
                row["phase"] = "accepted" if report["verdict"] == "pass" else "rejected"
                row["review_sha256"] = digest(path)
                row["allow_cleanup"] = report.get("allow_cleanup") is True
                self.event("reviewed", job=key, result=row["phase"], reviewer=report["reviewer"])
                if row["phase"] == "rejected":
                    self.pending_plan = True
            except (OSError, TypeError, ValueError, KeyError, RuntimeError) as exc:
                if row.get("review_error") != str(exc):
                    row["review_error"] = str(exc)
                    self.event("invalid-review", job=key, error=str(exc))
        self.invalidate([key for key, row in self.rows.items() if row["phase"] == "rejected"])

    def reviews(self, update=True):
        if update:
            self.read_decisions()
        for key, row in list(self.rows.items()):
            if key in self.releasing:
                future = self.releasing[key]
                if future.done():
                    del self.releasing[key]
                    try:
                        row["released_bytes"] = future.result()
                        self.event("released", job=key, take=row["take"], size=row["released_bytes"])
                    except Exception as exc:
                        row["release_error"] = str(exc)
                        self.event("retained", job=key, error=str(exc))
                    if row.get("invalidated_by"):
                        self.archive(key, row["invalidated_by"])
                continue
            if (self.pending_plan or self.plan_error or self.state.get("runtime_errors")
                    or row["phase"] != "accepted" or row.get("external") or not row.get("allow_cleanup")
                    or "released_bytes" in row or row.get("release_error") or row.get("invalidated_by")
                    or not self.accepted_chain(row)):
                continue
            try:
                path = self.root / "reviews" / (row["take"] + ".json")
                require(digest(path) == row["review_sha256"] and read(path)["verdict"] == "pass", "Review changed")
                self.verify_folder(self.folders[row["volume"]])
                save(self.state_file, self.state)
                self.releasing[key] = self.cleanup.submit(
                    reclaim, self.root, self.folders[row["volume"]], row.copy(), self.state["batch"])
            except (OSError, TypeError, ValueError, KeyError, RuntimeError) as exc:
                row["release_error"] = str(exc)
                self.event("retained", job=key, error=str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, help="Use only a fixed common-route index")
    parser.add_argument("--lanes", type=int, choices=(1, 2), default=2)
    parser.add_argument("--retry", action="append", default=[], metavar="JOB")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--adopt", action="append", default=[], metavar="J1_BATCH")
    args = parser.parse_args()
    if args.status:
        if (PROD / "status.json").is_file():
            status = read(PROD / "status.json")
            status["jobs"] = {k: v for k, v in status["jobs"].items() if v["pid"] or v["error"]}
            print(json.dumps(status, indent=2, ensure_ascii=False))
        else:
            print("暂无生产状态")
        return 0
    require(not os.getenv("WINGLESS_CAPTURE_MANAGED"), "Run the controller outside a managed worker")
    sys.path.insert(0, str(J.parent / "release"))
    from common import heavy
    sys.path.insert(0, str(J / "take"))
    from runtime_host import prepare_seed, workspace_path
    workspace_path(PROD).mkdir(parents=True, exist_ok=True)
    with workspace_path(PROD / "controller.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        for folder in ("inputs", "takes", "logs", "plans", "reviews", "state.json", "status.json", "events.jsonl"):
            workspace_path(PROD / folder)
        if (PROD / "STOP").exists():
            print("STOP")
            return 2
        queue = Queue(index=args.index.resolve() if args.index else None, lanes=args.lanes)
        with heavy():
            if (PROD / "STOP").exists():
                return 2
            prepare_seed()
            for batch in args.adopt:
                queue.adopt(batch)
            return queue.loop(args.retry)


if __name__ == "__main__":
    sys.exit(main())
