"""Original SOB_INIT names -> existing source bundles, no private game copy."""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import struct
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
H=ROOT/'子代理工作区/ISSUE-20261011-02/unified-semantics-20261114/ot'
BULK=Path(r'D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk\converted\ot-bulk-20261101-01')
sys.path.insert(0,str(ROOT/'工程/我们没有翅膀R/工具'))
import lpk_patch
sys.path.insert(0,str(ROOT/'子代理工作区/ISSUE-20261011-02/dispatch-20261101-node6-ot-system-scene-consumer/module'))
from tjs_literal import Parser
MAPS=Path(r'D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59\data\ot_maps')


def sha(data):return hashlib.sha256(data).hexdigest()


def request_hash(data):
    value=0
    for b in data:value=(value*33+b)&0xffffffff
    return value


def main():
    archive_path=Path(r'D:\Gal\[Navel]我们没有翅膀\SCRIPT.LPK')
    archive=lpk_patch.load(str(archive_path))
    metadata=lpk_patch.read_entry(archive,'sob_init.dat')['plain']
    if sha(metadata)!='b8ce644662634016c9b5e29fd3e6a6b61bd99b39cc238aa72a559c520040d53c':raise RuntimeError('original SOB_INIT pin drift')
    old_path=BULK/'ot_bulk_scene_catalog.json';old=json.loads(old_path.read_text(encoding='utf8'))
    rows=[];cursor=2
    for index in range(struct.unpack_from('<H',metadata)[0]):
        size=metadata[cursor];cursor+=1;name=metadata[cursor:cursor+size];cursor+=size
        low,high=struct.unpack_from('<HH',metadata,cursor);cursor+=4
        if name[-1:]!=b'\0' or any(b>=128 for b in name) or name[:-1].upper()!=name[:-1]:raise RuntimeError('name outside established original ASCII uppercase registry domain')
        name=name[:-1];module=name.decode('ascii').lower()+'.sob'
        blob=lpk_patch.read_entry(archive,module)['plain'];source=ROOT/'工程/我们没有翅膀/解包/SCRIPT'/module
        if source.read_bytes()!=blob:raise RuntimeError('original archive/extracted source mismatch:'+module)
        hashes=old.get('by_module',{}).get(module,[])
        converted=[old['entries'][str(key)] for key in hashes if str(key)!='entry' and old['entries'][str(key)].get('request_hash') is not None]
        entry=converted[0] if converted else None
        bundle=BULK/'bundles'/module[:-4]/'ot_bundle.tjs'
        info=dict(index=index,name=name.decode('ascii'),name_bytes=name.hex(),module=module,original_magic=blob[:4].decode('ascii'),source_sha256=sha(blob),source_bytes=len(blob),metadata_word0=low,metadata_word1=high,
                  converted_hash=(entry['request_hash'] if entry else request_hash(name)),converted_request=(entry['request'] if entry else name.decode('ascii')),
                  alias_hashes=[r['request_hash'] for r in converted],bundle=None,bundle_id=None,bundle_sha256=None,ready=False)
        if blob[:4]==b'SOB0' and bundle.is_file():
            with bundle.open('r',encoding='utf8') as stream:header=stream.readline().strip()
            match=re.fullmatch(r'// OT bulk bundle; module=([^;]+); source_sha256=([0-9a-f]{64}); role=([^;]+); bundle_id=([^;]+); run=([^;]+)',header)
            if not match or match.group(1)!=module or match.group(2)!=sha(blob):raise RuntimeError('existing bundle source identity mismatch:'+module)
            if entry and (entry['bundle_id']!=match.group(4) or entry['bundle']!=bundle.relative_to(BULK).as_posix()):raise RuntimeError('existing catalog disagreement:'+module)
            info.update(bundle=bundle.relative_to(BULK).as_posix(),bundle_id=match.group(4),bundle_sha256=sha(bundle.read_bytes()),role=match.group(3),ready=True)
            sidecar=MAPS/'modules'/module[:-4]/'ot_text_voice_map.tjs';map_text=sidecar.read_text(encoding='utf8')
            assignment=re.search(r'OTK10SourceSceneMapMeta\s*=\s*',map_text)
            meta=Parser(map_text,assignment.end()).value()
            content=map_text.split('\n',2)[2]
            if meta['source_sha256']!=sha(blob) or meta['bundle_id']!=info['bundle_id'] or sha(content.encode('utf8'))!=meta['map_sha256']:raise RuntimeError('existing sidecar source/content disagreement:'+module)
            info.update(map_original_hash=meta['hash'],map_original_file=str(sidecar),map_original_file_sha256=sha(sidecar.read_bytes()),map_content_sha256=meta['map_sha256'],map_text_entries=meta['text_entries'],map_name_entries=meta['name_entries'],map_voice_entries=meta['voice_entries'])
            if meta['hash']==str(info['converted_hash']):info['map_rebind']=False
            elif meta['hash']=='':
                info['map_rebind']=True;relative='ot_module_maps_2803_r01/'+module[:-4]+'.tjs';info['map_wrapper']=relative
                wrapper=HERE/'runtime'/relative;wrapper.parent.mkdir(exist_ok=True)
                wrapper.write_text('// Only the conversion hash binding changes; existing source arrays stay read-only.\nOTModuleMapLoadPrepared2803('+','.join(json.dumps(v) for v in [module,info['source_sha256'],info['bundle_id'],meta['map_sha256'],str(info['converted_hash'])])+');\n',encoding='utf8')
            else:raise RuntimeError('unexpected preexisting sidecar request hash:'+module)
        rows.append(info)
    if cursor!=len(metadata) or len(rows)!=412 or len({r['name'] for r in rows})!=412:raise RuntimeError('metadata boundary/uniqueness drift')
    result=dict(schema='ot-original-module-index/1',version='r01',metadata_archive=str(archive_path),metadata_entry='sob_init.dat',metadata_sha256=sha(metadata),metadata_bytes=len(metadata),
                previous_catalog=str(old_path),previous_catalog_sha256=sha(old_path.read_bytes()),bulk_root=str(BULK),rows=rows,
                scope='ASCII original registration names, exact source identities and existing bundle mapping; no new SOB parser or source semantic completion',
                limits=['SOB0 named loader rejects FUNC_LIB SOB2 even though it has a registry record','metadata two words retain raw labels; no voice-count or readbit interpretation is assumed','ready means existing data bundle identity, not source-map/native/route readiness'])
    path=HERE/'module-index-2803-r01.json';path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    spec=importlib.util.spec_from_file_location('unified_module_catalog_tjs',HERE.parents[1]/'tools/unified.py');serializer=importlib.util.module_from_spec(spec);spec.loader.exec_module(serializer)
    (HERE/'runtime/ot_module_catalog_2803_r01.tjs').write_text('// Original metadata and existing source identities; no automatic execution.\nvar OTModuleCatalog2803='+serializer.tjs(result)+';\n',encoding='utf8')
    summary=dict(ok=True,rows=len(rows),sob0=sum(r['original_magic']=='SOB0' for r in rows),bundles=sum(r['ready'] for r in rows),previous_mapped_modules=len(old['by_module']),new_ready_modules=[r['module'] for r in rows if r['ready'] and not r['alias_hashes']],map_rebindings=sum(r.get('map_rebind',False) for r in rows),index_sha256=sha(path.read_bytes()))
    (H/'module-index-validation-r01.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()
