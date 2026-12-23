"""Replace mutable candidate files without writing through inherited hardlinks."""
import filecmp
import os
from pathlib import Path
import shutil
import tempfile


def write_candidate_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".candidate-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)  # this invocation's new temporary file only


def copy_candidate_file(source, target):
    source, target = Path(source), Path(target)
    if target.is_file() and target.stat().st_nlink == 1 and filecmp.cmp(source, target, shallow=False):
        return "reused"
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".candidate-", dir=target.parent)
    os.close(fd)
    try:
        shutil.copy2(source, name)
        os.replace(name, target)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return "copied"
