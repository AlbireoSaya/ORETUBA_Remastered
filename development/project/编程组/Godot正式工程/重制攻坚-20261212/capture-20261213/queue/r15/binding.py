"""Bind path aliases to immutable delivery records in this one batch."""
import importlib.util
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r14"))
from placement import EQueue, run, runtime
from dispatch import t, base, options, checks
from run import require

spec = importlib.util.spec_from_file_location("r15_delivery",HERE/"deliver.py")
named = importlib.util.module_from_spec(spec)
spec.loader.exec_module(named)
PIN = "b25ece338d8f358f8fa3a3c97776be8d8520e62aae25bf82885fd7d8c568d6d4"


def receipt(dest,row):
    file = dest/"delivery.json"
    named.plain(file)
    require(dest.resolve(strict=True)==dest and dest.name==row["take"]
            and named.digest(file)==row["delivery_sha256"],"Changed delivery receipt")
    meta = named.read(file)
    require(meta==row["delivery"] and meta["take"]==dest.name
            and meta["encode_sha256"]==row["encode_sha256"] and meta["segments"],
            "Unexpected delivery record")
    return meta


def bound(q,key,row,cache=None,full=False):
    require(q.state["batch"]==t.BATCH and row["volume"] in ("X","E")
            and row["phase"] in ("review","accepted","rejected") and not row.get("invalidated_by")
            and not row.get("running"),"Not a current published take")
    folder = q.folders[row["volume"]]
    q.verify_folder(folder)
    dest = folder/named.ident(row["take"])
    require(not any((other/dest.name).exists() for other in q.folders.values() if other!=folder),
            "Duplicate destination across volumes")
    meta = receipt(dest,row)
    if full:
        if row["phase"] in ("accepted","rejected"):
            decision = t.document(q.root/"reviews"/(row["take"]+".json"),row["review_sha256"])
            require(decision["take"]==row["take"] and decision["delivery_sha256"]==row["delivery_sha256"]
                    and decision["verdict"]==("pass" if row["phase"]=="accepted" else "rework"),
                    "Historical review mismatch")
        take = q.take(row)
        if row.get("external"):
            require(take.name==key==row["take"] and take.parent.name in
                    ("first-r01","refill-"+t.BATCH,"surge-"+t.BATCH),"Foreign adopted take")
        else:
            require(row["owner"]==t.BATCH and take.resolve(strict=True)==take,"Foreign recording")
        require(named.digest(take/"receipt.json")==row["receipt_sha256"]
                and named.read(take/"job.json")["job_id"]==key,"Wrong recording")
        movies = named.verify_existing(take,dest,named.checked(take,published=True),cache)
    else:
        movies = [named.resolve_movie(dest,part,cache) for part in meta["segments"]]
    return dict(zip((s["id"] for s in meta["segments"]),movies,strict=True))


def projected(q,movies,cache):
    """Only touch snapshot dictionaries, never persistent state or original receipts."""
    lookup = {}
    errors = {}
    output = []
    for movie in movies:
        key = movie["job"]
        if key not in lookup:
            try:
                lookup[key] = bound(q,key,q.rows[key],cache)
            except (OSError,RuntimeError,ValueError,KeyError,TypeError) as exc:
                errors[key] = str(exc)
                lookup[key] = {}
        actual = lookup[key].get(movie["id"])
        if actual is not None:
            output.append(dict(movie,path=str(actual)))
    return output,errors


def mapped_folder(folder,row):
    dest = folder/named.ident(row["take"])
    meta = receipt(dest,row)
    paths = {s["path"]:named.resolve_movie(dest,s) for s in meta["segments"]}
    require(len(paths)==len(meta["segments"]),"Repeated receipt path")

    class VerifiedPath(type(folder)):
        # The old reclamation code verifies the original receipt and digests
        # the published file again. Only its exact movie lookup is redirected.
        def __truediv__(self,name):
            if self==dest and name in paths:
                return paths[name]
            return super().__truediv__(name)
    return VerifiedPath(folder)

