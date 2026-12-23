"""Compare the six corrected eye corners against the identical authored times of 17."""
from __future__ import annotations
import argparse
from collections import Counter
from review_more import review
from series_report import compiled,TEMPLE
from recheck import H,U,pack,dump,checked,sha,signed,native,read,records,box_count,np
from difference import validate_version
from delta import block
import json

def versions(forced,series):
    a=U/f'revisions/{forced:02d}'
    b=U/'revisions/16'
    c=U/f'revisions/{series:02d}'
    for f in ('surface.gd','paper.gdshader'):assert sha(a/f)==sha(c/f)
    return a,b,c

def list_changes(before,after):
    return [(k,i) for k,c in before.items() for i in c if c[i]!=after[k][i]]

def prepare(forced=18,series=19,write=False):
    a,b,c=versions(forced,series)
    rows=records(U/'events-r16.jsonl')
    assert sha(U/'events-r16.jsonl')=='4fcc46a44976e1a2bef764fbb1a8bba520d3d2c43348d18209c8b5bcfec24c0f'
    old,now=[json.loads(block((base/'surface.gd').read_text('utf8'))) for base in (b,a)]
    assert old.keys()==now.keys()
    affected={z['asset_sha256']:z['n'] for z in rows}
    assert {(affected[k],int(i)) for k,i in list_changes(old,now)}=={(n,int(n in (5,6,39))) for n,_ in TEMPLE}
    assert sha(a/'paper.gdshader')==sha(b/'paper.gdshader')
    assert (a/'surface.gd').read_text('utf8').split('const FINISH := ',1)[1].split('\n}',1)[1]==(b/'surface.gd').read_text('utf8').split('const FINISH := ',1)[1].split('\n}',1)[1]
    for key,i in list_changes(old,now):
        assert set(now[key][i])-set(old[key][i])==({'right'} if i=='1' else {'left'})
        assert all(now[key][i][f]==v for f,v in old[key][i].items())
    target={n for n,_ in TEMPLE}
    changes=H/f'compare-16-{forced:02d}.json'
    comparison=read(changes)
    assert comparison['rows']==sha(changes.with_suffix('.jsonl'))
    assert set(comparison['eyes'])==set(comparison['peaks'])==target
    assert comparison['time_or_outside_changed']==0
    _,_,stage=validate_version(forced)
    _,_,_,_,forced_meta=signed(forced)
    assert forced_meta['manifest']==comparison['manifests'][1]
    title=forced_meta['label']+'-'+forced_meta['manifest'][:12]+'-'+forced_meta['capture'][:12]
    before,pre=compiled(17)
    after,post=compiled(series)
    assert set(before)==set(after)==set(TEMPLE)
    assert read(H/'eventtrial16.json')['files']==pre['files'] and forced_meta['files']==post['files']
    ldir,ldoc=signed(17)[:2]
    rdir,rdoc=signed(series)[:2]
    result=[]
    for n,person in sorted(after):
        old_film,new_film=before[n,person],after[n,person]
        assert old_film['window']==new_film['window'] and old_film['onset']==new_film['onset']
        q=rows[n-1]
        assert q['asset_sha256']==old_film['sha256']==stage[n]['sha256']==new_film['sha256']
        X,Y,W,Ht=old_film['window']
        orig=q['windows'][0]
        chosen=int(n in (5,6,39))
        ex,ey,last,end=orig['eyes'][chosen]
        changed=[];extents=[]
        for m,item in enumerate(new_film['samples']):
            prev=old_film['samples'][m]
            assert all(item[k]==prev[k] for k in ('tick','t','closure','rect','id','n','person'))
            assert (item['rgb']==prev['rgb'])==(item['full']==prev['full'])
            if item['rgb']==prev['rgb']: continue
            assert 2<m<28 and item['closure']>0
            block_a=native(ldir,ldoc,prev,prev['file'][:-4],(W,Ht))
            block_b=native(rdir,rdoc,item,item['file'][:-4],(W,Ht))
            count,box=box_count(np.any(block_a!=block_b,axis=2))
            x,y,w,h=box
            assert ex<=X+x<X+x+w<=last and ey<=Y+y<Y+y+h<=end
            assert w<=38 and h<=38
            extents.append(dict(tick=m,xywh=[X+x,Y+y,w,h],pixels=count))
            changed.append(m)
        assert {10,11,12,13}<=set(changed)
        assert q['current']['adjudication']=='watch'
        row=dict(n=n,id=q['id'],group=q['prior']['observation']['group'],label=title,eyes=[person],
                 seen=['high','r16_half','r16_shut','half','shut'],width=W,reference=q['current']['observation'],
                 affected_eye=chosen,continuous=extents,original=q['asset_sha256'])
        result.append(row)
    manifest=dict(label=title,summary=sha(changes),reference=pre['index'],continuous=post['index'],
                  runs=[forced_meta,pre,post],group={g:[q['n'] for q in result if q['group']==g] for g in 'AD'})
    guide=H/f'{title}-corners.json'
    if write:
        manifest['directions']=checked(guide.with_suffix('.jsonl'),dump(result))
        print(checked(guide,dump([manifest])))
    else:
        manifest['directions']=sha(guide.with_suffix('.jsonl'))
        assert read(guide)==manifest and records(guide.with_suffix('.jsonl'))==result
    return result,manifest

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forced',type=int,default=18)
    parser.add_argument('--series',type=int,default=19)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--batch',choices=['A','D'])
    parser.add_argument('--iteration',type=int,default=6)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    guide,meta=prepare(args.forced,args.series,args.write)
    print(meta['label'],meta['group'])
    for g in 'AD':
        if args.batch and g!=args.batch:continue
        if args.check:
            entries,receipt=review(g,args.iteration,guide)
            print(g,receipt,dict(Counter(z['verdict'] for z in entries)))
