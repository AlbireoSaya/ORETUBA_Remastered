"""Verify contiguous changes, including exact ECFG encoding, against the immutable H8 r02 reference."""
from title_patch import *
import mmap

def fallback():
    backup=PARENT/PCK
    plain(backup)
    require(backup.resolve(strict=True)==backup and not backup.samefile(DEST/PCK)
            and digest(backup)==PIN and baseline()[PCK]==PIN,"No verified rollback candidate")
    return {"path":str(backup),"sha256":PIN,"bytes":backup.stat().st_size,"separate_from_live":True}

def verify():
    report=check(JOB/PCK)
    require(report==read(JOB/"delta.json"),"Title report differs")
    old,new=report["old_length"],report["new_length"]
    offset,record=report["config_offset"],report["directory_length_offset"]
    require((old,new)==(907,843) and 112<offset<offset+old<record,"Invalid slot")
    with (PARENT/PCK).open("rb") as f1,(JOB/PCK).open("rb") as f2, \
            mmap.mmap(f1.fileno(),0,access=mmap.ACCESS_READ) as first, \
            mmap.mmap(f2.fileno(),0,access=mmap.ACCESS_READ) as second:
        h=hashlib.sha256()
        for start,end in [(0,offset),(offset+old,record),(record+24,len(first))]:
            for pos in range(start,end,1048576):
                stop=min(end,pos+1048576)
                require(first[pos:stop]==second[pos:stop],"Out-of-scope binary update")
        prior=first[offset:offset+old]
        src_name=SOURCE.read_text(encoding="utf-8").split('config/name="',1)[1].split('"',1)[0]
        encoded=src_name.encode()
        require(len(encoded)==40 and src_name==TITLE and
                prior[8:35]==b"\x17\0\0\0application/config/name","Bad setting")
        # Independent encoding for this exact revision: first key is a text Variant.
        payload=prior[:35]+struct.pack("<III",48,4,40)+encoded+prior[151:]
        require(len(payload)==new and second[offset:offset+old]==payload+bytes(64),"Wrong binary title content")
        meta=struct.pack("<Q",new)+hashlib.md5(payload).digest()
        require(second[record:record+24]==meta,"Wrong entry hash")
        for start,end,insert in [(0,offset,payload+bytes(64)),(offset+old,record,meta),(record+24,len(first),b"")]:
            h.update(memoryview(first)[start:end])
            h.update(insert)
        require(h.hexdigest()==report["pck"],"In-memory rebuild drift")
    raw=pack.recipe()[4].bundle(JOB/PCK,report["pck"])
    refs={n:[v.strip() for v in b.splitlines() if b'project.binary' in v] for n,b in raw.items()
          if n.endswith(".gd") and b"project.binary" in b}
    require(len(refs)==4 and all(b'FileAccess.file_exists("res://project.binary")' in line
            for lines in refs.values() for line in lines),"Unexpected project.binary consumer")
    require(not any(b"application/config/name" in b or b"window_set_title" in b or b"get_window().title" in b
                    for n,b in raw.items() if n.endswith(".gd")),"Runtime title override")
    return {"delta":digest(JOB/"delta.json"),"pck":report["pck"],"title":TITLE,"profile":PROFILE,
            "settings":12,"unchanged_settings":11,"unchanged_offsets":len(raw),"unchanged_resources":len(raw)-1,
            "zero_padding":64,"only_changed_ranges":[[offset,offset+old],[record,record+24]],
            "runtime_existence_checks":sorted(refs),"rollback":fallback()}

if __name__=="__main__":
    result=verify()
    save(JOB/"rebuild.json",result)
    print(result)
