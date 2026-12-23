"""Exact byte-range addressing for portrait profiles, mouth profiles and site tables."""
from paths import *
from overlay import edit,read,add,block
from compression import zstd
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import re
ROOT_DIR='motion/identity/'
SPEECH='motion/faces/speech.json'
PAYLOAD='fast/portraits.bin'
PACK=QA/'compiled-data/portraits'
STEP=64*1024

def spans(text,start=0):
    # The pinned maps are compact JSON. Preserve punctuation, object order,
    # line endings and the original spelling of all scalar values.
    is_list=text[start]=='['
    assert is_list or text[start]=='{'
    end=']'if is_list else '}'
    pos=start+1
    readone=json.JSONDecoder().raw_decode
    n=0
    while text[pos]!=end:
        if is_list:key=n
        else:
            key,colon=readone(text,pos)
            assert isinstance(key,str) and text[colon]==':'
            pos=colon+1
        _,over=readone(text,pos)
        assert text[over] in (',',end)
        yield key,pos,over
        n+=1
        pos=over+int(text[over]==',')

def index(raw,source):
    text=raw.decode()
    locations={}
    positions=set()
    for name,a,b in spans(text):
        assert name not in locations
        positions.update((a,b))
        if source:
            assert name in ('views','scenes','media','products')
            group={}
            for key,i,j in spans(text,a):
                assert key not in group and a<i<j<b
                positions.update((i,j))
                group[key]=[i,j]
            locations[name]=group
        else:
            locations[name]=[a,b]
    if source:assert set(locations)=={'views','scenes','products','media'}
    table={}
    n=last=0
    for p in sorted(positions):
        n+=len(text[last:p].encode())
        last=p
        table[p]=n
    def coordinates(v):
        if isinstance(v,dict):
            return {k:coordinates(w) for k,w in v.items()}
        a,b=v
        x,y=table[a],table[b]
        assert text[a:b].encode()==raw[x:y] and 0<=x<y<=len(raw)
        return [x,y-x]
    result=coordinates(locations)
    if source:
        result['views']=list(result['views'].values())
        assert len(result['views'])==len(json.loads(raw)['views'])
    return result

def maps(src):
    return sorted([k for k in src if k.startswith((ROOT_DIR+'profile-',ROOT_DIR+'source-')) and k.endswith('.json')]+[SPEECH])

def pack_one(args):
    path,raw=args
    view=index(raw,'/source-'in path)
    frames=[]
    for start in range(0,len(raw),STEP):
        page=raw[start:start+STEP]
        data=zstd.compress(page,level=16)
        assert zstd.decompress(data)==page
        frames.append([data,len(page)])
    return path,view,frames

def bake():
    lower_priority()
    _,_,src=pck()
    paths=maps(src)
    assert len(paths)==42
    stream=bytearray(b'WFO-PORTRAITS-1\0')
    assert len(stream)==16
    dirs={}
    counts=Counter()
    with ThreadPoolExecutor(4) as workers:
        for key,items,blocks in workers.map(pack_one,[(k,src[k])for k in paths]):
            refs=[]
            for blob,n in blocks:
                refs.append([len(stream),len(blob),n,sha(blob)])
                stream.extend(blob)
            name=Path(key).stem
            assert name not in dirs
            if name.startswith('source-'):
                for category in items:counts[category]+=len(items[category])
            else:counts['speech' if key==SPEECH else 'profile']+=len(items)
            desc=json.dumps({'items':items,'blocks':refs,'schema':1},ensure_ascii=False,separators=(',',':')).encode()
            assert 0<len(desc)<262144
            dirs[name]=[key,len(desc),sha(desc),len(src[key]),sha(src[key])]
            safe_write(PACK/key,desc)
    total=sum(x[3] for x in dirs.values())
    final=sum(x[1] for x in dirs.values())+len(stream)
    assert final<total
    safe_write(PACK/PAYLOAD,stream)
    save_json(PACK/'index.json',{'source':PIN,'hash':sha(stream),'maps':dirs,'count':counts,'before':total,'after':final})
    print('Portrait maps',total,final,len(stream),dict(counts))

def install(src,new):
    checked=json.loads((PACK/'index.json').read_bytes())
    wire=(PACK/PAYLOAD).read_bytes()
    assert checked['source']==PIN and sha(wire)==checked['hash']
    dirs=checked['maps']
    assert {v[0]for v in dirs.values()}==set(maps(src))
    for name,(k,size,sig,n,old)in dirs.items():
        assert Path(k).stem==name and k not in new and sha(src[k])==old and n==len(src[k])
        v=(PACK/k).read_bytes()
        assert len(v)==size and sha(v)==sig
        new[k]=v
    new[PAYLOAD]=wire
    code=edit(read('fast/portraits.gd'),'@MAPS@',json.dumps(dirs,separators=(',',':')))
    new['fast/portraits.gd']=code.encode()
    use='const Profiles:=preload("res://fast/portraits.gd")\n'
    k='motion/faces/speech.gd'
    s=add(new.get(k,src[k]).decode(),use)
    s=edit(s,'const TABLE := "res://motion/faces/speech.json"\n','')
    s=edit(s,'static var _profiles := {}\n','')
    s=block(s,'\t\tif FileAccess.file_exists(TABLE):','\tif not row.get("kind","")',
        '\tvar row:=Profiles.record("speech",id)')
    new[k]=s.encode()
    k='motion/identity.gd'
    s=add(new.get(k,src[k]).decode(),use)
    s=edit(s,'static var _profiles := {}\n','')
    s=edit(s,'\tvar path := ROOT + name + ".json"', '''	if name.begins_with("profile-") or name.begins_with("source-"):
		return Profiles.full(name)
	var path := ROOT + name + ".json"''')
    s=edit(s,'\tvar table := _cached(_profiles,actor,"profile-" + actor,6)\n\tvar item: Variant = table.get(canonical)',
        '\tvar item: Variant = Profiles.record("profile-"+actor,canonical)')
    s=edit(s,'\tvar chapter := _chapter(source)\n\tif chapter.is_empty() or scene.is_empty()',
        '\tvar chapter:String=_index.get("chapters",{}).get(source,"")\n\tif chapter.is_empty() or scene.is_empty()')
    s=edit(s,'chapter.get("products",{}).get(tag,[])','Profiles.legacy(chapter,true,tag)')
    s=edit(s,'chapter.get("media",{}).get(scene,[])','Profiles.legacy(chapter,false,scene)')
    s=edit(s,'\tvar rows := _site(source,q.scene,_chapter(source))','\tvar rows := _page_site(source,q.scene)')
    s+='''

static func _page_site(source:String,scene:String)->Dictionary:
	var tag:=JSON.stringify([source,scene])
	if _sites.has(tag):return _sites[tag]
	var name:String=_index.get("chapters",{}).get(source,"")
	if name.is_empty():return {}
	return _site(source,scene,Profiles.select_scene(name,scene))
'''
    new[k]=s.encode()

if __name__=='__main__':bake()
