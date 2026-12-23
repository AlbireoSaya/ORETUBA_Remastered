"""Capture the six observed temples at the same signed cadence as series 15."""
import argparse
import sequence
from recheck import H,U,records,read,sha
FOCUS={5:[0],6:[0],20:[0],39:[0],58:[0],185:[0]}

def study(version,source=None,write=False):
    sequence.ACTORS=FOCUS
    if source: sequence.emit(version,source,write)
    else: sequence.verify(version,write)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version',type=int)
    parser.add_argument('--source',type=int)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    study(args.version,args.source,args.write)
