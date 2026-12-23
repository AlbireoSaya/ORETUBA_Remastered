"""Bind OT recipe admission to original pixels decoded by this Godot build."""
from paths import *
from overlay import edit,read,add
import re
from bandpack import PROOF
import scrolls, opening_art
TALL=scrolls.PROOF.is_file()
OPENING=opening_art.PROOF.is_file()
SEAL=QA/('paint-approval-op.json' if OPENING else 'paint-approval-tall.json' if TALL else 'paint-approval-bands.json' if PROOF.is_file() else 'paint-approval.json')

if OPENING and (QA/'mixer/candidate.json').is_file():
    SEAL=QA/'paint-approval-mix.json'
if (QA/'mix-installed.json').is_file() and 'static func upload_token(' in read('fast/art.gd'):
    SEAL=QA/'paint-approval-upload.json'
if SEAL.name=='paint-approval-upload.json' and 'if not _capture and SIBLINGS.has' in read('siblings.py'):
    SEAL=QA/'paint-approval-siblings.json'
if SEAL.name=='paint-approval-siblings.json' and 'var transient_donor:bool=' in read('siblings.py'):
    SEAL=QA/'paint-approval-donor.json'

def assemble(label):
    assert re.fullmatch('[a-zA-Z0-9_-]+',label)
    folder=QA/'runs'/label
    def get(name):return json.loads((folder/name).read_bytes())
    report=get('result.json')
    setup=json.loads((QA/'probe.json').read_bytes())
    assert report['ok'] and report['mode']=='imageproof' and not report['errors'] and not setup['partial']
    assert report['delta']==setup['overlay']==digest(QA/'runtime.delta.pck')
    stats=report['images']
    checks=report['image_proof']
    assert not stats['mismatches'] and stats['pixels']==5971073863+(scrolls.PIXELS if TALL else 0)+(opening_art.PIXELS if OPENING else 0)
    assert stats['patches']==1159 and stats['after']['n']==len(setup['files'])==4852+(scrolls.COUNT if TALL else 0)+(opening_art.COUNT if OPENING else 0)
    assert checks['receipts']==digest(folder/'images.ndjson')
    # Test the assembled decoder after archive and sound routes are wired.
    pk,_,src=pck()
    delta=pk.parse((QA/'runtime.delta.pck').read_bytes())
    assert checks['art']==sha(delta['fast/art.gd']) and checks['data']==sha(delta['fast/data.gd'])
    assert '4.7.2' in checks['decoder']
    api= get('private.json')
    assert api['desktop_owned'] and api['returncode']==0 and api['desktop_closed']
    from build import indices
    blobs,tables,_=indices(src)
    assert sha(blobs['fast/art.idx'])==checks['index']
    table={}
    for line in (folder/'images.ndjson').read_bytes().splitlines():
        key,_,_,patch,size,compact,pin,pixels,w,h,wire=json.loads(line)
        assert key in setup['files'] and key not in table
        assert all(re.fullmatch('[0-9a-f]{64}',q) for q in (key,pin,pixels,wire))
        entry=tables['art'][key]
        assert [size,w,h,compact,wire,patch]==[entry[0],entry[1],entry[2],entry[4],entry[5],bool(entry[6])]
        if entry[8]!=0:continue
        table[key]=[pin,pixels]
    assert set(table)=={k for k,v in tables['art'].items() if v[8]==0}
    save_json(SEAL,{'release':PIN,'validation':label,'evidence':checks,'pictures':table})
    print('Pixel receipts',len(table),'verified on',checks['decoder'],flush=True)

def use(art):
    if not SEAL.is_file():return {}
    proof=json.loads(SEAL.read_bytes())
    assert proof['release']==PIN
    expected=proof['evidence']
    # install() checks the actual merged script hashes, not the fragments.
    assert expected['receipts']==digest(QA/'runs'/proof['validation']/'images.ndjson')
    table=proof['pictures']
    assert set(table)=={k for k,v in art.items()if v[8]==0}
    return table

def install(new):
    proof=json.loads(SEAL.read_bytes())
    pins=proof['evidence']
    assert sha(new['fast/art.idx'])==pins['index']
    assert sha(new['fast/art.gd'])==pins['art'] and sha(new['fast/data.gd'])==pins['data']
    recipe=read('fast/paint.gd')
    for key in ('decoder','art','index','data'):
        recipe=edit(recipe,'@'+key.upper()+'@',json.dumps(pins[key]))
    new['fast/paint.gd']=recipe.encode()
    k='formal/unified_picture_store.gd'
    t=add(new[k].decode(),'const Paint:=preload("res://fast/paint.gd")\n')
    t=edit(t,'\t# Use the complete texture recipe, including native dimensions and','''	# Only immutable source parts that have just passed the live file
	# checks can use the original-pixel receipts. Keep the decode cache
	# separate; these items have not been uploaded to this device.
	if Paint.approved(_root,row,verified_paths):
		return true
	# Use the complete texture recipe, including native dimensions and''')
    new[k]=t.encode()
    k='formal/presentation_catalog.gd'
    t=edit(new[k].decode(),'\tif scope == null or scope.scene != request.get("scene") or scope.window.workers == 0:',
           '\tif scope == null or scope.scene != request.get("scene") or scope.window.workers == 0 or UnifiedPictures.Paint.covered(selected):')
    new[k]=t.encode()
if __name__=='__main__':assemble(sys.argv[1])
