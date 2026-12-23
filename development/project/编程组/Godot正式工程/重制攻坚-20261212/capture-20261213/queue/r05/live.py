"""Read-only progress samples. Keep the per-controller totals separate from earlier sessions."""
from collections import deque
from datetime import datetime
from pathlib import Path
import json
import os
import time
import psutil

from run import G, free, now, save


def frame_count(take):
    """The final JSON line may still be in flight, read only a bounded tail."""
    try:
        with (take / "timeline.jsonl").open("rb") as stream:
            stream.seek(max(0, stream.seek(0, 2) - 65536))
            for line in reversed(stream.read().splitlines()):
                try:
                    record = json.loads(line)
                    count = record.get("closed_frame", record.get("frame"))
                    if type(count) is int and count >= 0:
                        return count
                except (ValueError, AttributeError):
                    continue
    except OSError:
        pass
    return 0


class Meter:
    def __init__(self):
        self.started = time.monotonic()
        self.last_cpu = self.started
        self.cpu = deque(maxlen=5)
        self.cpu_hold = False
        self.ended_frames = 0
        self.samples = deque()
        self.done = {stage: dict(ok=0, failed=0, seconds=0.0, mp4_seconds=0.0)
                     for stage in ("capture", "encode", "publish")}
        self.recent = deque(maxlen=8)
        psutil.cpu_percent(None)

    def sample_cpu(self, percent):
        self.cpu.append(round(percent, 1))
        if len(self.cpu) >= 4 and all(n >= 95 for n in list(self.cpu)[-4:]):
            self.cpu_hold = True
        elif len(self.cpu) >= 2 and max(list(self.cpu)[-2:]) < 90:
            self.cpu_hold = False

    def poll(self):
        t = time.monotonic()
        if t - self.last_cpu >= 3:
            self.last_cpu = t
            self.sample_cpu(psutil.cpu_percent(None))

    def finished(self, key, stage, row, run, take, success):
        try:
            start = datetime.fromisoformat(run["start"])
            duration = max(0, (datetime.now().astimezone() - start).total_seconds())
        except (TypeError, KeyError, ValueError):
            return
        if stage == "capture":
            self.ended_frames += frame_count(take)
        stats = self.done[stage]
        stats["ok" if success else "failed"] += 1
        stats["seconds"] = round(stats["seconds"] + duration, 2)
        if success and stage in ("publish", "encode"):
            stats["mp4_seconds"] += row.get("mp4_seconds", 0)
        self.recent.append(dict(job=key, stage=stage, ok=success, seconds=round(duration, 1)))

    def report(self, queue, status):
        t = time.monotonic()
        active = []
        raw = self.ended_frames
        for key, child in queue.active.items():
            row = queue.rows[key]
            item = dict(job=key, stage=row["phase"], elapsed_s=round(t-child.start, 1),
                        pid=child.process.pid, take=row["take"])
            if row["phase"] == "capture":
                frames = frame_count(queue.take(row))
                raw += frames
                item.update(frames=frames, volume=row.get("capture_volume", "X"),
                            avg_fps=round(frames / max(.01, t-child.start), 2))
            active.append(item)
        captures = sum(r["stage"] == "capture" for r in active)
        if not self.samples:
            self.samples.append((self.started, 0))
        self.samples.append((t, raw))
        while len(self.samples)>2 and t - self.samples[1][0] > 120:
            self.samples.popleft()
        interval = max(.01, t-self.samples[0][0])
        fps = max(0, (raw-self.samples[0][1])/interval)
        data = dict(time=now(), status=status, pid=os.getpid(), batch=queue.state["batch"],
                    uptime_s=round(t-self.started, 1), requested=queue.lanes, recording=captures,
                    probe=queue.probe.last_result,
                    ready=sum(k in queue.ready and row["phase"] == "capture" and not row.get("running")
                              for k,row in queue.rows.items()),
                    cpu_samples=list(self.cpu), cpu_hold=self.cpu_hold, admission=queue.admission,
                    ram_gib=round(psutil.virtual_memory().available/G, 2),
                    x_gib=round(free(queue.root)/G, 2), e_gib=round(free(queue.spill)/G, 2),
                    window_s=round(interval, 1), raw_fps=round(fps, 2), realtime=round(fps/60, 3),
                    total_raw_frames=raw, active=active, stages=self.done, finished=list(self.recent))
        if hasattr(queue, "isolation"):
            data["isolation"] = queue.isolation.status()
        save(queue.root / "throughput.json", data)
        with (queue.root / "throughput.jsonl").open("a", encoding="utf8") as stream:
            stream.write(json.dumps(data, ensure_ascii=False, separators=(",", ":"))+"\n")


def display(data):
    cpu = data["cpu_samples"][-1] if data["cpu_samples"] else "…"
    print(f'{data["time"]}  {data["status"]}  PID {data["pid"]}')
    print(f'录制 {data["recording"]}/{data["requested"]} 路，另有 {data["ready"]} 件就绪。'
          f'最近 {data["window_s"]} 秒合计 {data["raw_fps"]} 帧/秒，约 {data["realtime"]} 倍实时速度（含前置）')
    print(f'CPU {cpu}%  可用内存 {data["ram_gib"]} GiB  X 余 {data["x_gib"]} GiB  E 余 {data["e_gib"]} GiB')
    if data["admission"]:
        print(data["admission"])
    for item in data["active"]:
        suffix = f'  {item["volume"]}  平均 {item["avg_fps"]} 帧/秒' if "frames" in item else ""
        print(f'  {item["job"]}  {item["stage"]}  已用 {item["elapsed_s"]} 秒{suffix}')
    for stage, label in (("capture","录制"), ("encode","编码"), ("publish","交付")):
        value = data["stages"][stage]
        suffix = f'  视频 {round(value["mp4_seconds"]/60, 1)} 分钟' if stage != "capture" else ""
        print(f'本轮{label}成功 {value["ok"]}，失败 {value["failed"]}，合计用时 {value["seconds"]} 秒{suffix}')


class ScalingProbe:
    """Probe past seven channels only when aggregate rendered frames continue to grow."""
    def __init__(self):
        self.group = ()
        self.baseline = {}
        self.begin = 0
        self.start_frames = None
        self.until = 0
        self.last_check = 0
        self.last_result = None

    def check(self, active, t=None, sampler=frame_count):
        t = time.monotonic() if t is None else t
        if len(active) < 7:
            self.group = ()
            return True
        group = tuple(sorted(active))
        if group != self.group:
            self.group, self.begin, self.start_frames = group, t, None
            self.until = self.last_check = 0
        if t < self.until or t - self.begin < 12:
            return False
        if self.start_frames is None:
            self.start_frames = {k: sampler(take) for k,take in active.items()}
            self.begin = t
            return False
        if t - self.begin < 60 or t-self.last_check < 10:
            return False
        self.last_check = t
        counts = {k:sampler(take) for k,take in active.items()}
        fps = sum(max(0, counts[k]-self.start_frames[k]) for k in active)/(t-self.begin)
        baseline = self.baseline.get(len(active)-1)
        moving = all(counts[k] > self.start_frames[k] for k in active)
        allow = moving and (baseline is None or fps >= baseline * 1.02)
        self.last_result = dict(lanes=len(active), fps=round(fps, 2), previous_fps=baseline,
                                moving=moving, allow=allow)
        self.start_frames, self.begin = counts, t
        if allow:
            self.baseline[len(active)] = round(fps, 2)
        else:
            self.until = t + 120
        return allow
