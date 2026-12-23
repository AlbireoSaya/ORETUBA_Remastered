"""Build the rest shape once using the unmodified Godot algorithms."""
from paths import *
from overlay import read,add,edit
from compression import zstd
from textwrap import indent
import re
APPROVAL=QA/'sheet-weights.json'

def publish(tag):
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',tag)
    p=QA/'runs'/tag
    report=json.loads((p/'result.json').read_bytes())
    assert report['ok'] and report['mode']=='sheet' and not report['errors']
    assert report['delta']==digest(QA/'runtime.delta.pck')
    _,_,src=pck()
    ref=report['sheet']
    assert ref['points']==4193280 and ref['rejected']==9 and ref['surfaces']==4 and ref['mapped']==432
    assert ref['template']==digest(p/'before_sheet.gd')==sha(src['motion/actors/sheet.gd'])
    assert ref['mapper']==digest(p/'before_map.gd')==sha(src['motion/actors/mapped.gd'].replace(
        b'res://motion/actors/sheet.gd',b'res://before_sheet.gd').replace(
        b'res://motion/actors/body.gd',b'res://before.gd'))
    raw=(p/'bind.bin').read_bytes()
    assert sha(raw)==ref['pin'] and 200000<len(raw)<2097152
    wire=zstd.compress(raw,level=18)
    assert zstd.decompress(wire)==raw
    safe_write(QA/'uniform.zst',wire)
    save_json(APPROVAL,{'build':PIN,'source':ref['template'],'mapping':sha(src['motion/actors/mapped.gd']),'test':tag,
                        'result':digest(p/'result.json'),'length':len(wire),'pin':sha(wire),'bytes':len(raw)})
    print('Body forms',len(raw),len(wire),ref['init'],ref['prepared'])

def install(src,new):
    if not APPROVAL.is_file():return
    p=json.loads(APPROVAL.read_bytes())
    assert p['build']==PIN and p['source']==sha(src['motion/actors/sheet.gd']) and p['mapping']==sha(src['motion/actors/mapped.gd'])
    assert p['result']==digest(QA/'runs'/p['test']/'result.json')
    k='fast/forms.gd'
    wire=(QA/'uniform.zst').read_bytes()
    assert p['pin']==sha(wire) and len(wire)==p['length']
    new['fast/sheet.bin']=wire
    new[k]=read(k).replace('@PIN@',p['pin']).replace('@WIRE@',str(p['length'])).replace('@BYTES@',str(p['bytes'])).encode()
    k='motion/actors/sheet.gd'
    t=edit(new[k].decode(),'\tfor row in ROWS:', '''	if preload("res://fast/forms.gd").bind_body(self):
		points=rest.duplicate()
		_sampler.setup(self,true)
		return
	for row in ROWS:''')
    new[k]=t.encode()
    k='motion/actors/mapped.gd'
    t=new[k].decode()
    left=t.index('\tvar size := Body.xy(body.size)')
    right=t.index('\tpoints.resize(_rest.size())',left)
    new[k]=(t[:left]+'\tif not preload("res://fast/forms.gd").padded(self,body):\n'+indent(t[left:right],'\t')+t[right:]).encode()
if __name__=='__main__':publish(sys.argv[1])
