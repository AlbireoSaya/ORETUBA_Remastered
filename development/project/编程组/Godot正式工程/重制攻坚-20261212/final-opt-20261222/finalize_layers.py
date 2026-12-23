"""Release only this run's verified intermediate E files once the replacement is installed."""
from deploy import *
from compression import zstd

def qa(k):
    return json.loads((QA/(k+'.json')).read_bytes())
def completed(label,mode):
    report=qa('runs/'+label+'/result')
    assert report['mode']==mode and report['ok'] and report['delta']==qa('probe')['overlay']
    return report

def retire(story,pcm):
    idle()
    package=qa('assembly')
    assert package['pack']==digest(GAME/PCK)
    pk,h,source,updates,tables,paths=prepare(False)
    installed=pk.parse((GAME/PCK).read_bytes())
    for k,v in updates.items():
        assert installed[k]==v
    assert (GAME/'override.cfg').read_bytes()==override()
    assert (GAME/'WinglessRaster.dll').read_bytes()==native().read_bytes()
    assert completed(story,'story')['execution']['documents']==3339
    assert completed(pcm,'wave')['wave']['exact']==516
    original=qa('unchanged')
    waves=qa('waves')
    docs=qa('documents')
    book=qa('bank')
    confirmed={}
    def add(k,pin):
        p=GAME/k
        assert str(pin) and p.resolve()==p and p.is_relative_to(GAME)
        assert '..' not in p.parts and p.is_file() and p.stat().st_nlink==1 and digest(p)==pin
        assert k not in confirmed
        confirmed[k]=[p.stat().st_size,pin]
    bank=(GAME/'WinglessStory.wdb').read_bytes()
    for k,r in docs.items():
        assert k.endswith('.json') and r[:2]==book[k][:2] and book[k][6]==1
        n,s,start,size,len_plain,hash_z,_=book[k]
        blob=bank[start:start+size]
        assert sha(blob)==hash_z and len(zstd.decompress(blob))==len_plain and digest(SRC/k)==s
        add(k+'.zst',r[3])
    for k,r in waves.items():
        assert k.startswith('formal_data/media/') and k.endswith('.wav')
        assert digest(SRC/k)==original[k]==Path(k).stem and (SRC/k).stat().st_size==r[0]
        assert digest(GAME/(k+'.zst'))==r[2]
        add(k,original[k])
    for k in ['wingless_display_1440.pck','wingless_display_1440.gd']:
        assert original[k]==digest(SRC/k) and b'wingless_display_1440' not in override()
        add(k,original[k])
    assert len(confirmed)==3132
    idle()
    manifest={'files':confirmed,'total':sum(x[0] for x in confirmed.values()),'pack':package['pack'],
              'verified':{'story':story,'pcm':pcm},'bank':sha(bank)}
    save_json(QA/'retired-layers.json',manifest)
    for k,(_,pin) in confirmed.items():
        p=GAME/k
        assert p.resolve(strict=True)==p and p.is_relative_to(GAME) and p.stat().st_nlink==1 and digest(p)==pin
        p.unlink()
    print('Released scratch only',len(confirmed),manifest['total'])
if __name__=='__main__':retire(*sys.argv[1:])
