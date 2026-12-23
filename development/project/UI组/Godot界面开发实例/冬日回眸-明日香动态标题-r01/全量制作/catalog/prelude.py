"""Prelude native variants verified against both the original register and live plan."""
from inventory import *
def extras():
    dispatch=D/'prelude-image-admission'
    mapped={x['source_asset_key']:x for x in lines(F/'prelude-source/art-work/final-mapping.jsonl')}
    old_keys={x['asset_key'] for x in lines(HERE/'portraits.jsonl') if x['source']=='Prelude'}
    matches={x['variant']:x for x in lines(HERE/'portraits.jsonl') if x['eligible']}
    names={id.lower():r['source_role'] for r in read(D/'voice-roles.json')['roles'] for id in r['prefixes']}
    stage=defaultdict(set)
    docs={}
    for x in read(dispatch/'index.json')['scenes']:
        for c in read(dispatch/x['file']).get('calls',{}).values():
            for r in c['rows']:
                k=r['request'];a=k['asset_key']
                if k['role']!='character_image':continue
                if mapped[a].get('approved_alias_evidence') or a in old_keys:continue
                if not re.fullmatch(r'Prelude:CHR\.LPK/(eri|hiy|kur|nar)[0-9]{2}[a-z]?\.elg',a):continue
                variant=stem(a)
                if variant not in matches:continue
                assert r['operation']=='file' and set(r['parts'])=={'main'}
                assert 'Prelude:'+k['scene'] not in A['scenes']
                assert docs.setdefault(a,r['parts']['main'])==r['parts']['main']
                stage[a].add('Prelude:'+k['scene'])
    for a in sorted(docs):
        source=mapped[a]['source']
        orig=docs[a]
        name=stem(a)
        path=W/'资源组/krkr素材库/otp/chr'/('otp_'+name+'.png')
        data=pic(path)
        assert source['png_sha256']==data['sha256']==orig['sha256'] and data['bytes']==orig['bytes']
        assert source['native_size']==data['size']==orig['raster_size']
        ref=matches[name]
        actor=ref['character_id']
        assert name[:3]==actor and actor in names and mapped[a]['source_original_verified']
        yield dict(id='portrait:extra_pre_'+name,variant='extra_pre_'+name,actor=ref['actor'],actor_id=actor,character_id=actor,source='Prelude',
                   asset_key=a,sources=['Prelude'],members=[dict(source='Prelude',asset_key=a,size=source['native_size'],anchor=source['native_origin'])],
                   group='',source_hints=[],pose_evidence=[],group_reference=ref['group'],reference_id=ref['id'],identity_basis='prelude_actor_call_voice_and_original_ledger',
                   source_actor=names[actor],selected_name=source['name'],native_origin=source['native_origin'],native_size=source['native_size'],
                   visits=sorted(stage[a]),rated_scene_count=0,script_scene_count=len(stage[a]),eligible=True,reason='',representation='prelude_native_png',
                   **data)
if __name__=='__main__':export('portraits.prelude',extras())
