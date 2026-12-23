"""Build an explicit allowlist. No historical releases, archive walks or reparse points."""
from source import *
import sqlite3, csv

BASE=R/'美术统一'
DELIVERY=R/'美术统一_交付'
WIDE=R/'美术统一_交付_16比9'
ART=A/'索引.jsonl'
PATCH=A/'背景补块屏内版'
JOBS=A/'超分发包/切入图与背景补块'
ADOPT=A/'立绘补块采用.jsonl'
RETURNS=L/'验收/切入图与背景补块超分返图/收件/收件清单-r01.tsv'
RAW=L/'原始媒体/manifest.jsonl'
PORT=D/'image-library/portable-objects-plan.json'
LATEST=S/'图像闭包/r25/portable-objects-plan.json'
DEFAULT=S/'current.json'
DB=S/'r05/catalog.sqlite3'
KEYSHA='c35620445e95b357a3453b1f0f5770961924d83465188923ae0986748a755c2a'
SUB=('CG背景','立绘','系统UI')
EXT={'.png','.jpg','.jpeg','.webp','.gif','.svg','.bmp','.tga','.ktx','.ctex','.tif','.tiff','.dds','.exr','.avif','.qoi'}
INPUTS=(G,ART,RAW,ADOPT,RETURNS,PORT,LATEST,DEFAULT,DB,BASE/'交付清单.tsv',
    X/'超分清单.tsv',DELIVERY/'交付清单.tsv',WIDE/'交付清单.tsv',
    PATCH/'屏内贴图.tsv',JOBS/'文件校验.tsv',S/'图像闭包/r25/paired-snapshot.json')
def dbopen():
    db=sqlite3.connect((ROOT/DB).as_uri()+'?mode=ro&immutable=1',uri=True)
    db.execute('PRAGMA temp_store=MEMORY')
    db.execute('PRAGMA query_only=ON')
    db.row_factory=sqlite3.Row
    return db
def tsv(p):
    with (ROOT/p).open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f,delimiter='\t')
def tree(p):
    def fail(e):raise e
    for root,dirs,files in os.walk(ROOT/p,onerror=fail):
        dirs.sort()
        for d in dirs:
            check(not (Path(root)/d).lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,(root,d))
        for name in sorted(files):
            obj=Path(root)/name
            if obj.suffix.lower() in EXT:
                yield obj.relative_to(ROOT)
def selection():
    check(sha(HERE/'keys.jsonl')==KEYSHA,'key pin')
    for row in rows(HERE/'keys.jsonl'):
        yield Path(row['path']), {'a':'art_current','h':'hd','g':'gallery'}[row['key'][0]],row['sha256']
    for p in tree(F):
        yield p,'product',None
    for obj in load(PORT)['objects']:
        yield D/'image-library'/obj['path'],'product_plan',obj['sha256']
    current=load(DEFAULT)
    check(current['version']=='r05' and current['catalog_file']=='r05/catalog.sqlite3' and
          sha(DB)==current['catalog_sha256'],'development version drift')
    with closing(dbopen()) as db:
        for row in db.execute("SELECT * FROM object WHERE kind='image' ORDER BY path"):
            yield S/row['path'],'dev_r05',row['sha256']
    check(sha(S/'图像闭包/r25/paired-snapshot.json')=='ddca3bc6016ab70319e3a2e8c1f7e9818c16271efd3c68e4919195ec122fd812','r25 drift')
    for obj in load(LATEST)['objects']:
        yield S/obj['path'],'pair_r25',obj['sha256']
    for prefix,role in ((BASE,'unified_original'),(X,'hd'),(DELIVERY,'delivery')):
        for category in SUB:
            for p in tree(prefix/category):
                yield p,role,None
    for p in tree(WIDE/'CG背景'):
        yield p,'delivery_wide',None
    for row in rows(ART):
        p=Path(row['path'])
        if p.parts[0]=='现行':
            yield A/p,'art_current',row['sha256']
            orig=Path(row['origin_path'])
            check(orig.is_relative_to(R.parent),orig)
            yield orig,'current_origin',row['origin_sha256']
    for row in rows(ADOPT):
        for tag in ('base','texture','composite'):
            item=row[tag];p=Path(item['origin_path'])
            check(p.is_relative_to(R.parent),p)
            yield p,'approved_'+tag,item['sha256']
    for row in tsv(PATCH/'屏内贴图.tsv'):
        yield PATCH/row['透明补块PNG'],'screen_patch',row['透明补块PNG_SHA256']
    for row in tsv(JOBS/'文件校验.tsv'):
        p=Path(row['包内路径'])
        if p.suffix.lower()=='.png':
            yield JOBS/p,'patch_inputs',row['SHA-256']
    for row in rows(RAW):
        if row['kind']=='image' and row['status']=='available':
            yield RAW.parent/row['path'],'native_fallback',row['sha256']
def plan():
    result={}
    for p,role,expected in selection():
        check(not p.is_absolute() and '..' not in p.parts and (p.is_relative_to(F) or p.is_relative_to(R.parent)),p)
        entry=result.setdefault(p,{'path':p.as_posix(),'roles':[]})
        if role not in entry['roles']:entry['roles'].append(role)
        if expected:
            check(entry.setdefault('expected',expected)==expected,(p,'pin conflict'))
    counts=Counter(role for row in result.values() for role in row['roles'])
    for role,n in dict(gallery=1159,product_plan=4059,dev_r05=4377,pair_r25=4069,
                        unified_original=4415,hd=4415,delivery=4415,delivery_wide=46,
                        art_current=2521,current_origin=2521,screen_patch=42,patch_inputs=352).items():
        check(counts[role]==n,(role,n,counts[role]))
    print('paths',len(result),'roles',dict(counts),flush=True)
    return result
