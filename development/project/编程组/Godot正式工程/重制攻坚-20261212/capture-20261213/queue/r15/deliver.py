"""Copy a verified set into a fresh directory. Never overwrite a media file."""
from hashlib import file_digest
import json
import os
import stat
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def ident(value):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,100}", value), f"Bad identifier: {value}")
    return value


def checked(take, *, published=False):
    job, result = read(take / "job.json"), read(take / "encode.json")
    expected = {ident(s["id"]): s for s in job["output_segments"]}
    rows = result["segments"]
    require(result["pck"] == job["release_pck_sha256"]
            and result["master_sha256"] == read(take / "receipt.json")["capture_sha256"]
            and result["production_sha256"] == digest(take / "production.json"), "Wrong recording or package")
    require(result["ok"] is True and rows and len(expected) == len(rows)
            and set(expected) == set(job["delivers"]) == {s["id"] for s in rows}, "Segment mismatch")
    for segment in rows:
        key = segment["id"]
        path = take / segment["path"]
        require(path.resolve() == take / "segments" / key / "clip.mp4", "Unexpected source path")
        require(segment["frames"] > 0 and segment["bytes"] > 0, "Invalid size")
        if not published or os.path.lexists(path):
            require(plain(path).st_size == segment["bytes"], "Source size changed")
        require(re.fullmatch("[0-9a-f]{64}", segment["sha256"]), "Missing segment SHA-256")
        require(segment["kind"] == expected[key]["kind"], "Unexpected segment kind")
        qa = path.parent / "qa.json"
        require(segment["audio_samples"] == 800 * segment["frames"]
                and digest(qa) == segment["qa_sha256"] and read(qa)["qualified"] is True
                and read(qa)["clip_sha256"] == segment["sha256"], "Missing or changed media checks")
    return rows


def filename(part):
    """The complete formal title is retained, including every variant suffix."""
    title = part["title"]
    require(isinstance(title,str) and not re.search(r'[\x00-\x1f<>:"/\\|?*]',title)
            and title==title.rstrip(". "),"Unsafe formal title")
    if part["kind"]=="story":
        match = re.fullmatch(r"(共通[1-9][0-9]*) (.+)",title)
        require(match,"Unexpected common title")
        name = f"[{match[1]}] {match[2]}.mp4"
    else:
        match = re.fullmatch(r"本篇 OP([1-9][0-9]*)",title)
        require(part["kind"]=="op" and match,"Unexpected film title")
        name = f"[OP] 本篇{match[1]}.mp4"
    require(len(name.encode("utf-16-le"))<=510,"Filename too long")
    return name


def legacy(part):
    title = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", part["title"])[:58].rstrip(". ")
    return ident(part["id"])+" "+title+".mp4"


def plain(path):
    info = path.lstat()
    require(path.resolve(strict=True)==path and stat.S_ISREG(info.st_mode) and info.st_nlink==1
            and not getattr(info,"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "Linked or redirected file: "+path.name)
    return info


def token(path):
    info = plain(path)
    return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns


def resolve_movie(dest,part,cache=None):
    """An old receipt may point to its exact new name. New receipts cannot move backwards."""
    old,new = legacy(part),filename(part)
    require(part["path"] in (old,new) and dest.resolve(strict=True)==dest,"Invalid delivery path")
    original,renamed = dest/old,dest/new
    was,now = os.path.lexists(original),os.path.lexists(renamed)
    require(was!=now and (now or part["path"]==old),"Missing or conflicting delivered movie: "+new)
    movie = renamed if now else original
    before = token(movie)
    require(before[2]==part["bytes"]>0 and re.fullmatch("[a-f0-9]{64}",part["sha256"]),
            "Invalid delivered size or digest")
    stamp = (before,part["sha256"])
    if cache is None or cache.get(movie)!=stamp:
        require(digest(movie)==part["sha256"] and token(movie)==before,"Delivered movie changed")
        if cache is not None:
            cache[movie]=stamp
    return movie


def metadata(take,rows,naming):
    titles = {s["id"]:s["title"] for s in read(take/"job.json")["output_segments"]}
    meta = dict(take=take.name,encode_sha256=digest(take/"encode.json"),segments=[])
    for row in rows:
        part = dict(row,title=titles[row["id"]])
        part["path"] = naming(part)
        meta["segments"].append(part)
    names = [s["path"].casefold() for s in meta["segments"]]
    require(len(names)==len(set(names)),"Duplicate output name")
    return meta


def verify_existing(take,dest,rows,cache=None):
    require(dest.is_absolute() and dest.name==take.name and dest.resolve(strict=True)==dest,"Wrong directory")
    receipt = dest/"delivery.json"
    plain(receipt)
    actual = read(receipt)
    require(actual==metadata(take,rows,filename) or actual==metadata(take,rows,legacy),
            "Existing destination differs")
    return [resolve_movie(dest,s,cache) for s in actual["segments"]]


def publish(take,dest):
    require(take.is_absolute() and dest.is_absolute() and dest.name==take.name, "Take mismatch")
    require(dest.resolve()==dest, "Redirected destination")
    existing = os.path.lexists(dest)
    rows = checked(take,published=existing)
    if existing:
        verify_existing(take,dest,rows)
        return
    meta = metadata(take,rows,filename)
    stage = dest.parent / (".writing-" + uuid4().hex)
    stage.mkdir()
    for source,output in zip(rows,meta["segments"]):
        path = stage/output["path"]
        require(shutil.disk_usage(stage).free>=output["bytes"]+(5<<30),"Delivery space low")
        with (take/source["path"]).open("rb") as src,path.open("xb") as dst:
            shutil.copyfileobj(src,dst,2<<20)
        require(path.stat().st_size==output["bytes"] and digest(path)==output["sha256"],"Copy drift")
    with (stage/"delivery.json").open("x",encoding="utf8") as out:
        json.dump(meta,out,ensure_ascii=False,indent=2)
        out.write("\n")
    require(not os.path.lexists(dest),"Destination appeared during publication")
    stage.rename(dest)  # Windows MoveFile semantics, never replace.


if __name__=="__main__":
    require(len(sys.argv)==3,"Expected take and destination")
    publish(Path(sys.argv[1]),Path(sys.argv[2]))

