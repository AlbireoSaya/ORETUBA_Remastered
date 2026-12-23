"""Prepare selected shared SYS images using the reviewed pixel conversion.

Candidate hook: no private game, image copy, original process, or new decoder.
The 69-row image-r01 index and its existing preparation remain unchanged.
"""
from pathlib import Path
import hashlib,importlib.util,json,shutil
from PIL import Image
HERE=Path(__file__).resolve().parent
CANONICAL=Path(r'E:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\统一运行底座\adapters\ot')
def module(path,name):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def sha(data):return hashlib.sha256(data).hexdigest()
def prepare(fresh_runtime_dir,request):
    image=module(CANONICAL/'prepare_image_2803.py','ot_body_reviewed_pixels')
    config=dict(request.get('imageSemantics',{}))
    if config.get('enabled') is not True:raise ValueError('OT_BODY_IMAGES_EXPLICIT_ENABLE')
    core=config.get('assets',[])
    if core:
        result=image.prepare(fresh_runtime_dir,request)
    else:
        result=module(CANONICAL/'prepare.py','ot_body_audio_prepare').prepare(fresh_runtime_dir,request)
    index_path=HERE/'resource-index-extra-2803-r01.json'
    raw=index_path.read_bytes();index=json.loads(raw)
    if sha(raw)!='58a840c92da31d5b7cce2a2629d6803b9b8d0c79ef7e8e1636ffd640b1f984f3':raise RuntimeError('OT_BODY_EXTRA_INDEX_DRIFT')
    names=config.get('extraAssets',['MS_FRM_B','MS_FRM_A','MS_FRM_G','NM_FRM_B','NM_FRM_A','NM_FRM_G'])
    if not isinstance(names,list) or not names or not all(isinstance(n,str) for n in names):raise ValueError('OT_BODY_EXTRA_SELECTION')
    rows={r['name']:r for r in index['rows']};selected=[rows[n] for n in dict.fromkeys(names)]
    cache=image.CACHE;cache.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(cache).free < sum(r['width']*r['height']*15 for r in selected)+128*1024*1024:raise RuntimeError('OT_BODY_CACHE_SPACE')
    serializer=module(CANONICAL.parents[1]/'tools/unified.py','ot_body_tjs_serializer').tjs
    prepared=dict(result['request'].get('imageSemantics',{}));data_index=dict(prepared.get('dataIndex',{}));files=[]
    for row in selected:
        path=Path(row['path']);png=path.read_bytes()
        if sha(png)!=row['png_sha256']:raise RuntimeError('OT_BODY_IMAGE_DRIFT:'+row['name'])
        with Image.open(path) as source:
            if list(source.size)!=[row['width'],row['height']]:raise RuntimeError('OT_BODY_IMAGE_SIZE')
            for variant in (228,229):
                pixels=image.pixels(source,variant)
                if pixels['source_bpp']!=row['source_bpp']:raise RuntimeError('OT_BODY_SOURCE_DEPTH')
                meta={k:v for k,v in pixels.items() if k not in ('data','palette')}
                key=str(row['hash'])+':'+str(variant)
                meta.update(key=key,variant=variant,hash=row['hash'],name=row['name'],width=row['width'],height=row['height'],
                    offset_x=row['offset_x'],offset_y=row['offset_y'],png_sha256=row['png_sha256'],
                    data_sha256=sha(pixels['data']),data_bytes=len(pixels['data']),palette_sha256=sha(pixels['palette']),palette_bytes=len(pixels['palette']))
                # Exactly the reviewed image-r01 derived-cache representation.
                text='// Source-pinned decoded-image semantics data; no handler or startup.\nvar OTSourceImageBlob='+serializer(meta)+';\n'
                text+='OTSourceImageBlob.bytes=<%'+pixels['data'].hex(' ')+'%>;\n'
                text+='OTSourceImageBlob.palette=<%'+pixels['palette'].hex(' ')+'%>;\n'
                encoded=text.encode('utf-8');filename=row['png_sha256']+'-h'+str(variant)+'-r01.tjs';target=cache/filename
                if target.exists():
                    if target.read_bytes()!=encoded:raise RuntimeError('OT_BODY_DERIVED_CACHE_DRIFT')
                else:
                    with target.open('xb') as stream:stream.write(encoded)
                entry=dict(file=filename,sha256=sha(encoded),data_sha256=meta['data_sha256'],data_bytes=meta['data_bytes'])
                if key in data_index and data_index[key]!=entry:raise RuntimeError('OT_BODY_PROVIDER_KEY_COLLISION')
                data_index[key]=entry;files.append(dict(path=str(target),sha256=sha(encoded),bytes=len(encoded),key=key))
    prepared.update(enabled=True,dataIndex=data_index,extraIndexSha256=sha(raw),extraIndexRows=index['rows'],extraAssets=names)
    result['request']['imageSemantics']=prepared
    result.setdefault('resourceRoots',{}).update({'ot.image-data':str(cache),'ot.sys-assets':index['root']})
    report=dict(schema='ot-body-image-preparation/1',index_sha256=sha(raw),files=files,shared_png_copied_bytes=0,
        conversion_source=str(CANONICAL/'prepare_image_2803.py'),conversion_source_sha256=sha((CANONICAL/'prepare_image_2803.py').read_bytes()),
        scope='Selected decoded-cache bytes only; no constructor/blank composition/renderer or normal source claim')
    (Path(fresh_runtime_dir)/'ot-body-image-preparation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf-8')
    return result
