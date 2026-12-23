"""Non-shipping timing packs. No engine launch or save access."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

HERE = Path(__file__).resolve().parent
F = HERE.parent
I = F.parents[5] / "临时/Wingless-FullMotion-20261219/formal"
B = I / "base/project"
INDEX = I / "base/members.jsonl"
HUB = "system/hub.gd"
CANDIDATE = "0caa5ffbc6e50e7495c2dcf10a2e5f0fe4d29040ecacedcf1434f488e958185a"
PIN = "df03e26d59cf074dad75436dd569a9199f0316dee65276d16c8ee92b04a50627"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def before(source, marks):
    """One-based source lines in pinned scripts. No retiming of yields."""
    lines = source.splitlines(keepends=True)
    for line, tag in sorted(marks.items(), reverse=True):
        prefix = lines[line - 1]
        indent = prefix[:len(prefix) - len(prefix.lstrip("\t"))]
        assert indent and tag.isidentifier(), (line, tag)
        lines.insert(line - 1, indent + 'print("STARTUP01 ' + tag + ' %d" % Time.get_ticks_usec())\n')
    return ''.join(lines)


def overlay(optimized):
    data = INDEX.read_bytes()
    assert sha(data) == PIN
    members = {it['path']:it['sha256'] for it in map(json.loads, data.splitlines())}
    patch = {}
    def base(key):
        raw = (B / key).read_bytes()
        assert sha(raw) == members[key] and b"STARTUP01" not in raw
        return raw.decode()

    key = "formal/title_startup.gd"
    patch[key] = before(base(key), {
        32:"enter",39:"title_ready",76:"player_request",185:"group_launched",
        202:"staging",203:"staged",319:"install",345:"attach",346:"attached",
    }).encode()

    key = "formal/ui/title_menu.gd"
    p = before(base(key), {79:"art_begin",90:"background",93:"mist",149:"rings",154:"title_audio"})
    p = p.replace('\t_busy[index] = busy\n', '\t_busy[index] = busy\n\tprint("STARTUP01 ring%d_%d %d" % [index, int(busy), Time.get_ticks_usec()])\n')
    p = p.replace('.title_install(self)\n', '.title_install(self)\n\tprint("STARTUP01 art_end %d" % Time.get_ticks_usec())\n')
    assert p.count("STARTUP01 ") == 7
    patch[key] = p.encode()

    key = "formal/main_opening_preparation.gd"
    p = before(base(key), {77:"dispatch",95:"join"})
    # One log line per completed task, no data shared across threads.
    p = p.replace('\tif part == Part.MEDIA_INDEX:\n','\tvar qa_started := Time.get_ticks_usec()\n\tif part == Part.MEDIA_INDEX:\n')
    p = p.replace('\t\tdata.build(root)\n','\t\tdata.build(root)\n\tprint("STARTUP01 worker%d %d %d" % [part, Time.get_ticks_usec(), qa_started])\n')
    assert p.count("qa_started") == 2
    patch[key] = p.encode()

    key = "formal/ui/player_ui.gd"
    patch[key] = before(base(key), {
        70:"ui_begin",82:"fx",85:"gallery",87:"gallery_ready",137:"reader",
        138:"preferences",145:"hub",152:"ui_end",224:"slot_scan",234:"scan_ready",
    }).encode()

    p = base(HUB)
    if optimized:
        raw = (HERE / "project" / HUB).read_bytes()
        assert sha(raw) == CANDIDATE
        p = raw.decode()
    patch[HUB] = before(p, {
        430:"rank_begin",468:"rank_end",512:"continue",513:"ranked",
        (519 if optimized else 520):"open", (520 if optimized else 521):"opened",
        (537 if optimized else 527):"focus", (538 if optimized else 528):"restore",
    }).encode()
    return patch


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("--optimized", action="store_true")
    parser.add_argument("--pack", action="store_true")
    args = parser.parse_args()
    if not __debug__ or not sys.dont_write_bytecode:
        raise SystemExit("Use python -B without -O")
    assert all(Path(os.environ[k]).resolve() == I / "startup" for k in ["TEMP", "TMP", "TMPDIR"])
    patches = overlay(args.optimized)
    print({key:sha(raw) for key, raw in patches.items()})
    if args.pack:
        sys.path.insert(0, str(F / "release"))
        from motion_pack import diagnostic
        packed = diagnostic("startup", args.label, patches)
        print(packed.relative_to(I), sha(packed.read_bytes()))
