"""在项目根 python 说明/H01/自验-r03.py。默认只读，首次封版加 --freeze，只增不改。"""
from pathlib import Path
import difflib,hashlib,json,re,sys
h=Path(__file__).resolve().parent
d=h.parents[1]
ot=d/'译稿'/'ot'
p=Path('临时/全剧情重译资料-20261211-r01')
b=p/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
r=p/'01_日文原稿'
S=['s03_01a','s03_02a','s03_02b','s03_03a']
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
label={'太ったハゲ':'胖秃子','ハゲの仲間たち':'秃子的同伙','右にいたギャル男':'右边的潮男','左にいたレゲエ風':'左边的雷鬼男','奥にいたロン毛':'里头的长毛','ロン毛のツレ':'长毛的同伴','コーダイン':'科达因'}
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
        check(not q['choice_group_size'],s,num,'choice')
        if num in ids:continue
        check(q['jp']=='　…………。$',s,num,q['jp'])
        extra.append(['ot',s,q['id'],q['jp'],'…………。','置于本场工程第%d槽后。原稿末尾 $ 同叙述终止符，未放进中文显示串。'%sum(k<num for k in ids)])
    controls=[]
    for i,(x,y) in enumerate(zip(a,c),1):
        q=raw[x['lineno']]
        z=x['jp']
        check(i==x['seq'] and z==q['jp'].removesuffix('$') and all(q[k]==x[k] for k in ('speaker_jp','voice','kind','index')),s,i,'mapping')
        check(y and not x['empty_slot'] and y==y.strip() and not re.search(r'[\t\r\n\x00-\x1f\u3000\uFFFD「」『』ぁ-ヿ]',y),s,i,'text')
        check(y.count('“')==y.count('”') and y.count('‘')==y.replace('ｎ’ｔ','').count('’') and y.count('（')==y.count('）'),s,i,'quotes')
        check(z.strip().startswith(('「','“'))==y.startswith('“') and z.endswith('」')==y.endswith('”'),s,i,'dialogue')
        check(y.count('♪')==z.count('♪') and '…' not in y.replace('……',''),s,i,'symbol')
        prefix=re.match(r'^<\d+>\\',z)
        if prefix:
            check(y.startswith(prefix.group()+chr(92)+'“'),s,i,'control')
            controls.append(i)
        check(y.count(chr(92))==2*z.count(chr(92)) and y.count('<')==z.count('<'),s,i,'escape')
        if i<=2: titles.append(['ot',s,i,q['id'],['标题','简介'][i-1],z,y])
        if x['speaker_jp'] in label:names.append(['ot',s,i,q['id'],x['speaker_jp'],x['speaker'],label[x['speaker_jp']],x['voice']])
        T[s,i]=y
    P=[q['jp'] for q in J(pre) if q['kind']!='ascii']
    R=[x['jp'] for x in raw.values()]
    op=difflib.SequenceMatcher(None,R,P,autojunk=False).get_opcodes()
    stats[s]=dict(slots=len(c),raw=len(raw),extra=len(raw)-len(c),voices=sum(bool(x['voice']) for x in a),controls=controls,max_len=max(map(len,c)),candidate_sha256=sha(f),raw_sha256=sha(j),prelude_sha256=sha(pre),prelude_slots=len(P),exact=sum(y-x for t,x,y,_,__ in op if t=='equal'),OT_Prelude_diff_0_based_half_open=[v for v in op if v[0]!='equal'])
    print(s,len(c),len(raw),len(controls),sha(f))
check(len(extra)==8 and sum(row[4]=='コーダイン' for row in names)==42,'supplements')
for k,n,sub in [(0,1,'邂逅～对抗：成田隼人～'),(0,17,'“说点什么”，小学生都知道回一句“什么”'),(1,25,'麻取'),(1,27,'缉毒搜查官'),(1,91,'平胡'),(1,222,'大鸟翔'),(1,267,'××××'),(1,393,'法卢空'),(2,2,'亚衣'),(2,50,'２０×３'),(2,104,'入Ｍ'),(2,105,'入梅'),(2,252,'科达因'),(2,286,'ａｓ ｋｎｏｗｎ ａｓ'),(2,430,'俺的——俺们的故事'),(2,432,'你谁啊'),(3,118,'ＦＵＴＵＲＥ'),(3,130,'倒数第三任'),(3,136,'哈里·库洛德'),(3,193,'硬核电子舞曲'),(3,252,'对不起。')]:
    check(sub in T[S[k],n],k,n,sub)
check(T[S[2],197]==T[S[2],405],'type')
check(all('街坊的万事屋，就在您身边' in T[S[3],n] for n in [1,105,209]),'slogan')
check(all('艾吉' not in y and '小田依' not in y for y in T.values()),'aliases')
tsv('标题元数据.tsv',titles)
tsv('补充.tsv',extra)
tsv('名字框.tsv',names)
old=h/'冻结-r02.json'
check(sha(old)=='8282188bc7d596be96ca5633c7102f8b3eda8b9ce413a9024d03999ec5ea001f','r02')
base=json.loads(old.read_text('utf8'))
prior={}
def previous(f,digest):
    backup=h/'旧版-r02'/f.relative_to(d)
    x=backup if backup.is_file() else f
    check(sha(x)==digest,x)
    if x==backup:prior[x.relative_to(h).as_posix()]=digest
    return x
diff=[['script','seq','id','speaker_jp','voice','jp','r02','r03','before_2_1','after_1_2']]
for s in S:
    f=ot/(s+'.txt')
    a=previous(f,base['scenes'][s]['candidate_sha256']).read_text('utf8').splitlines()
    raw={q['seq']:q for q in J(r/'OT'/(s+'.jsonl'))}
    check({i:v for i,v in json.loads(json.dumps(stats[s])).items() if i not in ['max_len','candidate_sha256']}=={i:v for i,v in base['scenes'][s].items() if i not in ['max_len','candidate_sha256']},s,'stats')
    for num,y in enumerate(a,1):
        if y==T[s,num]:continue
        q=raw[A[s]['lines'][num-1]['lineno']]
        ctx=lambda l,m:' ／ '.join(T[s,i] for i in range(l,m) if (s,i) in T)
        diff.append([s,num,q['id'],q['speaker_jp'],q['voice'],q['jp'],y,T[s,num],ctx(num-2,num),ctx(num+1,num+3)])
for name,digest in base['other_sha256'].items():previous(h/name,digest)
check(len(prior)==2 and len(diff)==2,'backups or diff',len(prior),len(diff))
check([[S.index(x[0]),x[1]] for x in diff[1:]]==[[1,389]],'changes')
tsv('差量-r03.tsv',diff)
check('阿米戈'in T[S[1],389] and '瓦加亚罗'in T[S[1],261] and '友情' in T[S[1],388],'翔')
for m,digest in base['backups'].items():check(sha(h/m)==digest,m)
check(sha(h/'冻结.json')==base['r01_sha256'],'old')

evidence=dict(r02_sha256=sha(old),backups=prior,review_sha256=sha(d/'独审/Q05-r01.md'),glossary_sha256=sha(d/'总览/跨篇用语与回扣-04.md'),scene_ot_sha256=sha(b),scenes=stats,total=len(T),other_sha256={m:sha(h/m) for m in [*base['other_sha256'],'自验-r03.py','差量-r03.tsv']})
prove(h/'冻结-r03.json',json.dumps(evidence,ensure_ascii=False,indent=2))
print('H01 r03 OK',len(T),len(diff)-1,sha(h/'冻结-r03.json'))
