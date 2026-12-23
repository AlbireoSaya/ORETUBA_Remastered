"""Select the independent G3 v2 production tree. The audited first builder is immutable."""
from pathlib import Path
import hashlib,sys
HERE=Path(__file__).resolve().parent
BASE_BUILDER='424a96c73e32f8ed00a724b149ce2b307e39128664f24336a2c5e34efc4faa92'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8 on X')
if hashlib.sha256((HERE/'gallery.py').read_bytes()).hexdigest()!=BASE_BUILDER:
    raise SystemExit('unexpected gallery.py')
sys.path.insert(0,str(HERE))
import gallery as g
ROOT=g.G
ADAPTER=g.digest(HERE/'gallery_v2.py')
V2={'formal/gallery_recall.gd','formal/presentation.gd','formal/session.gd'}
class Owners:
    @staticmethod
    def __truediv__(owner):
        g.require(owner in ('mapping','ui','recall'),'unexpected owner')
        return ROOT/'recall/v2' if owner=='recall' else ROOT/owner
def create(label,modules,recall,old):
    g.require(label!='gallery01' and label not in {'preview%02d'%i for i in range(1,9)},'reserved batch')
    g.require(set(recall)==V2,'select the complete G3 v2 set')
    g.G=Owners()
    try:
        plan,changes,guide=original(label,modules,recall,old)
    finally:
        g.G=ROOT
    plan['recall_version']='recall/v2/project'
    plan['source_adapter']=ADAPTER
    return plan,changes,guide
original=g.create
if __name__=='__main__':
    g.create=create
    g.main()
