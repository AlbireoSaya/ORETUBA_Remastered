"""Read-only checks against the standalone motion package. No image decoding."""
from pathlib import Path
from collections import Counter
import json, hashlib, os, struct, time

HERE = Path(__file__).resolve().parent
S = HERE.parents[3]
ROOT = S.parents[4]
P = S / "全量制作"
Q = P / "speech"
A = S / "project/motion"
V = Q / "voice"
W = S / "Windows"
E = S / "证据/全量制作"
T = ROOT / "临时/Wingless-FullMotion-20261219"
TEMP = T / "speech/inspection/media"
OUTPUT = HERE
read = lambda path: json.loads(path.read_bytes())


def save(name, data):
    with (OUTPUT / name).open("x", encoding="utf-8", newline="\n") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)
        fp.write("\n")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def local(uri):
    check(uri.startswith("res://") and ".." not in Path(uri).parts, uri)
    return S / "project" / uri[6:]


def pinned():
    table = E / "冻结清单.sha256"
    check(sha(table) == "48496d9f2cec21dd6170de5977dfe3ac5897866ed390442343aa886e97b0e377", table)
    return {S / n: h for h, n in (ln.split("  ", 1) for ln in table.read_text("utf-8-sig").splitlines() if ln)}


def assets():
    m = read(A / "asset_map.json")
    original = read(T / "release/dev-inputs.json")
    pins = pinned()
    package = W / "AsukaMotion.assets"
    c = read(A / "catalog/index.json")
    items = m["items"]
    voice = read(A / "voices/index.json")
    check(m["identity"] == original["identity"] == read(T / "release/active-assets.json")["identity"], "map")
    check({k for k, v in items.items() if not v[4]} == set(original["paths"]), "missing paths")
    inputs = [A / "asset_map.json", A / "catalog/index.json", A / "voices/index.json"]
    tables = [(p, sha(p)) for p in inputs]
    for p, h in tables:
        check(h == pins[p], p)
    identified = {}
    counts = Counter()
    for role in ("portraits", "cg"):
        for row in c[role]:
            check(row.get("eligible") is True, row["id"])
            if role == "portraits":
                check(row["actor_id"] == row["character_id"], row["id"])
                counts[row["actor_id"]] += 1
            for rec in row.get("parts", [row]):
                uri = rec["file"]
                meta = items[uri]
                check(rec["sha256"] == Path(uri).stem and rec["bytes"] == meta[1] and
                      rec["size"] == meta[2:4] and rec["id"] in meta[5], rec["id"])
                identified[uri] = rec["sha256"]
    check(set(counts) - set(voice) == {"y0301"} and set(voice) <= set(counts), "silent actor")
    speed = 34 * 1024**2
    elapsed = time.monotonic()
    deadline = elapsed
    check(package.stat().st_size == m["bytes"], "package size")
    archive_hash = hashlib.sha256()
    total = 0
    streams = Counter()
    with package.open("rb") as fh:
        header = fh.read(40)
        check(header == b"AWINGS01" + bytes.fromhex(m["identity"]), "asset header")
        archive_hash.update(header)
        for uri, (start, n, width, height, builtin, origins) in sorted(items.items(), key=lambda p:p[1][0]):
            path = local(builtin) if builtin else Path(original["paths"][uri])
            check(path.resolve().is_relative_to(S.parents[2]) and path.suffix.lower() == ".png", path)
            check(path.stat().st_size == n, path)
            if not builtin:
                check(start == fh.tell(), uri)
            source = hashlib.sha256()
            with path.open("rb") as src:
                while chunk := src.read(512 * 1024):
                    source.update(chunk)
                    if not builtin:
                        block = fh.read(len(chunk))
                        check(block == chunk, uri)
                        archive_hash.update(block)
                    count = len(chunk) * (1 if builtin else 2)
                    total += count
                    now = time.monotonic()
                    deadline = max(deadline, now - 0.12) + count / speed
                    if deadline - now > 0.025:
                        time.sleep(deadline - now)
            check(source.hexdigest() == Path(uri).stem, uri)
            streams["same_original_builtin" if builtin else "same_original_archive"] += 1
        check(not fh.read(1) and archive_hash.hexdigest() == pins[package], "archive digest")
    return dict(archive_sha256=archive_hash.hexdigest(), archive_bytes=m["bytes"], asset_map_id=m["identity"],
                items=len(items), compared=dict(streams), direct_catalog_objects=len(identified),
                extra_objects=len(items.keys()-identified.keys()), portraits=len(c["portraits"]), cg=len(c["cg"]),
                portraits_by_actor=dict(counts), silent_actor="y0301", voices=len(voice),
                input_tables={str(p.relative_to(ROOT).as_posix()):h for p,h in tables},
                bytes_read_for_comparison=total, limit_mib_s=34,
                seconds=round(time.monotonic()-elapsed,2), decoded_images=0)


if __name__ == "__main__":
    info = assets()
    save("assets.json", info)
    print(json.dumps(info, ensure_ascii=False))
