"""Same audited hotfix ordinary/flow probe, with only its isolated output root rebound."""
from pathlib import Path
import argparse,hashlib,sys,os
HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/'hotfix-20261220/qa'
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8')
def digest(data):return hashlib.sha256(data).hexdigest()
assert (OLD/'run.py').resolve(strict=True)==OLD/'run.py' and digest((OLD/'run.py').read_bytes())=='b21f8625de125dbf285a6955d6a7fbde7bbaf7825381b25a74c50acc41893463'
sys.path.insert(0,str(OLD))
import run as original
def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('label')
    parser.add_argument('--candidate',required=True)
    parser.add_argument('--pack',required=True)
    parser.add_argument('--seat')
    a=parser.parse_args()
    a.entry='ordinary'
    a.ctrl='921436b1af7e085f655872462f67c202efe40bf4640d5fdcc3ea747dd2d64cc1'
    previous=original.checked(original.W/'new01/probe.gd','17bf426e31acfd24bf7975093e452ea8fc7f7f31360af4e8565534df74bd4711').read_bytes()
    target='/Wingless-Gallery-20261220/qa/'
    expected=digest(previous.replace(b'/Wingless-Hotfix-20261220/qa/',target.encode()))
    assert not a.seat or a.seat==expected
    original.Z=original.ROOT/'临时/Wingless-Gallery-20261220'
    original.W=original.exact(original.Z/'qa')
    a.candidate='release/'+original.base.leaf(a.candidate)
    for k in ('TEMP','TMP','TMPDIR'):
        os.environ[k]=str(original.exact(original.W/'temp',original.W))
    text=original.text
    def adapted(p,h):
        checked=text(p,h)
        if p==original.base.PROBE:
            checked=checked.replace('/Wingless-FullMotion-20261219/formal/regression/',target)
        return checked
    original.text=adapted
    original.launch(a)
    print('ticket',expected)
if __name__=='__main__':main()
