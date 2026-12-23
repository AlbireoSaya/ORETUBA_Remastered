"""Which real-window checks can be carried to the nominated candidate? Re-read only approved metadata."""
from pathlib import Path
from collections import Counter
import hashlib,json,sys,re
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode): raise SystemExit('Use python -B -I -X utf8')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from dense_audit import audit,T,check,decode,sha
from instrument import pk,PACK,OUT,PIN
E='motion/events/'
def extract(label):
    check(bool(re.fullmatch(r'(polish|sample)[0-9]{2}',label)))
    folder=OUT/label
    meta=decode(folder/'delta.json')
    check(meta['base']==PIN and meta['label']==label)
    path=folder/PACK
    check(path.resolve(strict=True)==path)
    raw=path.read_bytes()
    check(sha(raw)==meta['pck'])
    files={k:v for k,v in pk.parse(raw).items() if k.startswith(E) or k=='motion/events.gd'}
    for key,info in meta['overlay'].items():
        if key in files:check(sha(files[key])==(info if type(info) is str else info['sha256']))
    files['label']=label
    files['pin']=meta['pck']
    files['links']=json.loads(files[E+'links.json'])
    files['recipes']=json.loads(files[E+'lids.json'])
    return files
def dispatch(source,target):
    for key in ['motion/events.gd',E+'index.json']:
        if source[key]!=target[key]:return False
    for key,references in [(E+'contract.gd',['links.json','lids.json','surface.gd','paper.gdshader']),
                           (E+'surface.gd',['basic.gdshader','custom.gdshader','paired.gdshader','soft_lids.gdshader'])]:
        content=source[key]
        for dep in references:
            before=sha(source[E+dep]).encode()
            after=sha(target[E+dep]).encode()
            if before==after:continue
            if content.count(before)!=1:return False
            content=content.replace(before,after)
        if content!=target[key]:return False
    return True
def registration(files,sample):
    key=sample['id']
    row=files['links']['gallery'].get(key)
    if not row:return None
    contract=files['links']['gallery_scope'][key]
    details=dict(files['recipes'].get(row['id'],{}))
    if 'paired' in details:
        pair=details['paired'].copy()
        at=pair.pop('offset')
        check(sha(files[E+'lids.bin'][at:at+pair['bytes']])==pair['digest'])
        details['paired']=pair
    return row,contract,details
def validate(want,checks):
    target=extract(want)
    stock=target['links']['gallery']
    updates={key for key,row in stock.items() if row['mode']=='motion' and row['id'] in target['recipes']}
    covered={}
    statuses={}
    for job,old in checks:
        source=target if old==want else extract(old)
        summary=audit(job)
        check(summary['pack']==source['pin'] and not summary['review'])
        result=decode(T/'qa'/job/'lids/result.json')
        common=dispatch(source,target)
        matches=[]
        leftovers=[]
        for name,x in result['samples'].items():
            shader=x['shader'].removeprefix('res://')
            prior=registration(source,x)
            check(prior and prior[0]['id']==x['name'] and prior[0]['image']['sha256']==x['source'])
            if common and source[shader]==target[shader] and prior==registration(target,x):
                covered[x['id']]={'job':job,'label':name,'shader':shader.rsplit('/',1)[-1],'eyes':len(x['eyes']),'pairs':len(x['solo'])}
                matches.append(name)
            else:leftovers.append(name)
        statuses[job]={'sample':old,'proof':summary,'equivalent_dispatch':common,'same':sorted(matches),'different':sorted(leftovers)}
    summary={'pck':target['pin'],'label':want,'per_job':statuses,'new_blinking':len(updates),'new_sampled':len(updates&covered.keys()),
      'old_sampled':len(covered.keys()-updates),'eye_regions':sum(x['eyes'] for x in covered.values()),
      'modes':dict(Counter(x['shader'] for x in covered.values())),
      'not_seen':sorted([target['links']['gallery_scope'][i]['label'] for i in updates-covered.keys()]),'records':covered}
    return summary
if __name__=='__main__':
    result=validate(sys.argv[1],[s.split('=') for s in sys.argv[2:]])
    print(json.dumps({k:v for k,v in result.items() if k not in ('records','per_job')},sort_keys=True))
    for k,v in result['per_job'].items():print(k,'same',len(v['same']),'requires separate verification',len(v['different']))
