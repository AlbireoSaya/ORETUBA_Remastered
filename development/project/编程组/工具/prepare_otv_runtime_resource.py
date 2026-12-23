#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Resolve one OTV scene/task/field resource request without materializing it.

Production G helper for 33.  It reads the production binding index under this
task's D root, verifies that the requested scene/task/field maps to exactly one
resource key, and writes a derived planning request under the same D root.

It never copies/materializes a resource, never writes G/33/library/frontend and
never claims a scene is loaded.  ``--delta`` is an explicit planning delta only;
it is not the old H41 ``resource_delta.json`` and must never point there.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import otv_resource_demand_service as S  # noqa: E402


def under(path: Path, root: Path) -> bool:
    return S.is_under(path, root)


def availability(index: Dict[str, Any], entry: Dict[str, Any],
                 cache_root: Path, shared_roots: List[Path],
                 check: bool) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "shared": {"exists": 0, "path": "", "bytes": 0, "sha256": ""},
        "cache": {"exists": 0, "path": "", "bytes": 0, "sha256": ""},
        "local_source": {"exists": 0, "path": "", "bytes": 0, "sha256": ""},
        "materialize_supported": 0,
    }
    shared = S.shared_path(shared_roots, entry)
    if shared is not None:
        result["shared"]["exists"] = 1
        result["shared"]["path"] = str(shared).replace("\\", "/")
        if check:
            result["shared"]["bytes"] = int(shared.stat().st_size)
            result["shared"]["sha256"] = S.sha256_file(shared)
    cached = S.cache_path(cache_root / "resources" / "assets" / "otv", entry)
    if cached is not None and cached.is_file():
        result["cache"]["exists"] = 1
        result["cache"]["path"] = str(cached).replace("\\", "/")
        if check:
            result["cache"]["bytes"] = int(cached.stat().st_size)
            result["cache"]["sha256"] = S.sha256_file(cached)
    root_name = str(entry.get("root", ""))
    local = str(entry.get("local", "")).replace("\\", "/")
    root = index.get("roots", {}).get(root_name, "")
    if root and local:
        source = Path(root) / local.replace("/", os.sep)
        if source.is_file():
            result["local_source"]["exists"] = 1
            result["local_source"]["path"] = str(source).replace("\\", "/")
            if check:
                result["local_source"]["bytes"] = int(source.stat().st_size)
                result["local_source"]["sha256"] = S.sha256_file(source)
    result["materialize_supported"] = 1 if str(entry.get("mode", "")) == \
        "archive_audio" else 0
    return result


def shell_quote(value: Any) -> str:
    text = str(value).replace("\\", "/")
    if '"' in text or "\r" in text or "\n" in text:
        raise SystemExit("E_PATH_QUOTE " + text)
    return '"' + text + '"'


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepare one OTV runtime resource request (no materialization)")
    parser.add_argument("--scene", required=True)
    parser.add_argument("--task", type=int, required=True)
    parser.add_argument("--field", required=True)
    parser.add_argument("--key", default="")
    parser.add_argument("--request-id", default="")
    parser.add_argument("--task-root", type=Path, default=None,
                        help="task-owned output root; default: production root")
    parser.add_argument("--index", type=Path, default=S.INDEX)
    parser.add_argument("--cache-root", type=Path, default=None,
                        help="default: <task-root>/cache")
    parser.add_argument("--shared-root", action="append", default=None)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--delta", type=Path, default=None)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    task = S.task_paths(args.task_root)
    if args.cache_root is None or str(args.cache_root).strip() == "":
        args.cache_root = task.cache
    args.cache_root = Path(args.cache_root).resolve()
    if not S.is_under(args.cache_root, task.root):
        print("E_CACHE_OUTSIDE_TASK " + str(args.cache_root))
        return 2
    shared_roots = ([Path(p) for p in args.shared_root] if args.shared_root
                    else [Path(p) for p in S.DEFAULT_SHARED_ROOTS])
    request_id = args.request_id or S.make_request_id(argparse.Namespace(
        scene=args.scene, task=args.task, field=args.field))
    try:
        index = S.load_index(Path(args.index), S.EXPECTED_INDEX_SHA)
        resolved = S.resolve_binding(index, args.scene, args.task,
                                     args.field, args.key)
        scene = resolved["scene"]
        entry = resolved["entry"]
        gaps, semantic, movies = S.scene_gap_info(index, scene)
        state = str(scene.get("resource_state", ""))
        command = (shell_quote(S.PYTHONW) + " " +
                   shell_quote(HERE / "otv_resource_demand_service.py") +
                   " --demand --scene " + shell_quote(args.scene) +
                   " --task " + str(int(args.task)) +
                   " --field " + shell_quote(args.field) +
                   ((" --key " + shell_quote(args.key)) if args.key else "") +
                   " --request-id " + shell_quote(request_id) +
                   " --task-root " + shell_quote(task.root) +
                   " --cache-root " + shell_quote(args.cache_root))
        for root in shared_roots:
            command += " --shared-root " + shell_quote(root)
        payload: Dict[str, Any] = {
            "schema": "otv-runtime-resource-request/1",
            "request_id": request_id,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "status": "planned",
            "materialized": 0,
            "task_root": str(task.root),
            "cache_root": str(args.cache_root),
            "scene": args.scene,
            "task": int(args.task),
            "line": int(resolved["line"]),
            "field": resolved["field"],
            "key": resolved["key"],
            "entry": S.entry_summary(entry),
            "binding": {
                "scene": args.scene,
                "task": int(args.task),
                "line": int(resolved["line"]),
                "field": resolved["field"],
                "key": resolved["key"],
            },
            "scene_state": state,
            "scene_ready": 0 if gaps else (1 if state.startswith("files_ready") else 0),
            "scene_gaps": gaps,
            "scene_semantic": semantic,
            "scene_movies": movies,
            "availability": availability(index, entry, Path(args.cache_root),
                                          shared_roots, bool(args.check)),
            "index": {
                "path": str(Path(args.index)).replace("\\", "/"),
                "sha256": S.EXPECTED_INDEX_SHA,
                "bytes": int(Path(args.index).stat().st_size),
            },
            "command_hint": command,
            "no_source_text": True,
            "no_audio_playback": True,
            "notes": [
                "planning snapshot only; no resource was copied or materialized",
                "entry/loadable/NextScene are not modified by this helper",
                "TJS host execution/scene playback remain 33 owner work",
            ],
        }
        out = Path(args.out).resolve()
        if not under(out, task.root):
            raise SystemExit("E_OUT_OUTSIDE_TASK " + str(out))
        S.atomic_write_json(out, payload)
        payload["out"] = str(out).replace("\\", "/")
        if args.delta is not None:
            delta_path = Path(args.delta).resolve()
            if not under(delta_path, task.root):
                raise SystemExit("E_DELTA_OUTSIDE_TASK " + str(delta_path))
            S.atomic_write_json(delta_path, {
                "schema": "otv-runtime-resource-prepare-delta/1",
                "generated_at": payload["created_at"],
                "planning_only": 1,
                "items": [payload],
            })
            payload["delta"] = str(delta_path).replace("\\", "/")
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        else:
            print("[prepare] scene=%s task=%d field=%s key=%s state=%s gaps=%d out=%s"
                  % (args.scene, int(args.task), payload["field"], payload["key"],
                     payload["scene_state"], len(payload["scene_gaps"]),
                     payload["out"]))
        return 0
    except S.ServiceError as exc:
        print(json.dumps({"schema": "otv-runtime-resource-request/1",
                          "ok": 0, "status": exc.code,
                          "error": exc.code, "detail": exc.detail},
                         ensure_ascii=False, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
