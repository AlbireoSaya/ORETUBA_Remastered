"""Metadata only, no text or sounds are delivered with the port."""
import gzip,csv,io,struct,wave
from paths import *
from curtain_names import reviewed
from take_evidence import load
import voice_port

PORT=LAB/'男主配音接口'
TEST=QA/'curtain/voice'
TABLE=PORT/'locations.tsv.gz'
FIRST='OT:s01_02a.sob@line-159'
OLD='OT:s01_01a.sob@line-13'

def write_catalog():
    changes=reviewed()[0]
    stream=io.StringIO(newline='')
    writer=csv.writer(stream,delimiter='\t',lineterminator='\n')
    used=set()
    counts={}
    base=SRC/'formal_data/manuscript-r01'
    for source,scenes in sorted(load(base/'index.json')['scenes'].items()):
        for scene,description in sorted(scenes.items()):
            f=base/description['file']
            assert digest(f)==description['sha256']
            doc=load(f)
            assert (source,scene)==(doc['source'],doc['scene'])
            for step,r in doc['steps'].items():
                if r.get('voice_hint'):continue
                who,content=r['speaker'],r['text']
                if r['id'] in changes:
                    if changes[r['id']]==1:who='鹰志'
                    else:content=content.replace('汰架示','鹰志')
                key=source+':'+scene+'@'+step
                assert key not in used and not any(x in who+key for x in ('\n','\r','\t'))
                used.add(key)
                counts[source]=counts.get(source,0)+1
                writer.writerow((key,r['id'],who,sha((who+'\n'+content).encode())))
    raw=stream.getvalue().encode()
    data=gzip.compress(raw,compresslevel=6,mtime=0)
    safe_write(TABLE,data)
    safe_write(PORT/'voice_port.py',(HERE/'voice_port.py').read_bytes())
    safe_write(PORT/'男主配音接口说明.md',(HERE/'voice_port.md').read_bytes())
    safe_write(PORT/'voices.tsv',b'key\trole\tclip\r\n')
    print(counts,len(data),digest(TABLE))
    return voice_port.catalog(TABLE)

def fixtures(lookup):
    assert FIRST in lookup and OLD not in lookup and not (GAME/'VoicePatch').exists()
    f=io.BytesIO()
    with wave.open(f,'wb') as out:
        out.setparams((1,2,24000,0,'NONE','not compressed'))
        out.writeframes(b'\x00\x00'*(4*24000))
    wav=f.getvalue()
    rows=['key\trole\tclip']
    roles=voice_port.ROLES
    for i,role in enumerate(roles):
        key=FIRST if not i else next(k for k,x in lookup.items() if x[1]==['鹰志','鹫介','隼人','迦楼罗','小鹰志','鹰志'][i] and k!=FIRST and (i<5 or k.startswith('OTA:')))
        rows.append(key+'\t'+role+'\tqa')
        safe_write(TEST/role/'v_qa.wav',wav)
    safe_write(TEST/'voices.tsv',('\r\n'.join(rows)+'\r\n').encode())
    safe_write(TEST/'index.json',voice_port.prepare(TEST,lookup))
    safe_write(TEST/'TAK/v_invalid.wav',b'not a wave')
    safe_write(TEST/'bad/index.json',b'{"schema":')
    native=load(SRC/'formal_data/manuscript-r01/scenes/ot/s01_01a.json')['steps']['line-13']
    assert native['voice_hint']=='TAK1004'
    print(rows[1:],sha(wav))
if __name__=='__main__':fixtures(write_catalog())
