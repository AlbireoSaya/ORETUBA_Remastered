"""Offline verification of a frozen mapping. Does not grant access or run Godot."""
import argparse
import re
import copy
import json
from collections import Counter
from measure import B,D,I,HERE,OUT,S,Q,checked,encode,inventory,require,sha,parse,write_new,lines
from build import HOLD,PROJECTION,MEASURE,CONTEXT,generate,decision
from context import HD,SD,ORIGINAL

def same(a,b):
    if type(a) in (int,float):
        return type(b) in (int,float) and a==b
    if type(a)!=type(b):
        return False
    if type(a) is dict:
        return a.keys()==b.keys() and all(same(v,b[k])for k,v in a.items())
    if type(a) is list:
        return len(a)==len(b) and all(same(x,y)for x,y in zip(a,b))
    return a==b

def match_story(links,ref,request,digest,dims,allowed):
    uid=request.get('use_id')
    if not allowed or type(uid) not in (int,float) or int(uid)!=uid:
        return False
    row=links['story'].get(str(int(uid)))
    if not row or not ref.get('source') or not ref.get('scene') or not ref.get('step'):
        return False
    return (same(row['request'],request) and request['source']==ref.get('source')
            and request['scene']==ref.get('scene') and digest=='sha256:'+row['sha'] and dims==row['size'])

def check_story(links):
    denied=0
    for key,row in links['story'].items():
        req=row['request']
        ref={'source':req['source'],'scene':req['scene'],'step':'fixture'}
        fail=lambda cond:require(not cond,'unexpected match '+key)
        def match(request=req,context=ref,stamp='sha256:'+row['sha'],dims=row['size'],grant=True):
            return match_story(links,context,request,stamp,dims,grant)
        require(match() and match(dict(req,use_id=float(key))),key)
        for field in req:
            changed=copy.deepcopy(req)
            changed[field]=req[field]+1 if type(req[field])is int else 'other'
            fail(match(changed))
            del changed[field]
            fail(match(changed))
            denied+=2
        fail(match(dict(req,use_id=str(key))))
        fail(match(dict(req,use_id=float(key)+.25)))
        fail(match(context={}))
        fail(match(context=dict(ref,scene='other')))
        fail(match(context=dict(ref,source='other')))
        fail(match(stamp='rgba8:'+row['sha']))
        fail(match(stamp='sha256:'+'0'*64))
        fail(match(dims=list(reversed(row['size']))))
        fail(match(grant=False))
        denied+=9
    return denied

def verify(target,manifest):
    checked_files=generate(manifest['revision'],'context'in manifest)
    docs,receipt=checked_files
    project=(target if manifest['candidate'] else HERE)/'project'
    for path,data in docs.items():
        require(checked(project/path,manifest['files'][path])==data,path)
    require(checked(target/'coverage.jsonl',manifest['coverage_sha256'])==b''.join(encode(r)for r in receipt),'coverage')
    events=docs['motion/events.gd'].decode()
    layer=docs['motion/events/surface.gd'].decode()
    hooks=docs['motion/events/hooks.gd'].decode()
    viewer=docs['gallery/viewer.gd'].decode()
    otv=docs['formal/otv_full_stage_host.gd'].decode()
    require(viewer.index('EventHooks.discard')<viewer.index('_picture.texture=_resolve.call')<viewer.index('events.gallery'),'viewer order')
    require('EventHooks.still(child)' in otv and 'actors/hooks.gd").still(child)' in otv,'snapshot isolation')
    require(all(s in hooks for s in ('Contract.USES.has','node.has_meta(TAG)','tex.has_meta(VERIFIED)','node.add_to_group(GROUP)')),'hooks')
    require(all(token not in layer for token in ['ApprovedMedia','LASH_PAIR','res://motion/assets/','FileAccess','load_png']),
            'unexpected auxiliary path')
    require('layer.bind_art(card,node.get("texture"))' in events and '{"closure":0.0}' in events
            and 'Media.digest_for(id)' in events and '_scope(ref,req)' in events,'source and expression')
    links=json.loads(docs['motion/events/links.json'])
    items=json.loads(docs['motion/events/index.json'])['items']
    trial={k for k,v in items.items()if v['mode']=='motion'}
    require(len(trial)==236 and {r['id']for r in links['story'].values()}==trial,'all motion masters')
    require(all(v['mode']=='breath' for tab in ('story','gallery')for v in links[tab].values()if v['id']in HOLD),'auxiliary')
    require(links['story']['82595']['sha']==HD and '77571'not in links['story'] and ORIGINAL not in links['gallery'],'cockpit fail safe')
    by_id={v['id']:v for v in parse(D/'gallery-catalog/index.json')['pictures']}
    evidence={r['id']:r for r in lines(Q/'entries.jsonl')if r['key'].startswith('g:')}
    permission=parse(D/'age-rating-r01.json')
    for key,row in links['gallery'].items():
        pic=by_id[key]
        require(key in permission['all_ages_gallery_entries'] and key not in permission['gallery_entries']
                and evidence[key]['preview_ok'] and pic['image']==row['image'] and pic['kind']==row['kind'],key)
    ambiguous={r['key']for r in receipt if r['held']=='ambiguous'}
    require(len(ambiguous)==7 and not ambiguous.intersection(links['gallery']),'ambiguous')
    require(sum(row['kind']=='background' for row in links['gallery'].values())==7,'display projection')
    distances=json.loads(checked(OUT/'projection01.json',PROJECTION))['pairs']
    counts={}
    for group in ('eyes','poses'):
        values=[x for p in distances.values()for x in p[group]]
        counts[group]={'total':len(values),'inside':sum(x['inside']for x in values),'zero_shift':sum(x['shift']==[0,0]for x in values)}
    sample=next(v for v in distances.values()if v['eyes'])
    require(decision({'opaque':False},sample)=='static','alpha')
    changed=copy.deepcopy(sample)
    changed['eyes'][0]['shift']=[0,1]
    require(decision({'opaque':True},changed)=='static','geometry')
    return {'manifest':sha(encode(manifest)),'signed_candidate':manifest['candidate'],'masters':len(trial),
            'story':len(links['story']),'gallery':len(links['gallery']),
            'negatives':check_story(links),'windows':counts,
            'roots':dict(Counter(v['request']['source'] for v in links['story'].values())),
            'mode':{tab:dict(Counter(v['mode'] for v in links[tab].values()))for tab in ('story','gallery')},
            'blocked_gallery_ambiguity':len(ambiguous),'hold':sorted(HOLD),
            'auxiliary_reads':False,'test':'offline metadata, projected geometry and program contracts only'}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('label')
    args=parser.parse_args()
    require(re.fullmatch('[a-z][a-z0-9_-]*',args.label),'path')
    out=OUT/args.label
    result=verify(out,json.loads((out/'manifest.json').read_bytes()))
    write_new(out/'audit.json',encode(result))
    print(result['manifest'],result['story'],result['gallery'],result['negatives'],sha(encode(result)))

if __name__=='__main__':
    main()
