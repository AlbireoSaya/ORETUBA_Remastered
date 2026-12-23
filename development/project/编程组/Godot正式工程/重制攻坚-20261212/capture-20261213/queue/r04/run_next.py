"""Next controller: graceful DRAIN and explicit import of manually-repaired encodes."""
import argparse
import msvcrt
import os
from pathlib import Path
import sys

from recover_encoded import closed_encoder, confirm, destination, inspect
from deliver import digest, ident, publish, read, require
from run import J, PROD, Queue, save


class NextQueue(Queue):
    draining = False

    def drain_requested(self):
        if not self.draining and (self.root / "DRAIN").is_file():
            self.draining = True
            self.event("drain-requested", active=list(self.active))
        return self.draining

    def read_decisions(self):
        if not self.drain_requested():
            super().read_decisions()

    def refresh(self, allow_repair=True):
        if not self.drain_requested():
            super().refresh(allow_repair)

    def reviews(self, update=True):
        if self.drain_requested():
            # Only collect existing cleanup futures. Never start cleanup while draining.
            self.pending_plan = True
            super().reviews(update=False)
        else:
            super().reviews(update)

    def schedule(self):
        if not self.drain_requested():
            super().schedule()
        if self.draining:
            self.hold = {"drain": "不再启动新任务"}
            if not self.active and not self.releasing:
                self.reason = "DRAIN"

    def launch(self, key, row):
        if not self.drain_requested():
            super().launch(key, row)

    def snapshot(self, status="运行中"):
        if self.draining and status == "运行中":
            status = "排空中，等待现有任务自然结束"
        super().snapshot(status)

    def accept_encoded(self, key, batch, published_only=False):
        """Called only under controller.lock, before scheduling any new work."""
        require(self.state["batch"] == batch, "Queue run changed")
        row = self.rows[key]
        if row["phase"] in ("review", "accepted") and row.get("delivery"):
            folder = self.folders[row["volume"]]
            dest = destination(folder, batch, self.take(row))
            require(digest(dest / "delivery.json") == row["delivery_sha256"]
                    and read(dest / "delivery.json") == row["delivery"], "Published receipt drift")
            for part in row["delivery"]["segments"]:
                require(digest(dest / part["path"]) == part["sha256"], "Published segment drift")
            return
        take = inspect(self.root, key, row)
        require(key not in self.state.get("runtime_errors", {}) and str(take) not in self.state.get("runtime_errors", {}),
                "Planner rejected this take")
        with closed_encoder(take):
            sha, _ = confirm(take, self.root, key, row)
            approved = dict(row, phase="encode")
            self.valid_result(approved)
            require(approved["encode_sha256"] == sha, "Changed encoded receipt")
            volumes = [v for v, folder in self.folders.items() if (folder / take.name).exists()]
            require(len(volumes) <= 1, "Conflicting published locations")
            if volumes:
                volume, = volumes
                dest = destination(self.folders[volume], batch, take)
                require((dest / "delivery.json").is_file(), "Incomplete external delivery")
                publish(take, dest)  # Verify exact existing names, metadata and every MP4 digest.
                approved["volume"] = volume
                self.valid_result(approved)
            else:
                require(not published_only, "No published copy. Run recover_encoded.py --publish first.")
            approved.pop("error", None)
            approved.pop("failed_stage", None)
            self.rows[key] = approved
            self.event("encoded-recovery", job=key, take=take.name, encode_sha256=sha,
                       previous_failure=row.get("error"), next=approved["phase"])
            save(self.state_file, self.state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch")
    parser.add_argument("--accept-encoded", action="append", default=[], metavar="JOB")
    parser.add_argument("--accept-only", action="store_true", help="Merge existing deliveries and exit")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--lanes", type=int, choices=(1, 2), default=2)
    parser.add_argument("--retry", action="append", default=[], metavar="JOB")
    parser.add_argument("--adopt", action="append", default=[], metavar="J1_BATCH")
    args = parser.parse_args()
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
                     "events.jsonl", "delivery-index.json"):
            workspace_path(PROD / name)
        if (PROD / "STOP").exists() or ((PROD / "DRAIN").exists() and not args.accept_only):
            return 2
        queue = NextQueue(index=args.index.resolve() if args.index else None, lanes=args.lanes)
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
