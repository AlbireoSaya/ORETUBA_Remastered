"""Explicit decoded-image preparation for OT native228/229 consumers.

Reuses source-pinned immutable PNGs; creates only hash-named byte literals in
the authorized D cache. No source script/process/private service is launched.
"""
from pathlib import Path
import hashlib,importlib.util,json,shutil
from PIL import Image
HERE=Path(__file__).resolve().parent
U=HERE.parents[1]
CACHE=Path(r'D:\E盘暂存\codex借用\临时\unified-semantics-20261114\ot-source-image-2803\bytes-r01')
def sha(data):return hashlib.sha256(data).hexdigest()
def pixels(image,variant):
    """Rules independently compared against original warm-cache consumers."""
    source_bpp=8 if image.mode=='P' else 32
    palette=b''
    if variant==229:
        if source_bpp==8:
            data=image.tobytes();p=image.getpalette()
            palette=b''.join(bytes((p[i*3+2],p[i*3+1],p[i*3],0)) for i in range(256))
        else:
            rgb=image.convert('RGB').tobytes()
            data=bytes((77*rgb[i]+150*rgb[i+1]+29*rgb[i+2])>>8 for i in range(0,len(rgb),3))
        bpp=8
    else:
        data=image.convert('RGBA').tobytes('raw','BGRA');bpp=32
        if source_bpp==8:
            data=bytearray(data)
            for a in range(3,len(data),4):data[a]=0
            data=bytes(data)
    # Source raw buffers are top-down, pitch aligned to four bytes.
    width,height=image.size;row_bytes=width*(bpp//8);pitch=(row_bytes+3)&~3
    padded=b''.join(data[y*row_bytes:(y+1)*row_bytes]+b'\0'*(pitch-row_bytes) for y in range(height))
    return dict(data=padded,palette=palette,bpp=bpp,pitch=pitch,source_bpp=source_bpp,
                has_alpha=(variant==228 and source_bpp==32),rows_sha256=sha(data))
def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def prepare(fresh_runtime_dir,request):
    base=module(HERE/'prepare.py','ot_image_audio_prepare').prepare(fresh_runtime_dir,request)
    config=request.get('imageSemantics',{})
    if config.get('enabled') is not True:return base
    index_path=HERE/'resource-index-r02.json';index=json.loads(index_path.read_text(encoding='utf8'))
    names=config.get('assets',['EC1_NAME','RULE000'])
    if names=='all':names=[r['name'] for r in index['rows']]
    if not isinstance(names,list) or not names or not all(isinstance(n,str) for n in names):raise ValueError('OT_IMAGE_ASSET_SELECTION')
    by_name={r['name']:r for r in index['rows']}
    selected=[by_name[n] for n in dict.fromkeys(names)]
    estimate=sum(r['width']*r['height']*15 for r in selected)
    CACHE.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(CACHE).free<estimate+128*1024*1024:raise RuntimeError('OT_IMAGE_CACHE_SPACE')
    serializer=module(U/'tools/unified.py','ot_image_tjs').tjs
    data_index={};manifest=[]
    for row in selected:
        path=Path(row['path']);png=path.read_bytes()
        if sha(png)!=row['png_sha256']:raise RuntimeError('OT_IMAGE_PNG_DRIFT:'+row['name'])
        with Image.open(path) as image:
            if list(image.size)!=[row['width'],row['height']]:raise RuntimeError('OT_IMAGE_SIZE_DRIFT')
            for variant in (228,229):
                result=pixels(image,variant)
                if result['source_bpp']!=row['source_bpp']:raise RuntimeError('OT_IMAGE_SOURCE_DEPTH')
                meta={k:v for k,v in result.items() if k not in ('data','palette')}
                meta.update(key=str(row['hash'])+':'+str(variant),variant=variant,hash=row['hash'],name=row['name'],
                            width=row['width'],height=row['height'],offset_x=row['offset_x'],offset_y=row['offset_y'],
                            png_sha256=row['png_sha256'],data_sha256=sha(result['data']),data_bytes=len(result['data']),
                            palette_sha256=sha(result['palette']),palette_bytes=len(result['palette']))
                text='// Source-pinned decoded-image semantics data; no handler or startup.\nvar OTSourceImageBlob='+serializer(meta)+';\n'
                text+='OTSourceImageBlob.bytes=<%'+result['data'].hex(' ')+'%>;\n'
                text+='OTSourceImageBlob.palette=<%'+result['palette'].hex(' ')+'%>;\n'
                encoded=text.encode('utf8');filename=row['png_sha256']+'-h'+str(variant)+'-r01.tjs';target=CACHE/filename
                if target.exists():
                    if target.read_bytes()!=encoded:raise RuntimeError('OT_IMAGE_DERIVED_CACHE_DRIFT:'+filename)
                else:
                    with target.open('xb') as stream:stream.write(encoded)
                data_index[meta['key']]=dict(file=filename,sha256=sha(encoded),data_sha256=meta['data_sha256'],data_bytes=meta['data_bytes'])
                manifest.append(dict(file=str(target),sha256=sha(encoded),bytes=len(encoded),key=meta['key']))
    request['imageSemantics']=dict(enabled=True,assets=names,dataIndex=data_index,indexSha256=sha(index_path.read_bytes()),
                                    sourceContext='explicit shared-host initialized resource manager; not cold Advinit',
                                    unresolved=['original cold ELG decoder','flags bit1 region-owner pool','renderer/draw owned by separate S2914'])
    base['request']=request
    base.setdefault('resourceRoots',{}).update({'ot.sys-assets':index['root'],'ot.image-data':str(CACHE)})
    run=Path(fresh_runtime_dir)
    (run/'ot-image-preparation.json').write_text(json.dumps(dict(schema='ot-image-preparation/1',index_sha256=sha(index_path.read_bytes()),files=manifest,payload_png_copied_bytes=0),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return base
