"""在项目根 python 说明/H02/自验-r02.py。默认只读，首次封版加 --freeze，只增不改。"""
from pathlib import Path
import difflib,hashlib,json,re,sys
h=Path(__file__).resolve().parent
d=h.parents[1]
ot=d/'译稿'/'ot'
p=Path('临时/全剧情重译资料-20261211-r01')
b=p/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
r=p/'01_日文原稿'
S=['s03_03'+x for x in 'b c1 c2 d e f g h i j1 j2 k l1 l2'.split()]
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
label={'小娘':'丫头','作業員Ａ':'作业员Ａ','作業員Ｂ':'作业员Ｂ','監督':'工头','不良Ａ':'不良少年Ａ','不良Ｂ':'不良少年Ｂ','不良Ｃ':'不良少年Ｃ','声':'声音'}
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
        check(q['jp']=='　…………。$',s,num,q['jp'])
        extra.append(['ot',s,q['id'],q['jp'],'…………。','置于本场工程第%d槽后。原稿末尾 $ 同叙述终止符，未放进中文显示串。'%sum(k<num for k in ids)])
    controls=[]
    for i,(x,y) in enumerate(zip(a,c),1):
        q=raw[x['lineno']]
        z=x['jp']
        check(i==x['seq'] and z==q['jp'].removesuffix('$') and all(q[k]==x[k] for k in ('speaker_jp','voice','kind','index')),s,i,'mapping')
        check(y and not x['empty_slot'] and y==y.strip() and not re.search(r'[\t\r\n\x00-\x1f\u3000\uFFFD「」『』ぁ-ヿ]',y),s,i,'text')
        check(y.count('“')==y.count('”') and y.count('‘')==re.sub('ｎ’ｔ|ＨＡＴ’Ｓ|ＩＴ’Ｓ|ＩＮ’|Ｎ’Ｔ','',y).count('’') and y.count('（')==y.count('）'),s,i,'quotes')
        check(i==1 or z.strip().startswith(('「','“'))==y.startswith('“') and z.endswith('」')==y.endswith('”'),s,i,'dialogue')
        check(y.count('♪')==z.count('♪') and '…' not in y.replace('……',''),s,i,'symbol')
        if q['choice_group_size']:
            check(q['choice_group_size']==2,s,i,'group')
            k=S.index(s)
            check((k,i-q['index']) in [(0,199),(8,310)],s,i,'choice')
            route=S[k+1+q['index']]
            check(route.upper() in [t['jp'] for t in J(j) if t['seq']>q['seq'] and t['kind']=='ascii'],s,i,route)
            choices.append(['ot',s,i,q['id'],z,y,route])
        prefix=re.match(r'^<\d+>',z)
        if prefix:
            check(y.startswith(prefix.group()+chr(92)*2*z.count(chr(92))+'“'),s,i,'control')
            controls.append(i)
        check(y.count(chr(92))==2*z.count(chr(92)) and y.count('<')==z.count('<'),s,i,'escape')
        if i<=2: titles.append(['ot',s,i,q['id'],['标题','简介'][i-1],z,y])
        if x['speaker_jp'] in label:names.append(['ot',s,i,q['id'],x['speaker_jp'],x['speaker'],label[x['speaker_jp']],x['voice']])
        T[s,i]=y
    P=[q['jp'] for q in J(pre) if q['kind']!='ascii'] if pre.exists() else []
    R=[x['jp'] for x in raw.values()]
    op=difflib.SequenceMatcher(None,R,P,autojunk=False).get_opcodes()
    stats[s]=dict(slots=len(c),raw=len(raw),extra=len(raw)-len(c),voices=sum(bool(x['voice']) for x in a),controls=controls,max_len=max(map(len,c)),candidate_sha256=sha(f),raw_sha256=sha(j),prelude_sha256=sha(pre) if pre.exists() else None,prelude_slots=len(P),exact=sum(y-x for t,x,y,_,__ in op if t=='equal'),OT_Prelude_diff_0_based_half_open=[v for v in op if v[0]!='equal'])
    print(s,len(c),len(raw),len(controls),sha(f))
check(len(extra)==2 and extra[1][2]=='PC:984:0' and len(choices)==5,'supplements')
for k,n,sub in [(0,88,'街坊的万事屋，就在您身边'),(1,19,'杜兰塞·莫利纳'),(2,10,'吡硫翁锌'),(3,63,'窝囊那点事'),(3,85,'红背蜘蛛'),(3,194,'办不到'),(4,60,'七万亿'),(4,140,'ＤＱＮ'),(4,155,'烂橘子方程式'),(4,310,'《ｅｇｇ》'),(5,79,'猫车'),(5,80,'独轮手推车'),(6,98,'法卢空'),(6,171,'ＣＯＶＥＲ'),(7,102,'步行'),(7,103,'不～行'),(7,151,'念歪经'),(8,116,'头春茶'),(8,193,'信天翁大厦'),(8,266,'死亡激流金属'),(9,3,'没准儿还真会'),(10,3,'那倒不至于吧'),(11,12,'<10>“鸣！”'),(11,20,'霍梅……该说是鸣了'),(11,62,'愿世界和平'),(12,65,'凤翔'),(12,120,'硬了'),(12,207,'攥紧了森里的脖子'),(12,245,'开车'),(13,131,'命运的锁链，藏得没踪影'),(13,139,'《约定》'),(13,211,'攥紧了森里的脖子'),(13,249,'开车')]:
    check(sub in T[S[k],n],k,n,sub)
check(T[S[8],263]==T[S[11],61],'same')
check(all('艾吉' not in y and '小田依' not in y and '凤凰寺翔' not in y for y in T.values()),'aliases')
for i,j in [(6,13),(12,13)]:
    aa,bb=([x['jp'] for x in A[S[k]]['lines']] for k in (i,j))
    m=difflib.SequenceMatcher(None,aa,bb,autojunk=False)
    for p1,p2,n in m.get_matching_blocks():
        for t in range(1,n+1):check(T[S[i],p1+t]==T[S[j],p2+t],i,j,p1+t,p2+t)
tsv('选项.tsv',choices)
tsv('标题元数据.tsv',titles)
tsv('补充.tsv',extra)
tsv('名字框.tsv',names)
old=h/'冻结.json'
check(sha(old)=='6dc88a4b08710daa74f8864336b538880b52909849cc1bde2a63d4dd8a881ff7','r01')
base=json.loads(old.read_text('utf8'))
prior={}
def previous(f,digest):
    backup=h/'旧版-r01'/f.relative_to(d)
    x=backup if backup.is_file() else f
    check(sha(x)==digest,x)
    if x==backup:prior[x.relative_to(h).as_posix()]=digest
    return x
diff=[['script','seq','id','speaker_jp','voice','jp','r01','r02','before_2_1','after_1_2']]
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
check(len(prior)==13 and len(diff)==55,'backups or diff',len(prior),len(diff))
check([[S.index(x[0]),x[1]] for x in diff[1:]]==[[0,77],[0,80],[0,153],[0,164],[0,175],[2,4],[2,13],[2,21],[2,26],[2,35],[3,149],[4,51],[4,63],[4,81],[4,83],[4,93],[4,135],[4,161],[4,164],[4,256],[4,267],[5,103],[6,140],[6,236],[6,268],[6,278],[6,285],[7,5],[7,38],[7,43],[7,61],[7,70],[7,143],[8,4],[8,92],[8,108],[8,109],[8,142],[8,152],[8,160],[8,256],[10,21],[11,11],[11,14],[11,49],[12,66],[12,69],[12,93],[12,120],[12,238],[13,76],[13,79],[13,123],[13,242]],'changes')
tsv('差量-r02.tsv',diff)
for k,num,sub in [(4,81,'前辈'),(4,83,'ＮＯ ＰＲＯ啦，ＮＯ ＰＲＯＢＬＥＭ'),(4,161,'俺们'),(4,164,'俺身边'),(6,140,'很快的，很快的，很舒服的'),(6,145,'很快就到家'),(6,146,'车座'),(6,278,'着迷'),(8,4,'哈里'),(8,108,'要宰了呀'),(11,11,'插票口'),(11,14,'一成酬金'),(12,66,'阿米戈'),(13,76,'阿米戈'),(12,71,'朋友'),(13,81,'朋友'),(12,120,'瓦加亚罗'),(13,123,'瓦加亚罗'),(12,238,'成田君'),(13,242,'成田君')]:
    check(sub in T[S[k],num],k,num,sub)
check('到'not in T[S[6],140] and '库洛德'not in T[S[8],4] and T[S[8],106].count('宰了你')==2 and not re.search('[我你她]',T[S[8],108]) and '宰了你'not in T[S[8],109],'timing')

evidence=dict(r01_sha256=sha(old),backups=prior,review_sha256=sha(d/'独审/Q05-r01.md'),glossary_sha256=sha(d/'总览/跨篇用语与回扣-04.md'),scene_ot_sha256=sha(b),scenes=stats,total=len(T),other_sha256={m:sha(h/m) for m in [*base['other_sha256'],'自验-r02.py','差量-r02.tsv']})
prove(h/'冻结-r02.json',json.dumps(evidence,ensure_ascii=False,indent=2))
print('H02 r02 OK',len(T),len(diff)-1,sha(h/'冻结-r02.json'))
