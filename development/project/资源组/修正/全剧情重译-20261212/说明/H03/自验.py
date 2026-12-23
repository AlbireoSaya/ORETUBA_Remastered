"""在项目根 python 说明/H03/自验.py。默认只读，首次封版加 --freeze，只增不改。"""
from pathlib import Path
import difflib,hashlib,json,re,sys
h=Path(__file__).resolve().parent
d=h.parents[1]
ot=d/'译稿'/'ot'
p=Path('临时/全剧情重译资料-20261211-r01')
b=p/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
r=p/'01_日文原稿'
S=['s03_'+x for x in '04a1 04a2 04b 05a 05b1 05b2 05c 05d1 05d2 06d1 06d2 06e1 06e2 06f1 06f2 06g1 06g2'.split()]
def check(flag,*why):
    if not flag: raise ValueError(why)
def J(f):
    with f.open(encoding='utf-8-sig') as stream:
        for line in stream:yield json.loads(line)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def prove(f,content):
    data=(content+'\n').encode('utf8')
    if not f.exists() and '--freeze' in sys.argv:
        with f.open('xb') as out:out.write(data)
    check(f.read_bytes()==data,f)
def tsv(n,rows):
    prove(h/n,'\n'.join('\t'.join(str(e) for e in row) for row in rows))
A={a['script']:a for a in J(b) if a['script'] in S}
check(list(A)==S,'order')
titles=[['source','script','seq','id','role','jp','cn']]
names=[['source','script','seq','id','speaker_jp','speaker_cn','proposed_cn','voice']]
extra=[['source','script','id','jp','cn','note']]
stats={}
label={'監督':'工头'}
mis=[['source','script','seq','id','speaker_jp','voice','speaker_cn','byte_cp932']]
choices=[['source','script','seq','id','jp','cn','script_after_choice']]
T={}
for s in S:
    j=r/'OT'/(s+'.jsonl')
    pre=r/'Prelude'/(s[1:]+'.jsonl')
    a=A[s]['lines']
    raw={q['seq']:q for q in J(j) if q['kind']!='ascii'}
    f=ot/(s+'.txt')
    data=f.read_bytes()
    check(not data.startswith(b'\xef\xbb\xbf') and b'\r' not in data and data.endswith(b'\n'),s,'UTF8/LF')
    c=data.decode().splitlines()
    check(len(a)==len(c),s,len(a),len(c))
    ids=[x['lineno'] for x in a]
    check(ids==sorted(set(ids)),s,'lineno')
    for num,q in raw.items():

        if num in ids:continue
        title='Ｐｕｎｋ　Ｔｏ　Ｆｕｎｋ（'+('Ｎ' if s==S[11] else 'Ｃ')+'）'
        check(s in S[11:13] and q['id']=='PC:28:0' and q['jp']==title,s,num,q['jp'])
        extra.append(['ot',s,q['id'],q['jp'],title.replace('　',' '),'工程首槽为简介。此项是缺收的章题，置于简介之前。'])
    controls=[]
    for i,(x,y) in enumerate(zip(a,c),1):
        q=raw[x['lineno']]
        z=x['jp']
        if '\ufffd' in q['speaker_jp']:
            tail,voice=q['voice'].split(chr(92))
            who=q['speaker_jp'][0]+'ソ'+tail
            check('ソ'.encode('cp932')==bytes.fromhex('835c') and q['speaker_jp'] in ['ク�','ウ�'] and who==x['speaker_jp'] and voice==x['voice'],s,i,q['id'])
            mis.append(['ot',s,i,q['id'],who,voice,x['speaker'],'83 5C'])
            q={**q,'speaker_jp':who,'voice':voice}
        check(i==x['seq'] and z==q['jp'].removesuffix('$') and all(q[k]==x[k] for k in ('speaker_jp','voice','kind','index')),s,i,'mapping')
        if x['speaker_jp']=='咲夜' and '俺' in z:check('俺' in y,s,i,'俺')
        check(y and not x['empty_slot'] and y==y.strip() and not re.search(r'[\t\r\n\x00-\x1f\u3000\uFFFD「」『』ぁ-ヿ]',y),s,i,'text')
        check(y.count('“')==y.count('”') and y.count('‘')==re.sub('ｎ’ｔ|ＨＡＴ’Ｓ|ＩＴ’Ｓ|ＩＮ’|Ｎ’Ｔ','',y).count('’') and y.count('（')==y.count('）'),s,i,'quotes')
        check(i==1 or z.strip().startswith(('「','“'))==y.startswith('“') and z.endswith('」')==y.endswith('”'),s,i,'dialogue')
        check(y.count('♪')==z.count('♪') and '…' not in y.replace('……',''),s,i,'symbol')
        if q['choice_group_size']:
            check(q['choice_group_size']==2,s,i,'group')
            k=S.index(s)
            check((k,i-q['index']) in [(6,134)],s,i,'choice')
            route=S[k+1+q['index']]
            check(route.upper() in [t['jp'] for t in J(j) if t['seq']>q['seq'] and t['kind']=='ascii'],s,i,route)
            choices.append(['ot',s,i,q['id'],z,y,route])
        prefix=re.match(r'^<\d+>',z)
        if prefix:
            check(y.startswith(prefix.group()+chr(92)*2*z.count(chr(92))+'“'),s,i,'control')
            controls.append(i)
        check(y.count(chr(92))==2*z.count(chr(92)) and y.count('<')==z.count('<'),s,i,'escape')
        if x['lineno'] in [1,3]: titles.append(['ot',s,i,q['id'],['标题','简介'][x['lineno']//2],z,y])
        if x['speaker_jp'] in label:names.append(['ot',s,i,q['id'],x['speaker_jp'],x['speaker'],label[x['speaker_jp']],x['voice']])
        T[s,i]=y
    P=[q['jp'] for q in J(pre) if q['kind']!='ascii'] if pre.exists() else []
    R=[x['jp'] for x in raw.values()]
    op=difflib.SequenceMatcher(None,R,P,autojunk=False).get_opcodes()
    stats[s]=dict(slots=len(c),raw=len(raw),extra=len(raw)-len(c),voices=sum(bool(x['voice']) for x in a),controls=controls,max_len=max(map(len,c)),candidate_sha256=sha(f),raw_sha256=sha(j),prelude_sha256=sha(pre) if pre.exists() else None,prelude_slots=len(P),exact=sum(y-x for t,x,y,_,__ in op if t=='equal'),OT_Prelude_diff_0_based_half_open=[v for v in op if v[0]!='equal'])
    print(s,len(c),len(raw),len(controls),sha(f))
check(len(extra)==3 and len(names)==15 and len(choices)==3 and len(titles)==33 and len(mis)==36 and len(T)==2611,'supplements',len(extra),len(names),len(titles),len(mis),len(T))
for k,n,sub in [(0,17,'汉塞尔与格蕾特'),(0,36,'鸣宝'),(1,37,'鸣暴'),(2,71,'高枝剪'),(3,27,'一二三，哥伦布！'),(3,71,'不肯被埋没'),(4,73,'七成田刀'),(5,72,'七成田刀'),(6,71,'重新布置'),(6,128,'奶油炸弹'),(7,3,T[S[6],134]),(8,3,T[S[6],135]),(9,38,'包括本数'),(10,70,'的真嘛'),(11,106,'她可跟这事没关系'),(11,107,'说了个‘可’'),(11,120,'别跟他说了'),(12,74,'萌酷'),(12,76,'萌酷'),(12,143,'†'),(13,98,'叫俺安男'),(13,99,'俺亲手刻的'),(13,198,T[S[11],69].strip('“”')),(13,220,'站上两道题'),(14,181,'戳眼和平手势'),(15,62,'你·们·疯·了·吧'),(15,146,'伽鲁炟'),(16,168,'针生的事儿'),(16,211,'奶油炸弹')]:
    check(sub in T[S[k],n],k,n,sub)
for k in (15,16):
    shift=5*(k-15)
    check(all('震不动俺的心' in T[S[k],n-shift] for n in [74,75,231]),k)
    check(T[S[k],240-shift]=='“愿世界和平。”',k)
check(all('艾吉' not in y and '小田依' not in y and '凤凰寺翔' not in y for y in T.values()),'aliases')
for i,j in [(0,1),(4,5),(7,8),(9,10),(11,12),(13,14),(15,16)]:
    aa,bb=([x['jp'] for x in A[S[k]]['lines']] for k in (i,j))
    m=difflib.SequenceMatcher(None,aa,bb,autojunk=False)
    for p1,p2,n in m.get_matching_blocks():
        for t in range(1,n+1):check(T[S[i],p1+t]==T[S[j],p2+t],i,j,p1+t,p2+t)
tsv('导出误拆.tsv',mis)
tsv('选项.tsv',choices)
tsv('标题元数据.tsv',titles)
tsv('补充.tsv',extra)
tsv('名字框.tsv',names)
evidence=dict(scene_ot_sha256=sha(b),scenes=stats,total=len(T),other_sha256={n:sha(h/n) for n in ['自验.py','导出误拆.tsv','选项.tsv','梗与疑点.md','标题元数据.tsv','补充.tsv','名字框.tsv']})
prove(h/'冻结.json',json.dumps(evidence,ensure_ascii=False,indent=2))
print('H03 OK',len(T),len(extra)-1,sha(h/'冻结.json'))
