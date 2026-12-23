"""r02 edit regressions. Read through a per-test in-memory overlay. Never write the simulated text."""
from contextlib import contextmanager
from unittest.mock import patch
from book import *
from compile_book import Master
from read_book import READ_COPY,reading,visible
from scene_cache import PIN

MANIFEST=BATCH/'script/交付清单.sha256'
BASE_SHA='1eb5675ca7f792889fd80bc29322aa437e64faf3781a6f601e48d65d8a3c3cdd'


@contextmanager
def edited(changes):
    grids={}
    chosen={}
    for k,column,transform in changes:
        path=BOOK/(k.split('#')[0]+'.tsv')
        if path not in grids:
            grids[path]=table(path,header=False)
        [row]=[r for r in grids[path] if r[0]==k]
        old=row[column]
        row[column]=transform(old)
        ensure(row[column]!=old,'测试未命中',k)
        chosen[k]=row
    blobs={p:dump_tsv(rows) for p,rows in grids.items()}
    disk=Path.read_bytes
    def access(path):
        return blobs[path] if path in blobs else disk(path)
    with patch.object(Path,'read_bytes',access):
        yield chosen


def guard_negatives():
    cases=[
        ('ot/s01_02a#350',7,lambda s:'呀，'+s,'字号须按原格式置于列首'),
        ('ot/s01_01a#4',7,lambda s:r'\t'+s,'未识别的反斜线转义'),
        ('ot/s04_06k#3',4,lambda s:'','结构或控制码不符'),
        ('ot/s04_06k#4',4,lambda s:' ','结构或控制码不符'),
        ('ot/s04_06k#5',4,lambda s:s+s,'结构或控制码不符'),
        ('ot/s04_06k#44',4,lambda s:'某人','结构或控制码不符'),
        ('ot/s01_02a#3',4,lambda s:'　','结构或控制码不符'),
        ('ot/s02_02a#225',7,lambda s:s.replace('“','呀“'),'字号须按原格式置于列首'),
        ('ot_extra/s03c_01a#50',7,lambda s:s.replace('\\','\\\\'),'结构或控制码不符'),
        ('otp/buru01#132',7,lambda s:'“'+s,'字号须按原格式置于列首'),
        ('otp/title#3',7,lambda s:s.replace('%s',''),'结构或控制码不符'),
        ('otv/M01_01#1',7,lambda s:s.replace(r'\n','',1),'结构或控制码不符'),
        ('ot/s01_01a#3',4,lambda s:s+'\\','未识别的反斜线转义')]
    tested=[]
    for k,col,change,why in cases:
        # Both constructors must reject before producing output, including the
        # incremental entry point. Do not count unrelated exceptions as success.
        checks=[]
        with edited([(k,col,change)]):
            for name,entry in [('compile',lambda:Master().build(incremental=True)),('reading',reading)]:
                try:
                    entry()
                except ValueError as exc:
                    ensure(why in str(exc) and k.split('#')[0]+'.tsv' in str(exc),'非预期拒绝',k,exc)
                    checks.append(name)
                else:
                    raise AssertionError(f'{name} accepted invalid edit at {k}')
        tested.append(dict(id=k,column=HEAD[col],reason=why,blocked=checks))
    return tested


def edit_success(changes,required):
    with edited(changes) as chosen:
        inc=Master()
        inc.build(incremental=True)
        dirty={p for p,blob in inc.out.items() if (PRODUCT/p).read_bytes()!=blob}
        scenes={k.split('#')[0] for k in chosen}
        ensure(inc.reused==733-len(scenes) and dirty==required and inc.pin!=PIN.read_bytes(),
               '修订传播与预期不同',sorted(dirty),inc.reused)
        projected=reading().decode('utf-8-sig')
        copies={line.split('　',1)[0]:line for line in projected.splitlines() if line.split('　',1)[0] in chosen}
        for k,row in chosen.items():
            a,sc,seq=bucket(k)
            doc=json.loads(inc.out[json_scene(a,sc)])
            hits=[x for x in doc['steps'].values() if x['id']==k]
            if k in doc['reserves']:
                hits.append(doc['reserves'][k])
            ensure(hits and all(x['text']==display(row[7]) and x['speaker']==row[4] for x in hits),'修订未生效',k)
            line=copies[k]
            ensure(visible(row[7]).split('\n',1)[0] in line and
                   (not row[4].strip() or '【'+row[4]+'】' in line) and not MISPLACED_SIZE.search(line),
                   '阅读本未同步',k)
        full=Master()
        full.build()
        ensure(full.out==inc.out and full.pin==inc.pin and full.stats==inc.stats,'增量及完整构建不一致')
        return dict(edited=sorted(chosen),reused=inc.reused,changed=sorted(dirty),
                    compared_files=len(full.out),pin_matches=True)


def unchanged():
    ensure(sha(MANIFEST.read_bytes())==BASE_SHA,'r01 清单')
    expected={fn:h for h,fn in [line.split('  ',1) for line in read(MANIFEST).splitlines()]}
    # Compare the same r01 set under its historical paths, then allow only
    # the authenticated B2 changes. The original sidecars remain untouched.
    revised={
        BOOK/'ot/s01_01a.tsv':'4ebfb8504a71198f61e0653f44222070ebd51104e26497404f409b7dc3e72fed',
        BOOK/'附表/旁读译文.tsv':B2_VARIANTS,
        PIN:'cdffb03e0483ea74cdd7821ef79045dcd371a1c9e1102143a5f13160d478027c',
        READ_COPY:'d525c658c63f4f266250d1f3c1ca0ea7cac9ec3193af21bb17c7a72093e3d828',
        PRODUCT/'index.json':'69f0603ae3d045b3ddcd9b6f0faad9a3dc446175ac94570cf19d4caf53fae080',
        PRODUCT/'readings.json':'a1e4f263beaed89f40d4375e8fa21aee13e9b661bbdb1f6319554fdcf2170fb7',
        PRODUCT/'scenes/ot/s01_01a.json':'a391986a28f4d241ec8880b7ad79bb18e600040c6626a8ecc7931ec592673fa5',
    }
    counts=Counter()
    for p,kind in [(q,'json') for q in PRODUCT.rglob('*.json')]+[(PIN,'pin'),(READ_COPY,'reader')]+[
                      (q,'master') for q in BOOK.rglob('*') if q.is_file() and q.name!='结构校验.json']:
        old_path = MANIFEST.parent/p.relative_to(OUT) if kind=='json' else p
        old_file = OUT/'A1原件'/p.relative_to(HERE) if kind!='json' and p in revised else old_path
        old_hash = expected[old_path.relative_to(ROOT).as_posix()]
        ensure(sha(old_file.read_bytes())==old_hash,'原件变化',old_file)
        ensure(sha(p.read_bytes())==revised.pop(p,old_hash),'冻结内容变化',p)
        counts[kind]+=1
    ensure(not revised,'漏核 B2 文件',list(revised))
    prior=MANIFEST.parent/'r01维护工具原件/母稿/结构校验.json'
    ensure(sha(prior.read_bytes())==expected[(BOOK/'结构校验.json').relative_to(ROOT).as_posix()],'结构依据')
    new=validate_structure(BOOK)
    old=load(prior)
    ensure(set(new)==set(old) and [name for name in old if new[name]!=old[name]]==['ot/s04_06k.tsv'],'结构差量')
    ensure(counts=={'master':745,'json':740,'pin':1,'reader':1},'旧版复核分母',counts)
    return counts


def run():
    before=unchanged()
    rejected=guard_negatives()
    single=edit_success([('ot/s01_01a#4',7,lambda s:'〔试读〕'+s)],{'scenes/ot/s01_01a.json','index.json'})
    def add_mark(s):
        return s+'〔试读〕'
    edits=[
        ('ot/s01_01a#4',4,add_mark),
        ('ot/s01_02a#350',7,add_mark),       # two literal slashes
        ('ot_extra/s03c_01a#50',7,add_mark), # one literal slash
        ('ot/s02_02a#225',7,add_mark),       # bare positive size
        ('otp/buru01#132',7,add_mark),       # bare negative size
        ('ot/s04_06k#3',7,add_mark),         # U+3000 name unchanged
        ('otv/M01_01#1',7,lambda s:'〔试读〕'+s), # literal newline and synopsis
        ('otp/title#3',7,add_mark),          # %s
        ('ot/s04_03e#123',7,add_mark),       # choice
        ('ot/s03_24#3',7,add_mark)]          # linked R chapter
    dirty={'scenes/'+k.split('#')[0]+'.json' for k,*_ in edits}
    dirty.update({'scenes/otr/s03_24.json','index.json','chapters.json','choices.json','readings.json'})
    group=edit_success(edits,dirty)
    ensure(unchanged()==before,'写回冻结文件')
    report=dict(schema='wingless-edits/2',previous_manifest_sha256=BASE_SHA,
                verified=before,negative=rejected,ordinary=single,cross_scene=group)
    put(OUT/'修订保护-B2.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(rejected=len(rejected),paths=2,single=single,group=group,unchanged=before),
                     ensure_ascii=False))


if __name__=='__main__':
    run()
