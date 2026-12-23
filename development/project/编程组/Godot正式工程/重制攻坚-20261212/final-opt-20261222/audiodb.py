"""Shared, bit-exact Ogg headers. Eight seekable banks; original object keys and URIs remain unchanged."""
from ogg_pages import *
from overlay import add,edit
from itertools import groupby
from operator import itemgetter

MAGIC=b'WFO-AUDIO-01'
PREFIX=64
ROW=64
START=PREFIX+65537*2
PIN_PATH=QA/'sound-proof.json'
INDEX=QA/'sound.idx'
def path_for(bucket):
    assert 0<=bucket<8
    return GAME/f'WinglessSound{bucket}.wdb'
def payloads():
    base=source()
    media={k:(n,Path(k).stem,int('/r05/' in k))for k,n in base.items()}
    voices=json.loads((QA/'voices.json').read_bytes())
    for k,r in voices.items():
        if 'sha' not in r:continue
        other=k[:-4]+'.ogg'
        assert other not in media
        media[other]=(r['encoded'],r['sha'],2)
    assert len(media)==38372 and len({Path(k).stem for k in media})==len(media)
    return sorted(((Path(k).stem,k,*v)for k,v in media.items()))
def bucket(key):return int(key[:2],16)>>5
def envelope(idx):return MAGIC+struct.pack('<I',idx)
def pack():
    check_root()
    lower_priority()
    items=payloads()
    count=len(items)
    directory=bytearray(START+ROW*count)
    directory[:16]=envelope(count)
    last=0
    for pfx in range(65537):
        while last<count and int(items[last][0][:4],16)<pfx:last+=1
        struct.pack_into('<H',directory,PREFIX+2*pfx,last)
    assert last==count
    by_head={}
    chunks=[]
    total=0
    i=0
    assert not PIN_PATH.exists() and not INDEX.exists()
    for sid,chunk in groupby(items,lambda item:bucket(item[0])):
        bank=path_for(sid)
        assert bank.resolve()==bank and not bank.exists()
        tmp=bank.with_suffix('.assembling')
        checksum=hashlib.sha256()
        with tmp.open('xb') as dest:
            dest.write(envelope(sid))
            checksum.update(envelope(sid))
            here=i
            for key,k,size,pin,kind in chunk:
                path=GAME/k
                assert path.resolve()==path and path.stat().st_nlink==1
                raw=path.read_bytes()
                assert len(raw)==size and sha(raw)==pin and (kind==2 or key==pin)
                head,patch,start=pages(raw)
                assert head and 0<start<len(raw) and len(patch)==16
                second=27+head[26]+sum(head[27:27+head[26]])
                assert 26<second<len(head)-26
                if head not in by_head:
                    by_head[head]=len(directory)
                    directory.extend(head)
                h=by_head[head]
                assert h<1<<24
                offset=dest.tell()
                wire=memoryview(raw)[start:]
                dest.write(wire)
                checksum.update(wire)
                total+=size
                struct.pack_into('<32sIIIHH16s',directory,START+i*ROW,bytes.fromhex(key),
                                 offset,size,h|(kind<<24),start,second,patch)
                i+=1
            length=dest.tell()
            assert 0<length<2**31
            dest.flush()
            os.fsync(dest.fileno())
        assert length==tmp.stat().st_size and digest(tmp)==checksum.hexdigest()
        struct.pack_into('<I',directory,16+4*sid,length)
        tmp.rename(bank)
        chunks.append({'file':bank.name,'bytes':length,'sha':checksum.hexdigest(),'rows':i-here})
        print(bank.name, i-here,length,flush=True)
    assert len(chunks)==8 and i==count
    safe_write(INDEX,directory)
    proof={'version':PIN,'rows':count,'total':total,'bytes':len(directory),
           'heads':len(by_head),'index':sha(directory),'banks':chunks}
    proof['savings']=total-sum(v['bytes']for v in chunks)-len(directory)
    info=verify(proof)
    assert info['rows']==count
    save_json(PIN_PATH,proof)
    print({k:v for k,v in proof.items()if k!='banks'})
def verify(proof=None):
    if proof is None:proof=json.loads(PIN_PATH.read_bytes())
    bits=INDEX.read_bytes()
    assert sha(bits)==proof['index'] and len(bits)==proof['bytes']
    rows=payloads()
    assert proof['version']==PIN and proof['rows']==len(rows)
    assert bits[:16]==envelope(len(rows))
    stats=collections.Counter()
    i=0
    for sid,chunk in groupby(rows,lambda item:bucket(item[0])):
        bank=path_for(sid)
        rec=proof['banks'][sid]
        assert digest(bank)==rec['sha'] and bank.name==rec['file'] and bank.stat().st_size==rec['bytes']==struct.unpack_from('<I',bits,16+sid*4)[0]
        with bank.open('rb') as stream:
            assert stream.read(16)==envelope(sid)
            here=i
            for key,k,size,pin,flag in chunk:
                start,end=struct.unpack_from('<HH',bits,PREFIX+int(key[:4],16)*2)
                assert start<=i<end
                row=struct.unpack_from('<32sIIIHH16s',bits,START+ROW*i)
                ident,cursor,n,h,hlen,page2,patch=row
                assert ident.hex()==key and stream.tell()==cursor and size==n and flag==h>>24
                h&=0xffffff
                assert h>=START+len(rows)*ROW and h+hlen<=len(bits)
                header=bits[h:h+hlen]
                assert page2==27+header[26]+sum(header[27:27+header[26]])
                tail=stream.read(size-hlen)
                assert len(tail)==size-hlen
                result=rebuild(header,patch,tail)
                assert len(result)==n and sha(result)==pin
                stats['rows']+=1
                stats['bytes']+=n
                stats['regular' if flag==0 else 'r05' if flag==1 else 'vita']+=1
                i+=1
            assert stream.tell()==rec['bytes'] and i-here==rec['rows']
    assert stats['bytes']==proof['total']
    return stats
SOUND='const FastSound := preload("res://fast/sound.gd")\n'
DIRECT=set('''
ota_service_presentation otr_audio_runtime otr_aya06_runtime otr_aya_chapter_bank_audio
otr_visual_live_presentation otr_visual_mixed_audio prelude_audio_runtime
prelude_formal_audio_bindings presentation_audio_ot presentation_audio_se_ot
r24_bookmark_audio r24_present r24_coda_program side_ota_chapter_audio
'''.split())

def install(source,updates):
    proof=json.loads(PIN_PATH.read_bytes())
    index=INDEX.read_bytes()
    assert proof['version']==PIN and sha(index)==proof['index'] and len(index)==proof['bytes']
    for i,rec in enumerate(proof['banks']):
        assert path_for(i).stat().st_size==rec['bytes']
    updates['fast/sound_identity.gd']=('extends RefCounted\nconst SIZE := %d\nconst COUNT := %d\nconst SHA := "%s"\n'%(
        proof['bytes'],proof['rows'],proof['index'])).encode()
    updates['fast/sound.idx']=index
    updates['fast/sound.gd']=(HERE/'fast/sound.gd').read_bytes()
    merged=source|updates
    def get(k):return merged[k].decode('utf8')
    def put(k,t):
        s=add(t,SOUND) if 'FastSound.' in t else t
        assert merged[k]!=s.encode('utf8'),k
        updates[k]=s.encode('utf8')
    k='fast/data.gd'
    t=edit(get(k),'\tvar bytes := bounded(path, row[0], row[1])','''	var bytes:=FastSound.packet(path,row[1])
	if bytes.is_empty() and FileAccess.file_exists(path):
		bytes=bounded(path,row[0],row[1])
	if bytes.size()!=int(row[0]):return null''')
    put(k,t)
    for name in ('art','archive'):
        k='fast/'+name+'.gd'
        t=get(k)
        exists='file_exists' if name=='archive' else 'exists'
        digest_name='get_sha256' if name=='archive' else 'source_sha'
        for func,sig,call in [(exists,'bool','exists'),(digest_name,'String','hash_file')]:
            ref='static func '+func+'(path: String) -> '+sig+':\n'
            t=edit(t,ref,ref+'\tif path.ends_with(".ogg"):return FastSound.'+call+'(path)\n')
        if name=='archive':
            header='static func get_size(path: String) -> int:\n'
            t=edit(t,header,header+'\tif path.ends_with(".ogg"):return FastSound.length(path)\n')
        put(k,t)
    k='formal/presentation_catalog.gd'
    t=edit(get(k),'AudioStreamOggVorbis.load_from_file(local)','FastSound.stream(local)')
    t=edit(t,'not encoded.is_empty() and FastArchive.file_exists(encoded)','not encoded.is_empty() and FastSound.exists(encoded,true)')
    put(k,t)
    k='formal/unified_picture_store.gd'
    ref='func _verified(path: String, sha: String, byte_count: Variant, raster: Variant) -> Dictionary:\n'
    t=edit(get(k),ref,ref+'''	if path.ends_with(".ogg") and FastSound.locate(path)>=0:
		if raster!=null or sha!=path.get_file().get_basename():return {}
		if not _verified_files.has(path):
			if FastSound.hash_file(path)!=sha:return {}
			_verified_files[path]={"sha256":sha,"bytes":FastSound.length(path)}
		var count:int=_verified_files[path]["bytes"]
		if count<=0 or (byte_count!=null and (not _integral(byte_count) or int(byte_count)!=count)):return {}
		return {"path":path,"identity":"sha256:"+sha,"sha256":sha,"bytes":count,"raster_size":raster}
''')
    put(k,t)
    k='formal/np_r10_media_access.gd'
    put(k,edit(get(k),'AudioStreamOggVorbis.load_from_file(path)','FastSound.stream(path)'))
    k='flowchart/flow_guide_voice_source.gd'
    put(k,edit(get(k),'\tvar file := FileAccess.open(root.path_join(resource.trim_prefix("res://")), FileAccess.READ)',
            '''	var path:=root.path_join(resource.trim_prefix("res://"))
	var packet:=FastSound.packet(path)
	if not packet.is_empty():
		if packet.size()!=int(record["bytes"]) or path.get_file().get_basename()!=record["sha256"]:return null
		return AudioStreamOggVorbis.load_from_buffer(packet)
	var file := FileAccess.open(path, FileAccess.READ)'''))
    for name in sorted(DIRECT):
        k='formal/'+name+'.gd'
        t=get(k).replace('FileAccess.file_exists(','FastSound.exists(').replace('FileAccess.get_sha256(','FastSound.hash_file(')
        t=t.replace('AudioStreamOggVorbis.load_from_file(path)','FastSound.stream(path)')
        put(k,t)

if __name__=='__main__':
    if '--pack' in sys.argv:pack()
    else:print(verify())
