"""Optional low-priority pair sampling; never grant a quality verdict or change queue rows."""
from itertools import combinations
from pathlib import Path
import time
from uuid import uuid4

import psutil

from run import J, Child, ROOT, G, read, require


class Overlap:
    script = J / "encode/isolation.py"
    minimum = 180

    def __init__(self, root):
        self.folder = root / "overlap"
        self.pending = {}
        self.live = {}
        self.closed = set()
        self.attempted = set()
        self.process = None
        self.output = None
        self.last = None
        self.error = None

    def status(self):
        return dict(pending=len(self.pending), running=str(self.output) if self.process else None,
                    last=self.last, error=self.error)

    def observe(self, recorders, closed, now):
        for path in set(self.live) - recorders.keys():
            if path in closed:
                self.closed.add(path)
                for other in self.live:
                    if path != other:
                        pair = tuple(sorted((path, other)))
                        self.pending.setdefault(("closed", pair), None)
        self.live = recorders
        for pair in combinations(sorted(self.live), 2):
            if now-max(self.live[p] for p in pair) >= self.minimum and ("live", pair) not in self.attempted:
                self.pending[("live", pair)] = None
        for phase, pair in list(self.pending):
            if phase == "live" and not all(p in self.live for p in pair):
                self.pending.pop((phase, pair))
            if phase == "closed" and not all(p in self.live or p in self.closed for p in pair):
                self.pending.pop((phase, pair))

    def next_group(self):
        for phase in ("closed", "live"):
            group = set()
            for kind, pair in self.pending:
                if kind != phase or (phase == "closed" and not set(pair) <= self.closed):
                    continue
                if group and not group.intersection(pair):
                    continue
                if len(group.union(pair)) > 7:
                    continue
                group.update(pair)
            if group:
                for pair in combinations(sorted(group), 2):
                    self.pending.pop((phase, pair), None)
                    self.attempted.add((phase, pair))
                return phase, sorted(group)
        return None

    def poll(self, queue):
        t = time.monotonic()
        captures = {queue.take(queue.rows[k]): worker.start for k, worker in queue.active.items()
                    if queue.rows[k]["phase"] == "capture" and not queue.rows[k].get("invalidated_by")}
        ended = set(self.live) - captures.keys()
        closed = {path for path in ended if (path / "receipt.json").is_file()
                  and read(path / "receipt.json").get("status") == "recorded_review_pending"}
        self.observe(captures, closed, t)
        if self.process:
            code = self.process.process.poll()
            if code is None and t - self.process.start < 180:
                return
            self.process.close()
            self.process = None
            self.last = dict(report=str(self.output), code=code, exists=self.output.is_file())
            queue.event("overlap-result", **self.last)
        if queue.reason or queue.draining or queue.meter.cpu_hold or psutil.virtual_memory().available < 4*G:
            return
        if not self.script.is_file() or not self.pending:
            return
        job = self.next_group()
        if not job:
            return
        phase, group = job
        require(self.folder.resolve() == self.folder, "Redirected audit folder")
        self.folder.mkdir(exist_ok=True)
        self.output = self.folder / (phase + "-" + uuid4().hex + ".json")
        self.process = Child([self.script, *group, "--output", self.output], self.output.with_suffix(".log"), ROOT)
        try:
            worker = psutil.Process(self.process.process.pid)
            if worker.create_time() == self.process.born:
                worker.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        except psutil.Error:
            pass
        queue.event("overlap-start", phase=phase, takes=[p.name for p in group], report=str(self.output))

    def close(self):
        if self.process:
            self.process.close()
            self.process = None
