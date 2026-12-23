"""Build a local provenance index for dd4f882e. No source-media payloads are written."""
from pathlib import Path
from compression import zstd
from collections import defaultdict, Counter
import base64, re, argparse, hashlib, json, struct, sqlite3
from pack import payload, PIN,sha,check

ROOT=Path(__file__).resolve().parents[1]
GAME=ROOT/'game'
LOCAL=ROOT/'assets/local'
DB=LOCAL/'final.sqlite3'

def load(path):
    return json.loads(path.read_bytes())

def table(name):
    return json.loads(zstd.decompress((GAME/'fast'/(name+'.idx')).read_bytes()))

def require(ok,what):
    if not ok:
        raise ValueError(what)

def make(args):
    base=args.game
    files=load(ROOT/'assets/install.json')
    require(files['Wingless.pck'][1]==PIN,'Wrong installation')
    source=sqlite3.connect(args.provenance.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    native=defaultdict(set)
    src=defaultdict(set)
    raw=defaultdict(set)
    pixels=defaultdict(set)
    for s,key,kind,identity,h in source.execute('select source,asset_key,kind,native_identity,raw_sha256 from original_asset'):
        if h:raw[h].add((s,key))
        if identity and identity.startswith('rgba8:'):pixels[identity.split(':')[-1]].add((s,key))
    for h,s,key in source.execute('select distinct p.object_sha256,u.source,u.asset_key from recipe_part p join original_use u on u.recipe_id=p.recipe_id'):
        src[h].add((s,key or ''))
    for h,s,key in source.execute('select distinct l.old_sha256,u.source,u.asset_key from legacy_media_link l join original_use u on u.id=l.original_use_id'):
        src[h].add((s,key or ''))
    rgba=dict(source.execute('select sha256,rgba_sha256 from object where rgba_sha256 is not null'))
    if args.raster:
        for path,n,mode,w,h,pixel,*rest in load(args.raster):
            rgba[Path(path).stem]=pixel
    plan=load(base/'formal_data/image-library/objects-plan.json')['objects']+load(base/'formal_data/image-library/portable-objects-plan.json')['objects']
    locations={x['sha256']:x.get('source_locations',[]) for x in plan}
    for x in plan:
        if x.get('rgba8_sha256'):rgba.setdefault(x['sha256'],x['rgba8_sha256'])
    for h,path in source.execute("select object_sha256,package_path from package_file where package_path like '%.ogg'"):
        locations.setdefault(h,[]).append('r05/'+path)
    for item in load(base/'formal_data/image-library/r27-prelude-eye-objects.json')['objects']:
        for use in item['uses']:
            src[item['sha256']].add(('Prelude',use['member']))
            native[item['sha256']].add(('Prelude',use['member']))
    if args.donors:
        for obj in load(args.donors/'runtime/r02/assets.json'):
            locations.setdefault(obj['sha256'],[]).append(obj['path'])
        for name in ('otv-fit/otv-atlas-r01','otv-fit/otv-r01','pc-fit/pc-extra','pc-fit/pc','pc-fit/smoothing-r02','runtime/r02/np-finish'):
            for obj in load(args.donors/(name+'.json')):
                key=obj['asset_key']
                tag='OTV' if name.startswith('otv-') else ('NP' if 'np-finish' in name else key.split(':')[0].upper())
                if tag=='PRELUDE':tag='Prelude'
                for part in obj['parts']:
                    if 'sha256' in part:src[part['sha256']].add((tag,key))
    prelude=zstd.decompress(base64.b64decode((base/'formal_data/prelude-audio-catalog-r01.txt').read_bytes()))
    for key in set(re.findall(rb'[a-f0-9]{64}',prelude)):
        src[key.decode()].add(('Prelude','prelude-audio-catalog-r01.txt'))
    for item in load(base/'formal_data/gallery-catalog/index.json')['pictures']:
        h=item['image']['sha256']
        for s in item['sources']:src[h].add((s,item['id']))
    for h,px in rgba.items():
        if px in pixels:native[h].update(pixels[px])
    db=sqlite3.connect(':memory:')
    db.executescript("""
    create table files(path text primary key,bytes integer,sha256 text,scope text) without rowid;
    create table members(path text primary key,local_path text,sha256 text,scope text) without rowid;
    create table assets(kind text,key text,file text,offset integer,bytes integer,sha256 text,method text,scope text,base text,primary key(kind,key)) without rowid;
    create table origin(key text,source text,asset text,relation text,primary key(key,source,asset,relation)) without rowid;
    create table locations(key text,reference text,primary key(key,reference)) without rowid;
    create table motion_refs(id text primary key,key text) without rowid;
    """)
    def provenance(key):
        tags=set()
        for name,links in [('raw',raw.get(key,())),('pixels',native.get(key,())),('use',src.get(key,()))]:
            for s,k in links:
                tags.add(name)
                db.execute('insert or ignore into origin values(?,?,?,?)',(key,s,k,name))
        for path in locations.get(key,()):
            db.execute('insert or ignore into locations values(?,?)',(key,path))
            if '素材提取/' in path or '解包/' in path:tags.add('direct')
        return tags
    def scope(key,art=False):
        tags=provenance(key)
        if tags & {'raw','pixels','direct'}:return 'native-hold'
        if art and any(('美术统一_超分/' in p or '立绘母版与舞台派生' in p) for p in locations.get(key,())):
            return 'MIT-art-candidate'
        return 'review'
    def asset(kind,key,file,start,size,pin,method,rights,parent=None):
        db.execute('insert into assets values(?,?,?,?,?,?,?,?,?)',(kind,key,file,start,size,pin,method,rights,parent))
    for path,(size,pin) in files.items():
        file=base/check(path)
        require(file.stat().st_size==size,path)
        if args.full:
            with file.open('rb') as fp:require(hashlib.file_digest(fp,'sha256').hexdigest()==pin,path)
        status=scope(pin,path.endswith(('.jpg','.png')))
        if path.endswith(('.sob','.tob')):status='native-hold'
        elif path=='Wingless.exe' or path.startswith('licenses/') or (path.endswith('.dll') and path!='WinglessRaster.dll'):status='third-party'
        elif path.endswith(('.gd','.cmd')) or path=='WinglessRaster.dll':status='MIT-code'
        elif path.endswith(('.wdb','.pck','.assets')):status='container-hold'
        db.execute('insert into files values(?,?,?,?)',(path,size,pin,status))
    for k,(rel,pin) in load(ROOT/'assets/members.json').items():
        require(sha(payload(ROOT,rel))==pin,k)
        status=scope(pin,k.endswith('.png'))
        if k.startswith('addons/') or k.endswith(('.fontdata','.ttf.import','OFL.txt')):status='third-party'
        elif k.endswith(('.gd','.gdshader','.gdshaderinc','.gdextension')):status='MIT-code'
        elif k.endswith(('.sample','.pcm','.wav.import')):status='audio-hold'
        if k=='formal/otr_aya_snow_retail_data.gd':status='mixed-native'
        db.execute('insert into members values(?,?,?,?)',(k,rel,pin,status))
    art=table('art')
    for key,row in art.items():
        folder=['image-library','gallery-catalog','portrait-reuse'][row[8]]
        name=f'formal_data/{folder}/objects/{key[:2]}/{key}'+('.wfi' if len(row)==10 else '.webp')
        require(files.get(name)==row[4:6] and (not row[6] or row[6] in art),name)
        policy=scope(key,True)
        if row[6] and policy=='MIT-art-candidate':policy='review-base'
        asset('art',key,name,0,row[4],row[5],'bandpack.py' if len(row)==10 else ('donors.py' if row[8]==2 else 'pictures.py'),policy,row[6] or None)
        db.execute('update files set scope=? where path=?',(policy,name))
    for key,row in table('waves').items():
        name=f'formal_data/media/{key[:2]}/{key}.wav.zst'
        require(files.get(name)==row[1:3],name)
        asset('wave',key,name,0,row[1],row[2],'pcm.py',scope(key))
    for key,row in table('archive').items():
        name=key+'.wfc'
        require(files.get(name)==row[2:4],name)
        asset('archive',key,name,0,row[2],row[3],'archive.py','review',row[1])
    def block(kind,key,file,buf,off,size,pin,method,rights='review',parent=None):
        require(off>=0 and size>0 and off+size<=len(buf) and sha(buf[off:off+size])==pin,(file,key,off))
        asset(kind,key,file,off,size,pin,method,rights,parent)
    for kind,idx,file,at,method in [('story','documents','WinglessStory.wdb',2,'database.py'),('geometry','geometry','WinglessMotion.wdb',0,'rigbank.py'),('scene','scenes','res://fast/projection.dat',3,'routebank.py')]:
        buf=((GAME/file[6:]) if file.startswith('res://') else (base/file)).read_bytes()
        for key,row in table(idx).items():
            block(kind,key,file,buf,row[at],row[at+1],row[at+3],method,parent=row[1] if kind=='story' else None)
    motion=load(GAME/'motion/resources/index.json')
    db.executemany('insert into motion_refs values(?,?)',motion['refs'].items())
    name='WinglessMotion.assets'
    buf=(base/name).read_bytes()
    for key,row in motion['images'].items():
        if row[0]==0:block('motion',key,name,buf,row[4],row[1],key,'motion/asset_io.gd',scope(key,True))
    for key,row in motion['regions'].items():
        if row[6]>0:block('region',key,name,buf,row[6],row[7],row[8],'motion/asset_io.gd',parent=row[0])
    for tag,rows in table('eyes').items():
        name=f'motion/events/{tag}.bin'
        buf=(GAME/name).read_bytes()
        for key,row in rows.items():block('eye',tag+'/'+key,'res://'+name,buf,row[0],row[1],row[3],'fast/expressions.gd')
    index=(GAME/'fast/sound.idx').read_bytes()
    voices=table('voices')
    count,=struct.unpack_from('<I',index,12)
    require(index[:12]==b'WFO-AUDIO-01' and count==38372,'sound index')
    sid=-1
    for i in range(count):
        ident,off,size,ref,hlen,page,patch=struct.unpack_from('<32sIIIHH16s',index,64+65537*2+i*64)
        key=ident.hex()
        if ident[0]>>5!=sid:
            if sid>=0:require(cursor==len(buf),name)
            sid=ident[0]>>5
            name=f'WinglessSound{sid}.wdb'
            buf=(base/name).read_bytes()
            require(buf[:16]==index[:12]+struct.pack('<I',sid),name)
            cursor=16
        require(off==cursor and size>hlen,(name,off))
        cursor=off+size-hlen
        start=ref & 0xffffff
        head=bytearray(index[start:start+hlen])
        for j,where in enumerate((14,22,page+14,page+22)):
            head[where:where+4]=patch[j*4:j*4+4]
        head.extend(buf[off:cursor])
        pin=voices[key][1] if ref>>24==2 else key
        require(len(head)==size and sha(head)==pin,(name,key))
        status=scope(key)
        asset('sound',key,name,off,size-hlen,pin,'audiodb.py + fast/sound.idx#'+str(i),status)
    require(cursor==len(buf),name)
    report={'pck':PIN,'origin_by_use':dict(db.execute('select kind,count(*) from assets where exists(select 1 from origin where origin.key=assets.key) group by kind')),'files':len(files),'file_hashes_rechecked':args.full,
            'members':db.execute('select count(*) from members').fetchone()[0],
            'records':dict(db.execute('select kind,count(*) from assets group by kind')),
            'art_policy':dict(db.execute("select scope,count(*) from assets where kind='art' group by scope")),
            'origin_matches':dict(db.execute("select kind,count(*) from assets where exists(select 1 from origin where origin.key=assets.key) or exists(select 1 from locations where locations.key=assets.key) group by kind"))}
    db.commit()
    LOCAL.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(DB) as target:db.backup(target)
    text=json.dumps(report,ensure_ascii=False,indent=2)
    (LOCAL/'summary.json').write_text(text+'\n',encoding='utf8')
    print(text)

def lookup(q):
    db=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)
    for name,cols in [('files','path sha256'),('members','path sha256'),('assets','key file sha256 base'),('origin','key asset'),('locations','key reference'),('motion_refs','id key')]:
        sql='select * from '+name+' where '+' or '.join('instr('+c+',?1)' for c in cols.split())+' limit 20'
        for row in db.execute(sql,(q,)):print(name,*row,sep='\t')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_subparsers(dest='action',required=True)
    build=cmd.add_parser('index')
    for key in ('game','provenance','raster','donors'):build.add_argument('--'+key,type=Path,required=key in ('game','provenance'))
    build.add_argument('--full',action='store_true')
    search=cmd.add_parser('find')
    search.add_argument('text')
    opts=parser.parse_args()
    if opts.action=='index':make(opts)
    else:lookup(opts.text)
