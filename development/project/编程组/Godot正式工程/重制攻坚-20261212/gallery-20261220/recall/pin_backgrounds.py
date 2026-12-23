from pathlib import Path
import hashlib, json, re
Q=Path(__file__).resolve().parent
ROOT=next(p for p in Q.parents if (p/'Galgame.md').is_file())
B=ROOT/'临时/Wingless-Hotfix-20261220/base/formal'
D=ROOT/'成品/我们没有翅膀 重制版/formal_data'
I=D/'image-library'
E=D/'执行稿/r07'
P=Q/'project/formal'
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_bytes())
def idx(root,name):
    return {a['scene']:a for a in read(root/name)['scenes'] if a['source']=='OT'}
def load(root,r):
    p=root/r['file']
    if 'sha256' in r:assert sha(p)==r['sha256']
    return read(p)
def table():
    slots=json.loads((B/'ot_gallery_replay_table.gd').read_text('utf8').split('const TABLE := ')[1].splitlines()[0])
    execution=idx(E,'manifest.json')
    requests=idx(I,'index.json')
    images=idx(D,'presentation-media-index.json')
    pins={}
    for slot in slots:
        scene=slot['scene']
        if scene=='s03_24.sob':continue
        assert execution[scene]['sha256']==slot['scene_sha256'] and slot['admitted']
        steps=load(E,execution[scene])['steps']
        source=load(I,requests[scene])
        assert source['source']=='OT' and source['scene']==scene
        media=load(D,images[scene])
        if type(media)==dict:media=media['assets']
        before=0;after=slot['return']['gate_pc'];bounds={}
        for s in reversed(steps):
            if s['kind']=='line':after=s['origin']['site']['source_address']
            bounds[s['id']]=after
        for s in steps:
            if s['kind']=='line':before=s['origin']['site']['source_address']
            if s.get('command')!='stage.background' or s.get('priority')!='production_fallback' or s['id'] in slot['normal_only_old_owner_ids']:continue
            product=s['media']['product_asset']
            m=re.fullmatch(r"legacy_game:story_assets/bg__([a-z0-9_]+)\.jpg",product)
            if not m or m[1] in ('bg_black','bg_white'):continue
            asset='OT:PIC.LPK/'+m[1]+'.elg'
            candidates=[r for r in source['selections'] if r['status']=='admitted_rendition' and r['request']['asset_key']==asset
                and r['request']['source']=='OT' and r['request']['scene']==scene and r['request']['role'] in ('background','named_cg_or_overlay')
                and slot['entry']['entry_pc']<=r['request']['site']<slot['return']['gate_pc']
                and before<r['request']['site']<bounds[s['id']]]
            if len(candidates)!=1:continue
            selected=candidates[0];req=selected['request']
            for part in selected['rendition']['parts']:
                path=I/part['path']
                assert path.stat().st_size==part['bytes'] and sha(path)==part['sha256']
            refs=[r for r in media if r.get('kind')=='image' and r.get('reason')=='explicit_product_fallback'
                and r['reference'].get('step_id')==s['id'] and r['reference'].get('product_asset')==product]
            if len(refs)!=1:continue
            digest=Path(refs[0]['files']['main']).stem
            assert re.fullmatch(r'[0-9a-f]{64}',digest)
            assert s['id']==('g08:ot_'+scene[:-4]+':'+s['origin']['site'])
            pins[s['id']]=[m[1],req['site'],req['use_id'],digest]
    return pins
def main():
    pins=table()
    path=P/'gallery_recall.gd'
    text=path.read_text('utf-8')
    start=text.index('const REPLAY_BACKGROUNDS := {')
    last=text.index('\n}\n',start)
    rows='\n'.join('\t'+json.dumps(k)+': '+json.dumps(v)+',' for k,v in sorted(pins.items()))
    text=text[:start]+'const REPLAY_BACKGROUNDS := {\n'+rows+text[last:]
    path.write_text(text,encoding='utf8',newline='\n')
    print('pinned',len(pins))
if __name__=='__main__':main()
