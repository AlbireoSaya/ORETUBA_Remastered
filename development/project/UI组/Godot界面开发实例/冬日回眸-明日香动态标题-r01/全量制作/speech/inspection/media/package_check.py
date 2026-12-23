"""Inspect our own unencrypted standalone Godot package. No extraction. Decode only the three admitted ASU02 portraits and their local face patches."""
from inputs import *
from PIL import Image
import ast, wave, re

BASE = T/"speech/release"
COMBO = BASE/"combo"
GAME = S.parents[2]
PROJECT = S/"project"


def portraits():
    book=read(A/"catalog/index.json")
    portraits={r["id"]:r for r in book["portraits"]}
    motion={r["id"]:r for r in read(A/"portraits/index.json")["portraits"]}
    events={r["id"]:r for r in book["cg"]}
    cg=read(A/"cg/index.json")["items"]
    check(len(portraits)==len(motion)==1667 and portraits.keys()==motion.keys(),"portrait keys")
    check(len(events)==len(cg)==242 and events.keys()==cg.keys(),"event keys")
    labels={}
    for k,r in motion.items():
        check(all(r[field]==portraits[k][field] for field in r.keys()&portraits[k].keys()),k+" portrait metadata")
    for k,r in cg.items():
        check(all(r[f]==events[k][f] for f in ["sha256","group","mode","size","variant"]),k+" event identity")
        if r["actor"]!=events[k]["actor"]:
            labels[k]=[events[k]["actor"],r["actor"]]
    lids=read(A/"faces/lids.json")
    check(all(portraits[k]["actor_id"]==portraits[v[0]]["actor_id"] for k,v in lids.items()),"lid donor")
    voice=read(A/"voices/index.json")
    speech=read(COMBO/"motion/faces/speech.json")
    silent={k for k,v in portraits.items() if v["actor_id"] not in voice}
    exc={k:v["facial"]["occlusion"] for k,v in motion.items() if k not in speech}
    check(exc=={"portrait:asu09":"mask","portrait:hiy08":"foam","portrait:kur04":"mask","portrait:ten03":"mask"} and
          not (speech.keys()-portraits.keys()) and all(motion[k]["facial"]["mouth_evidence"]=="occluded_or_prop" for k in exc),"speech exceptions")
    check(len(silent)==10 and not silent.intersection(exc),"silent")
    return dict(portrait_pairs=len(portraits),event_pairs=len(cg),event_actor_labels_catalog_then_motion=labels,
                same_character_lid_pairs=len(lids),speech_profiles=len(speech),occluded_source_mouth=exc,
                silent_portrait_ids=sorted(silent),voiced_with_profile=len(speech)-len(silent),
                ids_not_in_speech_and_silent=len(set(exc)&silent))


def title_and_classroom():
    routes=E.parent/"十四景"
    titles={d["dest"]:ROOT/d["src"] for d in read(routes/"原画来源.json")+[read(routes/"四人图来源.json")]+
            read(routes/"小鸠表情来源.json")+read(routes/"表情差分来源.json")}
    for key,stem in [("asuka","ASU20__background-c9b9b35c68b2c03c_1"),("summer","ASU21__cg-cbb574a0cdad6d83_1"),
                     ("summer_a","ASU21A__cg-37ec814d9e0254bf_1"),("summer_b","ASU21B__cg-9ef2e727141419b6_1")]:
        titles["res://art/"+key+".png"]=GAME/"素材超分"/(stem+".png")
    check(len(titles)==23,"title art")
    full={"res://art/actor/background/bg41.png":GAME/"素材超分/bg41__background-87105c398ea3376c_1.png"}
    store=GAME/"资源组/美术统一_超分/立绘"
    for key in ["asu02","asu02j"]:
        full["res://art/actor/face/"+key+".png"]=store/(key+".png")
    raw={}
    for uri,path in {**titles,**full}.items():
        check(path.resolve().is_relative_to(GAME) and path.suffix.lower()==".png",path)
        expected=sha(path)
        check(expected==sha(local(uri)),uri)
        raw[uri]=dict(original=path.relative_to(ROOT).as_posix(),sha256=expected)
        time.sleep(.03)
    parts={}
    cat={r["id"]:r for r in read(A/"catalog/index.json")["portraits"]}
    for key,ext,x,y in [("asu02c","_face",300,144),("asu02n","_face",300,144),("asu02a","_fringe",346,190)]:
        src=store/(key+".png")
        row=cat["portrait:"+key]
        check(row["eligible"] and row["sha256"]==sha(src) and row["actor_id"]=="asu",key)
        uri="res://art/actor/face/"+key+ext+".png"
        with Image.open(src) as a,Image.open(local(uri)) as b:
            check(a.mode==b.mode=="RGBA" and a.crop((x,y,x+b.width,y+b.height)).tobytes()==b.tobytes(),uri)
            parts[uri]=dict(source=src.relative_to(ROOT).as_posix(),xywh=[x,y,b.width,b.height],
                            original_sha256=row["sha256"],sha256=sha(local(uri)))
    gd=PROJECT/"actor/voice/asuka_curve.gd"
    values=ast.literal_eval(gd.read_text("utf-8-sig").split("const VALUES := ")[1].split("]")[0]+"]")
    check(values==read(A/"voices/asu.json") and len(values)==1251,"classroom curve")
    check(read(A/"voices/index.json")["asu"]["audio"]=="res://actor/voice/asuka.wav","classroom take")
    return dict(title_png=len(titles),classroom_png=len(full)+len(parts),classroom_contour_points=len(values),
                original_sha_equal=raw,rgba_pixels_equal=parts)


def packets(data,package):
    # Require all complete Vorbis packets, including the three headers, in order in Godot's byte arrays.
    i=0;cursor=0;pkt=b"";count=0;eos=False
    while data[i:i+4]==b"OggS":
        check(not eos,"unexpected Ogg stream")
        eos=bool(data[i+5]&4)
        n=data[i+26]
        sizes=data[i+27:i+27+n]
        i+=27+n
        for val in sizes:
            pkt+=data[i:i+val]
            i+=val
            if val<255:
                tag=struct.pack("<II",31,len(pkt))+pkt
                off=package.find(tag,cursor)
                check(off>=0,"missing imported packet "+str(count))
                cursor=off+len(tag)
                pkt=b""
                count+=1
    check(eos and pkt==b"" and count>=3 and len(data)-i in (0,14),"Vorbis end")
    return dict(vorbis_packets_in_sequence=count,source_extra_bytes_after_eos=len(data)-i)


def inspect_pack(pkg,addition=False):
    pins=pinned()
    baseline=read(BASE/"baseline.json")
    overlay=read(BASE/"overlay.json")
    check(overlay["raw"]==baseline["assets"]==read(HERE/"assets.json")["archive_sha256"],"shared asset identity")
    check(os.path.samefile(BASE/"Windows/AsukaMotion.assets",W/"AsukaMotion.assets"),"shared package")
    if not addition:
        check(sha(pkg)==pins[pkg]==baseline["pack"],"base PCK")
    media={}
    tables={}
    with pkg.open("rb") as f:
        magic,version,major,minor,patch,flags,start,tail=struct.unpack("<4sIIIIIQQ",f.read(40))
        check((magic,version,flags)==(b"GDPC",4,2),"only our unencrypted PCK v4")
        f.seek(tail)
        files={}
        for i in range(struct.unpack("<I",f.read(4))[0]):
            name=f.read(struct.unpack("<I",f.read(4))[0]).rstrip(b"\0").decode()
            offset,size,md5,fl=struct.unpack("<QQ16sI",f.read(36))
            check(fl==0 and name not in files and start+offset+size<=tail,name)
            files[name]=(start+offset,size)
        def get(name):
            pos,length=files[name]
            f.seek(pos)
            return f.read(length)
        for k in files:
            if k.endswith(".json") and k.startswith("motion/"):
                digest=hashlib.sha256(get(k)).hexdigest()
                if k=="motion/faces/speech.json" and addition:
                    check(digest==sha(COMBO/k),k)
                else:
                    check(digest==pins[PROJECT/k]==sha(COMBO/k)==sha(PROJECT/k),k)
                tables[k]=digest
            if not k.endswith((".wav.import",".ogg.import",".png.import")):
                continue
            rel=k[:-7]
            path=PROJECT/rel
            original=(COMBO/rel).read_bytes()
            h=hashlib.sha256(original).hexdigest()
            check(h==pins[path]==sha(path)==baseline["inputs"][rel],k)
            target=get(k).decode().split('path="res://')[-1].split('"')[0]
            check(target.startswith(".godot/imported/") and ".." not in target,target)
            converted=get(target)
            check(converted==(COMBO/target).read_bytes(),target)
            tags=(COMBO/target).with_suffix(".md5").read_text()
            for b,key in ((original,"source"),(converted,"dest")):
                value=hashlib.md5(b,usedforsecurity=False).hexdigest()
                check(key+'_md5="'+value+'"' in tags,k+" import pair")
            rec=dict(sha256=h,packed_file=target,packed_sha256=hashlib.sha256(converted).hexdigest())
            if rel.endswith(".ogg"):
                rec.update(packets(original,converted))
            if rel.endswith(".wav"):
                with wave.open(str(path),"rb") as wav:
                    check(wav.getnchannels()==1 and wav.getframerate()==44100 and wav.getsampwidth()==2,k)
                    pcm=wav.readframes(wav.getnframes())
                    check(converted.find(pcm)>=0,k+" PCM")
                    rec["pcm_samples_in_sequence"]=wav.getnframes()
            media[rel]=rec
    counts=Counter(Path(k).suffix for k in media)
    check(counts=={".ogg":32,".wav":2,".png":36} and len(tables)==40+int(addition),"counts")
    check({v["audio"][6:] for v in read(A/"voices/index.json").values()}==
          {k for k in media if k.endswith((".ogg",".wav"))},"audio set")
    return dict(pck_sha256=sha(pkg),godot_version=[major,minor,patch],embedded_entries=len(files),
                import_counts=dict(counts),tables=tables,media=media)


def main():
    speech=COMBO/"motion/faces/speech.json"
    check(sha(speech)==sha(Q/"project/motion/faces/speech.json")==read(BASE/"overlay.json")["overlay"]["motion/faces/speech.json"],"speech overlay")
    result=dict(links=portraits(),stage=title_and_classroom(),speech_sha256=sha(speech),
                baseline=inspect_pack(W/"AsukaMotion.pck"))
    save("package.json",result)
    print("Matched source and standalone imports",result["baseline"]["import_counts"])


if __name__=="__main__":
    main()
