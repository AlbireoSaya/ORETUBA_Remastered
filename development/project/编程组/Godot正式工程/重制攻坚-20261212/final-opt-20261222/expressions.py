"""Random-access original iris pixels, eye-fold samples and a single face record.
No geometry synthesis, re-quantisation, row edits or repacking of the game here.
"""
from paths import *
from overlay import add,edit,block,read
from concurrent.futures import ThreadPoolExecutor
from compression import zstd
from collections import defaultdict
import re,struct

PACK=QA/'compiled-data/expressions'
EVENTS={'iris_patch':'iris','paired':'lids','lf_guide':'folds'}
JOINS='motion/faces/joins.json'
VOICE='motion/voice/curves.bin'
CELLS='fast/eyes.idx'
PAGES='fast/joins.bin'
TAG=b'WFO-EXPRESSION1\0'
assert len(TAG)==16
def compact(v):
    return json.dumps(v,separators=(',',':'),ensure_ascii=False).encode()
def references(src):
    points=defaultdict(set)
    def visit(v,k=''):
        if isinstance(v,dict):
            if {'bytes','offset','digest'}<=v.keys():
                assert k in EVENTS
                points[EVENTS[k]].add((v['offset'],v['bytes'],v['digest']))
            for key,child in v.items():visit(child,key)
        elif isinstance(v,list):
            for child in v:visit(child,k)
    for name in ('index','lids','links'):visit(json.loads(src['motion/events/'+name+'.json']))
    assert {k:len(v) for k,v in points.items()}=={'iris':192,'lids':24,'folds':178}
    return {k:sorted(v) for k,v in points.items()}
def segments(raw):
    # Copy original JSON lexemes. Do not round-trip calibrated points through floats.
    text=raw.decode('utf8')
    assert text[0]=='{'
    ix=1
    read_one=json.JSONDecoder().raw_decode
    keys=set()
    while True:
        key,colon=read_one(text,ix)
        assert isinstance(key,str) and key not in keys and text[colon]==':'
        keys.add(key)
        value,end=read_one(text,colon+1)
        assert isinstance(value,(dict,list))
        yield key,text[colon+1:end].encode()
        if text[end]=='}':break
        assert text[end]==','
        ix=end+1
    assert not text[end+1:].strip() and len(keys)==942
def compress(raw):
    chunk=zstd.compress(raw,level=17)
    assert zstd.decompress(chunk)==raw
    return chunk
def add_chunk(buf,raw,enc):
    info=[len(buf),len(enc),len(raw),sha(enc)]
    buf.extend(enc)
    return info
def fabric(src):
    events=references(src)
    table={}
    built={}
    with ThreadPoolExecutor(4) as workers:
        for name,spans in events.items():
            key='motion/events/'+name+'.bin'
            raw=src[key]
            data=bytearray(TAG)
            index={}
            blocks=[]
            end=0
            for off,n,pin in spans:
                assert off==end and 0<n<=8*1024**2 and sha(raw[off:off+n])==pin
                end+=n
                blocks.append(raw[off:off+n])
            assert end==len(raw)
            for (off,n,pin),old,packet in zip(spans,blocks,workers.map(compress,blocks),strict=True):
                index[str(off)]=add_chunk(data,old,packet)
            table[name]=index
            built[key]=bytes(data)
        raw=src[JOINS]
        items=list(segments(raw))
        pages=[]
        lookup={}
        for i in range(0,len(items),32):
            page=bytearray()
            for k,value in items[i:i+32]:
                lookup[k]=[len(pages),len(page),len(value)]
                page.extend(value)
            assert 0<len(page)<131072
            pages.append(bytes(page))
        wire=bytearray(TAG)
        rows=[add_chunk(wire,a,b)for a,b in zip(pages,workers.map(compress,pages),strict=True)]
        built[JOINS]=compact({'rows':lookup,'pages':rows})
        built[PAGES]=bytes(wire)
    built[CELLS]=compress(compact(table))
    built[VOICE]=compress(src[VOICE])
    pins={'cells':[len(built[CELLS]),sha(built[CELLS]),len(compact(table))],
          'joins':[len(built[JOINS]),sha(built[JOINS])],'voice':[len(built[VOICE]),sha(built[VOICE])]}
    return built,pins
def bake():
    lower_priority()
    _,_,src=pck()
    built,pins=fabric(src)
    original={k:sha(src[k]) for k in built if k in src}
    assert len(original)==5
    for k,v in built.items():safe_write(PACK/k,v)
    size=sum(len(src[k])for k in original)
    final=sum(map(len,built.values()))
    assert final<size
    save_json(PACK/'index.json',{'release':PIN,'original':original,'new':{k:sha(v)for k,v in built.items()},
        'pins':pins,'before':size,'after':final})
    print('Expressions',size,final,{k:len(v)for k,v in built.items()},flush=True)

def install(src,new):
    proof=json.loads((PACK/'index.json').read_bytes())
    assert proof['release']==PIN
    for k,pin in proof['original'].items():assert pin==sha(src[k])
    for k,pin in proof['new'].items():
        chunk=(PACK/k).read_bytes()
        assert k not in new and sha(chunk)==pin
        new[k]=chunk
    s=read('fast/expressions.gd')
    for name,vals in proof['pins'].items():s=edit(s,'@'+name.upper()+'@',compact(vals).decode())
    new['fast/expressions.gd']=s.encode()
    decl='const Expressions:=preload("res://fast/expressions.gd")\n'
    k='motion/events/surface.gd'
    s=add(new.get(k,src[k]).decode(),decl)
    for data,var in [('lids','eyes'),('iris','pixels')]:
        a='\tvar handle := FileAccess.open("res://motion/events/'+data+'.bin",FileAccess.READ)'
        b='\tvar patch_img := Image.create_from_data(w,h,false,Image.FORMAT_RGBA8,'+var+')'
        s=block(s,a,b,'\tvar '+var+':=Expressions.piece("'+data+'",proof)\n\tif '+var+'.size()!=w*h*4:return false')
    s=block(s,'\tvar stream := FileAccess.open("res://motion/events/folds.bin",FileAccess.READ)',
        '\tvar field := Image.create_from_data(65,4*count,false,Image.FORMAT_RGBAF,samples)',
        '\tvar samples:=Expressions.piece("folds",ref)\n\tif samples.size()!=size:return false')
    new[k]=s.encode()
    # Refresh the exact source witness and extend it to the reader. Leave
    # the approved image list, use IDs, skin, shader and link hashes intact.
    contract='motion/events/contract.gd'
    assert contract not in new
    raw=src[contract].decode()
    raw=edit(raw,'const SURFACE := "'+sha(src[k])+'"','const SURFACE := "'+sha(new[k])+'"')
    owner='motion/events.gd'
    t=new.get(owner,src[owner]).decode()
    guard='FileAccess.get_sha256(DIR+"surface.gd") != Contract.SURFACE'
    checks=[guard]
    for path,constant in [('fast/expressions.gd','EXPRESSION'),('fast/data.gd','READER'),('fast/integrity.gd','DIGEST')]:
        raw+='\nconst '+constant+' := "'+sha(new[path])+'"\n'
        checks.append('FileAccess.get_sha256("res://'+path+'") != Contract.'+constant)
    new[contract]=raw.encode()
    new[owner]=edit(t,guard,' \\\n\t\t\t\tor '.join(checks)).encode()
    k='motion/faces/face.gd'
    s=add(new.get(k,src[k]).decode(),decl)
    s=block(s,'const JOINS := "res://motion/faces/joins.json"','func _bind_joins(key: String,','')
    s=block(s,'\tif not _joins_ready:', '\tif entry is Dictionary and entry.has("cover"):',
        '\tvar entry:Variant=Expressions.face(key)\n\tif entry==null:return')
    s=edit(s,'_joins.is_empty()','Expressions.failed(str(facial.get("id","")))')
    assert '_joins_ready'not in s
    new[k]=s.encode()
    k='motion/voice.gd'
    s=add(new.get(k,src[k]).decode(),decl)
    s=edit(s,'const DATA := "res://motion/voice/curves.bin"\n','')
    s=block(s,'\tvar file := FileAccess.open(DATA,FileAccess.READ)','\tif payload.size() != Map.SIZE',
        '\tvar payload:=Expressions.curves(Map.SIZE,Map.SHA256)')
    s=block(s,'\tvar digest := HashingContext.new()','func _resolve(digest:', '\t_bytes=payload')
    new[k]=s.encode()

def check_contract(pack):
    sig=pack['motion/events/contract.gd'].decode()
    bindings={'LINKS':'motion/events/links.json','INDEX':'motion/events/index.json',
        'LIDS':'motion/events/lids.json','SKIN':'routes/eyes/skin.gdshaderinc',
        'SURFACE':'motion/events/surface.gd','SHADER':'motion/events/paper.gdshader',
        'EXPRESSION':'fast/expressions.gd','READER':'fast/data.gd','DIGEST':'fast/integrity.gd'}
    for name,file in bindings.items():
        assert 'const '+name+' := "'+sha(pack[file])+'"' in sig,(name,file)
    assert pack['motion/events.gd'].count(b'Contract.')>=len(bindings)

if __name__=='__main__':bake()
