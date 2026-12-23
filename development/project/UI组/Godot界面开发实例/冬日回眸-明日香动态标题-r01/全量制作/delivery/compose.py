"""Assemble the isolated overlay. Never alter a source, export target or owner file."""
from pathlib import Path
import sys,re,os,hashlib,json,shutil,struct,subprocess,argparse
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
P=HERE.parent
S=P.parent
R=S.parents[4]
T=R/'临时/Wingless-FullMotion-20261219/release'
SRC=S/'project'
PROJ=T/'combo'
WIN=S/'Windows'
E=S/'证据/全量制作'
BASE=S/'证据/明日香直切/冻结清单.sha256'
ART=R/'工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组'
Q=ART/'美术统一/素材去重与CG归类_20261219'
LIBRARY=Q/'library/entries.jsonl'
PHASE=P/'catalog/phase01'
EARLY=R/'临时/Wingless-Assets-20261219/library/phase01/entries.jsonl'
PHASE_NAME='phase01'
def enable_phase(name):
    global PHASE, EARLY, PHASE_NAME
    assert name in ('phase01','phase02','phase03')
    PHASE_NAME=name
    PHASE=P/'catalog'/name
    EARLY=R/'临时/Wingless-Assets-20261219/library'/('phase02' if name=='phase03' else name)/'entries.jsonl'
FIXES=P/'catalog/cg.corrections.jsonl'
ART_ALLOWED=(ART/'美术统一_超分/立绘',ART/'美术统一_超分/CG背景',ART/'游戏资源库/美术/现行/立绘',
             ART/'游戏资源库/美术/现行/表情补块',ART/'游戏资源库/原始媒体/blobs')
BASE_SHEETS=ART/'游戏资源库/美术/现行/技术底图/已登记底图贴图'
EXACT_ART={
 ART/'游戏资源库/美术/现行/事件CG/2026-11-27-1022/hiy07__cg-e244529f40a967fc_1.png':('b14c1687b75b3d54007923bfaaff55d0882f4d0c29e4ca5eb37e4831e3d2e19c',None),
 ART/'游戏资源库/美术/现行/背景/2026-11-27-1022/YY_32__background-0be79295fcedc6e9_1.png':('083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261',None),
 BASE_SHEETS/'BASE-c9253a429ee4cf46.png':('e31470ebc24727d4d8d18524ef4cf607fb3a1d88a3f3d20fc1c479f3a3bf72aa','portrait:extra_aki_003_v119'),
 BASE_SHEETS/'BASE-91be947712f56e3c.png':('dcacefe9135b74857bcbe3f29ffb54e7c8aa0074446d4a3fd20ea09d250f4f3c','portrait:extra_hiy_024_v1204'),
 ART/'krkr素材库/otv/chr/otv_st_hiy07h.png':('5b760d68a14bcb9df10837e5f4f01d483efefbfe69ec8a3bbbf99b305b318063',None)}
assert sys.flags.optimize==0 and S.name=='冬日回眸-明日香动态标题-r01'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_bytes())
def lines(p):return [json.loads(s) for s in p.read_text('utf-8-sig').splitlines() if s.strip()]
def obj(b):return json.dumps(b,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
def put(p,content):
    assert p.resolve()==p and (not p.exists() or p.is_file() and p.stat().st_nlink==1),p
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists() and p.read_bytes()==content:return
    with p.open('wb') as f:f.write(content)
def dump(p,data):put(p,obj(data)+b'\n')
def verify_base():
    assert sha(BASE)=='95a9854f4d304d99f9c355103a80a01824c18f62f4e05b626c6c8895b393e834'
    m={p:h for h,p in (line.split('  ',1) for line in BASE.read_text('utf8').splitlines())}
    assert len(m)==192
    assert {p.name for p in WIN.iterdir()}=={n[8:] for n in m if n.startswith('Windows/')}
    for p,h in m.items():
        path=S/p
        assert path.resolve()==path and sha(path)==h,p
    return {k[8:]:v for k,v in m.items() if k.startswith('project/')}
def physical(p):return p.resolve()==p and p.is_file() and not p.is_symlink()
def permitted(p,h):
    if not physical(p):return False
    if p.parent==ART/'krkr素材库/otp/chr':
        return any(a.get('eligible') is True and a.get('source')=='Prelude' and a.get('sha256')==h and R/a['file']==p
                   for a in lines(P/'catalog/portraits.prelude.jsonl'))
    return any(p.is_relative_to(root) for root in ART_ALLOWED) or (p in EXACT_ART and EXACT_ART[p][0]==h)
def art_index(doc,src,verify_all=False,phase=False):
    rowlist=doc['portraits']+doc.get('cg',[])
    ordinary={r['id'] for r in lines(P/'cg_review/decisions.jsonl') if r['decision']=='ordinary' and r.get('evidence')}
    visual=set(read(P/'cg/approved_visual.json'))
    coverage={r['id']:r for r in lines(P/'cg/coverage.jsonl')}
    corrected={r['id']:r for r in lines(FIXES)} if FIXES.is_file() else {}
    supplemental={r['cg_id']:r for r in lines(Q/'links/supplement.jsonl')} if (Q/'links/supplement.jsonl').is_file() else {}
    if (Q/'links/gallery-gaps.jsonl').is_file():
        for row in lines(Q/'links/gallery-gaps.jsonl'):
            if row.get('cg_id')=='cg:ot_hiy07':supplemental[row['cg_id']]=row
    lib=EARLY if phase else LIBRARY
    library={x['key']:x for x in lines(lib)} if lib.is_file() else {}
    approved={x['key']:x for x in lines(Q/'visual/visual.jsonl')} if library else {}
    if verify_all:assert library and (phase or not read(P/'catalog/assembly.json').get('sample',True))
    for r in doc.get('cg',[]):
        for identity in [r['id']]+r.get('alias_ids',[]):
            assert identity in visual,identity
            assert coverage[identity]['mode'] in ('motion','static') and coverage[identity].get('reason'),identity
            if identity==r['id']:assert coverage[identity]['mode']==r['mode'],identity
            key='h:'+identity.removeprefix('cg:')
            if identity in corrected:
                fix=corrected[identity]
                link=supplemental[identity]
                key=fix['library_key']
                assert library and fix.get('eligible') is True and link['decision']=='ordinary' and link['evidence']
                assert link['key']==key and link['sha256']==fix['sha256']==r['sha256']
            else:assert identity in ordinary,identity
            if library:
                row=library[key]
                view=approved[key]
                assert all(item['kind']=='cg' and item.get('preview_ok') is True and item['sha256']==r['sha256']
                           and not item.get('review') for item in (view,row)),identity
                assert view['age_gate']=='all_ages' and view['evidence'] and view['age_evidence'] and view['path']==row['path'],identity
    assert len({r['id'] for r in rowlist})==len(rowlist)
    rows={}
    for r in rowlist:
        assert r.get('eligible') is True
        parts=[r] if r.get('file') else r.get('parts',[])
        assert parts
        if not r.get('file'):
            assert r['id'].startswith('portrait:') and parts[0]['op']=='base'
            assert parts[0]['size']==r['size'] and parts[0]['offset']==[0,0]
            for patch in parts[1:]:
                assert patch['op']=='replace'
                assert all(0<=x and x+size<=bound for x,size,bound in zip(patch['offset'],patch['size'],r['size']))
        for part in parts:
            assert part.get('eligible') is True
            original=rows.setdefault(part['id'],part)
            assert original['file']==part['file'] and original['size']==part['size']
    assert len(rows)==len(src) and set(rows)==set(q['id'] for q in src),'catalog and pack.jsonl must be from same generation'
    stock={sha(p):'res://'+p.relative_to(SRC).as_posix() for p in (SRC/'art/actor/face').glob('*.png')}
    files={}
    items={}
    index={a['id']:a for name in ('portraits','cg') for a in lines(P/f'catalog/{name}.jsonl') if a.get('eligible') is True}
    index.update({k:v for k,v in corrected.items() if v.get('eligible') is True})
    for row in doc.get('cg',[]):
        for identity in [row['id']]+row.get('alias_ids',[]):
            ref=index[identity]
            assert ref['sha256']==row['sha256'] and ref['size']==row['size']
            if library:assert library[ref.get('library_key','h:'+identity[3:])]['path']==ref['file']
    for extra in (P/'catalog/portraits.extra.jsonl',P/'catalog/portraits.prelude.jsonl'):
        if not extra.is_file():continue
        for a in lines(extra):
            if a.get('eligible') is not True:continue
            index[a['id']]=a
            for part in a.get('parts',[]):
                if part.get('eligible') is True:
                    assert part['id']=='part:'+part['sha256']
                    index[part['id']]=part
    for r in rowlist:
        ref=index[r['id']]
        assert r['size']==ref['size']
        if not r.get('file'):
            assert len(ref['parts'])==len(r['parts'])
            for a,b in zip(ref['parts'],r['parts']):
                assert all(a[k]==b[k] for k in ('op','id','offset','size','sha256'))
    offset=40
    ledger=read(T/'validated.json') if (T/'validated.json').is_file() else {}
    # The approved portrait block is immutable as CG candidates complete review.
    for info in sorted(src,key=lambda q:(q['id'].startswith('cg:'),q['sha256'],q['id'])):
        r=rows[info['id']]
        ref=index[r['id']]
        h=info['sha256']
        assert re.fullmatch('[0-9a-f]{64}',h) and h==r['sha256']==ref['sha256']
        k=f'res://motion/assets/{h}.blob'
        assert r.get('eligible') is True and r['file']==k==info['uri'] and r['size']==info['size']==ref['size']
        f=R/info['file']
        if f.name=='YY_32__background-0be79295fcedc6e9_1.png':assert r['id']=='cg:ota_yy_01' and r['id'] in corrected
        if f.name=='hiy07__cg-e244529f40a967fc_1.png':assert r['id']=='cg:ot_hiy07' and r['id'] in corrected
        assert permitted(f,h) and f.suffix.lower()=='.png' and f==R/ref['file'],f
        if f in EXACT_ART and EXACT_ART[f][1]:
            assert [a['id'] for a in rowlist for b in a.get('parts',[]) if b['id']==r['id']]==[EXACT_ART[f][1]]
            assert r['op']=='base'
        size=f.stat().st_size
        assert size==info['bytes']==ref['bytes'] and size>0
        stamp=[size,f.stat().st_mtime_ns,h]
        if verify_all or ledger.get(str(f))!=stamp:
            with f.open('rb') as fp:
                assert fp.read(8)==b'\x89PNG\r\n\x1a\n' and fp.read(8)==b'\x00\x00\x00\rIHDR'
                assert list(struct.unpack('>II',fp.read(8)))==r['size']
            assert sha(f)==h
            ledger[str(f)]=stamp
        if k not in items:
            builtin=stock.get(h,'')
            items[k]=[offset if not builtin else 0,size,*r['size'],builtin,[]]
            if not builtin:
                files[k]=str(f)
                offset+=size
        items[k][-1].append(info['id'])
    dump(T/'validated.json',ledger)
    table=dict(format='AWINGS01',identity=hashlib.sha256(obj(items)).hexdigest(),bytes=offset,items=items)
    return table,dict(identity=table['identity'],paths=files)
def assemble(deep=False,portraits_only=False,phase=False):
    assert not (deep and portraits_only)
    assert not (phase and portraits_only)
    base=verify_base()
    assert T.resolve()==T and PROJ.resolve()==PROJ
    T.mkdir(parents=True,exist_ok=True)
    overlay=P/'project'
    targets=base.copy()
    assets={}
    files={}
    for name,h in base.items():
        src=SRC/name
        dst=PROJ/name
        if name in ('export_presets.cfg','main.tscn'):continue
        if src.suffix in ('.png','.otf','.wav'):
            dst.parent.mkdir(exist_ok=True,parents=True)
            if not dst.exists():os.link(src,dst)
            assert src.samefile(dst) and physical(dst)
        else:put(dst,src.read_bytes())
    for path in sorted(overlay.rglob('*')):
        if not path.is_file():continue
        rel=path.relative_to(overlay).as_posix()
        assert physical(path) and (rel=='main.tscn' or rel.startswith('motion/')),rel
        assert path.suffix in ('.tscn','.gd','.gdshader','.gdshaderinc','.json','.ogg','.wav','.uid','.import'),rel
        files[rel]=path.read_bytes()
    if phase:files['motion/catalog/index.json']=(PHASE/'index.json').read_bytes()
    doc=json.loads(files['motion/catalog/index.json'])
    pack_rows=lines((PHASE if phase else P/'catalog')/'pack.jsonl')
    if portraits_only:
        doc['cg']=[]
        files['motion/catalog/index.json']=obj(doc)
        pack_rows=[x for x in pack_rows if not x['id'].startswith('cg:')]
    for kind in ('cg','portraits'):
        sub='motion/'+kind+'/index.json'
        if sub not in files:
            assert not doc.get(kind)
            continue
        block=json.loads(files[sub])
        accepted={r['id'] for r in doc[kind]}
        if kind=='cg':
            assert accepted<=block['items'].keys()
            if accepted!=block['items'].keys():
                block['items']={k:v for k,v in block['items'].items() if k in accepted}
                files[sub]=obj(block)
        else:
            entries=[r for r in block[kind] if r['id'] in accepted]
            assert len(entries)==len(accepted) and {r['id'] for r in entries}==accepted
            if len(entries)!=len(block[kind]):
                block[kind]=entries
                files[sub]=obj(block)
    table,paths=art_index(doc,pack_rows,deep,phase)
    if phase:
        assert doc['cg'] and EARLY.is_file()
        inputs={f.relative_to(R).as_posix():sha(f) for f in (EARLY,PHASE/'index.json',PHASE/'pack.jsonl',PHASE/'aliases.jsonl',PHASE/'assembly.json',
            Q/'visual/visual.jsonl',Q/'links/supplement.jsonl',P/'cg/coverage.jsonl',P/'cg/approved_visual.json')}
        evidence={r['id']:r for r in lines(FIXES)}
        use={evidence.get(i,{}).get('library_key','h:'+i[3:]) for row in doc['cg'] for i in [row['id']]+row.get('alias_ids',[])}
        selected={r['key']:r for r in lines(EARLY) if r['key'] in use}
        assert set(selected)==use
        receipt=T/(PHASE_NAME+'-approved.json')
        snapshot=dict(inputs=inputs,keys=selected)
        if receipt.exists() and read(receipt)!=snapshot:
            assert read(receipt)['keys']==selected
            receipt=T/(PHASE_NAME+'-approved-'+hashlib.sha256(obj(snapshot)).hexdigest()+'.json')
        if receipt.exists():assert read(receipt)==snapshot
        else:dump(receipt,snapshot)
    dump(T/'dev-inputs.json',paths)
    files['motion/asset_map.json']=obj(table)
    files['motion/asset_io.gd']=(HERE/'asset_io.gd').read_bytes()
    preset=(SRC/'export_presets.cfg').read_text('utf8')
    assert preset.count('include_filter=""')==1
    files['export_presets.cfg']=preset.replace('include_filter=""','include_filter="*.json"').encode()
    for rel,b in files.items():
        put(PROJ/rel,b)
        targets[rel]=hashlib.sha256(b).hexdigest()
    for f in (PROJ/'motion').rglob('*'):
        if not f.is_file():continue
        name=f.relative_to(PROJ).as_posix()
        if name in targets or (name.endswith(('.uid','.import')) and name.rsplit('.',1)[0] in targets):continue
        assert physical(f) and f.stat().st_nlink==1 and f.resolve().is_relative_to((PROJ/'motion').resolve())
        # Only obsolete files created by this isolated overlay are archived.
        archive=T/'superseded'/sha(f)/name
        archive.parent.mkdir(parents=True,exist_ok=True)
        assert not archive.exists() and archive.resolve().is_relative_to((T/'superseded').resolve())
        f.rename(archive)
    for meta in (PROJ/'motion/voices').glob('*.import'):
        raw=meta.read_bytes()
        if meta.name.endswith('.wav.import'):
            for param in (b'edit/trim=false',b'edit/normalize=false',b'edit/loop_mode=0'):
                assert param in raw,meta
            put(meta,re.sub(rb'compress/mode=\d+',b'compress/mode=0',raw))
        else:
            assert b'loop=false' in raw and meta.name.endswith('.ogg.import'),meta
    for key,h in targets.items():assert sha(PROJ/key)==h,key
    report=dict(inputs=targets,archive=table['identity'],bytes=table['bytes'],stock=len(table['items'])-len(paths['paths']),
      provisional=not deep,
      unique=len(table['items']),portraits=len(doc['portraits']),cg=len(doc.get('cg',[])),voice=len(json.loads(files['motion/voices/index.json'])),
      linked=sum((SRC/n).stat().st_size for n in base if (SRC/n).suffix in ('.png','.wav','.otf')))
    dump(T/'composition.json',report)
    print({k:v for k,v in report.items() if k!='inputs'})
    return report
if __name__=='__main__':
    phases=[x[2:] for x in sys.argv if x.startswith('--phase')]
    assert len(phases)<=1
    if phases:enable_phase(phases[0])
    assemble('--deep' in sys.argv,'--portraits' in sys.argv,bool(phases))

