"""Discover repeated Vorbis identification and setup pages, without reencoding."""
from paths import *
import struct,collections,statistics

def source():
    rows=json.loads((QA/'unchanged.json').read_bytes())
    org=json.loads((QA/'source.json').read_bytes())
    audio={k:org[k] for k,h in rows.items() if k.endswith('.ogg') and Path(k).stem==h}
    assert len(audio)==37428
    assert all(k.startswith('formal_data/media/') and k.count('/') in (3,5) for k in audio)
    return audio

def pages(buf):
    head=bytearray()
    patch=bytearray()
    start=0
    for i in range(2):
        if buf[start:start+5]!=b'OggS\0' or start+27>len(buf):return b'',b'',0
        n=buf[start+26]
        off=start+27+n
        end=off+sum(buf[start+27:off])
        if not n or end>len(buf) or buf[off:off+7]!=(b'\x01vorbis',b'\x03vorbis')[i]:return b'',b'',0
        if i:assert b'\x05vorbis' in buf[off:end]
        piece=bytearray(buf[start:end])
        for p in (14,22):
            patch.extend(piece[p:p+4])
            piece[p:p+4]=b'\x00'*4
        head+=piece
        start=end
    if start>=len(buf) or start>65535:return b'',b'',0
    return bytes(head),bytes(patch),start

def rebuild(head,patch,tail):
    if not head:return tail
    dst=bytearray(head)
    ix=0
    for i in range(2):
        for j in (14,22):
            dst[ix+j:ix+j+4]=patch[:4];patch=patch[4:]
        n=dst[ix+26]
        ix+=27+n+sum(dst[ix+27:ix+27+n])
    assert not patch and ix==len(head)
    dst+=tail
    return bytes(dst)

def survey():
    lower_priority()
    audio=source()
    stats=collections.Counter()
    heads=collections.Counter()
    serial=collections.Counter()
    bodies=collections.defaultdict(list)
    for k,n in audio.items():
        p=GAME/k if (GAME/k).is_file() else SRC/k
        raw=p.read_bytes()
        assert len(raw)==n and sha(raw)==Path(k).stem
        head,patch,start=pages(raw)
        assert rebuild(head,patch,raw[start:])==raw
        heads[(len(head),sha(head))]+=1
        serial[patch[:4]]+=1
        stats['setup']+=start
        stats['files']+=1
        stats['bytes']+=n
        stats['r05']+=int('/r05/' in k)
        stats['regular']+=int(bool(head))
        # Same audio payloads may use different Ogg page serial numbers.
        cursor=start
        payload=hashlib.sha256()
        while cursor+27<=len(raw) and raw[cursor:cursor+4]==b'OggS':
            nseg=raw[cursor+26]
            offset=cursor+27+nseg
            end=offset+sum(raw[cursor+27:offset])
            payload.update(raw[offset:end])
            cursor=end
        if cursor!=len(raw):
            stats['opaque_tail']+=1
            payload.update(raw[cursor:])
        bodies[(len(head),sha(head),payload.hexdigest())].append(n-start)
    stats['distinct_headers']=len(heads)
    stats['unique_size']=sum(size for size,_ in heads)
    stats['headers_over_1024']=sum(n for h,n in heads.items() if n>1024)
    stats['serials']=len(serial)
    stats['same_payload']=sum(len(l)-1 for l in bodies.values())
    stats['repeat_payload']=sum(sum(l[1:]) for l in bodies.values())
    print(stats)
    save_json(QA/'ogg-survey.json',dict(stats))
if __name__=='__main__':survey()
