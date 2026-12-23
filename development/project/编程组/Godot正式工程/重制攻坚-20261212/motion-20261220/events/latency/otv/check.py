"""Verify a one-member OTV transition delta without assembling or running a game."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

HERE=Path(__file__).resolve().parent
F=HERE.parents[2]
ROOT=next(p for p in F.parents if (p/"Galgame.md").is_file())
I=ROOT/"临时/Wingless-FullMotion-20261219/formal"
WORK=I/"events/latency"
NAME="formal/otv_full_stage_host.gd"
HOST=I/"events/candidate04/project"/NAME
ACTOR=F/"actors/project/formal/otv_character_stage.gd"
OUT=HERE/"project"/NAME
BEFORE="f53d7d57bdf266f4cb3b41bd36c12ebd8e9b7db520387a2ebcf315b05b5b9458"
CAST="cf96e14f850e2cc9aac7255e8d9ed55e53c5f6fd8bef2b25264d0ec620e6cff9"
ACTORS="4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667"
EVENTS="a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de"
PATCH=(
    (' if adoption==0.0:\n',
     ' if adoption!=0.0 and actors.has_method("begin_pose_pages"):actors.begin_pose_pages()\n if adoption==0.0:\n'),
    ('  if not adopted and t >= adoption:\n   captured_actors = actors.adopt_staged_logical()\n',
     '  if not adopted and t >= adoption:\n   if actors.has_method("set_pose_elapsed"):actors.set_pose_elapsed(elapsed)\n   captured_actors = actors.adopt_staged_logical()\n'),
    (' if not adopted:captured_actors=actors.adopt_staged_logical();_adopt_all(staged)\n',
     ' if not adopted:\n  if actors.has_method("set_pose_elapsed"):actors.set_pose_elapsed(elapsed)\n  captured_actors=actors.adopt_staged_logical();_adopt_all(staged)\n'),
)


def need(test,reason):
    if not test:
        raise RuntimeError(str(reason))


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def pinned(p,sha):
    need(p.is_relative_to(ROOT) and p.resolve(strict=True)==p,p)
    b=p.read_bytes()
    need(digest(b)==sha,p)
    return b


def transform(text,reverse=False):
    start=text.index("func _full_transition(")
    end=text.index("\nfunc ",start+1)
    part=text[start:end]
    for left,right in PATCH:
        old,new=(right,left) if reverse else (left,right)
        need(part.count(old)==1,old)
        part=part.replace(old,new)
    return text[:start]+part+text[end:]


def verify():
    need(ROOT.drive.upper()=="X:" and sys.dont_write_bytecode,"Use python -B on X")
    for name in ("TMP","TEMP","TMPDIR","LOCALAPPDATA","APPDATA","HOME","USERPROFILE","XDG_CACHE_HOME"):
        os.environ[name]=str((WORK/"temp").resolve(strict=True))
    sys.path.insert(0,str(I.parent/"gateway/parser"))
    from gdtoolkit.parser import parser
    seal=json.loads(pinned(F/"events/seals/r02.json",EVENTS))
    actors=json.loads(pinned(F/"actors/seals/r04.json",ACTORS))
    need(seal["files"][NAME]["sha256"]==BEFORE and actors["files"]["formal/otv_character_stage.gd"]["sha256"]==CAST,"owner changes")
    original=pinned(HOST,BEFORE)
    api=pinned(ACTOR,CAST).decode("utf8")
    need(all(api.count(f"func {s}")==1 for s in [
        "begin_pose_pages()->void:","set_pose_elapsed(seconds:float)->void:",
        "adopt_staged_logical()->Dictionary:","retire_display() -> void:"]),"actor API")
    need("_native_handoff=true" in api and "for table:Dictionary in [_actors,_staged,_outgoing_actors]:" in api,"cleanup contract")
    candidate=transform(original.decode("utf8"))
    need(transform(candidate,True).encode("utf8")==original,"extra changes")
    # The frozen host uses ";if" three times. gdtoolkit rejects this existing
    # Godot syntax at line 478. Inspect both copies with in-memory line breaks
    # while leaving the actual host byte-identical outside the three edits.
    for text in (original.decode("utf8"),candidate):
        legacy=[line for line in text.splitlines() if ";if " in line]
        need(len(legacy)==3 and all(line.startswith(" var ") or line.startswith("  var ") for line in legacy),"legacy forms")
        normalized="\n".join(line.replace(";if ","\n"+" "*(len(line)-len(line.lstrip()))+"if ") for line in text.splitlines())+"\n"
        need(parser.parse(normalized).data=="start","host syntax after legacy normalization")
    return candidate.encode("utf8")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    opts=cli.parse_args()
    solution=verify()
    if opts.write:
        OUT.parent.mkdir(parents=True,exist_ok=True)
        need(OUT.parent.resolve(strict=True)==OUT.parent and OUT.is_relative_to(HERE),"linked write")
        with OUT.open("xb") as file:
            file.write(solution)
    pinned(OUT,digest(solution))
    print("OTV",digest(solution),"actors:r04",ACTORS)
