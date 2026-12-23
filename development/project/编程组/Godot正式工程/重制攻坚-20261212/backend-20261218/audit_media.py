"""Read-only scan of the pinned image plan, all physical media objects and literal script loads."""
from pathlib import Path
import sys, json, time, hashlib, struct, re, os, traceback, collections
from batch import private, engine, emit, module
from release import HERE, GAME, ROOT, WORK, PACK, digest
BASE=HERE.parent/'backend-20261216'

def run(out,rev):
    desktop=private()
    assert desktop.startswith('d77_private_')
    start=time.monotonic()
    def read(f):return json.loads(f.read_bytes())
    def sha(data):return hashlib.sha256(data).hexdigest()
    problems=[]
    counts=collections.Counter()
    report={'desktop':desktop,'counts':counts,'problems':problems}
    def check(ok,why,name):
        if not ok:problems.append([why,str(name)])
    pack=WORK/rev/PACK
    report['sha256']=digest(pack)
    assert read(HERE/(rev+'.json'))['delta']['pck']==report['sha256']
    idx=module(BASE/'build.py').slot(pack)
    with pack.open('rb') as h:
        for name,(off,pos,n,md) in idx.items():
            if not name.endswith('.gd'):continue
            h.seek(off)
            for target in re.findall(rb'''(?:preload|load)\s*\(\s*["']res://([^"']+\.gd)["']\s*\)''',h.read(n)):
                counts['literal_gd_loads']+=1
                dep=target.decode('utf8')
                check(dep in idx or dep+'.remap' in idx, 'script', name+' -> '+dep)
    data=GAME/'formal_data'
    library=data/'image-library'
    image_index=read(library/'index.json')
    portable=image_index['portable_objects_plan']
    manifest=library/portable['file']
    assert digest(manifest)==portable['sha256']
    plan={obj['sha256']:obj for obj in read(manifest)['objects']}
    report['inputs']={'portable':portable['sha256'],'index':digest(library/'index.json')}
    # The portable plan predates the native PC portrait and eye overlays.
    # Only accept exact pinned dispatches and the compiled OTA synthesis adapter.
    native=image_index['r16_pc_native_portrait_overlay']
    assert digest(library/native['file'])==native['sha256']
    pc=read(library/native['file'])
    native_rows={json.dumps(item['request'],sort_keys=True):item for item in pc['rows']}
    policy='formal/ota_ban_native_policy.gd'
    with pack.open('rb') as game:
        off,pos,n,_=idx[policy]
        game.seek(off)
        source=game.read(n)
        synthesized=re.search(rb'const SOURCE_SHA := "([a-f0-9]{64})"',source)[1].decode()
        assert b'static func synthesize(' in source
    def same(part,other):
        return all(part.get(k)==other.get(k) for k in ['path','bytes','raster_size','sha256'])
    for view in pc['views'].values():
        for part in view['parts']+[obj for group in view['fragments'].values() for obj in group]:
            check(same(part,plan.get(part['sha256'],{})),'native-fragment',part['sha256'])
            counts['native_recipe_parts']+=1
    extra=read(library/'r27-prelude-eye-objects.json')
    assert extra['base_index_sha256']==report['inputs']['index'] and extra['base_portable_plan_sha256']==portable['sha256']
    for obj in extra['objects']:
        code=obj['sha256']
        assert (code in plan)==obj['also_in_base_objects_plan']
        for use in obj['uses']:
            part=dict(obj,raster_size=use['geometry']['native_size'])
            check(same(part,plan.setdefault(code,part)),'prelude',code)
    original=set(plan)
    for row in image_index['scenes']:
        raw=(library/row['file']).read_bytes()
        check(len(raw)==row['bytes'] and sha(raw)==row['sha256'],'index',row['file'])
        doc=json.loads(raw)
        check(len(doc['selections'])==row['rows'] and all(doc[k]==row[k] for k in ['source','scene']),'scene',row['file'])
        counts['image_scenes']+=1
        for entry in doc['selections']:
            rend=entry.get('rendition') or {}
            if entry.get('status') not in ('admitted_rendition','approved_original_only'):continue
            counts['selections']+=1
            for part in rend.get('parts',[]):
                code=part['sha256']
                if code not in original:
                    adapter=native_rows.get(json.dumps(entry['request'],sort_keys=True),{})
                    if code==synthesized:
                        ok=(adapter.get('original_sha256')==code and adapter['recipe']=='ban01a'
                            and entry['request']['source']=='OTA' and entry['request']['asset_key']=='ota:chr.lpk:ban01a.elg'
                            and entry['request']['role'] in ('portrait_image','foreground_image')
                            and adapter['native_size']==[441,595] and adapter['native_origin']==[165,5]
                            and code in pc['views']['ban01a']['fragments'])
                        check(ok,'synthesized',row['file'])
                        counts['synthesized']+=1
                        continue
                    check(code in {i['original_sha256'] for i in pc['rows']},'native-id',code)
                    plan.setdefault(code,part)
                    counts['native_dispatches']+=1
                check(same(part,plan[code]),'part',row['file']+' '+code)
                counts['parts']+=1
    check(set(plan)=={f.stem for f in (library/'objects').glob('*/*.png')},'inventory','image-library')
    emit(out/'indexes.json',report)
    for code,obj in plan.items():
        assert re.fullmatch('[a-f0-9]{64}',code) and obj['path']==f'objects/{code[:2]}/{code}.png'
        file=library/obj['path']
        if not file.is_file():
            check(False,'missing',code)
            continue
        raw=file.read_bytes()
        check(len(raw)==obj['bytes'] and sha(raw)==code,'sha256',code)
        check(raw.startswith(b'\x89PNG\r\n\x1a\n') and list(struct.unpack_from('>II',raw,16))==obj['raster_size'],'raster',code)
        counts['png']+=1
        counts['png_bytes']+=len(raw)
        time.sleep(len(raw)/140000000)
    emit(out/'pictures.json',report)
    if 'pictures-only' in sys.argv:
        report['scope']='pictures and scripts'
        report['seconds']=round(time.monotonic()-start,3)
        emit(out/'final.json',report)
        assert not problems
        return
    media={}
    for path in (data/'media').rglob('*'):
        if not path.is_file():continue
        if not re.fullmatch(r'[a-f0-9]{64}',path.stem):
            counts['other_names']+=1
            continue
        actual=digest(path)
        check(actual==path.stem,'media-hash',path.name)
        media['res://'+path.relative_to(data).as_posix()]=actual
        counts['media'+path.suffix.lower()]+=1
        counts['media_bytes']+=path.stat().st_size
        if len(media)%80==0:time.sleep(.04)
        if len(media)%20000==0:emit(out/('media'+str(len(media))+'.json'),report)
    for entry in read(data/'audio-exact-byte-aliases.json')['aliases']:
        check(media.get(entry['chosen_uri'])==entry['sha256'],'alias',entry['chosen_uri'])
        counts['audio_aliases']+=1
    report['seconds']=round(time.monotonic()-start,3)
    assert digest(pack)==report['sha256'] and digest(library/'index.json')==report['inputs']['index']
    emit(out/'final.json',report)
    assert not problems
if __name__=='__main__':
    assert __debug__ and re.fullmatch('r[0-9]+',sys.argv[1]) and re.fullmatch('[a-z0-9-]+',sys.argv[2])
    rev,label=sys.argv[1:3]
    out=WORK/rev/label
    if 'inside' in sys.argv:
        try:run(out,rev)
        except Exception:
            (out/'error.txt').open('x',encoding='utf8').write(traceback.format_exc())
            raise
    else:
        out.mkdir()
        env={}
        for key in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE']:
            path=out/key
            path.mkdir()
            env[key]=str(path)
        rec=engine.BASE['LAUNCH']['run_private_observed']([sys.executable,'-B','-X','utf8',__file__,rev,label,'inside',*sys.argv[3:]],ROOT,env,timeout=1200)
        emit(out/'desktop.json',rec)
        from suite import terminal
        assert terminal(rec)==json.loads((out/'final.json').read_bytes())['desktop']
