"""Resolve the single OGV for a J1 take. No directory scans or automatic drive fallback."""
import os
from pathlib import Path
import re
import stat

JOBS = Path(__file__).resolve().parents[7] / '临时/翼重制攻坚-20261212/J1'
SPILL = Path('E:/我们没有翅膀 重制版 - 全年龄分章录制/临时母带')


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _plain(path, *, leaf=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    _check(not (info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),
           'Redirected media location: ' + str(path))
    if leaf:
        _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'Linked or irregular master')
    else:
        _check(stat.S_ISDIR(info.st_mode), 'Expected directory: ' + str(path))
    return True


def _chain(folder):
    for item in (*reversed(folder.parents), folder):
        if not _plain(item):
            return False
    return True


def planned_path(out, volume):
    """Path for space checks. Missing output and master are allowed, links are never allowed."""
    out = Path(out)
    _check(out.is_absolute() and out != JOBS and out.is_relative_to(JOBS)
           and '..' not in out.parts and os.path.abspath(out) == str(out), 'Invalid J1 output')
    for name in out.relative_to(JOBS).parts:
        _check(not name.endswith((' ', '.')) and not re.search(r'[<>:"|?*\x00-\x1f]', name)
               and not re.fullmatch(r'(?:aux|con|prn|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?', name, re.I),
               'Reserved output component')
    _check(volume in ('X', 'E'), 'Unknown capture volume')
    _chain(out)
    folder = out if volume == 'X' else SPILL / out.name
    if volume == 'E':
        _check(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}', out.name), 'Unsafe spill take name')
    path = folder / 'record.ogv'
    if _chain(folder):
        _plain(path, leaf=True)
    return path


def capture_path(out, receipt, *, allow_missing=False):
    """Read a sealed receipt or validate an already reclaimed path. r01 is always local."""
    volume = receipt.get('capture_volume', 'X')
    path = planned_path(out, volume)
    if 'capture_volume' in receipt or 'capture_path' in receipt:
        _check('capture_volume' in receipt and receipt.get('capture_path') == str(path),
               'Master receipt path or volume mismatch')
    _check(_chain(Path(out)), 'Missing J1 take')
    present = _chain(path.parent) and _plain(path, leaf=True)
    _check(present or allow_missing, 'Missing master: ' + str(path))
    return path


def reserve_master(out, volume):
    """Only the worker creates the E take directory. Never reuse a prior take."""
    path = planned_path(out, volume)
    _check(_chain(Path(out)), 'Missing J1 take')
    if volume == 'E':
        for folder in (SPILL.parent, SPILL):
            folder.mkdir(exist_ok=True)
            _check(_chain(folder), 'Unable to verify spill directory')
        path.parent.mkdir()
    ensure_unused(out, volume, path)
    return path


def ensure_unused(out, volume, path):
    _check(planned_path(out, volume) == path and _chain(path.parent), 'Master parent changed')
    _check(not _plain(path, leaf=True), 'Refusing to overwrite an existing master')
    if volume == 'E':
        _check(not any(path.parent.iterdir()), 'Reserved spill directory changed')
