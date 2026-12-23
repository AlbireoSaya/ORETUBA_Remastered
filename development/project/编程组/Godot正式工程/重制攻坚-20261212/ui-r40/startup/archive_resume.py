"""Run the final Windows release with only the previous revision archive present."""
from build import v
import private as host, regression, shutil, struct

def text_variant(s):
    raw=s.encode()
    return struct.pack('<II',4,len(raw))+raw+bytes(-len(raw)%4)

original=host.environment
def archived(root,args):
    assert args.resume=='last8-save' and args.probe=='frames' and not args.installed
    args.resume=None
    env,profile=original(root,args)
    bank=profile/'formal-saves-cleared'
    reference=v.RUNS/'last8-save/roaming'/host.seat.PROFILE/'formal-saves-cleared'
    archive=bank/'before-row-history-v4/slot-02'
    archive.mkdir(parents=True)
    source=reference/'slot-02.a.save'
    assert source.resolve(strict=True)==source and not list(bank.glob('slot-*.save'))
    dest=archive/source.name
    shutil.copyfile(source,dest)
    assert v.digest(dest)==v.digest(source)
    # Godot FileAccess.store_var({name: sha256}), little-endian Variant header.
    marker=struct.pack('<II',27,1)+text_variant(source.name)+text_variant(v.digest(dest))
    (archive/'complete').write_bytes(struct.pack('<I',len(marker))+marker)
    return env,profile

if __name__=='__main__':
    host.environment=archived
    regression.execute('fast09','v9-archive','continue','last8-save')
