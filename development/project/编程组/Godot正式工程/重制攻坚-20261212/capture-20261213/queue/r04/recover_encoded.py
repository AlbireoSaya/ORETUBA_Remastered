"""Independently publish one failed-then-manually-encoded take. Never write queue state."""
import argparse
from contextlib import contextmanager
import json
import msvcrt
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from deliver import checked, digest, ident, publish, read, require
from run import G, J, OUT, PROD, SPILL, free


@contextmanager
def closed_encoder(take):
    # Require the existing encoder lock. Do not create a file or race the manual encoder.
    lock = take / "encode.lock"
    require(lock.resolve() == lock and lock.stat().st_size == 0, "Invalid encoder lock")
    with lock.open("r+b") as handle:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        yield


def verify_complete(take, report):
    # import_take in the encoder would create a missing proof. Only use the readback branch.
    require((take / "production.json").is_file(), "Missing production proof")
    sys.path.insert(0, str(J / "encode/r04"))
    from chapter import verify_complete as verify
    verify(take, report)


def inspect(root, key, row):
    require(row.get("phase") == "failed" and row.get("failed_stage") == "encode"
            and row.get("recorded") and not row.get("running") and not row.get("delivery")
            and not row.get("seed_blocked") and not row.get("invalidated_by"), "Not a closed encode failure")
    take_name = ident(row["take"])
    if row.get("external"):
        take = Path(row["external"])
        require(take.parent.parent == root.parent and take.name == take_name == key, "Wrong adopted take")
    else:
        take = root / "takes" / take_name
    require(take.resolve() == take and take.is_dir() and not (take / "STOP").exists(), "Unsafe take")
    return take


def confirm(take, root, key, row):
    receipt = take / "receipt.json"
    frozen = root / "inputs" / (row["sha"] + ".json")
    require(digest(receipt) == row["receipt_sha256"] and read(receipt)["job_id"] == key,
            "Original capture receipt changed")
    require(frozen.resolve().parent == root / "inputs" and digest(frozen) == row["sha"]
            and read(frozen) == read(take / "assignment.json") and read(frozen)["job_id"] == key,
            "Assignment changed")
    report = read(take / "encode.json")
    require(report.get("ok") is True and not report.get("failures"), "Manual encode not complete")
    sha = digest(take / "encode.json")
    verify_complete(take, report)
    segments = checked(take)
    require(digest(take / "encode.json") == sha and digest(receipt) == row["receipt_sha256"],
            "Verification inputs changed")
    return sha, segments


def destination(folder, batch, take):
    require(folder.resolve() == folder and (folder / "batch.id").read_text() == batch, "Wrong batch marker")
    dest = folder / take.name
    require(dest.resolve() == dest, "Redirected destination")
    return dest


def recover(root, folders, key, batch, copy):
    """Re-read the stable job identity, never claim or edit a running queue job."""
    ident(key)
    ident(batch)
    state = read(root / "state.json")
    require(root.resolve() == root and state["batch"] == batch, "Queue run changed")
    row = state["jobs"][key]
    take = inspect(root, key, row)
    require(key not in state.get("runtime_errors", {}) and str(take) not in state.get("runtime_errors", {}),
            "Unresolved planner errors for this take")
    with closed_encoder(take):
        sha, segments = confirm(take, root, key, row)
        fresh = read(root / "state.json")
        require(fresh["batch"] == batch and fresh["jobs"].get(key) == row, "Queue job changed")
        existing = [v for v, folder in folders.items() if (folder / take.name).exists()]
        require(len(existing) <= 1, "Conflicting published locations")
        volume = existing[0] if existing else "X"
        dest = destination(folders[volume], batch, take)
        size = sum(s["bytes"] for s in segments)
        if not existing and copy:
            reserved = sum(r["cap"] for r in fresh["jobs"].values() if r.get("running")
                           and r["phase"] == "capture" and r.get("capture_volume", "X") == volume)
            require(free(dest) > size + reserved + 16*G, "Insufficient publication headroom")
        if copy or existing:
            # Reuse the queue's exact manifest and file naming. Existing directories are rehashed only.
            publish(take, dest)
        return dict(job=key, batch=batch, volume=volume, directory=str(dest), bytes=size,
                    encode_sha256=sha, segments=[s["id"] for s in segments],
                    published=bool(existing or copy), already_present=bool(existing),
                    delivery_sha256=digest(dest / "delivery.json") if copy or existing else None,
                    queue_state_edited=False, review_pending=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--publish", action="store_true", help="Without this flag, verify only.")
    args = parser.parse_args()
    folders = {k: path / ("批次-" + ident(args.batch)) for k, path in (("X", OUT), ("E", SPILL))}
    print(json.dumps(recover(PROD, folders, args.job, args.batch, args.publish), ensure_ascii=False, indent=2))
