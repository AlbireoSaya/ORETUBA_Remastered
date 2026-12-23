"""Recover archive locators for selected artwork outside the five-source stage census."""
from inventory import *
N=ROOT/'工程/涅布＊普拉斯'
K=W/'资源组/krkr素材库'
LEGACY=HERE/'historical-sources.jsonl'
def build():
    inputs=[N/'解包/清单.txt',N/'素材提取/图片/清单.tsv',K/'ota/_清单.json',K/'np/_清单.json',HD/'超分清单.tsv']
    def byname(p,source):
        a=read(p)
        if isinstance(a,dict):a=a['entries']
        return {(source,x['out_relpath']):x for x in a}
    selected=byname(inputs[2],'OTA')|byname(inputs[3],'NP')
    raw=defaultdict(list)
    for i,row in enumerate(inputs[0].read_text('utf-8-sig').splitlines(),1):
        parts=row.split('\t')
        if len(parts)>=6 and parts[0]=='data02100.arc':raw[parts[1]].append((i,parts))
    extracted={p[0]:p for p in (r.split('\t')for r in inputs[1].read_text('utf-8-sig').splitlines())if len(p)>=5}
    # Verify the namespace by comparing known exact-address ledger records, not just the suffix.
    verified=Counter()
    for g in lines(Q/'主图分组.jsonl'):
        for c in g['reference_cards']:
            for m in c['original_members']:
                if m['source']=='OTA' and m['key'].startswith('ota:chr.lpk:'):
                    assert m['key']=='ota:chr.lpk:'+m['name'].lower()
                    verified['OTA']+=1
                if m['source']=='NP' and m['name'] in raw:
                    assert len(raw[m['name']])==1
                    line,row=raw[m['name']][0]
                    assert m['key']=='np-v101-bgi1539:data02100.arc:'+row[2]
                    verified['NP']+=1
    assert set(verified)=={'OTA','NP'}
    active={(x['source'],x['asset_key'])for x in lines(HERE/'formal-assets.jsonl')}
    records=[]
    for x in lines(HERE/'portraits.jsonl'):
        if not x['asset_key'].startswith('legacy:'):continue
        assert x['eligible'] and x['script_scene_count']==0
        src=x['source']
        name='chr/'+x['selected_name']
        r=selected[src,name];file=K/src.lower()/name
        tab=hd_index['立绘',Path(x['file']).name]
        buf=file.read_bytes()
        assert hashlib.md5(buf).hexdigest()==tab['输入md5'].lower() and len(buf)==r['out_bytes']
        assert tuple(map(int,tab['输入画布(w,h)'].split('x')))==struct.unpack_from('>II',buf,16)
        assert stem(x['selected_name'])==src.lower()+'_'+stem(r['orig_name'])
        data=dict(id=x['id'],source=src,selected_key=x['asset_key'],selected_file=rel(file),selected_sha256=sha(buf),
                  original_name=r['orig_name'],selected_size=list(struct.unpack_from('>II',buf,16)),selected_bytes=r['out_bytes'],
                  selection_record=rel(inputs[2 if src=='OTA' else 3]),upscale_input_md5=tab['输入md5'].lower(),active_plan=False)
        if src=='OTA':
            assert r['archive']=='CHR.LPK' and r['orig_name'].lower().endswith('.elg')
            data.update(archive=r['archive'],original_bytes=r['src_bytes'],original_asset_key='ota:chr.lpk:'+r['orig_name'].lower())
        else:
            assert src=='NP' and len(raw[x['variant']])==1
            ext=extracted[x['variant']]
            assert ext[1]=='立绘/'+r['orig_name'] and int(ext[4])==len(buf)
            assert digest(N/'素材提取/图片'/ext[1])==data['selected_sha256']
            i,rec=raw[x['variant']][0]
            assert rec[5]=='cbg'
            data.update(archive=rec[0],archive_record=rel(inputs[0]),line=i,original_bytes=int(rec[4]),offset=rec[3],archive_index=int(rec[2]),
                        original_asset_key='np-v101-bgi1539:data02100.arc:'+rec[2])
        assert data['original_asset_key'].casefold() not in blocked and (src,data['original_asset_key'])not in active
        records.append(data)
    assert len(records)==len({r['original_asset_key']for r in records})==51
    rows(LEGACY,records)
    save(HERE/'historical-pins.json',(js(dict(checked_namespace=verified,inputs={rel(p):digest(p) for p in inputs}))+'\n').encode())
    print(Counter(r['source']for r in records),verified)
if __name__=='__main__':
    assert __debug__
    build()
