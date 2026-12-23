"""Prepare a fresh OTV SE runtime using the reviewed normal r04 media and lifecycle."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SE_SOURCE_SHA = "ebd6acee5626205fd3372d3377bfa29a5d3bcc928628d244c3e3d738e32e5ec5"
MEDIA = Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\otv-20261121\se-normal-domain-r01\media")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def replace(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError("Changed OTV SE lifecycle anchor: " + anchor)
    return source.replace(anchor, replacement)


def lifecycle(source, mapping):
    init = '\tOtvUExec("otv_se_loop_profiles_r03.tjs");'
    source = replace(source, init, init + "\n\tOtvSeDomainRegister();")
    select = '\t\tvar lane = OtvSeStatus(0) == "play" ? 1 : 0;'
    check = '\t\tvar storage = OtvSeMediaStorage(loop, otvResourcePath(t.se_res));\n\t\tif(!Storages.isExistentStorage(storage)) return OtvSeError("se_storage_missing");'
    preflight = check.replace("OtvSeMediaStorage(loop, otvResourcePath(t.se_res))",
                             "OtvSeDomainMediaForTask(t, loop, otvResourcePath(t.se_res), id)")
    source = replace(source, check+"\n", "")
    source = replace(source, select, preflight+"\n"+select)
    restore = "row.path = OtvSeMediaStorage(loop, row.path);"
    source = replace(source, restore, "row.path = OtvSeDomainRestoreMedia(loop, row.path, ids[i]);")
    names = ",".join(f'"{cue}"=>"{row[0]}"' for cue,row in mapping.items())
    ids = ",".join(mapping)
    preamble = f"var OTV_SE_DOMAIN_ONESHOTS = %[{names}];\nvar OTV_SE_DOMAIN_IDS = [{ids}];\n"
    return preamble+(HERE/"se_exact.tjs").read_text("utf8")+"\n"+source


def prepare(runtime_dir, origins):
    """Verify all exact assets and stage only the overridden lifecycle source."""
    original = Path(origins["runtime"])/"otv_se_lifecycle.tjs"
    if digest(original)!=SE_SOURCE_SHA:
        raise ValueError("OTV SE lifecycle changed, rebase the scoped installation")
    mapping=json.loads((HERE/"media.json").read_text("utf8"))
    for track,(name,fingerprint) in mapping.items():
        source=MEDIA/name
        if digest(source)!=fingerprint or source.with_suffix(".wav.sli").exists():
            raise ValueError(f"Changed exact one-shot asset: {track}")
    target=Path(runtime_dir)/"otv_se_lifecycle.tjs"
    with target.open("x",encoding="utf8",newline="\n") as f:
        f.write(lifecycle(original.read_text("utf-8-sig"),mapping))
    return dict(resourceRoots={"seDomainOneShots":str(MEDIA)},source_sha256=SE_SOURCE_SHA,
                installed_sha256=digest(target),asset_count=len(mapping))

