"""Verify a single runnable release against every original and every transformation.
Do not run while a private probe is installed. No file is created in the game folder.
"""
from deploy import *
from take_evidence import load
from description import guide,TITLE,ORIGINAL
from collections import Counter
from compression import zstd
import audiodb, argparse, struct, re

def bank(name,header,rows):
    path=GAME/name
    pos=len(header)
    with path.open('rb') as stream:
        assert stream.read(pos)==header
        for offset,n,size,pin in sorted(rows):
            assert offset==pos and 0<n and 0<size<=64*2**20
            wire=stream.read(n)
            assert len(wire)==n and sha(wire)==pin
            assert len(zstd.decompress(wire))==size
            pos+=n
        assert stream.tell()==pos==path.stat().st_size
    return digest(path)

def sources():
    get=lambda k:load(QA/(k+'.json'))
    sizes=get('source')
    assert len(sizes)==48352 and sum(sizes.values())==11750565799
    files=get('unchanged')
    media=audiodb.source()
    audio=set(media)
    waves=get('waves')
    import mix_pcm
    projected=mix_pcm.approved()
    if projected:
        proof=load(mix_pcm.RECEIPT)
        assert proof['comparison']==digest(QA/'runs'/proof['run']/'result.json')
        assert set(projected)=={k for k,r in waves.items() if r[5]==32}
    docs=get('documents')
    oggs={k:v for k,v in get('voices').items() if 'sha'in v}
    art=get('art')
    stay=get('retained-ot')
    donors=get('donors')
    archive=get('archive')
    db=get('bank')
    geom=get('geometry')
    rig=get('geometry-proof')
    local=get('owned')
    from curtain import CLIP,CLIP_SHA,FILM
    managed_names={'override.cfg',PCK,'WinglessRaster.dll',TITLE,CLIP}
    assert local[CLIP]==CLIP_SHA==digest(FILM)
    assert local.keys()==managed_names
    orig={}
    final={}
    groups={}
    def original(k,h):
        assert k in sizes and k not in orig,k
        orig[k]=h
    def target(k,h,category):
        assert k not in final and re.fullmatch('[a-f0-9]{64}',h),k
        final[k]=h
        groups[k]=category
    integrated={'override.cfg','wingless_display_1440.gd','wingless_display_1440.pck'}
    assert len(files)==40030 and all(x in files for x in integrated)
    import scrolls,opening_art
    tall=scrolls.ready()
    if tall:
        assert load(scrolls.RETIRED)['proof']==digest(scrolls.PROOF)
        assert set(tall)<=set(files)
    opening=opening_art.ready()
    if opening:
        assert load(opening_art.RETIRED)['proof']==digest(opening_art.PROOF)
        assert set(opening)<=set(files) and not set(opening)&set(tall)
        tall.update(opening)
    for k,v in files.items():
        original(k,v)
        if k in tall:
            assert Path(k).stem==v and tall[k][0]==sizes[k]
            target(k[:-4]+'.wfi',tall[k][5],'band_lossless')
            continue
        if k in integrated or k in audio or k in waves or k in archive:continue
        target(k,v,'unchanged')
    for k,v in docs.items():
        original(k,v[1])
        assert db[k][:2]==v[:2] and db[k][6]==1
    for k,v in oggs.items():original(k,Path(k).stem)
    assert len(oggs)==944
    assert len(set(art)|set(donors))==4859 and stay.keys()<=art.keys()
    from bandpack import approved
    packet=approved()
    for k,row in (art|donors).items():
        if k not in donors:original(k,Path(k).stem)
        if k in stay:
            target(k,Path(k).stem,'legacy_image_proof')
        elif k in packet:
            target(k[:-4]+'.wfi',packet[k][1],'band_patch' if row[6] else 'band_lossless')
        else:
            target(k[:-4]+'.webp',row[5],'patch' if row[6] else 'lossless_webp')
    for k,row in archive.items():
        assert sizes[k]==row[0] and orig[k]==row[1]
        target(k+'.wfc',row[3],'seekable_text')
    for k,row in waves.items():
        assert sizes[k]==row[0] and orig[k]==Path(k).stem
        if k in projected:target(k+'.zst',projected[k][1],'engine_pcm')
        else:target(k+'.zst',row[2],'lossless_pcm')
    original(TITLE,ORIGINAL)
    original(PCK,PIN)
    assert orig.keys()==sizes.keys()
    assert all(orig[k]==row[1] and sizes[k]==row[0] for k,row in db.items())
    story=bank('WinglessStory.wdb',b'WFO-VARIANT-1\0\0\0',((v[2],v[3],v[4],v[5]) for v in db.values()))
    target('WinglessStory.wdb',story,'story')
    motion=bank('WinglessMotion.wdb',b'WFO-RIG-01\0\0',geom.values())
    assert rig['sha']==motion
    target('WinglessMotion.wdb',motion,'motion')
    proof=get('sound-proof')
    assert get('retired-ogg')['proof']==digest(audiodb.PIN_PATH)
    for row in proof['banks']:target(row['file'],row['sha'],'sound')
    assert local[TITLE]==sha(guide()) and local['override.cfg']==sha(override())
    assert local['WinglessRaster.dll']==digest(native())
    for k,h in local.items():target(k,h,'release')
    assert len(set(k.casefold() for k in final))==len(final)
    return orig,final,groups

def assembly(pck_pin):
    proof=load(QA/'assembly.json')
    assert proof['pack']==pck_pin and proof['base']==PIN
    catalogs={}
    pk,header,src,edits,tables,paths=prepare(False,catalogs)
    assert proof['catalogs']==json.loads(json.dumps(catalogs))
    assert {k:sha(v) for k,v in edits.items()}==proof['inputs']
    assert proof['inputs']['fast/sound.idx']==digest(audiodb.INDEX)
    wanted=src|edits
    for k,h in proof['removed_mapped'].items():
        assert k.startswith('portrait-reuse/') and k.endswith('.png')
        assert Path(k).stem==sha(wanted.pop(k))==h
        assert h in tables['art'] and int(tables['art'][h][8])==2
    assert len(proof['removed_mapped'])==97
    import extra_tables
    graph={k:sha(wanted.pop(k)) for k in extra_tables.embedded(src)}
    assert len(graph)==35 and graph==proof['np_graphs']
    actual=pk.parse((GAME/PCK).read_bytes())
    assert actual==wanted and pk.verify_refs(actual)==proof['references']
    assert sha(pk.encode(header,wanted))==pck_pin
    for k,v in actual.items():
        assert k not in ('private_probe.gd','actors_qa.gd','fast/qa_access.gd','fast/qa_return.gd','fast/qa_meter.gd')
        if k.endswith(('.gd','.tscn','.gdextension','.cfg')):
            assert not re.search(rb'(?<!\w)[EX]:[/\\]',v),k
    return {'references':proof['references'],'members':len(actual),'transformed':len(edits),'mappings':proof['tables']}

def snapshot(root,wanted,verify=True):
    result={}
    seen=set()
    def fail(exc):raise exc
    for parent,dirs,names in os.walk(root,onerror=fail):
        for part in dirs+names:
            path=Path(parent)/part
            info=path.lstat()
            assert not info.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,path
            if stat.S_ISDIR(info.st_mode):continue
            assert stat.S_ISREG(info.st_mode),path
            k=path.relative_to(root).as_posix()
            assert k not in seen and k in wanted,k
            if root==GAME:
                assert info.st_nlink==1 and path.resolve()==path
            if verify:
                h=digest(path)
                assert h==wanted[k],k
            seen.add(k)
            result[k]=info.st_size
    assert seen==set(wanted),sorted(wanted.keys()-seen)[:10]
    return dict(sorted(result.items()))

def run(label,full=False):
    assert re.fullmatch(r'[A-Za-z0-9_-]+',label)
    lower_priority()
    idle()
    assert not (GAME/'private_probe.gd').exists()
    initial,target,groups=sources()
    print('Accounting',len(initial),len(target),flush=True)
    proof=assembly(target[PCK])
    if full:proof['sound']=dict(audiodb.verify())
    before=snapshot(SRC,initial,full)
    assert before==load(QA/'source.json')
    print('Original sizes match, SHA checked',full,flush=True)
    after=snapshot(GAME,target)
    idle()
    bundle={k:[v,target[k]]for k,v in after.items()}
    kinds=Counter(groups.values())
    sizes=Counter()
    for k,v in after.items():sizes[groups[k]]+=v
    directory=QA/'audit'/label
    directory.mkdir(parents=True,exist_ok=False)
    save_json(directory/'files.json',bundle)
    report={'base':PIN,'pack':target[PCK],'source_bytes':sum(before.values()),'source_files':len(initial),
            'source_all_sha_verified':full,'release_bytes':sum(after.values()),'release_files':len(target),
            'saved_bytes':sum(before.values())-sum(after.values()),'groups':dict(kinds),'bytes':dict(sizes),
            'manifest':digest(directory/'files.json'),'assembly':proof}
    save_json(directory/'report.json',report)
    print(report)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('label')
    p.add_argument('--full',action='store_true')
    run(**vars(p.parse_args()))
