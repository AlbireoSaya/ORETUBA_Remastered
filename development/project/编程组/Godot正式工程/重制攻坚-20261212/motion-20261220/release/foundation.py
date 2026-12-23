"""Immutable settings02 identity and explicit production input routes."""
import hashlib
import json
import os
import re
import stat
import sys
import unicodedata
from pathlib import Path

if not __debug__:
    raise SystemExit("Python -O is not supported")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
F = HERE.parent
G = F.parent
ROOT = next(p for p in F.parents if (p / "Galgame.md").is_file())
if ROOT.drive.upper() != "X:":
    raise SystemExit("This release has a fixed X: workspace")
GAME = ROOT / "成品/我们没有翅膀 重制版"
I = ROOT / "临时/Wingless-FullMotion-20261219/formal"
BASE = I / "base"
RUNS = I / "release"
for key in ("TEMP", "TMP", "TMPDIR"):
    os.environ[key] = str(RUNS)
PACK = "Wingless.pck"
DOC = "成品说明.md"
PIN = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
INDEX = "df03e26d59cf074dad75436dd569a9199f0316dee65276d16c8ee92b04a50627"
ORIGINAL = "bc971e010e0ae0ec8933e403cb8a5ba4c0586d627015e99db687ea7756e62fe5"
DATA = "39167563b6758fac35ffef9d92cddc0c71c7fc3113cf9195c2376659a69b74c3"
CONTROL = {PACK, DOC, "从RC01导入个人进度.cmd", "override.cfg", "wingless_display_1440.gd",
           "wingless_display_1440.pck"}
DIRS = {"formal_data", "licenses", "np-media", "prelude-source"}
MODULES = "identity actors voice events endings title options performance bridge resources".split()
OWNERS = {
    "bridge": ["formal/player.gd", "formal/presentation.gd"],
    "actors": ["formal/presentation_stage.gd", "formal/ota_original_stage.gd", "formal/otv_character_stage.gd",
               "formal/np_r10_presentation.gd", "formal/prelude_original_pictures.gd", "formal/otr_aya06_runtime.gd",
               "prelude_stage02_next.gd", "prelude_stage_03.gd", "prelude_stage_03_fill.gd",
               "prelude_stage_buru234_paper.gd", "prelude_stage_chapters_wide.gd", "prelude_stage_p01.gd",
               "prelude_stage_r03.gd", "prelude_stage_staff.gd", "prelude_stage_trans69.gd", "prelude_stage_zoom.gd"],
    "options": ["system/settings.gd", "formal/ui/preferences.gd"],
    "events": ["gallery/viewer.gd", "formal/otv_full_stage_host.gd"],
    "performance": ["formal/session.gd", "formal/vendor/execution_store.gd", "formal/unified_picture_store.gd", "formal/presentation_catalog.gd",
                    "formal/navigation_history.gd", "formal/player_storage.gd"],
}
EXTRA = {"resources": ["motion/asset_io.gd"], "title": ["routes/eyes/skin.gdshaderinc"]}
SIDES = {"resources": ["WinglessMotion.assets"], "voice": ["WinglessVoice.assets"]}
TEXT = {".gd", ".gdshader", ".gdshaderinc", ".inc", ".json", ".jsonl", ".tres", ".tscn", ".cfg"}
ALLOWED = TEXT | {".bin", ".png", ".webp", ".jpg", ".dat"}


def require(ok, msg):
    if not ok:
        raise ValueError(str(msg))


def version(label):
    require(re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", label), "invalid label")
    return relative(label)


def relative(name):
    require(type(name) is str and name == unicodedata.normalize("NFC", name), "invalid path")
    for part in name.split("/"):
        require(part and not part.startswith(".") and not part.endswith((".", " "))
                and not re.search(r'[<>:"\\|?*\x00-\x1f]', part) and "~" not in part
                and not os.path.isreserved(part) and part.strip() == part, f"invalid path {name!r}")
    return name


def plain(p, *, directory=False, single=False):
    require(p.is_absolute() and p.is_relative_to(ROOT) and p.resolve(strict=True) == p, p)
    node = p
    while node != ROOT:
        require(not node.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, node)
        node = node.parent
    require(p.is_dir() if directory else p.is_file(), p)
    if single:
        require(p.stat().st_nlink == 1, f"linked file: {p}")
    return p


def subdirectory(parent, name):
    plain(parent, directory=True)
    p = parent / relative(name)
    p.mkdir(exist_ok=True)
    return plain(p, directory=True)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(p):
    with plain(p).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def facts(p):
    h = digest(p)
    return {"bytes": p.stat().st_size, "sha256": h}


def canonical(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def emit(p, raw):
    plain(p.parent, directory=True)
    relative(p.name)
    with p.open("xb") as stream:
        require(stream.write(raw) == len(raw), p)
        stream.flush()
        os.fsync(stream.fileno())
    require(digest(plain(p, single=True)) == sha(raw), p)


def pinned(p, pin, *, shared=False):
    b = plain(p, single=not shared).read_bytes()
    require(sha(b) == pin, f"pin mismatch: {p}")
    return b


def index():
    rows = [json.loads(line) for line in pinned(BASE/"members.jsonl", INDEX).splitlines()]
    require(len(rows) == 655, "base member count")
    return {r["path"]: r for r in rows}


def relative_source(module, ref):
    require(module in MODULES, module)
    scope, name = ref.split("/", 1)
    require(scope in ("F", "I"), scope)
    return (F if scope == "F" else I) / module / relative(name)


def member(module, path, old):
    relative(path)
    require(module in MODULES and Path(path).suffix in ALLOWED, path)
    if path in old:
        require(path in OWNERS.get(module, ()), f"{module} cannot replace {path}")
    else:
        require(path == f"motion/{module}.gd" or path.startswith(f"motion/{module}/")
                or (module == "actors" and path.startswith("motion/faces/"))
                or path in EXTRA.get(module, ()), f"{module} does not own {path}")
    require(not re.search(r"(?i)(^|/)(tests?|qa|demo|probe|trace|debug|smoke|fixture)([._/-]|$)", path), path)
    b = plain(F/module/"project"/path).read_bytes()
    require(b and sha(b) != old.get(path, {}).get("sha256"), f"empty or unchanged: {path}")
    if Path(path).suffix in TEXT:
        text = b.decode("utf-8-sig")
        require("\0" not in text and not re.search(r"(?i)(?:\b[a-z]:[\\/]|file:///)", text), path)
        if path.endswith(".json"):
            json.loads(text)
        if path.endswith(".jsonl"):
            for row in text.splitlines():
                json.loads(row)
    return b


def create(module, label, keys, sidecars):
    old = index()
    used = set()
    files, extra = {}, {}
    for k in sorted(keys):
        b = member(module, k, old)
        require(k.casefold() not in used, f"duplicate input {k}")
        used.add(k.casefold())
        files[k] = {"sha256": sha(b), "bytes": len(b), "before": old.get(k, {}).get("sha256")}
    for value in sorted(sidecars):
        target, src = value.split("=", 1)
        require(target in SIDES.get(module, ()) and target not in extra, target)
        item = facts(relative_source(module, src))
        require(item["bytes"] > 0, src)
        extra[target] = {"source": src, **item}
    require(module in MODULES and (files or extra), "empty module")
    return {"format": "wingless-motion-seal/1", "module": module, "version": version(label),
            "base": PIN, "index": INDEX, "files": files, "sidecars": extra}


def verify(module, label, pin=None):
    require(module in MODULES, module)
    source = plain(F/module/"seals"/(version(label)+".json"), single=True)
    raw = source.read_bytes()
    if pin is not None:
        require(sha(raw) == pin, f"{module} seal hash mismatch")
    obj = json.loads(raw)
    args = [k+"="+v["source"] for k,v in obj["sidecars"].items()]
    actual = create(module, label, list(obj["files"]), args)
    require(canonical(actual) == raw, f"{module} source drift or noncanonical seal")
    return actual, sha(raw)


def seal_cli(args):
    m, label = args.module, version(args.label)
    if args.action == "seal":
        def listed(names):
            for name in names:
                lines = plain(F/m/relative(name)).read_text(encoding="utf-8-sig").splitlines()
                yield from (s for s in lines if s.strip())
        obj = create(m, label, args.file + list(listed(args.list)), args.sidecar + list(listed(args.sidecars)))
        folder = subdirectory(F/m, "seals")
        emit(folder/(label+".json"), canonical(obj))
    _, h = verify(m, label, getattr(args, "sha256", None))
    print(f"{m}:{label}:{h}")
