"""Build or verify additional metadata. No image decoding, game interaction or writes outside this package."""
import sys
sys.dont_write_bytecode=True
from build import *
from layer_checks import verify_selectors, layers, analyze, mod

META=W/'资源组/游戏资源库/原始媒体/manifest-OT.jsonl'
FLAGS=ROOT/'成品/我们没有翅膀 重制版/formal_data/presentation-ot-cg-writes-v1.json'
PINS={
    IR:'98ed30b9a0e3eae6340d4c47773e8467c19335d475122518ccecb286b52bd9af',
    LINKS:'06b3828aa1ad11427ac0762f56cc937abf3de2a0bc23927496b034a31df4cef1',
    ROLES:'49c76eecdd0577815e5889618311c70193edc1e24a21fd6f798a3d0f452aaaad',
    META:'f750cf33210b377029ea682b00e1ebc2a6c0847d4e2888538239a42d12c6d31c',
    FLAGS:'1edec07bc022fd036296c73bbd2592579bd57d2221729ec29d74b0f735384487'}

def matching(orig,ref):
    identity=f"rgba8:{ref['width']}x{ref['height']}:{ref['frame_count']}:{ref['rgba8_sha256']}"
    require(orig['asset_key']==ref['asset_key'] and orig['source']==ref['source']=='OT','cross-source substitution')
    require(orig['original_sha256']==ref['original_sha256'] and orig['native_identity']==identity,'different version')

def join(pages,links,src):
    report=[]; conflicts=[]
    for n,row in enumerate(links,1):
        keys=[k for k in row['source_keys'] if k.startswith('OT:')]
        if not keys:
            if 'OT' not in row['sources']: continue
            k=row['legacy_key']
            require(k.startswith('OT:') and k not in src and k not in pages,'legacy-only entry')
            report.append(dict(key=row['key'],link_line=n,old_kind=row['old_kind'],legacy_key=k,asset_key=None,
                tab=None,page=None,slot=None,status='legacy_only',selected_ot=False,review=True))
            continue
        require(len(keys)==1,'multiple OT members')
        k=keys[0]
        orig,=[x for x in row['origins'] if x['asset_key']==k]
        matching(orig,src[k])
        p=pages[k]; tab=p['tab']
        reason=None; gallery=row['key'].startswith('g:')
        source_only=len(row['source_keys'])==1
        r=dict(key=row['key'],link_line=n,asset_key=k,old_kind=row['old_kind'],old_routes=row['old_routes'],
               tab=tab,page=p['page'],slot=p['slot'],routes=p['routes'],review=p['review'],
               status='direct' if tab else 'no_direct_picture',ot_only_in_link=source_only,
               selected_ot=None if gallery else row.get('selected_source_key')==k,
               selected_source=None if gallery else row.get('selected_source'))
        if gallery:
            member,=[b for b in row['gallery_members'] if b['asset_key']==k]
            require(member['source']=='OT' and not member['original_gallery'],'unexpected previous gallery map')
            r.update(old_ot_kind=member['original_category'],old_ot_routes=member['routes'],
                     previous_page_evidence='absent',old_route_basis=member['route_basis'])
            if member['original_category']=='cg':
                require(tab and tab<=6,'unmapped g CG')
                if member['routes']!=p['routes']:
                    reason='different_filter_scope'
        if tab and row['old_kind']!=('background' if tab==7 else 'cg'):
            reason='kind_vs_original_tab'
        if reason:
            r.update(difference=reason)
            conflicts.append(r)
        report.append(r)
    require(len({x['key']for x in report})==len(report)==2078,'join coverage')
    require(Counter((x['key'][0],x['difference'])for x in conflicts)==
        {('a','kind_vs_original_tab'):35,('h','kind_vs_original_tab'):3,('g','different_filter_scope'):11},'delta counts')
    return report,conflicts

def test_negative(m,code,scene,sl,src):
    # Mutate copies only. Preserve raw source, page table, manifests and flags.
    rejected=[]
    def rejects(test,fn):
        try:fn()
        except ValueError: rejected.append(test)
        else:raise ValueError('did not reject '+test)
    def bad(pc,value):
        copy=dict(code);copy[pc]=value;return copy
    rejects('tab_upper_bound',lambda:verify_selectors(m,bad(275288,(42,0,9,mod(275312)))))
    rejects('page_subtraction',lambda:verify_selectors(m,bad(275896,(14,0,10,mod(275916)))))
    rejects('pic_chr_reversal',lambda:verify_selectors(m,bad(277224,(34,0,40))))
    rejects('wrong_stride',lambda:verify_selectors(m,bad(277912,(15,0,15,mod(277944)))))
    rejects('missing_slot_boundary',lambda:tables(m,bad(26612,(28,8)),scene))

    rejects('cross_gate',lambda:analyze(m,bad(26060,(30,0,mod(26620))),sl[0],sorted(code)))
    rejects('wrong_layer_base',lambda:analyze(m,bad(26072,(31,mod(293193),mod(26132))),sl[0],sorted(code)))
    # +26196 rewrites the operand at +26216. A change to its placeholder must have no effect.
    require(analyze(m,bad(26212,(26,mod(293145))),sl[0],sorted(code))==analyze(m,code,sl[0],sorted(code)),
            'raw placeholder leaked into data flow')
    rejects('wrong_counter_address',lambda:analyze(m,bad(26156,(31,mod(293145),mod(26200))),sl[0],sorted(code)))
    original=src['OT:PIC.LPK/ai_01.elg']
    ref=dict(original,native_identity='rgba8:800x600:1:'+original['rgba8_sha256'])
    matching(ref,original)
    rejects('different_source',lambda:matching(dict(ref,source='OTR'),original))
    rejects('same_stem_other_archive',lambda:matching(ref,src['OT:CHR.LPK/ai_01.elg']))
    rejects('different_pixels',lambda:matching(dict(ref,native_identity=ref['native_identity']+'0'),original))
    return rejected

def validate(verify):
    for f,digest in PINS.items():require(sha(f)==digest,'drift: '+rel(f))
    primary=output()
    publish(primary,verify)
    m,c,scene=decode()
    checks=verify_selectors(m,c)
    sl=readl(OUT/'slots.jsonl')
    pages={x['asset_key']:x for x in readl(OUT/'pages.jsonl')}
    tabs=readl(OUT/'buttons.jsonl')
    rows=layers(m,c,scene,sl)
    src={x['asset_key']:x for x in readl(META) if x['kind']=='image'}
    refs={x['thumbnail'] for x in sl}|{x['asset_key'] for x in rows}|{x['button']for x in tabs}
    require(all(src[k]['status']=='available' and src[k]['source']=='OT' for k in refs),'unsubstantiated image')
    for t in tabs:
        require(src[t['button']]['sha256']==t['sha256'],'label not native')
    grants={x['flag']:set(x['gallery_asset_keys']) for x in read(FLAGS)['declarations']}
    evidence=defaultdict(set)
    gates={}
    by_asset={x['asset_key']:x for x in rows}
    for row in rows:
        k=row['asset_key']
        row.update(label=tabs[row['tab']-1]['label'],original_sha256=src[k]['original_sha256'])
        flag=row['gate_index']
        if row['format_index']==0:
            require(k not in pages,'unexpected declared CHR picture')
            peer=k.replace('CHR.LPK/','PIC.LPK/')
            if peer in pages:
                require(any(p['role']=='same_name_chr_excluded' and p['store_pc']==row['store_pc'] for p in pages[peer]['positions']),'missing rejected alias')
                evidence[flag].add(peer)
            continue
        p=pages[k]
        loc,=[z for z in p['positions'] if z['role']=='viewer']
        require([row[f] for f in ('tab','page','slot','store_pc','use_id')]==[loc[f] for f in ('tab','page','slot','store_pc','use_id')],'recomputed position')
        require((row['tab']==7)==(flag is None),'eligibility scope')
        if flag is not None:
            require(flag not in gates and k in grants[flag],'nonunique or undeclared direct gate')
            gates[flag]=k; evidence[flag].add(k)
    require(evidence==grants and len(grants)==len(gates)==355,'flag proof')
    require({k for k,x in pages.items() if x['review']}.isdisjoint(by_asset),'negative entry was present in source')
    require({x['asset_key'] for x in rows if x['format_index']==1}=={k for k,x in pages.items() if x['page']},'two-way check')
    require(len({s['thumbnail']for s in sl})==312,'thumbnail reuse')
    # Examples are checks of original assignments only. Names never drive the assignments.
    examples={
        'ai_01':(6,1,7),'mis51':(6,2,7),'bg70':(7,6,3),'asu01a':(1,1,1),
        'miy01':(2,1,1),'hiy01':(3,1,1),'nar01':(4,1,1),'kob01':(5,1,1),
        'bg06_0':(7,1,5),'zz_05':(6,5,2),'ec27':(None,None,None)}
    for stem,loc in examples.items():
        p=pages['OT:PIC.LPK/'+stem+'.elg']
        require((p['tab'],p['page'],p['slot'])==loc,'reference position '+stem)
    require(len([s for s in sl if s['thumbnail']=='OT:SYS.LPK/bg70.elg'])==2,'replay thumbnail')
    require(sum(p['role']=='composite_base'for row in pages.values() for p in row['positions'])==73,'base positions')
    require(sum(p['role']=='same_name_chr_excluded'for row in pages.values()for p in row['positions'])==76,'aliases')
    report,delta=join(pages,readl(LINKS),src)
    rejected=test_negative(m,c,scene,sl,src)
    totals=[]
    for t in tabs:
        idx=t['tab']
        cat=[x for x in sl if x['tab']==idx]
        rr=[x for x in rows if x['tab']==idx]
        totals.append(dict(tab=idx,label=t['label'],slots_by_page=[sum(s['page']==i for s in cat)for i in range(1,t['page_count']+1)],
            direct_slots=sum(s['background_base_pc'] is None for s in cat),composite_slots=sum(s['background_base_pc'] is not None for s in cat),
            pic_keys=sum(x['format_index']==1 for x in rr),chr_keys=sum(x['format_index']==0 for x in rr)))
    batches={OUT/'layers.jsonl':data(rows),OUT/'comparison.jsonl':data(report),OUT/'differences.jsonl':data(delta)}
    counts={k:dict(Counter(x['status'] for x in report if x['key'].startswith(k+':'))) for k in ('g','h','a')}
    audit=dict(version='WINGS-ART-01/original_ot-r01',source='OT',scope='original gallery placement only',
        inputs={rel(f):sha(f) for f in [SOB,SCENE,IR,META,FLAGS,ROLES,LINKS,UI/'manifest.json',W/'编程组/逆向引擎/执行模型.md']},
        selector_checks=checks,slot_entries=len(sl),thumbnail_keys=len({x['thumbnail'] for x in sl}),tabs=totals,
        direct_pic=560,chr_layers=872,base_placements=73,base_keys=37,rejected_same_stem_per_direction=76,
        eligible_event_flags=len(gates),flag_reference_pairs=sum(map(len,grants.values())),
        source_order_compressed=sum(x['ordering']=='count_of_earlier_passing_variants' for x in rows),
        by_corpus=counts,ot_only_cg_in_gallery_link=sum(x['key'][0]=='g' and x['old_kind']=='cg' and x['ot_only_in_link'] for x in report),
        delta_counts={k:sum(x['key'][0]==k for x in delta)for k in ('g','a','h')},
        selected_ot_in_delta={k:sum(x['key'][0]==k and x['selected_ot'] for x in delta if x['key'][0]!='g') for k in ('a','h')},
        negative_tests=rejected,reference_positions=examples,
        artifacts={f.name:dict(lines=b.count(b'\n'),sha256=hashlib.sha256(b).hexdigest())for f,b in (primary|batches).items()})
    batches[OUT/'audit.json']=(json.dumps(audit,ensure_ascii=False,indent=2)+'\n').encode()
    publish(batches,verify)
    print(json.dumps(dict(status='PASS',counts=counts,negative=len(rejected),audit=sha(OUT/'audit.json')),ensure_ascii=False))

if __name__=='__main__':
    require(sys.argv[1:] in ([],['--verify']),'use --verify or no arguments')
    validate('--verify' in sys.argv)
