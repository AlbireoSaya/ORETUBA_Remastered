"""1..16 live recorders, one encode/publish lane, one shared Windows heavy guard."""
import argparse
import msvcrt
import os
from pathlib import Path
import sys
import time

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "r04"))
from run_next import NextQueue
from run import J, PROD, G, current, encode_reserve, free, ident, read, require
from live import Meter, display, ScalingProbe


class FastQueue(NextQueue):
    launch_gap = 3.0

    def __init__(self, root=PROD, *args, **kwargs):
        super().__init__(root, *args, **kwargs)
        self.default_lanes = self.lanes
        self.last_launch = -1e8
        self.admission = ""
        self.control_error = None
        self.meter = Meter()
        self.probe = ScalingProbe()
        self.started_captures = 0
        self.update_lanes()

    def update_lanes(self):
        control = self.root / "LANES"
        error = None
        try:
            require(control.resolve() == control, "LANES must be a plain local file")
            with control.open("rb") as stream:
                raw = stream.read(33)
            value = raw.decode("utf-8-sig").strip()
            require(len(raw) <= 32 and value in {str(k) for k in range(1,17)}, "LANES must be 1 through 16")
            requested = int(value)
        except FileNotFoundError:
            requested = self.default_lanes
        except (OSError, ValueError, RuntimeError) as exc:
            error = str(exc)
            requested = self.lanes
        if error != self.control_error or self.lanes != requested:
            self.event("lane-limit", previous=self.lanes, limit=requested, error=error)
        self.lanes, self.control_error = requested, error

    def valid_result(self, row):
        stage = row["phase"]
        super().valid_result(row)
        if stage == "capture":
            try:
                data = read(self.take(row) / "terminal.json")
                row["observed_seconds"] = max(0, data["end_frame_exclusive"] - data["start_frame"])/60
            except (ValueError, OSError, TypeError, KeyError):
                pass
        if stage == "encode":
            row["mp4_seconds"] = sum(s["frames"] for s in read(self.take(row) / "encode.json")["segments"])/60

    def finish(self, key, code, interruption=None):
        row = self.rows[key]
        stage, run, take = row["phase"], row["running"], self.take(row)
        super().finish(key, code, interruption)
        if interruption != "controller-restart":
            self.meter.finished(key, stage, row, run, take, row["phase"] not in (stage, "failed"))

    def launch(self, key, row):
        super().launch(key, row)
        if key in self.active and row["phase"] == "capture":
            self.started_captures += 1
            self.last_launch = time.monotonic()

    def snapshot(self, status="运行中"):
        if self.draining and status == "运行中":
            status = "排空中，等待现有任务自然结束"
        super().snapshot(status)
        try:
            self.meter.report(self, status)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print("Throughput report:", exc, flush=True)

    def poll(self):
        self.update_lanes()
        self.meter.poll()
        super().poll()

    def schedule(self):
        if self.drain_requested():
            self.hold = {"drain": "不再启动新任务"}
            if not self.active and not self.releasing:
                self.reason = "DRAIN"
            return
        self.admission = ("LANES 读取失败，沿用当前限制 " + self.control_error) if self.control_error else ""
        self.issue()

    def other_reservations(self, room):
        return {}

    def issue(self):
        self.hold = {"planner": self.plan_error} if self.plan_error else {}
        # Reserve the remaining native capture cap, and one encoder's projected output.
        room = {"X": free(self.root), "E": free(self.spill)}
        other = self.other_reservations(room)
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
        # Stagger captures so a new process has time to allocate RAM before the next admission.
        # At least one capture in every four uses route order to protect long prerequisites.
        live = self.lanes - slots
        if live > self.lanes:
            self.admission = "降档，等待已有录制自然结束"
        if (live or other) and self.meter.cpu_hold:
            slots = 0
            self.admission = "CPU 持续繁忙，暂缓新增录制"
        if live and time.monotonic() - self.last_launch < self.launch_gap:
            slots = 0
        if 0 < slots and live+len(other) >= 7:
            plan = {**other, **{k: self.take(self.rows[k]) for k in self.active if self.rows[k]["phase"] == "capture"}}
            previous = self.probe.last_result
            if not self.probe.check(plan):
                self.admission = "等待稳定吞吐样本或上一档增益不足，暂缓加路"
                slots = 0
            if self.probe.last_result is not previous:
                self.event("probe", **self.probe.last_result)
        slots = min(slots, 1)
        for stage in ("publish", "encode", "capture"):
            short = stage == "encode" or (stage == "capture" and self.started_captures % 4 != 0)
            def rank(key):
                row = self.rows[key]
                estimate = row.get("observed_seconds", row["seconds"]) if stage == "encode" else row["seconds"]
                return ((estimate if short else 0), row["priority"], row["attempts"].get(stage, 0))
            order = sorted((k for k,r in self.rows.items() if current(stage,r)), key=rank)
            for key in order:
                if self.drain_requested():
                    return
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
                        self.admission = self.hold[key] = "等待母带空间、X 盘编码空间或内存"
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
                            self.admission = self.hold[key] = "等待编码空间或内存"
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

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch")
    parser.add_argument("--accept-encoded", action="append", default=[], metavar="JOB")
    parser.add_argument("--accept-only", action="store_true", help="Merge existing deliveries and exit")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--lanes", type=int, choices=range(1, 17), default=4)
    parser.add_argument("--retry", action="append", default=[], metavar="JOB")
    parser.add_argument("--adopt", action="append", default=[], metavar="J1_BATCH")
    parser.add_argument("--status", action="store_true", help="Read the latest throughput snapshot only")
    args = parser.parse_args()
    if args.status:
        path = PROD / "throughput.json"
        if path.is_file():
            display(read(path))
        else:
            print("尚无 r05 吞吐记录")
        return 0
    require(not args.accept_encoded or args.batch, "Specify --batch for manual recovery")
    require(not args.accept_only or (args.accept_encoded and not args.retry and not args.adopt),
            "--accept-only requires --accept-encoded and forbids --retry or --adopt")
    require(not set(args.accept_encoded).intersection(args.retry), "Choose recovery or retry for each job")
    require(not os.getenv("WINGLESS_CAPTURE_MANAGED"), "Do not run inside a worker")
    from runtime_host import workspace_path
    if args.accept_encoded:
        require((PROD / "state.json").is_file(), "No previous controller state")
    workspace_path(PROD).mkdir(parents=True, exist_ok=True)
    with workspace_path(PROD / "controller.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        for name in ("inputs", "takes", "logs", "plans", "reviews", "state.json", "status.json",
                     "events.jsonl", "delivery-index.json", "LANES", "throughput.json", "throughput.jsonl"):
            workspace_path(PROD / name)
        if (PROD / "STOP").exists() or ((PROD / "DRAIN").exists() and not args.accept_only):
            return 2
        queue = FastQueue(index=args.index.resolve() if args.index else None, lanes=args.lanes)
        if args.accept_encoded:
            require(not any(r.get("running") for r in queue.rows.values()),
                    "Unresolved work. Run a normal recovery before importing.")
            for key in args.accept_encoded:
                queue.accept_encoded(ident(key), ident(args.batch), args.accept_only)
            queue.snapshot("成片已同步，未派新任务")
            if args.accept_only:
                return 0
        sys.path.insert(0, str(J.parent / "release"))
        from common import heavy
        from runtime_host import prepare_seed
        with heavy():
            if any((PROD / name).exists() for name in ("STOP", "DRAIN")):
                return 2
            prepare_seed()
            for batch in args.adopt:
                queue.adopt(batch)
            return queue.loop(args.retry)


if __name__ == "__main__":
    sys.exit(main())
