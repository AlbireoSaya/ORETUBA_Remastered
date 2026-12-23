"""Build immutable 50 Hz voice data from the local formal installation on X."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import base64
import argparse
import ctypes
import json
import hashlib
import os
import struct
import time
import sys

import numpy as np
from envelope import DATA, STAGE, HERE, ROOT, HZ, RATE, curve, decode, require, unpack, FFMPEG
from inventory import select, NAMES, SOURCES, MEDIA, RATING, PRE

ASSETS = HERE/'project/motion/voice'
ACTORS = list(NAMES)
RECORD = struct.Struct('<32sIHBB')
HEADER = struct.Struct('<8sII16s')
MAGIC = b'WNGVCE01'
SIGNATURE = hashlib.sha256(('\n'.join(ACTORS+SOURCES)).encode()).digest()[:16]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()


def emit(path,blob):
    if path.exists():
        require(path.read_bytes()==blob, 'refusing to overwrite '+str(path))
    else:
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb') as handle:
            handle.write(blob)


def ordinary(directory):
    rows=select()
    by_key={}
    denied=[]
    for row in rows:
        if 'reason' in row:
            denied.append({k:row[k] for k in ('source','scene','step','asset','route','reason') if k in row})
            continue
        key=row['key']
        entry=by_key.setdefault(key,dict(actor=row['actor'],source_mask=0,paths=set()))
        require(entry['actor']==row['actor'],key)
        entry['source_mask']|=1<<SOURCES.index(row['source'])
        entry['paths'].add(row['physical'])
    lookup={}
    unavailable=set()
    for digest,item in sorted(by_key.items()):
        paths=sorted(item['paths'])
        file=Path(paths[0]).name
        paths+=['media/'+z+digest[:2]+'/'+file for z in ('','r05/objects/','build16-fallback/')]
        valid=next((p for p in paths if (DATA/p).is_file()),None)
        if not valid:
            unavailable.add(digest)
            continue
        lookup[digest]=dict(actor=item['actor'],mask=item['source_mask'],path=valid)
    admitted=[]
    for row in rows:
        if row.get('reason'):continue
        if row['key'] in unavailable:
            row['reason']='absent_payload'
            denied.append(row)
        else:
            admitted.append(row)
    counts=dict(total=len(rows),admitted=len(admitted),files=len(lookup),
                lines=len(set((r['source'],r['scene'],r['seq']) for r in admitted)),
                reasons=Counter(r['reason'] for r in denied),
                people=Counter(r['actor'] for r in lookup.values()),
                files_by_source={src:len(set(r['key'] for r in admitted if r['source']==src)) for src in SOURCES},
                lines_by_source={src:len(set((r['scene'],r['seq']) for r in admitted if r['source']==src)) for src in SOURCES})
    emit(directory/'admitted.jsonl',b''.join(map(encode,admitted)))
    emit(directory/'denied.jsonl',b''.join(map(encode,denied)))
    emit(directory/'lookup.json',encode(lookup))
    emit(directory/'counts.json',encode(counts))
    print(counts,flush=True)
    return lookup


def allow_work():
    start,stop=map(float,os.getenv('WING_VOICE_QUIET','0,0').split(','))
    while start<=time.time()<stop or (STAGE/'pause.flag').exists():
        time.sleep(.9)


def batch(group,lookup):
    start=time.perf_counter()
    allow_work()
    clips=decode([DATA/lookup[key]['path'] for key in group])
    result={}
    for key,x in zip(group,clips):
        packed=curve(x)
        n=len(x)
        values=unpack(packed)
        require(0<len(packed)<65536 and len(values)==2*((((n*HZ+RATE-1)//RATE)+2)//2),key)
        require(values[0]==values[-1]==0 and values.max()<=15,key)
        result[key]=[n,len(packed),int(np.count_nonzero(values)),int(values.max()),base64.b64encode(packed).decode('ascii')]
    return result,round(time.perf_counter()-start,3)


def calculate(directory, lookup, jobs, isolated=False):
    # A small resumable cache contains only packed envelopes and measurements.
    stamp=hashlib.sha256(encode([sha(HERE/'envelope.py'),sha(FFMPEG)])).hexdigest()[:16]
    cache=(directory if isolated else STAGE)/('cache-'+stamp)
    cache.mkdir(parents=True,exist_ok=True)
    data={}
    for prev in sorted(cache.glob('batch-*.json')):
        blob=prev.read_bytes()
        require(hashlib.sha256(blob).hexdigest()==prev.stem[6:],prev)
        for key,r in json.loads(blob).items():
            if key in lookup:
                data[key]=r
    missing=[k for k in lookup if k not in data]
    print('new',len(missing),'cached',len(data),'jobs',jobs,flush=True)
    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks={pool.submit(batch,missing[i:i+40],lookup):i//40 for i in range(0,len(missing),40)}
        try:
            for f in as_completed(tasks):
                payload,seconds=f.result()
                data.update(payload)
                blob=encode(payload)
                emit(cache/('batch-'+hashlib.sha256(blob).hexdigest()+'.json'),blob)
                with (directory/'progress.jsonl').open('ab') as progress:
                    progress.write(encode(dict(batch=tasks[f],count=len(data),seconds=seconds,
                                               elapsed=round(time.perf_counter()-start,3))))
                if len(data)%1000<40 or len(data)==len(lookup):
                    print('processed',len(data),round(time.perf_counter()-start,1),flush=True)
        except BaseException:
            for f in tasks:
                f.cancel()
            raise
    return data


def pack(directory,lookup,data):
    head=HEADER.pack(MAGIC,len(data),HZ,SIGNATURE)
    index=bytearray()
    levels=bytearray()
    records=[]
    for key in sorted(lookup):
        n,size,points,peak,encoded=data[key]
        raw=base64.b64decode(encoded,validate=True)
        entry=lookup[key]
        require(size==len(raw),key)
        offset=len(head)+RECORD.size*len(lookup)+len(levels)
        index.extend(RECORD.pack(bytes.fromhex(key),offset,size,ACTORS.index(entry['actor']),entry['mask']))
        levels.extend(raw)
        records.append(dict(key=key,samples_16k=n,bytes=size,nonzero=points,peak=peak,offset=offset))
    blob=head+index+levels
    emit(directory/'measurements.jsonl',b''.join(map(encode,records)))
    emit(directory/'curves.bin',blob)
    summary=dict(sha256=hashlib.sha256(blob).hexdigest(),bytes=len(blob),index=len(head)+len(index),
                 curves=len(levels),files=len(lookup),silent=sum(r['nonzero']==0 for r in records),
                 duration=sum(r['samples_16k']for r in records)/RATE)
    emit(directory/'summary.json',encode(summary))
    print(summary,flush=True)


def verify(directory,lookup):
    binary=(directory/'curves.bin').read_bytes()
    expected=json.loads((directory/'summary.json').read_bytes())
    require(sha(directory/'curves.bin')==expected['sha256'],'file integrity')
    require(HEADER.unpack_from(binary)==(MAGIC,len(lookup),HZ,SIGNATURE),'header')
    records=[json.loads(t)for t in (directory/'measurements.jsonl').read_bytes().splitlines()]
    end=HEADER.size+RECORD.size*len(lookup)
    require(len(records)==len(lookup),'rows')
    for i,digest in enumerate(sorted(lookup)):
        key,pos,n,person,mask=RECORD.unpack_from(binary,HEADER.size+i*RECORD.size)
        rec=records[i]
        require(0<n and pos==end and rec['offset']==pos and rec['bytes']==n and key.hex()==digest==rec['key'],digest)
        require(ACTORS[person]==lookup[digest]['actor'] and lookup[digest]['mask']==mask,digest)
        values=unpack(binary[pos:pos+n])
        end+=n
        total=(rec['samples_16k']*HZ+RATE-1)//RATE
        require(len(values) in (total+1,total+2) and values[0]==0 and not np.any(values[total:]),digest)
        require(rec['nonzero']==np.count_nonzero(values) and rec['peak']==values.max(),digest)
    require(end==len(binary),'payload')
    print('verified',len(lookup),expected['sha256'])


def roster(directory):
    summary=json.loads((directory/'summary.json').read_bytes())
    lookup={name:i for i,k in enumerate(ACTORS) for name in NAMES[k]}
    require(len(lookup)==sum(map(len,NAMES.values())),'ambiguous name')
    values=dict(ACTORS=ACTORS,SPEAKERS=lookup,SOURCES=SOURCES,
                COUNT=summary['files'],SIZE=summary['bytes'],HZ=HZ,SHA256=summary['sha256'])
    return ('extends RefCounted\n# Generated from the same verified pack by bake.py.\n'+
            ''.join('const '+key+' := '+json.dumps(value,ensure_ascii=False)+'\n'for key,value in values.items())).encode()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('task',choices=['inventory','bake','verify','install'])
    ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--jobs',type=int,choices=[1,2],default=2)
    ap.add_argument('--isolated',action='store_true',help='use a resumable cache below this output only')
    cfg=ap.parse_args()
    require(ROOT.drive.upper()=='X:' and cfg.out.resolve().is_relative_to(STAGE),'X scratch only')
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetCurrentProcess.restype=ctypes.c_void_p
    kernel.SetPriorityClass.argtypes=[ctypes.c_void_p,ctypes.c_uint32]
    require(kernel.SetPriorityClass(kernel.GetCurrentProcess(),0x40),'idle class')
    d=cfg.out.resolve()
    d.mkdir(parents=True,exist_ok=True)
    if cfg.task=='inventory':
        ordinary(d)
        return
    lookup=json.loads((d/'lookup.json').read_bytes())
    if cfg.task=='bake':
        pack(d,lookup,calculate(d,lookup,cfg.jobs,cfg.isolated))
    verify(d,lookup)
    if cfg.task=='install':
        emit(ASSETS/'curves.bin',(d/'curves.bin').read_bytes())
        emit(ASSETS/'roster.gd',roster(d))


if __name__=='__main__':
    main()
