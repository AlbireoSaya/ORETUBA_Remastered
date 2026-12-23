"""从项目根执行。默认只读，--freeze 以独占新建方式写入当前说明目录。"""
from pathlib import Path as P
import sys,hashlib,json,re,csv,collections
r=P('临时/全剧情重译资料-20261211-r01')
w=P('工程/我们没有翅膀——格雷塔迦露德与柳木原')
d=w/'资源组/修正/全剧情重译-20261212'
n=P(sys.argv[1]);t=d/'译稿/ot';k=n.name
lo,hi,num,slots={'F01':(1,3,17,1926),'F02':(4,8,18,2613),'F03':(9,17,17,2843),'F04':(18,23,10,2224),'F05':(24,29,12,2387)}[k]
b=r/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
def read(p):
    return list(map(json.loads,p.read_text(encoding='utf-8-sig').splitlines()))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tab(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f,delimiter='\t'))[1:]
def report(fn,header,rows):
    if '--freeze' in sys.argv:
        with (n/f'{fn}.tsv').open('x',encoding='utf-8',newline='') as f:
            out=csv.writer(f,delimiter='\t',lineterminator='\n');out.writerow(header.split());out.writerows(rows)
allsc={s['script']:s for s in read(b) if s['script'].startswith('s04_') and lo<=int(s['script'][4:6])<=hi}
assert (len(allsc),sum(x['line_count'] for x in allsc.values()))==(num,slots)
assert {p.stem for p in (r/'01_日文原稿/OT').glob('s04_*.jsonl') if lo<=int(p.stem[4:6])<=hi}==set(allsc)
extra={(s,id_):1 for _,s,id_,*z in tab(d/'总览/OT补充显示95处.tsv') if s in allsc}
edits=sorted((s,str(id_)) for s,id_ in extra)
summary=[];aliases=[];names=[];diff=[];bad=[];cn={};same=collections.defaultdict(list)
rolefix=dict(x[:2] for x in tab(n/'名框候选.tsv'))
glossary=dict(x.split('/') for x in ('グレタガルド/格雷塔迦露德 伽楼羅/迦楼罗 ガルーダ/伽鲁炟 ハヤブサ/隼 ファルコン/法卢空 イーグル/伊库鲁尔 ホーク/霍克 プリンセス・ダヴ/妲朴小公主 ダヴ/妲朴 カラス/乌鸦 フェニックス/菲尼克斯 レイヴン/雷布 コンドル/空多奴 プラチナ/普纳奇纳 ぐれっす/格咳 奈落/奈落 うぉんむ/唔嗯姆 なりたなりた/成田成田 チケドン/奇肯多 Ｒ－ウィング/Ｒ翼 ＬＲ２００１/ＬＲ２００１ ≪精髄≫/《精髓》 ≪コックピット≫/《驾驶舱》 ≪世界の声≫/《世界之声》 ≪世界の眼≫/《世界之眼》 聖騎士/圣骑士 世界が平和でありますように/愿世界和平 羽田君/羽田君 小鳩/小鸠 鳳凰寺カケル/凤凰寺翔 鳳翔/凤翔 森里君/森里君 渡来さん/渡来同学 ウイクエ/《ＷＱ》 クオリア/感质 じょわっち/咻哇嚓 信長の野心/《信长之野心》 アレックス２/亚历克斯２ お兄ちゃんパワー/哥哥神力').split())
glossary['ウイングクエスト']='《WING QUEST》'
def flag(msg,*v):bad.append((msg,s,i,*v))
for s,sc in sorted(allsc.items()):
    txt=t/f'{s}.txt';jp=r/f'01_日文原稿/OT/{s}.jsonl';sob=r/f'04_原脚本与旧译索引/OT/原脚本/{s}.sob'
    z=cn[s]=txt.read_text('utf-8').splitlines();a=read(jp);m={x['seq']:x for x in a};o=sob.read_bytes()
    assert txt.read_bytes()==(''.join(x+'\n' for x in z)).encode('utf8')
    assert len(z)==sc['line_count']==len(sc['lines'])
    unmatched=[x['id'] for x in a if x['kind']!='ascii' and x['seq'] not in {e['lineno'] for e in sc['lines']}]
    assert sorted(unmatched)==sorted(v for h,v in extra if s==h),(s,unmatched)
    assert [x['seq'] for x in a if x['kind']!='ascii' and x['id'] not in unmatched]==[e['lineno'] for e in sc['lines']]
    voices=ct=nb=tags=0;seen=set()
    for i,(l,c) in enumerate(zip(sc['lines'],z),1):
        x=m[l['lineno']];j=x['jp'].removesuffix('$')
        assert x['id']==f"PC:{x['pc']}:{l['index']}" and l['seq']==i and l['jp']==j and x['index']==l['index'],(s,i,x,l['jp'])
        assert bool(c.strip())==bool(j.strip()) and c==c.strip() and not l['empty_slot'],(s,i,c)
        if (l['voice'],l['speaker_jp'])!=(x['voice'],x['speaker_jp']):
            v=(l['speaker_jp']+'\\'+l['voice']+'$&').encode('cp932')
            assert v in o,(s,i)
            diff.append((s,i,x['id'],o.index(v),l['voice'],l['speaker_jp']))
        assert x['jp'].encode('cp932') in o,(s,i,x['id'])
        speaker=l['speaker_jp']
        if speaker and speaker not in seen:
            if speaker not in rolefix:flag('名框',speaker,l['speaker'])
            seen.add(speaker);names.append((s,i,x['id'],speaker,rolefix.get(speaker,''),l['speaker']))
        if i<3:
            if i==1:assert (sc['title_variants'][0]['offset'],sc['title_variants'][0]['jp'])==(x['pc'],j)
            aliases.append(('ot',s,x['id'],j.replace('\n',r'\n'),c,'同槽 '+str(i)+(' 标题' if i==1 else ' 简介')))
        if x['choice_group_size']:
            assert sc['choices'][ct]['text_jp']==j and j.encode('cp932') in o
            aliases.append(('ot',s,x['id'],j,c,f'同槽 {i} 选择序 {ct}'));ct+=1
        voices+=bool(l['voice'])
        esc=c.replace('\\\\','\\').replace('\\n','\n')
        assert re.findall(r'<[-0-9]+>\\',j)==re.findall(r'<[-0-9]+>\\',esc) and j.count('\\')==esc.count('\\') and c.count('\\')==j.count('\\')*2+j.count('\n') and j.count('\n')==esc.count('\n'),(s,i,j,c)
        tags+=j.count('\\');nb+=j.count('\n')
        if re.search(r'[ぁ-ヿ「」『』　〜,;!?:\t$]|游隼|伽楼罗|(?<!兆)哈内达|洋治|学姐|学长|法克|法——克|Ｒ－ＷＩＮＧ|(?<!…)…(?:……)*(?!…)|(?<!—)—(?:——)*(?!—)',c) or any(c.count(a1)!=c.count(a2) for a1,a2 in ['“”','‘’','《》','（）']):flag('标点',c)
        if j.strip().endswith('」') and ('“' not in c or '”' not in c):flag('引号',c)
        if j.count('～')>c.count('～') or any(j.count(x)>c.count(x) for x in ['♪','★','☆','×']):flag('特殊',j[:60],c[:65])
        for jr,cr in glossary.items():
            if (s,i,jr)==('s04_06l',21,'世界が平和でありますように'):
                assert j.strip()=='僕だけの世界が平和でありますように。' and c=='愿只属于我的世界和平。'
                continue
            if jr in j and cr not in c:flag('术语',jr,c[:72])
        if len(j)>14:same[j].append((s,i,c,l['voice']))
    assert ct==len(sc['choices'])
    summary.append([s,len(z),len(a),sum(v['kind']=='ascii' for v in a),len(unmatched),voices,tags,nb,ct,sha(jp),sha(sob),sha(txt)])
for j,ways in same.items():
    if len(set(z[2] for z in ways))>1: print('异译',j[:50],';'.join(f'{s}/{i} {v} {c[:28]}' for s,i,c,v in ways))
for a in bad:print(*a)
print('汇总',num,slots,tuple(map(sum,zip(*(a[1:9] for a in summary)))),'原位差异',edits,'旧名框差异',[(j,c,old) for j,c,old in set(x[3:] for x in names) if c!=old],'名音差异',diff,'提示',len(bad))
assert {p[3] for p in names}==set(rolefix)
if k=='F02':
    aud=tab(n/'原声另读.tsv');obs=tab(n/'姓名与口吻原音.tsv')
    assert len(aud)==6 and len(obs)==42
    for l in aud:
        assert l[4]==allsc[l[1]]['lines'][int(l[2])-1]['voice'] and sha(w/'资源组/krkr素材库'/l[10])==l[11]
    for l in obs:
        if l[0] in allsc:assert allsc[l[0]]['lines'][int(l[1])-1]['voice']==l[2]
        assert sha(w/'资源组/krkr素材库'/l[3])==l[4]
    assert [v[-1] for v in aliases if '选择序' in v[-1]]==['同槽 157 选择序 0','同槽 158 选择序 1']
    assert cn['s04_05i'][-2:]==['不带来救赎','带来救赎'] and '七一得一' in cn['s04_05c'][55]
    assert sum(c.count('川岛') for sc in cn.values() for c in sc)==7 and not any('河岛' in c for sc in cn.values() for c in sc)
    assert 'Yōji' in cn['s04_07c'][25] and 'Takashi' in cn['s04_07c'][26] and '羽田Yō……Takashi' in cn['s04_08b'][202]
    assert '去他的当大人，我就要当小孩！' in cn['s04_07b'][233]
    assert '鹰志君' in cn['s04_07b'][249] and '小鹰志君' in cn['s04_07b'][250]
    assert cn['s04_08a'][0]=='羽田５／１（一分之五）' and '汰架示' in cn['s04_08b'][1] and '还挺有压迫感的。' in cn['s04_08b'][173]
    assert '《微笑屠杀》' in cn['s04_04a'][157] and '微、笑——屠杀' in cn['s04_04a'][159]
    assert len(extra)==6 and sum(a[5] for a in summary)==1479 and len(diff)==2 and len(rolefix)==75
    assert all(a[4] in ['YOU1011','YOU1012'] for a in diff)
if k=='F01':
    for l in tab(n/'原声另读.tsv'):
        assert l[4]==allsc[l[1]]['lines'][int(l[2])-1]['voice'] and sha(w/'资源组/krkr素材库'/l[10])==l[11]
    assert len(tab(n/'原声另读.tsv'))==28
    for l in tab(n/'姓名与口吻原音.tsv'):
        if l[0] in allsc:assert allsc[l[0]]['lines'][int(l[1])-1]['voice']==l[2]
        assert sha(w/'资源组/krkr素材库'/l[3])==l[4]
    for verse in cn['s04_03f3'][10:12]:
        assert [len(q) for q in re.split('[，。]',verse.split('‘')[1].split('’')[0]) if q]==[5,7,5,7,7]
    assert cn['s04_01b1'][116]==cn['s04_01b2'][65] and 'HAY3431$&$&'.encode() in (r/'04_原脚本与旧译索引/OT/原脚本/s04_01b2.sob').read_bytes()
    assert cn['s04_03i'][181]=='“愿、愿世界和平！”' and cn['s04_03i'][218]=='（——伊丹迦楼罗。来自奈落的爱。）'
    assert cn['s04_03e'][45].count('×巴')==12 and cn['s04_01a'][36].count('往下')==15
    assert len(extra)==5 and sum(a[5] for a in summary)==1068
if '--freeze' in sys.argv:
    assert not bad
    report('补充','source script id jp cn note',aliases)
    report('逐场名框','script seq id jp cn 工程旧值',names)
    report('原稿误拆','script seq id sob_offset voice speaker_jp',diff)
    report('场次','script slots raw ascii unmapped voices backslash newline choices JP_SHA256 SOB_SHA256 CN_SHA256',summary)
    paths=[t/(s+'.txt') for s in sorted(allsc)]+[b,d/'00_重译工作说明.md',d/'总览/OT补充显示95处.tsv',P(__file__).resolve().relative_to(P.cwd())]+sorted(n.glob('*.*'))
    report('冻结','path size sha256',[(str(q),q.stat().st_size,sha(q)) for q in dict.fromkeys(paths) if q.name!='冻结.tsv'])
