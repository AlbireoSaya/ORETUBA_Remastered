#!/usr/bin/env python3
"""Freeze one mature small-code composition; keep media/checkpoints shared."""
import argparse
import hashlib
from pathlib import Path
import json
import os
import re
import sys
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unified as cli


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--jobs", type=Path, required=True, help="fresh prepared fixed five-source jobs")
    parser.add_argument("--evidence", type=Path, nargs="*", default=[])
    parser.add_argument("--support", type=Path, nargs="*", default=[], help="small verification sources to preserve with the composition")
    parser.add_argument("--tools-only", action="store_true", help="freeze CLI/vendor and common host contract without waiting for source adapters")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.name):
        raise ValueError("unsafe release id")
    directory = cli.U / "catalog/releases" / args.name
    directory.mkdir(parents=True, exist_ok=False)
    jobs = cli.load_json(args.jobs)
    pins = {row["path"]: row["sha256"] for job in jobs["jobs"] for row in job["pins"]}
    if args.tools_only:
        shared_common = {cli.REGISTRY.resolve(), cli.ENGINE.resolve(), (cli.G/'工具/r_private_desktop_process.py').resolve(), (cli.G/'工具/r_lpk_reader_verify.py').resolve(), (cli.ROOT/'.codex/agents/run-editor-easy.py').resolve()}
        pins = {raw: sha for raw, sha in pins.items() if Path(raw).is_relative_to(cli.U/'tools') or Path(raw).is_relative_to(cli.U/'game') or Path(raw) in shared_common or Path(raw).is_relative_to(cli.ENGINE.parent/'plugin')}
    for path in args.support:
        pins[str(path.resolve())] = cli.digest(path)
    # Supporting formal docs/build sources are small and part of the handoff.
    for parent, dirs, names in os.walk(cli.U, followlinks=False):
        dirs[:] = [name for name in dirs if name not in ("releases", "__pycache__") and not Path(parent, name).is_symlink() and not (hasattr(Path(parent, name), "is_junction") and Path(parent, name).is_junction())]
        if args.tools_only and Path(parent) == cli.U:
            dirs[:] = [name for name in dirs if name in ("tools", "game", "contracts", "jobs")]
        for name in names:
            path = Path(parent, name)
            if path.suffix.lower() in (".tjs", ".py", ".json", ".rs", ".toml", ".lock", ".md", ".dll"):
                pins.setdefault(str(path.resolve()), cli.digest(path))
    rows = []
    shared = []
    archive = directory / "small-source.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for raw, expected in sorted(pins.items()):
            path = Path(raw)
            actual = cli.digest(path)
            if actual != expected:
                raise ValueError("release input drift: " + raw)
            row = {"path": raw, "sha256": expected, "bytes": path.stat().st_size}
            inside = path.is_relative_to(cli.ROOT)
            embeddable = inside and path.suffix.lower() in (".tjs", ".py", ".json", ".rs", ".toml", ".lock", ".md", ".dll")
            if path.suffix.lower() == ".dll" and not path.is_relative_to(cli.U):
                embeddable = False
            if embeddable:
                member = "workspace/" + path.relative_to(cli.ROOT).as_posix()
                output.write(path, member)
                row["archive_member"] = member
                rows.append(row)
            else:
                row["policy"] = "shared exact input, not copied; preserve this path/blob or regenerate through owner mapping"
                shared.append(row)
        output.writestr("RESTORE.txt", "Extract workspace/ into a separate authorized issue checkout, preserving relative paths. Do not overwrite a dirty checkout. Shared input pins remain external; validate them before use. Do not extract onto historical originals.\n")
    for row in rows + shared:
        if cli.digest(row["path"]) != row["sha256"]:
            raise ValueError("release input changed while freezing: " + row["path"])
    with zipfile.ZipFile(archive) as check:
        if check.testzip() is not None:
            raise ValueError("snapshot ZIP CRC check failed")
        for row in rows:
            h = hashlib.sha256()
            with check.open(row["archive_member"]) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
            if h.hexdigest() != row["sha256"]:
                raise ValueError("snapshot byte hash mismatch: " + row["archive_member"])
    evidence = [{"path": str(path.resolve()), "sha256": cli.digest(path), "bytes": path.stat().st_size} for path in args.evidence]
    manifest = {"schema": "unified-foundation-release/1", "version": args.name,
                "scope": "CLI/vendor/common contract; source adapters separately versioned" if args.tools_only else "five-source composition",
                "status": "fixed_for_independent_review", "formal_entry": str(cli.U / "game/startup.tjs"),
                "python_runtime": {"version": sys.version, "executable": sys.executable},
                "jobs": {"path": str(args.jobs.resolve()), "sha256": cli.digest(args.jobs)},
                "small_source": {"path": str(archive), "sha256": cli.digest(archive), "archive_bytes": archive.stat().st_size, "files": rows},
                "shared_exact_inputs": shared, "evidence": evidence,
                "storage": {"source_bytes_frozen": sum(r["bytes"] for r in rows), "media_bytes_copied": 0, "preexisting_bytes_reclaimed": 0},
                "non_claims": ["snapshot is not an independent game package", "fixed source does not promote source blockers or experimental results", "not all-scene/route/AV or Win7 validation"]}
    cli.write_json(directory / "manifest.json", manifest)
    print(json.dumps({"manifest": str(directory / "manifest.json"), "archive": str(archive), "embedded_files": len(rows), "shared_inputs": len(shared), "archive_bytes": archive.stat().st_size}, ensure_ascii=False))


if __name__ == "__main__":
    main()
