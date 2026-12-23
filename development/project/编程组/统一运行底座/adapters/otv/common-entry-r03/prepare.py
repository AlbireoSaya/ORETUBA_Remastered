"""Reuse ordinary OTV preparation and select a verified one-scene cache replacement."""
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_r02():
    path = HERE.parent / "common-entry-r02/prepare.py"
    spec = importlib.util.spec_from_file_location("otv_ordinary_r02", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_scene_cache(roots, spec):
    old_overlay = Path(roots["sceneOverlay"])
    relative = Path(spec["relative_to_overlay"])
    effective = old_overlay / relative
    if not effective.is_file():
        effective = Path(roots["library"]) / relative.relative_to("scene_library")
    effective_sha = sha256(effective)

    selected_overlay = old_overlay
    if effective_sha == spec["legacy_sha256"]:
        # The candidate layers the fixed scene on the same existing overlay and
        # index, so the existing loadability and resource gates still apply.
        selected_overlay = Path(spec["fixed_overlay"])
        scene_files = [p.relative_to(old_overlay) for p in
                       (old_overlay / "scene_library").rglob("*") if p.is_file()]
        mapped = (selected_overlay / "scene_library")
        new_files = {p.relative_to(selected_overlay) for p in mapped.rglob("*") if p.is_file()}
        if new_files != set(scene_files) | {relative}:
            raise ValueError("OTV scene overlay topology drift")
        for path in scene_files:
            if path != relative and not (old_overlay / path).samefile(selected_overlay / path):
                raise ValueError("OTV overlay entry no longer shares the original bytes: " + str(path))
        target = selected_overlay / relative
        if sha256(target) != spec["fixed_sha256"]:
            raise ValueError("OTV corrected scene cache digest mismatch")
    elif effective_sha != spec["fixed_sha256"]:
        raise ValueError("OTV source cache revision unrecognized: " + str(effective))
    else:
        # A library built with the fixed converter may already carry these bytes.
        target = effective

    return {"schema": "otv-common-entry-cache-replacement/1", "effective_input": str(effective),
             "effective_input_sha256": effective_sha, "selected_scene": str(target),
             "selected_scene_sha256": spec["fixed_sha256"],
             "selected_overlay": str(selected_overlay), "base_library_index_rewritten": False}



def prepare(fresh_runtime_dir, request):
    prepared = load_r02().prepare(fresh_runtime_dir, request)
    run = Path(fresh_runtime_dir)
    spec = json.loads((HERE / "cache-replacement.json").read_text("utf-8"))
    roots = prepared["resourceRoots"]
    proof = select_scene_cache(roots, spec)
    roots["sceneOverlay"] = Path(proof["selected_overlay"]).as_posix()
    prepared["request"]["roots"]["sceneOverlay"] = roots["sceneOverlay"]
    with (run / "otv-scene-cache-replacement.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(proof, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return prepared
