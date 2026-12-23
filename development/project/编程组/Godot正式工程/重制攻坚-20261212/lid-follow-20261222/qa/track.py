"""Index actual in-process renders by configuration and real shader program.
Only a signed, same-scope eye response can carry to a later cumulative build.
This is a test inventory, not an artistic review.
"""
import sys,re,csv,io,collections,copy,hashlib,json,argparse
from pathlib import Path
from functools import lru_cache
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from receipts import candidate,report,checked,read,digest,base,need,W,T,PACK
from register import INVENTORY,release
from PIL import Image
D=Q.parent
def stamp(b):return hashlib.sha256(b).hexdigest()
def load(version):
    root=D/'integration'/('r'+version[-2:])
    h=candidate(version)
    meta=read(T/'release'/version/'delta.json')
    raw=read(checked(root/'delta.json',meta['integration_delta']))
    parts=release.pk.parse((T/'release'/version/PACK).read_bytes())
    links,cards=release.load_card_data(parts)
    def card_hash(k):
        c=copy.deepcopy(cards[k])
        for field,asset in [('iris_patch','iris.bin'),('paired','lids.bin'),('lf_guide','folds.bin')]:
            if field not in c:continue
            # The delivery order of packed ranges is not part of the rendered motion.
            m=c[field];start=m.pop('offset')
            block=parts['motion/events/'+asset][start:start+m['bytes']]
            need(m['digest']==stamp(block),'range '+k)
        return stamp(json.dumps(c,sort_keys=True,separators=(',',':')).encode())
    shaders={Path(k).stem:stamp(v) for k,v in parts.items() if k.startswith('motion/events/') and k.endswith('.gdshader')}
    entries={k:card_hash(k)for k in INVENTORY['active']}
    return h,raw['signatures'],shaders,entries
load=lru_cache(maxsize=None)(load)
def index(tag,labels,proof):
    v='rev'+tag
    target,target_sign,target_codes,target_cards=load(v)
    registered={c['config']:c for c in INVENTORY['configs'] if c['mode']=='motion' and c['slot']!=981}
    need(len(registered)==343 and len(target_sign)==174,'requires full candidate')
    versions={};pool=collections.defaultdict(list)
    if not labels:labels=sorted(p.parent.name for p in W.glob('*/audit.json'))
    for label in labels:
        folder=W/base.leaf(label)
        spec=read(W/'spec'/(label+'.json'))
        version=spec['version']
        if version=='rev00' or version>v:continue
        src,sig,codes,cards=load(version)
        audit=read(folder/'audit.json')
        complete=read(checked(folder/'complete.json',audit['complete']))
        result=read(checked(folder/'lids/result.json',complete['receipt']['result.json']))
        need(result['pin']==src['pack']==spec['pck']==audit['pack'] and result['ok'],'pack mismatch')
        need(not audit['review'],('requires resolution',label,audit['review']))
        if proof:report(label,versions)
        for uid,cid in spec['configs'].items():
            c=registered[cid]
            slot=str(c['slot'])
            key=c['card']
            if sig.get(slot)!=target_sign[slot] or target_cards[key]!=cards[key]:continue
            tag0=spec['tags'][uid]
            frame=result['samples'][tag0]
            shader=Path(frame['shader']).stem
            need(shader in c['programs'] and frame['name']==c['card'] and frame['source']==c['sha'] and len(frame['eyes'])==c['eyes'],'profile '+tag0)
            use=uid if c['source']=='prelude' else ''
            scope=('同包' if v==version else '同卡同程序' if codes[shader]==target_codes[shader] else '同卡同眼部签名')
            pool[cid,use,shader].append((v==version,codes[shader]==target_codes[shader],version,len(frame['phases'])-1,label,uid,tag0,scope))
    out=io.StringIO(newline='');cw=csv.writer(out,delimiter='\t',lineterminator='\n')
    cw.writerow('配置 槽位 标题 标签 负责人 入口 适用位置 运行卡 眼数 程序 版本 批次 实拍位置 实拍标签 lids目录 格数 继承依据'.split())
    missing=[];found=collections.Counter();refs=set();slots=set();only=set();eyes=0;captures=0
    for cid,c in registered.items():
        for use in c['positions'] if c['source']=='prelude' else ['']:
            for shader in c['programs']:
                cand=pool[cid,str(use),shader]
                item=[cid,c['slot'],c['title'],c['label'],c['owner'],c['source'],use or ','.join(map(str,c['positions'])),c['card'],c['eyes'],shader]
                if cand:
                    _,_,version,n,label,uid,tag0,why=max(cand)
                    record=[version,label,uid,tag0,W/label/'lids',n,why]
                    found[c['source']+'/'+shader]+=1
                    refs.add(label);slots.add(c['slot']);only.add(cid);eyes+=c['eyes'];captures+=1
                else:
                    missing.append([c['source'],c['slot'],shader,use])
                    record=['','','','','',0,'待拍']
                cw.writerow(item+record)
    return out.getvalue().encode('utf-8-sig'),dict(version=v,pck=target['pack'],captures=captures,configs=len(only),slots=len(slots),
        eye_sheets=eyes,labels=sorted(refs),missing=missing,counts=dict(found))
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('version')
    cli.add_argument('labels',nargs='*')
    cli.add_argument('--out')
    cli.add_argument('--proof',action='store_true')
    a=cli.parse_args()
    need(re.fullmatch(r'[0-9]{2}',a.version),'version')
    blob,status=index(a.version,a.labels,a.proof)
    if a.out:
        dst=W/(base.leaf(a.out)+'.tsv')
        if dst.exists():need(dst.read_bytes()==blob,'index already exists')
        else:
            with dst.open('xb')as f:f.write(blob)
        status['table']=digest(dst)
        dst=dst.with_suffix('.json')
        if dst.exists():need(read(dst)==status,'status already exists')
        else:base.emit(dst,status)
    print({k:v for k,v in status.items()if k!='missing'})
    groups=collections.defaultdict(set)
    for kind,slot,shader,use in status['missing']:groups[kind+('/custom' if shader=='custom'else '')].add(slot)
    for k,v in groups.items():print('remaining',k,len(v),','.join(map(str,sorted(v))))
