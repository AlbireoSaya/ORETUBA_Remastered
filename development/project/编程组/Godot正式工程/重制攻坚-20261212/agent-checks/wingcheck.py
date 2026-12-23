"""All input paths are workspace-local and opened read-only."""
from __future__ import annotations

import hashlib
import json
import os
import runpy
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath
from typing import Any, TypedDict

from desktop import HOST, HERE, ROOT

HOST_API = runpy.run_path(str(HOST))
BACKEND = HERE.parent / "backend-20261216"
CURRENT_PROFILE = HERE.parent / "backend-20261218" / "r10.json"
CURRENT_OVERLAY = CURRENT_PROFILE.parent / "project"
RELEASE = runpy.run_path(str(BACKEND / "release.py"))
DEFAULT = RELEASE["GAME"]
digest = RELEASE["digest"]
sha = lambda data: hashlib.sha256(data).hexdigest()


class ScriptFile(TypedDict):
    source: str
    scene: str
    file: str
    sha256: str


class Problem(TypedDict):
    rule: str
    location: str


def child(root: Path, name: str) -> Path:
    # Reject absolute/reset paths, NTFS streams, parent traversal and reparse points.
    path = PureWindowsPath(name)
    if path.anchor or not path.parts or ".." in path.parts or ":" in name:
        raise ValueError("Unsafe relative path")
    result = (root / name).resolve(strict=True)
    if not result.is_relative_to(root.resolve(strict=True)) or result != root / name:
        raise ValueError("Input is redirected")
    return result


def local(path: str | None, fallback: Path) -> Path:
    value = Path(path) if path else fallback
    return HOST_API["workspace_path"](ROOT / value)


def pairs(items):
    data = dict(items)
    if len(data) != len(items):
        raise ValueError("Duplicate JSON key")
    return data


def parse(data: bytes) -> Any:
    return json.loads(data, object_pairs_hook=pairs)


@dataclass
class Check:
    game: Path = DEFAULT
    profile: Path = CURRENT_PROFILE
    overlay: Path = CURRENT_OVERLAY
    pack: Path | None = None
    selected: set[str] = field(default_factory=set)
    problems: list[Problem] = field(default_factory=list, init=False)
    counts: dict[str, Any] = field(default_factory=dict, init=False)
    pins: dict = field(init=False)

    def __post_init__(self):
        self.pins = parse(self.profile.read_bytes())
        if self.pins["schema"] != "wingless-checks/1":
            raise ValueError("Invalid profile schema")
        self.data = child(self.game, "formal_data")

    def require(self, ok: bool, code: str, location: str):
        if not ok:
            self.problems.append({"rule": code, "location": location})

    def index(self, name: str) -> dict:
        data = child(self.data, name).read_bytes()
        self.require(sha(data) == self.pins["indexes"][name], "index.sha256", name)
        return parse(data)

    def document(self, folder: str, name: str, expected: str) -> dict:
        path = child(child(self.data, folder), name)
        data = path.read_bytes()
        self.require(sha(data) == expected, "file.sha256", f"{folder}/{name}")
        return parse(data)


def restrict_writes(output: Path):
    """Prevent this worker and imported Python validators from modifying any input."""
    import sys
    def audit(event, args):
        if event == "open":
            flags = args[2]
            if isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                if not Path(args[0]).resolve().is_relative_to(output) or not flags & os.O_EXCL:
                    raise PermissionError("Only new report files in the isolated run are writable")
        elif event in {"os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.link", "os.symlink",
                       "os.chmod", "os.truncate", "os.utime", "subprocess.Popen", "os.system"}:
            raise PermissionError("Read-only worker")
    sys.addaudithook(audit)
