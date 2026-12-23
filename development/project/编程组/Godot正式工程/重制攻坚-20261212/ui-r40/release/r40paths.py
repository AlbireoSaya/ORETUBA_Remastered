"""Locations and baseline identities for the r40 build and native checks."""
import hashlib, json, re, sys
from pathlib import Path

if not __debug__:
    raise SystemExit('Python assertions must be enabled.')
HERE = Path(__file__).resolve().parent
TASK = HERE.parent
ENGINE = TASK.parent
ROOT = next(p for p in HERE.parents if (p/'Galgame.md').is_file())
GAME = ROOT/'成品/我们没有翅膀 重制版'
RUNS = ROOT/'临时/r40native/release'
OLD = ROOT/'临时/翼重制后端-20261216/exec'
PACK = 'Wingless.pck'
R10 = OLD/'r10'/PACK
PIN = '41b7e3c45e5ae73dbf40a107d72429b47a6f0e157705a941abbf98257288e569'
BASE = {x['name']: x['sha256'].lower() for x in json.loads((RUNS.parent/'baseline-files.json').read_bytes())}
assert PIN == BASE[PACK]

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def name(value):
    assert re.fullmatch('[a-zA-Z0-9][-a-zA-Z0-9_]{0,63}', value)
    return value

def emit(path, data):
    with path.open('x', encoding='utf8', newline='\n') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')

def candidate(revision):
    if revision == 'r10':
        source, pin = R10, PIN
    else:
        folder = RUNS/name(revision)
        source = folder/PACK
        pin = json.loads((folder/'delta.json').read_bytes())['pck']
    assert source.resolve(strict=True) == source and digest(source) == pin
    return source, pin
