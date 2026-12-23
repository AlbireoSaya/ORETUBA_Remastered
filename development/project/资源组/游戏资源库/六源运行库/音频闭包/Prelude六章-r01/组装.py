"""Verify or stage the fixed Prelude chapter audio using only the permanent library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parents[1]
BINDING = Path("prelude-chapter-finish/prelude-chapter-audio-bindings-r01.json")
BINDING_SHA = "f5beb394643cb0ddcd2b5ad7f93e9c5055110818ff1b7f9784e4df963573801a"
PROGRAM_SHA = "f86df93cf46d49f80eb9cf06f74d2fc8aeea78faf924e973f9679d7d17eb69b2"
PLAN_SHA = "76585d7fe361be6cbac10395582b696d4fbd2af49cef9fa0667d36a3e013bb50"


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def admit_path(directory, path):
    if not path.resolve().is_relative_to(directory.resolve()):
        raise ValueError(f"Path escapes the expected directory: {path}")
    for pos in (path, *path.parents):
        if pos == directory:
            break
        if pos.is_symlink() or pos.is_junction():
            raise ValueError(f"Substituted path: {pos}")


def stage_audio(stage):
    plan_path = HERE / "permanent-plan.json"
    if digest(plan_path) != PLAN_SHA:
        raise ValueError("The permanent audio plan has changed.")
    plan = json.loads(plan_path.read_bytes())
    if (plan["schema"] != "prelude-chapter-permanent-audio-plan/1" or
            plan["source_program_sha256"] != PROGRAM_SHA or
            plan["runtime_binding_sha256"] != BINDING_SHA or len(plan["objects"]) != 4606):
        raise ValueError("The permanent audio plan has changed.")
    binding_file = HERE / "formal_data" / BINDING
    if digest(binding_file) != BINDING_SHA:
        raise ValueError("The permanent audio binding has changed.")
    binds = json.loads(binding_file.read_bytes())["bindings"]
    expected = {row["catalog_byte_sha256"] for row in binds}
    targets = []
    seen = set()
    for x in plan["objects"]:
        sha = x["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", sha) or sha in seen:
            raise ValueError(sha)
        seen.add(sha)
        pos = Path(sha[:2], sha + ".ogg")
        if x["object_path"] != (Path("objects") / pos).as_posix() or x["runtime_path"] != (Path("media") / pos).as_posix():
            raise ValueError(x)
        source = LIBRARY / x["object_path"]
        admit_path(LIBRARY, source)
        if not source.is_file() or source.stat().st_size != x["bytes"] or digest(source) != sha:
            raise ValueError(f"Mismatch in permanent library: {source}")
        targets.append((source, x))
    if seen != expected:
        raise ValueError("Runtime target closure differs from the permanent collection.")
    if stage is not None:
        if stage.exists() and (stage.is_symlink() or stage.is_junction() or not stage.is_dir()):
            raise ValueError(f"The destination must be an ordinary formal_data directory: {stage}")
        stage = stage.resolve()
        if stage.is_relative_to(LIBRARY) or stage.name != "formal_data":
            raise ValueError("Choose a separate build's formal_data directory.")
        bind_target = stage / BINDING
        admit_path(stage, bind_target)
        for source, x in targets:
            target = stage / x["runtime_path"]
            admit_path(stage, target)
            if target.exists() and (not target.is_file() or digest(target) != x["sha256"]):
                raise ValueError(f"Existing media differs: {target}")
        if bind_target.exists() and (not bind_target.is_file() or digest(bind_target) != BINDING_SHA):
            raise ValueError(f"Existing binding differs: {bind_target}")
        for source, x in targets:
            target = stage / x["runtime_path"]
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                os.link(source, target)
        if not bind_target.exists():
            bind_target.parent.mkdir(parents=True, exist_ok=True)
            with bind_target.open("xb") as handle:
                handle.write(binding_file.read_bytes())
    return {"objects": len(targets), "bytes": sum(x["bytes"] for _, x in targets),
            "source": "permanent-library-only", "binding_sha256": BINDING_SHA,
            "hardlink_stage": str(stage) if stage else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--formal-data", type=Path, help="add to a separate same-volume build")
    print(json.dumps(stage_audio(parser.parse_args().formal_data), ensure_ascii=False))

