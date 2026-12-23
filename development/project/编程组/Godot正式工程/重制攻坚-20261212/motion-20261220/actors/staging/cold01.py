"""Audit a single isolated GLES3 diagnostic on the signed actor and identity sources."""
from pathlib import Path
import sys,hashlib,json,re,ast
from collections import Counter
A=Path(__file__).resolve().parents[1]
F=A.parent
X=F.parents[5]
I=X/'临时/Wingless-FullMotion-20261219/formal'
OUT=I/'actors/cold01'
SH='motion/faces/portrait.gdshader'
SEAL='6b6a6647bb978c2c8fd7b251bce84118510dbd5ac24734ef79c79647eefeb7b2'
IDENTITY='57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb'
PRIOR='99427e0b5604233ffc950e71f9ba7ec7795035da5973b74a88997fae4f3b4b11'
def sha(b):
    return hashlib.sha256(b).hexdigest()
def read(p,d):
    raw=p.read_bytes()
    assert sha(raw)==d,p
    return raw
def signed(module,tag,signature):
    base=F/module
    data=json.loads(read(base/('seals/'+tag+'.json'),signature))
    return {n:read(base/'project'/n,v['sha256']) for n,v in data['files'].items()}

def eligibility(face,ids,actors):
    roots=set(json.loads(read(I/'identity/dependencies-r02.json','4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b'))['roots'])
    assert len(roots)==1310
    profiles={}
    owners=set()
    counter=Counter()
    for n,v in ids.items():
        if '/profile-'in n:profiles.update(json.loads(v))
        elif '/source-'in n:
            obj=json.loads(v)
            for row in obj['views']:
                if not row[11]:owners.add(row[0])
            for sites in obj['scenes'].values():
                for site,use,role,j in sites:
                    row=obj['views'][j]
                    if not row[11]:counter[row[0]]+=1
    ix=json.loads(ids['motion/identity/index.json'])
    aliases=set(ix['aliases'])|set(ix['aliases'].values())
    assert owners<=roots and set(ix['art'].values())<=roots
    unbound={
        12:'asu_c12x asu_d12x',14:'extra_kaz_020',16:'asu_a12x asu_b12x',
        19:'asu_c07l asu_c07x',23:'asu_a18l',24:'hiy_c01l hiy_c08l hiy_c11l',
        25:'hiy_c01x hiy_c05x hiy_c07x hiy_c08x',27:'hiy_c04x',28:'asu_c05x asu_d05x'}
    dormant=set()
    fl=face.splitlines()
    for value,names in unbound.items():
        line=next(i for i,l in enumerate(fl)if l.strip()=='socket = '+str(value)+'.0')
        direct=re.findall(r'(?:key == |key in \[)("portrait:[^"]+"(?:,"portrait:[^"]+")*)',fl[line-1])
        keys={'portrait:'+k for k in names.split()}
        assert set(re.findall('"([^"]+)"',','.join(direct)))==keys,(value,direct)
        dormant|=keys
    assert not dormant&(roots|aliases) and dormant&set(profiles)=={'portrait:asu_c07x'}
    # No rendering entry point calls face.bind for an auxiliary donor.
    assert not any(k.startswith(('portrait:extra_kaz_016','portrait:extra_kaz_017_'))or k=='portrait:extra_kaz_013_v60'for k in roots|aliases)
    pens=ast.literal_eval(face.split('const OPEN_PEN_DATA := ',1)[1].split('\nvar _pen_live',1)[0])
    assert not any(v[3] in {994,1389}for k,v in pens.items()if k in roots|aliases)
    joins=set(json.loads(actors['motion/faces/joins.json']))
    assert len(joins&roots)==729
    overlap=[]
    for k in sorted(roots|aliases):
        row=profiles[ix['aliases'].get(k,k)]
        boxes=[q.get('rect',[]) for q in row['facial'].get('eyes',[]) if len(q.get('rect',[]))==4]
        # Even without the positive temple test, no possible first/second eye pair matches steep_l.
        assert not any(abs(a[1]-366.74)<.07 and abs(a[2]-121)<.07 and abs(b[0]-1210.5)<.07 and abs(b[3]-101.48)<.07 for a in boxes for b in boxes),k
        bs=[q['rect'] for q in row['facial'].get('eyes',[]) if q.get('visible') and not q.get('closed') and (q.get('blink')or q.get('gaze'))]
        if k in roots&joins and len(bs)==2:
            a,b=bs
            if a[0]+a[2]*(1.56 if k.startswith('portrait:kaz04')else 1.365)>b[0]-b[2]*.365:overlap.append(k)
    assert 'portrait:kan01b'in roots and 'portrait:hiy_c01s'in roots and 'portrait:asu_b12l'in roots
    return dict(roots=len(roots),profiles=len(profiles),view_owners=len(owners),sites=sum(counter.values()),
        art=len(ix['art']),aliases=len(ix['aliases']),no_primary_socket=unbound,
        joins=729,overlap_x=len(overlap),pen_window_inactive=[[994,505],[1389,101]],
        active_examples={x:counter['portrait:'+x]for x in ('ai_05a','kaz02i','hiy_c01s','kan01b','asu_b12l')})

# Only whole branches whose controlling condition is known false in the fixed production domain.
GROUPS={'12':[704,715,727,821], '14':[722,828], '19':[771],'23':[1214],'28':[1138,1229,1654],
        '24/25/27 or steep_l':[590,595,647,900,936,954,1013,1058,1084,1099,1113,1242,1254,1264,1398,1413,1477,1507,1521,1529,1540],
        'no registered strip':[854,1658],'negative lock':[1634]}
LOOP="""		// Preserve order wherever both expanded eye domains overlap.
		int lid_count=motion_eye1.z>0.0 ? 2 : 1;
		for (int lid_index=0; lid_index<lid_count; lid_index++) {
			bool left_lid=lid_index==0;
			vec4 lid_box=left_lid ? motion_eye0 : motion_eye1;
			float lid_row=left_lid ? 0.25 : 0.75;
			base.rgb=drawn_blink(TEXTURE,UV*motion_size,base.rgb,lid_box,lid_row);
		}"""

def transform(src):
    lines=src.splitlines()
    omit=set()
    changes={}
    ranges={}
    for reason,starts in GROUPS.items():
        ranges[reason]=[]
        for first in starts:
            head=lines[first-1]
            assert head.lstrip().startswith('if (')and head.endswith('{')
            depth=0
            for last in range(first,len(lines)+1):
                row=lines[last-1].split('//')[0]
                if first==1013 and last==1049:
                    assert row=='\t} else if (kaz_slope) {' and depth==1
                    changes[last]='\tif (kaz_slope) {'
                    last-=1
                    break
                depth+=row.count('{')-row.count('}')
                if depth==0:
                    assert row.strip()=='}' and not lines[last].lstrip().startswith('else')
                    break
            else:raise AssertionError(first)
            next_drop=set(range(first,last+1))
            assert not omit&next_drop
            omit|=next_drop
            ranges[reason].append([first,last])
    # Keep the surviving small-size case and the original registered alternatives in mixed guards.
    assert lines[520].strip().startswith('bool steep_l=') and lines[522].endswith('0.06;')
    omit.update((521,522,523,528,530,606,607,609,610,611,612,751,883,1009,1010,1011))
    changes[747]='\t\tfloat sx=pixel.x;'
    for n in (617,631):
        assert lines[n-1].strip()=='if (hiy_long) {' and lines[n+5].strip()=='} else {'
        assert lines[n+8].strip()=='}'
        omit.update(range(n,n+7))
        omit.add(n+9)
        for i in (n+7,n+8):changes[i]=lines[i-1][1:]
    assert lines[1697].endswith('base.rgb,motion_eye0,0.25);') and lines[1698].endswith('base.rgb,motion_eye1,0.75);')
    assert 'if (box.z <= 0.0 || motion_blink <= 0.0 || motion_keep_open) { return opened; }'in src
    assert not omit&changes.keys()
    # No false constant propagates to a shared shader include. Only replace provably false alternatives.
    keep='\n'.join(changes.get(i,l) for i,l in enumerate(lines,1)if i not in omit)+'\n'
    for phrase in ('hiy_long || hiy_mid || ','steep_l || ','round_eye || ','hiy_slope || ',
                   'sweep_x || ',' || crease_b',' || motion_socket==28.0','motion_socket==28.0 || ',
                   ' || motion_pen_window.x==1389.0 || motion_pen_window.x==994.0'):
        assert phrase in keep,phrase
        keep=keep.replace(phrase,'')
    keep=keep.replace('(sweep_x ? 15.01 : 9.55)','9.55')
    assert not re.search(r'\b(steep_l|hiy_long|hiy_mid|front_c05|front_c08|front_c11|temple_trace|hiy_slope|round_eye|sweep_x|crease_b)\b',keep)
    assert not re.search(r'motion_socket==(?:12|14|16|19|23|24|25|27|28)\.0',keep)
    old='\n'.join(lines[1697:1699])
    assert keep.count(old)==1
    out=keep.replace(old,LOOP)
    assert not re.search(r'false\d',out)
    assert 'motion_socket==26.0' in out and 'motion_socket==17.0' in out
    assert 'if (kaz_slope) {' in out and 'if (tipped_pair && row<0.5)'in out
    return keep,out,ranges

def stats(text):
    code=re.sub(r'//.*','',text)
    level=0
    for c in code:
        level+=int(c=='{')-int(c=='}')
        assert level>=0
    assert level==0 and code.count('(')==code.count(')') and code.count('[')==code.count(']')
    body=code[code.index('vec3 drawn_blink('):code.index('void fragment()')]
    calls=code.count('drawn_blink(')-1
    def count(v):return len([l for l in v.splitlines()if l.strip()])
    return {'bytes':len(text.encode()),'nonempty_code':count(code),'drawn_lines':count(body),
            'drawn_call_sites':calls,'body_at_call_sites':count(body)*calls,'body_if_tokens':body.count('if ('),
            'body_texture_tokens':len(re.findall(r'\b(?:texture|story_read)\(',body))}
def save(dst,raw):
    assert OUT.resolve().is_relative_to((I/'actors').resolve()) and dst.resolve().is_relative_to(OUT.resolve())
    dst.parent.mkdir(parents=True,exist_ok=True)
    if not dst.exists():
        with dst.open('xb')as f:f.write(raw)
    assert dst.read_bytes()==raw
def run():
    assert __debug__ and X.drive=='X:' and (X/'Galgame.md').exists()
    actors=signed('actors','r07',SEAL)
    ids=signed('identity','r03',IDENTITY)
    assert sha(actors[SH])==PRIOR
    domain=eligibility(actors['motion/faces/face.gd'].decode(),ids,actors)
    src=actors[SH].decode()
    keep,out,ranges=transform(src)
    declarations=lambda s:[x for x in s.splitlines() if x.startswith(('uniform ','#','render_mode','shader_type','varying '))]
    assert declarations(src)==declarations(out)
    assert out[:out.index('vec3 drawn_blink(')]==src[:src.index('vec3 drawn_blink(')]
    assert out.split('void fragment()')[1].split('} else if (motion_asuka')[1]==src.split('void fragment()')[1].split('} else if (motion_asuka')[1]
    signature=sha(out.encode())
    report={'purpose':'isolated cold first draw only, no measured runtime or product approval',
        'actors':SEAL,'identity':IDENTITY,'member':SH,'prior':PRIOR,'candidate':signature,
        'script':sha(Path(__file__).read_bytes()),'eligibility':domain,'omitted_prior_intervals':ranges,
        'lexical_only':{'baseline':stats(src),'after_pruning':stats(keep),'candidate':stats(out)},
        'limits':'Source lines and call sites are not driver instruction counts. The driver may unroll the loop.'}
    save(OUT/'project'/SH,out.encode())
    raw=(json.dumps(report,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    save(OUT/'report.json',raw)
    print(signature,sha(raw),report['lexical_only'])
if __name__=='__main__':run()
