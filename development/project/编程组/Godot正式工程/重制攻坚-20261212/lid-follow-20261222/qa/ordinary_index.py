"""Recheck 53 normal captures, four held-action reference sets and the still entry.
Only open screenshots registered in the checksummed companion cases."""
from pathlib import Path
from PIL import Image
import argparse,sys,io,csv,json,hashlib,re
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
import ordinary as f
from ordinary import o,r,W,T,PACK,checked,digest,read,need,MAPPING
f.checked(Q/'ordinary.py','57c56f871da00583c4c96a67f47b6fe0c24cc9dada938bd2166a19a2b6c3e675')
OLD=Path('E:/Wingless-Gallery-20261222')
def digest(p):
    if not p.is_relative_to(OLD):return f.digest(p)
    need(p.resolve(strict=True)==p and '..' not in p.parts and
         (p.is_relative_to(OLD/'qa/action09') or p in (OLD/'qa/spec/action09.json',OLD/'release/rev09/Wingless.pck')),'old read scope')
    with p.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def checked(p,pin):
    need(digest(p)==pin,'reference '+str(p))
    return p
def pair(folder,name):
    root=folder/'qa'/o.base.leaf(name)
    proof=read(root/'complete.json')
    run=read(checked(root/'run.json',proof['run']))
    version=run['version']
    need(re.fullmatch('rev[0-9]{2}',version) and run['label']==name and proof['exit']==0,'run '+name)
    need(run['policy']==o.POLICY and run['catalog']==o.CAT and run['guard']==o.SEAT,'admission '+name)
    case=root/'lids'
    spec=read(checked(folder/'qa/spec'/(name+'.json'),run['witness']))
    pack=checked(folder/'release'/version/PACK,run['pack'])
    need((root/'host'/PACK).samefile(pack) and run['pack']==spec['pck'],'package '+name)
    for media in ('formal_data','np-media','prelude-source'):
        need((root/'host'/media).resolve()==o.APP/media,'media '+name)
    for file in ('game.log','result.json','seat.json','seed.json'):
        checked(case/file,proof['receipt'][file])
    o.base.terminal_ok(read(case/'seat.json'))
    result=read(case/'result.json')
    need(result['pin']==run['pack'] and result['ok'] and not result['errors'] and result['all_ages'] and result['profile']=='cleared','readout '+name)
    if run['kind']=='ordinary':
        need(f.source(argparse.Namespace(kind='ordinary'),spec)==checked(root/'probe.gd',run['probe']).read_bytes(),'probe')
        f.verify(spec,result,case)
    def image(file,raw=''):
        h=proof['receipt'][file]
        target=checked(case/file,h)
        need(result['screens'][file]==h,'screen')
        with Image.open(target) as im:
            need(im.size==(1920,1080) and im.mode=='RGBA','geometry')
            if raw:need(o.sha(im.tobytes())==raw,'decoded')
        return str(target),h
    return pack,spec,result['samples'],image,digest(root/'complete.json')
def main(a):
    need(re.fullmatch('ordinary[0-9]{2}[a-z]?',a.case),'label')
    rows={}
    def append(n,batch,checks,sample,A,B,why=''):
        m=MAPPING[n];row=m['row']
        need(n not in {994,*rows} and n in set(f.POOL)|{981} and row['id']==sample['id'] and sample['source']==row['image']['sha256'] and sample['title']==m['title'] and sample['zoom']=='100%','sample')
        rows[n]=[n,m['title'],row['label'],sample['mode'],batch,A[0],B[0],A[1],B[1],checks,why]
    pk,s,z,snap,receipt=pair(T,a.case)
    need(set(s['slots'].values())==f.NORMAL and f.candidate(s['version'])['pack']==s['pck'],'companion set')
    for uid,tag in s['tags'].items():
        c=z[tag]
        append(s['slots'][uid],a.case,receipt,c,snap(tag+'-a.png',c['a']),snap(tag+'-b.png',c['b']),
               '100% 鉴赏自然播映，两帧不同' if c['changed'] else '两帧一致，按普通静帧查看')
    pack,s0,z0,frames,proof=pair(OLD,'action09')
    files=r.release.pk.parse(pk.read_bytes())
    old=r.release.pk.parse(pack.read_bytes())
    links,cards=r.release.load_card_data(files)
    prior,actions=r.release.load_card_data(old)
    for uid,tag in s0['tags'].items():
        n=s0['slots'][uid]
        if n not in f.REUSE:continue
        c=z0[tag];key=c['name'];shader=c['shader'].removeprefix('res://')
        need(c['mode']=='breath' and c['returned'] and c['distinct']>1 and c['unbound'] and c['mode_again']=='playing','old sample')
        need(links['gallery'][uid]==prior['gallery'][uid] and actions[key]==cards[key] and files[shader]==old[shader],'changed program')
        poses=c['phases'][:-1]
        pins=[frames(f'{tag}-p{i:02d}.png',pose['sha']) for i,pose in enumerate(poses)]
        frames(tag+'-original.png',c['original'])
        later=next(i for i in range(len(pins)-1,0,-1) if pins[i][1]!=pins[0][1])
        append(n,'action09',proof,c,pins[0],pins[later],f'原画另列在同目录，另有 {len(pins)} 个实拍相位。鉴赏入口、动作卡和着色器一致')
    _,st,ss,images,proof=pair(T,'static33')
    c=ss['XX_67']
    need(c['mode']=='still' and c['before']==c['after'] and c['quiet'] and c['id'] not in links['gallery'] and
         all(uid not in links['story'] for uid in ['81463','81508']),'withdrawal')
    append(981,'static33',proof,c,images('XX_67-still.png',c['before']),images('XX_67-ui.png'),'原画与工具条，M 前后画面一致')
    need(set(rows)==set(f.POOL)|{981} and len(rows)==58,'missing entries')
    data=io.StringIO(newline='')
    out=csv.writer(data,delimiter='\t',lineterminator='\n')
    out.writerow('槽位 鉴赏标题 原标签 状态 批次 图A 图B 图A摘要 图B摘要 回执摘要 范围'.split())
    out.writerows(rows[n]for n in sorted(rows))
    result=W/(a.case+'.tsv')
    raw=data.getvalue().encode('utf-8-sig')
    if result.exists():need(result.read_bytes()==raw,'changed index')
    else:
        with result.open('xb')as stream:stream.write(raw)
    print(result,digest(result),len(rows),'corresponding slots, 994 excluded')
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('case')
    main(cli.parse_args())
