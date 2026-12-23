"""Additional requested eye-centred windows in combined batches. The standard camera is unchanged."""
import sys,hashlib,argparse
from pathlib import Path
Q=Path(__file__).resolve().parent
src=Q/'combined.py'
if src.resolve(strict=True)!=src or hashlib.sha256(src.read_bytes()).hexdigest()!='f499f180d342d768169739f1324cc309a3fcd0263ec7ff512e2f92b35f104777':
    raise SystemExit('camera changed')
sys.path.insert(0,str(Q))
import combined as c
o=c.o
c.ALLOW=c.ALLOW|{211,618,672,772,992,1094}
c.REGULAR=c.TARGET-c.ALLOW
o.need(c.ALLOW<c.TARGET and 994 not in c.ALLOW and 994 in c.REGULAR,'eye-only camera')
def source(a,s):
    text=c.source(a,s)
    o.need(b'if ref.label!="AI_34"' in text and b'if ref.label=="AI_34":return ""' in text and b'r.end.y>330' in text,'guard')
    return text+('\n# Extra eye windows '+o.digest(Q/'corners.py')+'\n').encode()
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    a=cli.parse_args()
    o.source=source
    o.main(a)
    if a.seat:c.audit(a.label)
