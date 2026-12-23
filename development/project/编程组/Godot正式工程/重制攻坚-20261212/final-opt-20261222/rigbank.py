"""Persist only verified neutral vertex layouts and weights, with a single shared index."""
from paths import *
from compression import zstd
from concurrent.futures import ThreadPoolExecutor
from deploy import idle

FILE='WinglessMotion.wdb'
def build(label):
    idle()
    lower_priority()
    p=QA/'runs'/label
    run=json.loads((p/'result.json').read_bytes())
    assert run['mode']=='rigs' and run['ok'] and run['poses']['unique']>=320
    _,_,src=pck()
    assert digest(p/'before_sheet.gd')==sha(src['motion/actors/sheet.gd'])
    assert (p/'before.gd').read_bytes()==src['motion/actors/body.gd'].replace(b'res://motion/actors/sheet.gd',b'res://before_sheet.gd')
    rows=json.loads((p/'rigs.json').read_bytes())
    original=(p/'rigs.bin').read_bytes()
    assert len(original)==run['poses']['bytes'] and len(rows)==run['poses']['rows']
    def block(key):
        offset,size,decoded,expected=rows[key]
        assert decoded<4194304
        frame=original[offset:offset+size]
        raw=zstd.decompress(frame)
        assert len(raw)==decoded and sha(raw)==expected
        z=zstd.compress(raw,level=16)
        if len(z)>=len(frame):z=frame
        assert zstd.decompress(z)==raw
        return key,z
    bank=bytearray(b'WFO-RIG-01\0\0')
    chars={}
    with ThreadPoolExecutor(4) as pool:
        for key,z in pool.map(block,sorted(rows),buffersize=12):
            chars[key]=[len(bank),len(z),rows[key][2],sha(z)]
            bank.extend(z)
    safe_write(GAME/FILE,bank)
    save_json(QA/'geometry.json',chars)
    save_json(QA/'geometry-proof.json',{'version':PIN,'compiler':digest(HERE/'rig_probe.gdpart'),
        'test':label,'bytes':len(bank),'sha':sha(bank),'rows':len(rows),'inputs':run['poses']})
    print(len(chars),'frames',len(bank),'bytes',sha(bank))
if __name__=='__main__':build(sys.argv[1])
