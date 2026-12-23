"""Metadata-only scan. No pixels are decoded. Relative paths are rooted at Galgame."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,csv,struct,sys,re,json,os,io,gzip
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
P=HERE.parent
W=next(p for p in HERE.parents if (p/'00_项目总纲.md').is_file())
F=ROOT/'成品/我们没有翅膀 重制版'
D=F/'formal_data'
I=D/'image-library'
B=W/'资源组/美术统一'
Q=B/'五源立绘超分前清点_20261125'
HD=W/'资源组/美术统一_超分'
E=B/'1080p批量超分/本地超分交接/全角色事件CG盘点/全覆盖及原场索引.jsonl'
def read(p):return json.loads(p.read_bytes())
def lines(p):
    with p.open(encoding='utf-8-sig') as f:
        for s in f:
            if s.strip():yield json.loads(s)
def table(p):
    with p.open(encoding='utf-8-sig') as f:
        yield from csv.DictReader(f,delimiter='\t')
def js(o):return json.dumps(o,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def save(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+'.partial')
    tmp.write_bytes(data)
    os.replace(tmp,p)
def rows(p,items):save(p,''.join(js(i)+'\n' for i in items).encode())
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rel(p):return p.relative_to(ROOT).as_posix()
def lookup(s):return 'Prelude' if s=='otp' else s.upper()
def pic(p):
    with p.open('rb') as f:
        b=f.read(24)
    assert b[:8]==b'\x89PNG\r\n\x1a\n'
    return dict(file=rel(p),bytes=p.stat().st_size,size=list(struct.unpack_from('>II',b,16)),sha256=digest(p))
def stem(s):return Path(s).stem.lower()
def item(a):
    return lookup(a['选中源']),stem(a['选中原名']).removeprefix(a['选中源']+'_')
A=read(D/'age-rating-r01.json')
gallery=read(D/'gallery-catalog/index.json')['pictures']
gallery_allow=set(A['all_ages_gallery_entries'])
gallery_block=set(A['gallery_entries'])
blocked={a.casefold() for a in A['gallery_assets']}
hd_index={(a['类别'],a['统一名']):a for a in table(HD/'超分清单.tsv')}
def art(a,kind):
    name=a['统一名']
    h=hd_index[a['类别'],name]
    sz=list(map(int,h['输出画布(w,h)'].split('x')))
    return dict(id=kind+':'+stem(name),variant=stem(name),size=sz,source=lookup(a['选中源']),art_class=a['判读类别'])
def admit(row,a,reason):
    row.update(eligible=not reason,reason=reason)
    if not reason:
        info=pic(HD/a['类别']/a['统一名'])
        if info['size']!=row['size']:row['historical_size']=row['size']
        row.update(info)
    return row
def cg():
    flagged={x['job_id'] for x in lines(W/'资源组/游戏资源库/美术/索引.jsonl') if (x.get('content_review') or {}).get('classification')=='adult_confirmed'}
    prekeys=defaultdict(set)
    for stage in read(D/'prelude-image-admission/index.json')['scenes']:
        for c in read(D/'prelude-image-admission'/stage['file']).get('calls',{}).values():
            for r in c['rows']:
                req=r['request']
                if req['role'] in {'named_picture','background_prepare','numbered_background'} and ':PIC.LPK/' in req['asset_key']:
                    prekeys[stem(req['asset_key'])].add(req['asset_key'])
    entries=defaultdict(list)
    gs=defaultdict(list)
    for a in lines(E):
        for k in {(x['source'],stem(x['name'])) for x in a['members']}:
            entries[k].append(a)
    for g in gallery:
        if g['kind']=='cg':
            for s in g['sources']:gs[s,g['label'].lower()].append(g)
    for a in table(B/'清单_CG背景.tsv'):
        s,name=item(a)
        row=art(a,'cg')
        choices=entries[s,name]
        if s=='Prelude' and len(prekeys[name])==1 and not choices:
            choices=[{'id':'prelude:'+name,'class':'prelude_script','members':[{'source':s,'name':name,'key':next(iter(prekeys[name]))}]}]
        rec=choices[0] if len(choices)==1 else {}
        aliases=rec.get('members',[])
        direct=[(s,name)]+[(x['source'],stem(x['name'])) for x in aliases]
        linked={g['id']:g for k in direct for g in gs[k]}
        deny=any(g in gallery_block for g in linked) or any(x['key'].casefold() in blocked for x in aliases)
        marks=rec.get('class','')
        reason=''
        if deny or rec.get('id') in flagged:reason='rating'
        elif marks in {'画面可确认 H','同段剧情或同构图差分','边界或待判'}:reason='restricted_or_uncertain'
        elif a['判读类别']!='CG':reason='not_cg'
        elif len(choices)!=1:reason='unbound_or_ambiguous_original'
        elif marks not in {'已有 1920×1080','普通画面','prelude_script'}:reason='not_ordinary_art'
        elif not linked or not set(linked)<=gallery_allow:reason='no_all_ages_cg'
        key=next((m['key'] for m in aliases if m['source']==s and stem(m['name'])==name),'')
        group=re.sub('(?<=\\d)[a-z]$','',name)
        row.update(group=group,asset_key=key,sources=sorted({s}|{x['source'] for x in aliases}),
                   visits=sorted({v for g in linked.values() for v in g['visits']}),art_id=rec.get('id',''),gallery_ids=sorted(linked),members=[{'source':x['source'],'asset_key':x['key']} for x in aliases])
        yield admit(row,a,reason)
def export(kind,stream):
    data=list(stream)
    assert len({r['id'] for r in data})==len(data)
    print(kind,len(data),Counter(r['reason'] for r in data),sum(r.get('bytes',0) for r in data))
    rows(HERE/(kind+'.jsonl'),data)
STAGE_ROLES={'bustshot','synchronized_face_crop','portrait_pose','portrait_set','portrait_image','foreground_image','character_image','character_pose','character_staged_pose','actor_prepare','actor_pose_cross'}
def actor_uses():
    index=read(I/'index.json')
    uses=defaultdict(set)
    for rec in index['scenes']:
        src=rec['source']
        for a in read(I/rec['file'])['selections']:
            r=a['request']
            if r['role'] in STAGE_ROLES:
                uses[src,r['asset_key']].add(src+':'+rec['scene'])
    return uses
def portraits():
    uses=actor_uses()
    groups=defaultdict(list)
    names={}
    for g in lines(Q/'主图分组.jsonl'):
        names[g['character_id']]=g['character']
        for c in g['reference_cards']:
            for m in c['original_members']:
                groups[m['source'],stem(m['name'])].append((g,c,m))
    # The Prelude uses CIT for a character. Numeric OTA CIT word strips are different assets.
    pre={a['prefixes'][0].lower():a['source_role'].replace(' ','') for a in read(D/'voice-roles.json')['roles'] if len(a['prefixes'])==1}
    report=(W/'资源组/剧本/前奏诗_产出报告.md').read_text('utf-8-sig')
    for actor,label in [('cit','西特拉斯'),('min','米内奥拉'),('pon','椪柑')]:
        assert any(pre[actor] in line and label in line for line in report.splitlines())
        names[actor]=label
    nonactors={(m['source'],stem(m['name'])) for a in lines(Q/'非人物用途.jsonl') for m in a['all_original_addresses']}
    pre_keys={}
    for rec in read(D/'prelude-image-admission/index.json')['scenes']:
        for c in read(D/'prelude-image-admission'/rec['file']).get('calls',{}).values():
            for r in c['rows']:
                req=r['request']
                if req['role']=='character_image':
                    pre_keys[stem(req['asset_key'])]=req['asset_key']
    for a in table(B/'清单_立绘.tsv'):
        s,name=item(a)
        row=art(a,'portrait')
        actor=key=group=tag=reason=''
        members=[]
        selected=groups[s,name]
        if a['判读类别']!='立绘':reason='icon'
        elif (s,name) in nonactors:reason='non_actor'
        elif len(selected)==1:
            g,c,m=selected[0]
            actor,key,group,tag=g['character_id'],m['key'],g['number'],'source_member'
            row.update(card=c['card'],pose_group_id=g['pose_group_id'],pose_evidence=g['evidence_pose_descriptions'],composition=c['composition'])
            members=[dict(source=i['source'],asset_key=i['key'],size=i['native_canvas'],anchor=i['inherited_original_anchor']['origin_elg_or_embedded_anchor'],relation=i['relation_to_card_master']) for i in c['original_members']]
        elif s=='Prelude' and re.fullmatch(r'(cit01|min01|pon01|mas02|miy07|hiy07)[a-n]?',name):
            actor=name[:3]
            assert actor in pre
            key=pre_keys.get(name,'')
            tag='prelude_voice_and_art_register'
        elif s=='OTA' and re.fullmatch(r'(aki|mis)0[1-4][a-n]',name):
            actor=name[:3]
            tag='legacy_selected_ota_family'
        elif s=='NP' and re.fullmatch(r'(asu|hiy)_e[0-9]{2}[lx]',name):
            close=groups[s,name[:-1]+'s']
            assert len(close)==1
            actor=close[0][0]['character_id']
            tag='legacy_np_framing_only'
        else:reason='unresolved_identity'
        if not key and actor:
            # Use the HD selection ledger as the only address if the original archive was not indexed.
            key='legacy:'+a['选中源']+'/chr/'+a['选中原名']
        if key and not members:members.append(dict(source=s,asset_key=key,relation=tag))
        visited=set().union(*(uses[m['source'],m['asset_key']] for m in members))
        row.update(script_scene_count=len(visited),rated_scene_count=len(visited.intersection(A['scenes'])))
        if visited and visited.issubset(A['scenes']):reason='only_rated_scripts'
        if any(m['asset_key'].casefold() in blocked for m in members):reason='rating'
        row.update(actor=names.get(actor,''),character_id=actor,actor_id=actor,group=group,identity_basis=tag,
                   asset_key=key,selected_name=a['选中原名'],sources=sorted({s}|{m['source'] for m in members}),members=members)
        yield admit(row,a,reason)
if __name__=='__main__':
    if 'portraits' in sys.argv or len(sys.argv)==1:export('portraits',portraits())
    if 'cg' in sys.argv or len(sys.argv)==1:export('cg',cg())
