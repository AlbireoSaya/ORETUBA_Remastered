"""Independent packed-reader checks and reproducible playback cue points. No audio playback."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

from bake import emit, encode, sha, ASSETS
from envelope import DATA, HERE, STAGE, RATE, HZ, require, decode, curve, unpack
from inventory import NAMES, SOURCES, read, jsonl, RATING

# OT reference pages shared with the engine owner. No dialogue in the receipts.
CUES = {'s01_02a.sob':[907,923,942,1089], 's01_04c.sob':[175,213,239,251,279,325]}
NEGATIVE = {'s01_01a.sob':[13,53], 's01_02a.sob':[10,105,938], 's01_04d.sob':[42,92,94]}
# ffmpeg raw f32le muxer warnings from the initial 40-clip batch run.
TICKS = [1393514,1329054,1784234,1445935,3148986,720184]


class Reader:
    def __init__(self,directory):
        self.raw=(directory/'curves.bin').read_bytes()
        self.actors=list(NAMES)
        sig=hashlib.sha256(('\n'.join(self.actors+SOURCES)).encode()).digest()[:16]
        magic,self.count,hz,stamp=struct.unpack_from('<8sII16s',self.raw)
        require(magic==b'WNGVCE01' and hz==HZ and sig==stamp,'bad header')
        require(self.raw==(ASSETS/'curves.bin').read_bytes(),'production data')
        tags={line.split(' ')[1]:json.loads(line.split(' := ',1)[1])
              for line in (ASSETS/'roster.gd').read_text('utf8').splitlines() if line.startswith('const ')}
        require(tags['SHA256']==hashlib.sha256(self.raw).hexdigest() and tags['SIZE']==len(self.raw)
                and tags['COUNT']==self.count and tags['HZ']==hz,'runtime constants')
        self.names={name:index for index,actor in enumerate(self.actors) for name in NAMES[actor]}
        require(tags['ACTORS']==self.actors and tags['SOURCES']==SOURCES
                and tags['SPEAKERS']==self.names,'roster')

    def find(self,key):
        target=bytes.fromhex(key)
        start,stop=0,self.count
        while start<stop:
            center=(start+stop)//2
            pos=32+40*center
            actual=self.raw[pos:pos+32]
            if actual<target:
                start=center+1
            elif actual>target:
                stop=center
            else:
                offset,count,actor,mask=struct.unpack_from('<IHBB',self.raw,pos+32)
                return self.raw[offset:offset+count],actor,mask
        return None

    def bind(self,rec,name,source):
        return bool(rec and self.names.get(name)==rec[1] and source in SOURCES and
                    rec[2]&(1<<SOURCES.index(source)) and any(rec[0]))

    @staticmethod
    def level(blob,seconds,duration):
        if not (0<=seconds<duration and math.isfinite(duration)):
            return 0
        t=seconds*HZ
        if abs((len(blob)*2-1)/HZ-duration)>.08 or t>=len(blob)*2:
            return 0
        i=int(t)
        def q(k):
            return ((blob[k//2]>>(4*(k%2)))&15)/15. if 0<=k<len(blob)*2 else 0.
        return q(i)+(q(i+1)-q(i))*(t-i)


def ranges(values,threshold,minimum=4):
    runs=[]
    start=None
    for i,x in enumerate([*values,None]):
        if x is not None and threshold(x):
            if start is None:
                start=i
        elif start is not None:
            if i-start>=minimum:
                runs.append([start/HZ,(i-1)/HZ])
            start=None
    return runs


def main(directory,confirm_ticks):
    reader=Reader(directory)
    lookup=read(directory/'lookup.json')
    require(len(lookup)==reader.count,'lookup length')
    measured={row['key']:row for row in jsonl(directory/'measurements.jsonl')}
    require(lookup.keys()==measured.keys(),'measurement set')
    approved=list(jsonl(directory/'admitted.jsonl'))
    denied=list(jsonl(directory/'denied.jsonl'))
    rating=read(RATING)['scenes']
    allowed={}
    masks=Counter()
    profiles=Counter()
    for row in approved:
        key=row['key']
        require(row['source']+':'+row['scene'] not in rating,'age exclusion')
        require(row['speaker'] in NAMES[row['actor']] and row['actor']==lookup[key]['actor'],key)
        allowed.setdefault(key,set()).add(row['source'])
    require(allowed.keys()==lookup.keys(),'selected set')
    for key,source_set in allowed.items():
        rec=reader.find(key)
        raw,actor,mask=rec
        want=lookup[key]
        person=want['actor']
        require(reader.actors[actor]==person and mask==sum(1<<SOURCES.index(s) for s in source_set),key)
        require(len(raw)==measured[key]['bytes'] and any(raw)==bool(measured[key]['nonzero']),key)
        # Adversarial inputs: all other known names, missing surname, wrong source, unknown source.
        source=next(iter(source_set))
        for speaker in [*reader.names,'','其他角色']:
            expected=bool(speaker in NAMES[person] and any(raw))
            require(reader.bind(rec,speaker,source)==expected,(key,speaker))
            masks['name_checks']+=1
        for src in [*SOURCES,'']:
            require(reader.bind(rec,NAMES[person][0],src)==bool(src in source_set and any(raw)),(key,src))
            masks['source_checks']+=1
        duration=measured[key]['samples_16k']/RATE
        require(0<duration and 0<=(len(raw)*2-1)/HZ-duration<.040001,key)
        for instant in [-.01,0,duration,duration+.025,math.nan]:
            require(reader.level(raw,instant,duration)==0,(key,instant))
            masks['edge_checks']+=1
        require(reader.level(raw,duration*.4,duration+.2)==0,'mismatched duration')
        profiles[person]+=bool(any(raw))
    for sentinel in ('00'*32,'ff'*32):
        require(reader.find(sentinel) is None,'absent digest')
    examples=[]
    for scene,seqs in CUES.items():
        for index in seqs:
            step='line-'+str(index)
            clip=next(x for x in approved if x['source']=='OT' and x['scene']==scene and x['step']==step)
            key=clip['key']
            raw=reader.find(key)[0]
            duration=measured[key]['samples_16k']/RATE
            times=unpack(raw)[:math.ceil(duration*HZ)]
            opened=ranges(times,lambda x:x>=8,3)
            pause=ranges(times,lambda x:x==0,6)
            peak=int(np.argmax(times))
            require(abs(reader.level(raw,peak/HZ,duration)-int(times[peak])/15)<1.e-7,'peak')
            examples.append(dict(source='OT',scene=scene,step=step,sha256=key,actor=clip['actor'],operand=clip['name'],
                duration=duration,first_peak_s=peak/HZ,maximum=int(times[peak])/15,opened=opened[:5],pause=pause[:5]))
    for scene,seqs in NEGATIVE.items():
        for index in seqs:
            step='line-'+str(index)
            require(not any(x['source']=='OT' and x['scene']==scene and x['step']==step for x in approved),step)
            result=next((x['reason']for x in denied if x['source']=='OT' and x['scene']==scene and x['step']==step),
                        'no_new_voice_operand')
            examples.append(dict(source='OT',scene=scene,step=step,actor='',why=result))
    emit(directory/'witness-live.json',encode(examples))
    # Policy/no-side-effect contract. Actual Godot player states require integrated measurement.
    gd=(ASSETS.parent/'voice.gd').read_text('utf8')
    for tag in ['.play(','.seek(','.stop(','.set_bus_', '.volume_db =', '.stream_paused =',
                'AudioStreamPlayer.new(', 'FileAccess.WRITE', 'get_bus_peak_volume', 'get_process_delta_time']:
        require(tag not in gd,tag)
    for tag in ['_paused','not _enabled','_restoring','_overlay','_confirm.visible','_force_skip_keys','快进',
                '_raw_speaker','scene_locked','voice_allowed','_audio_suspended','player.stream_paused',
                'player.get_playback_position()', 'Motion.story_context','_voice_path','_audio_paths',
                'prelude_audio_resolution','_last_voice','is_bus_mute','"FormalVoice"','"Master"']:
        require(tag in gd,tag)
    # The active NP native slot resolves parts by original use_id, not by legacy path.
    np_rows=[r for r in read(DATA.parent/'np-media/index.json')['by_use_id'].values()
             if r.get('role')=='story_voice']
    np_sources={row['parts'][0].get('byte_sha256',row['parts'][0].get('sha256')):row
                for row in np_rows if row.get('reason')=='verified_exact_original_file' and len(row['parts'])==1}
    selected_np=[r for r in approved if r['source']=='NP']
    for row in selected_np:
        require(np_sources[row['key']]['scene']==row['scene'],row['key'])
    checks=dict(np=dict(calls=len(np_rows),available=len(np_sources),approved=len(selected_np),
                        no_original=sum(r.get('reason')=='np_verified_absent_original_voice' for r in np_rows)),
                ota_image_hint=sum('legacy_image_hint' in r for r in approved),counts=masks,positive=profiles,without_energy=[k for k,x in measured.items() if not x['nonzero']],
                total_files=len(measured),active_files=sum(profiles.values()),references=len(approved),
                rejected=Counter(x['reason'] for x in denied),cues=len(examples),
                runtime=sha(ASSETS.parent/'voice.gd'),data=sha(ASSETS/'curves.bin'),roster=sha(ASSETS/'roster.gd'),
                fixture=sha(directory/'witness-live.json'),engine_tested=False)
    if confirm_ticks:
        checks['batch_continuity']=check_ticks(reader,lookup,measured)
    emit(directory/('audit-final.json' if confirm_ticks else 'audit.json'),encode(checks))
    print(json.dumps(checks,ensure_ascii=False,sort_keys=True))


def check_ticks(reader,lookup,measured):
    """Locate reported raw muxer packets and independently verify each neighbouring curve.
    I/r01 is the archived initial sorted queue. PCM is read by sample count, never by DTS.
    """
    old=read(STAGE/'r01/lookup.json')
    require(set(old)<=set(lookup),'queue subset')
    keys=sorted(old)
    hits={t:[] for t in TICKS}
    for base in range(0,len(keys),40):
        ids=keys[base:base+40]
        offset=0
        for j,k in enumerate(ids):
            offset+=measured[k]['samples_16k']
            for t in hits:
                delta=offset-t
                if 0<delta<=32:
                    hits[t].append((abs(delta),base//40,j,delta,k,ids[j+1] if j+1<len(ids) else None))
    representatives=set()
    likely={}
    for t in hits:
        require(hits[t],('unmatched timestamp',t))
        near=sorted(hits[t])
        likely[t]=[dict(batch=b,index=i,delta=d,preceding=k,following=n) for dist,b,i,d,k,n in near if dist==near[0][0]]
        for r in likely[t]:
            representatives.add(r['preceding'])
            if r['following']:
                representatives.add(r['following'])
    for person in NAMES:
        representatives.add(next(k for k,x in lookup.items() if x['actor']==person and measured[k]['nonzero']))
    for source in range(len(SOURCES)):
        representatives.add(next(k for k,x in lookup.items() if x['mask']&(1<<source)))
    for key in sorted(representatives):
        clip,=decode([DATA/lookup[key]['path']])
        require(len(clip)==measured[key]['samples_16k'] and curve(clip)==reader.find(key)[0],key)
    return dict(reported=likely,individual_decode_exact=len(representatives),
                individually_verified=sorted(representatives))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--confirm-initial-ticks',action='store_true')
    opt=cli.parse_args()
    require(opt.out.resolve().is_relative_to(STAGE),'X scratch only')
    main(opt.out.resolve(),opt.confirm_initial_ticks)
