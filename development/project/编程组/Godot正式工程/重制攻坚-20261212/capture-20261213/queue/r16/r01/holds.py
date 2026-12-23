"""r16.1. Pin two pending 198 recordings and suspend 032 until the visual review."""
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import repairs
from repairs import p,run,t

PENDING={
    "common-198":("6429de9891",
        "6449f585c02de43440d9adb3537809db03e716f1ad8acfa6baefe9752dc507e9",
        "e7b19f976af3dc381ba67850052d400b1ed4f4178339d5704f7839cb89a11e5d",
        "34423f6beca8937e9cae67abb5fd94ff64658de43339d48b2fe013fbf6605141"),
    "common-198-alt-555":("b60e87a59c",
        "253d2cb3ce6086fcc364fb65f291ea1bd103ac66a4e46a15e77da4aa37d1e83e",
        "b597221546330632a7646b727056c2f5a8b88740cde84da534cf05f6feb0df90",
        "b2b8fb8561cf1f61a9b20cff9aa8046614e217ff8381dd5ea1165a9a94dd6a47"),
}

catalogue=p.catalogue


def reviewed_scope():
    plan=catalogue()
    plan["jobs"]["common-032"]["group"]="age_and_background_pending"
    for key,(suffix,digest,receipt,timeline) in PENDING.items():
        path=run.PROD/"inputs"/(digest+".json")
        plan["jobs"][key]=dict(sha=digest,input=str(path),entry=t.document(path,digest)["entry"],
            old_phase="encode",group="background_pending",delivers=[key],
            take=str(run.PROD/"takes"/(key+"-"+suffix)),timeline_sha256=timeline,receipt_sha256=receipt)
    return plan


def install():
    p.catalogue=reviewed_scope

