"""Link the earlier Windows evidence to the next release without treating it as a rerun."""
from pathlib import Path
import argparse, json, re, sys
Q = Path(__file__).resolve().parent
sys.path.insert(0, str(Q))
import verify as v
from verify import g, digest, sha, need, read, W, G
APPROVED = 'e8a3c44030098b64f429b1779d38ff7b0e23f13668bfbedb6b15ad717864387c'
EVIDENCE = 'e12b825560396f8070ca84b91986a3a0372d7138e005119e65cddff29397f54d'
RAIL = '5ba8bb4a2914d7022310ee122150406bfdec3866b9d297c5be36b5677a37a000'
SCREEN = '6cb043d54ef45c2a0c25bc096ad0f5c88e25724abd7a6630d4302e4a7b45544b'
UI = 'gallery/gallery.gd'
REV03 = '1a6ad77231226fbd4b819e21b9afee8222cf77d1bd3c3260bb751cd9307ede23'
ADAPTER = '9cfdf3de49ecec0a593b057081cde7b84a43cb08dad6962f0aee0abe63def19a'
REPLAY = {'formal/gallery_recall.gd','formal/presentation.gd','formal/session.gd'}
GUIDE = '8803fedabc294590b4c8777bb0f7b6b9b1d49177f43c5f016447b928c37afa6a'
def load(tag, pck):
    plan, folder = g.paths(tag)
    spec = read(plan)
    rec = read(folder/'delta.json')
    raw = g.pinned(folder/g.PACK, pck, shared=True)
    blob = g.pk.parse(raw)
    need(rec['pck'] == pck and spec['label'] == rec['label'] == tag and rec['base'] == spec['base'] == g.PIN, tag)
    need(rec['plan_sha256'] == digest(plan) and rec['builder'] == spec['builder'] == g.BUILDER, 'plan binding')
    need(rec['controls'] == {g.PACK:g.meta(raw),g.DOC:g.meta(g.pinned(folder/g.DOC,GUIDE))}, 'control changes')
    need(rec['overlay'] == spec['overlay'] and len(spec['overlay']) == 12, 'overlay')
    need(len(blob) == rec['members'] == 782 and rec['unchanged'] == 770 and g.pk.verify_refs(blob) == rec['references'], 'inventory')
    for key, row in rec['overlay'].items():
        need(g.meta(blob[key]) == {name:row[name] for name in ('sha256','bytes')},'member '+key)
    if tag != 'gallery01':
        need(spec['source_adapter'] == ADAPTER and spec['recall_version'] == 'recall/v2/project' and
             set(spec['recall']) == REPLAY and sha(blob[UI]) == REV03, 'adapter or UI')
    return blob, rec, {'label':tag,'pck':pck,'plan':digest(plan),'delta':digest(folder/'delta.json')}
def compare(left, right):
    need(list(left) == list(right),'PCK order')
    return {k:{'prior':sha(left[k]),'next':sha(right[k])} for k in left if left[k]!=right[k]}
def main():
    cli = argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('preview')
    cli.add_argument('pck')
    cli.add_argument('--release')
    cli.add_argument('--record',action='store_true')
    a = cli.parse_args()
    need(re.fullmatch('preview[0-9]{2}',a.preview) and re.fullmatch('[0-9a-f]{64}',a.pck), 'preview')
    need(not a.release or re.fullmatch('gallery[0-9]{2}',a.release),'release')
    need(a.release or not a.record, 'record requires release')
    need(digest(G/'release/gallery_v2.py')==ADAPTER and digest(Q/'verify.py')=='2c2a0fc95b888e577b8db7d6c0155eaee780d62a9226035de9e218c9496ceccf', 'tool version')
    old, first, prev = load('gallery01',APPROVED)
    rev03, ninth, shot = load('preview09',RAIL)
    new, trial, tested = load(a.preview,a.pck)
    delta = compare(old,new)
    after_rail = compare(rev03,new)
    need(set(delta)==REPLAY|{UI} and set(after_rail)<=REPLAY, 'unexpected delta')
    need(rev03[UI] == new[UI] and all(r['mapping']=={'story':440,'previous':74,'gallery':229} for r in (first,ninth,trial)),'mapping or labels')
    links = json.loads(new[g.LINKS])['gallery']
    evidence = read(W/'gallery01-qa.json',EVIDENCE)
    cases = [v.case(label,first,links) for label in ('keys03','edge02','fav02','list08','sweep02','ordinary01')]
    need(evidence == dict(batch='gallery01',pck=APPROVED,delta=prev['delta'],verifier=digest(Q/'verify.py'),runs=cases,
                          checks=sum(row['checks'] for row in cases)) and evidence['checks']==182,'gallery01 receipt')
    rail = v.case('rail01',ninth,links)
    need(rail['checks']==21 and digest(W/'rail01/rail/dynamic.png')==SCREEN, 'rail receipt')
    report = {'format':'wingless-gallery-evidence-delta/1','tool':digest(Q/'compare.py'),'builder':g.BUILDER,'adapter':ADAPTER,
              'guide':GUIDE,'compared_to':prev,'origin_qa':{'source':'gallery01-qa.json','sha256':EVIDENCE,'checks':182,
                  'labels':{s['label']:s['checks'] for s in cases}},
              'rail_origin':shot|{'receipt':rail,'screenshot':SCREEN},'tested_preview':tested,
              'from_gallery01':delta,'from_preview09':after_rail,'unchanged_from_gallery01':len(new)-len(delta)}
    if a.release:
        final, obj, tag = load(a.release,a.pck)
        need(not compare(new,final) and obj['overlay']==trial['overlay'] and obj['controls']==trial['controls'], 'preview mismatch')
        report['release']=tag
    raw=g.canonical(report)
    if a.record:g.emit(W/(a.release+'-compare.json'),raw)
    print('evidence',sha(raw),'gallery01',182,'preview09',rail['checks'],'PCK unchanged from gallery01',len(new)-len(delta))
    print('changed vs gallery01',sorted(delta),'vs preview09',sorted(after_rail))
    if a.release:print('identical release and preview',a.release,a.preview,a.pck)
if __name__=='__main__':main()
