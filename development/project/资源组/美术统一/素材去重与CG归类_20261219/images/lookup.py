"""Exact byte lookup. Returns identities and read-only byte sources, not access rights."""
from source import *
import argparse,re

def internal_path(value):
    p=Path(value)
    if p.is_absolute():
        check(p.is_relative_to(ROOT),'path must be under project root')
        p=p.relative_to(ROOT)
    check(not p.drive and not p.root and '..' not in p.parts,'unsafe path')
    return p.as_posix().casefold()

class Index:
    """Use once per export process. Keep all recipe, role, gate and save state from the caller."""
    def __init__(self):
        self.objects={row['sha256']:row for row in rows(HERE/'objects.jsonl')}
        self.keys={}
        self.paths={}
        self.aliases=defaultdict(list)
        for row in rows(HERE/'aliases.jsonl'):
            key=row['path'].casefold()
            check(key not in self.paths,key)
            self.paths[key]=row
            self.aliases[row['sha256']].append(row)
            for k in row['keys']:
                check(k not in self.keys,k)
                self.keys[k]=row
    def identify(self,*,path=None,key=None,sha256=None):
        check(sum(arg is not None for arg in (path,key,sha256))==1,'use one of path / key / sha256')
        if sha256 is not None:
            check(re.fullmatch('[0-9a-fA-F]{64}',sha256),'full SHA-256 required')
            h=sha256.lower()
            check(h in self.objects,'unknown content')
            return h
        row=self.keys.get(key) if key is not None else self.paths.get(internal_path(path))
        check(row is not None,'unknown key or path')
        return row['sha256']
    def describe(self,h,related=False):
        check(h in self.objects,'unknown content')
        result={'object':self.objects[h],'aliases':self.aliases[h],
                'source_keys':[r for r in rows(HERE/'sources.jsonl') if r['sha256']==h]}
        if related:
            result['variants']=[row for row in rows(HERE/'variants.jsonl') if h in row['sha256s']]
            result['archived_receipts']=[r for r in rows(HERE/'archive-receipts.jsonl') if r['sha256']==h]
        return result
    def open_verified(self,h):
        """Return an open read-only binary stream. Never fall back to a similar version."""
        obj=self.objects[h];p=ROOT/obj['canonical_path']
        check(p.resolve(strict=True).is_relative_to(ROOT),'canonical path outside workspace')
        check(not p.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,'canonical path redirected')
        f=p.open('rb')
        try:
            check(os.fstat(f.fileno()).st_size==obj['bytes'] and
                  hashlib.file_digest(f,'sha256').hexdigest()==h,'canonical bytes changed')
            f.seek(0)
            return f
        except BaseException:
            f.close()
            raise

def main():
    parser=argparse.ArgumentParser(description='按字节内容、工作区路径、鉴赏键或原始素材键查询。结果不授予展示或解锁许可。')
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument('--key')
    g.add_argument('--path')
    g.add_argument('--sha256')
    g.add_argument('--source',nargs=2,metavar=('SOURCE','ASSET_KEY'))
    parser.add_argument('--verify',action='store_true',help='重算内容代表的文件 SHA-256')
    parser.add_argument('--related',action='store_true',help='附记同画异版和压缩包收件记录，不作替换')
    args=parser.parse_args()
    try:
        idx=Index()
        if args.source:
            source,key=args.source
            hashes=sorted({v['sha256'] for v in rows(HERE/'sources.jsonl') if v['source']==source and v['asset_key']==key})
            check(hashes,'unknown source identity')
        else:
            hashes=[idx.identify(path=args.path,key=args.key,sha256=args.sha256)]
        results=[]
        for h in hashes:
            rec=idx.describe(h,args.related)
            if args.verify:
                with idx.open_verified(h):
                    rec['verified_sha256']=h
            results.append(rec)
        print(json.dumps({'matches':results,'scope':'encoded_bytes_only'},ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError) as exc:
        parser.error(str(exc))

if __name__=='__main__':
    main()
