"""Resolve explicit NP product exclusions against project delivery provenance."""
import csv
import json
from collections import defaultdict
from pathlib import Path, PurePosixPath

SCOPE_PATH=Path("编程组/统一素材索引/np-product-scope.json")
HANDOFF_PATH=Path("资源组/交接编程组/素材库到统一名.tsv")


def read_scope(project):
    path=Path(project)/SCOPE_PATH
    return json.loads(path.read_bytes()) if path.is_file() else {}


def normalized(path):
    return str(path).replace("\\", "/").casefold()


def excluded_payload_names(project):
    """Only NP-owned names or delivery paths with exclusively excluded owners."""
    scope=read_scope(project)
    suffixes={"image":(".png",".jpg",".jpeg",".webp"),"audio":(".ogg",".wav",".mp3",".flac",".m4a")}
    known=scope.get("excluded_gallery_addresses", [])+scope.get("excluded_audio_addresses", [])
    protected=set(scope.get("protected_basename_stems", []))
    denied=set()
    bare=set()
    for item in known:
        if item["source"]!="NP" or item.get("gallery_only"):
            continue
        for suffix in suffixes[item["kind"]]:
            stem=item["name"].casefold()
            if stem.endswith(suffix):
                stem=stem.removesuffix(suffix)
            denied.add(f"np_{stem}{suffix}")
            if stem not in protected and "protected_basename_stems" in scope:
                bare.add(stem+suffix)
    if not denied:
        return frozenset()
    owned=defaultdict(set)
    handoff=Path(project)/HANDOFF_PATH
    with handoff.open(encoding="utf-8-sig",newline="") as source:
        rows=csv.reader(source,delimiter="\t")
        next(rows,None)
        for row in rows:
            if len(row)>=8 and row[7]:
                owned[normalized(row[7])].add((row[0].casefold(),row[2].casefold()))
    withheld={path for path, owners in owned.items()
              if owners and all(source=="np" and name in denied for source,name in owners)}
    used_by_retained={PurePosixPath(path).name for path,owners in owned.items()
                     if any(source!="np" or name not in denied for source,name in owners)}
    return frozenset((denied|bare|{PurePosixPath(path).name for path in withheld})-used_by_retained)


def excludes_story_asset(relative, names):
    path=PurePosixPath(normalized(relative))
    return len(path.parts)>=2 and path.parts[0]=="story_assets" and path.name in names



def find_excluded_story_asset(game, names):
    if not names:
        return None
    game=Path(game)
    return next((p for p in (game/"story_assets").rglob("*")
                 if p.is_file() and excludes_story_asset(p.relative_to(game).as_posix(),names)),None)
