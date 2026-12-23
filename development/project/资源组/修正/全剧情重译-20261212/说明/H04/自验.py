"""在项目根 python 说明/H04/自验.py。默认只读，首次封版加 --freeze，只增不改。"""
from pathlib import Path
import difflib,hashlib,json,re,sys
h=Path(__file__).resolve().parent
d=h.parents[1]
ot=d/'译稿'/'ot'
p=Path('临时/全剧情重译资料-20261211-r01')
b=p/'02_工程双语与成品对照/项目六源双语/scene_ot.jsonl'
r=p/'01_日文原稿'
S=['s03_'+x for x in '07a1 07a2 07b 08a 08b 08c1 08c2 09a1 09a2 09b 09c 09d 10a 10b 10c 10d 11a 11b 11c 11d 11e 12a 12b 12c 12d 12e 12f 12g 12h 12i 12j 13a 13b 13c 13d 14a 14b 14c 14d 14e 14f 15a 15b 15c 15d 15e 15f 15g 15h 16a 17a 18a'.split()]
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
C={a['script']:a for a in J(b) if a['script'].startswith('s03_')}
A={s:v for s,v in C.items() if s in S}
check(list(A)==S,'order')
titles=[['source','script','seq','id','role','jp','cn']]
names=[['source','script','seq','id','speaker_jp','speaker_cn','proposed_cn','voice']]
extra=[['source','script','id','jp','cn','note']]
stats={}
label={'ストールの小娘':'围着披肩的丫头','Ｒ－ウィング':'Ｒ翼','フレイムバーズ':'火烈鸟','ドレッド頭':'脏辫头'}
kana={(42,n)for n in (102,105,113,115,117,126,128)}|{(48,n)for n in (169,173,174,176)}|{(49,n)for n in (141,144,145,148,155,166,178)}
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
        text=q['jp'].strip().removesuffix('$')
        pos=sum(i<num for i in ids)
        if q['id']=='PC:28:0':
            check(s in [S[3],S[21],S[37]] and not pos,s)
            extra.append(['ot',s,q['id'],q['jp'],text.replace('　',' '),'工程首槽为简介。此项是缺收的章题，置于简介之前。'])
        elif text.startswith('…'):
            check(re.fullmatch('…+[。？]',text),s,q['id'])
            extra.append(['ot',s,q['id'],q['jp'],text,'第%d槽后。独立停顿保留一至四点的原级差和句末。'%pos])
        else:
            check(s==S[38] and text.startswith('Ｒ'),s)
            extra.append(['ot',s,q['id'],q['jp'],text.replace('・','·').replace('　',' '),'第%d槽后。按原声势保留呼喊次数。'%pos])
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
        k=S.index(s)
        check(bool(re.search('[ぁ-ヿ]',y))==((k,i) in kana),s,i,'pager')
        check(re.findall('[！？]{2,}',z)==re.findall('[！？]{2,}',y),s,i,'combined')
        check(y and not x['empty_slot'] and y==y.strip() and not re.search(r'[\t\r\n\x00-\x1f\u3000\uFFFD「」『』]',y),s,i,'text')
        check(y.count('“')==y.count('”') and y.count('‘')==re.sub('ｎ’ｔ|ＨＡＴ’Ｓ|ＩＴ’Ｓ|ＩＮ’|Ｎ’Ｔ|ＥＴ’Ｓ|ｅｔ’ｓ|Ｉ’Ｍ','',y).count('’') and y.count('（')==y.count('）'),s,i,'quotes')
        check(i==1 or (k,i) in [(10,5),(30,47)] or z.strip().startswith(('「','“','『'))==y.startswith('“') and z.strip().endswith(('」','”','』','｣'))==y.endswith('”'),s,i,'dialogue')
        check(y.count('♪')==z.count('♪') and '…' not in y.replace('……',''),s,i,'symbol')
        check(not q['choice_group_size'],s,i,'choice')
        prefix=re.match(r'^<\d+>',z)
        if prefix:
            check(y.startswith(prefix.group()+chr(92)*2*z.count(chr(92))+('咚！' if (k,i)==(47,367) else '“')),s,i,'control')
            controls.append(i)
        check(y.count('\\n')==z.count('\n') and y.count(chr(92))==2*z.count(chr(92))+z.count('\n') and y.count('<')==z.replace('<<コックピット>>','').count('<'),s,i,'escape')
        if x['lineno'] in [1,3]: titles.append(['ot',s,i,q['id'],['标题','简介'][x['lineno']//2],z.replace('\n','\\n'),y])
        if x['speaker_jp'] in label:names.append(['ot',s,i,q['id'],x['speaker_jp'],x['speaker'],label[x['speaker_jp']],x['voice']])
        T[s,i]=y
    P=[q['jp'] for q in J(pre) if q['kind']!='ascii'] if pre.exists() else []
    R=[x['jp'] for x in raw.values()]
    op=difflib.SequenceMatcher(None,R,P,autojunk=False).get_opcodes()
    stats[s]=dict(slots=len(c),raw=len(raw),extra=len(raw)-len(c),voices=sum(bool(x['voice']) for x in a),controls=controls,max_len=max(map(len,c)),candidate_sha256=sha(f),raw_sha256=sha(j),prelude_sha256=sha(pre) if pre.exists() else None,prelude_slots=len(P),exact=sum(y-x for t,x,y,_,__ in op if t=='equal'),OT_Prelude_diff_0_based_half_open=[v for v in op if v[0]!='equal'])
check(len(extra)==30 and len(names)==11 and len(choices)==1 and len(titles)==102 and len(mis)==21 and len(T)==9823,'meta',len(extra),len(names),len(titles),len(mis),len(T))
for k,n,sub in [(2,253,'信天翁大厦的巨型屏幕'),(4,91,'咔咔咔'),(5,115,'阿米戈'),(6,167,'瓦加亚罗'),(11,5,'前辈'),(18,151,'骑着买菜自行车、带个娃的团地妻'),(28,2,'分离性身份障碍'),(28,83,'分离性身份障碍'),(28,142,'奈落'),(39,49,'ＬＲ先生'),(41,89,'分离性身份障碍'),(42,126,'ゲンキデガンバレ'),(48,169,'ハマヨリ'),(48,197,'ＲＯＯ'),(49,46,'润滑液'),(50,16,'小千哥哥'),(51,326,'德拉面')]:
    check(sub in T[S[k],n],k,n,sub,T[S[k],n])
check(all('艾吉' not in y and '小田依' not in y and 'ＬＲ哥' not in y for y in T.values()),'aliases')
for i,j in [(0,1),(5,6),(7,8)]:
    aa,bb=([x['jp'] for x in A[S[k]]['lines']] for k in (i,j))
    m=difflib.SequenceMatcher(None,aa,bb,autojunk=False)
    for p1,p2,n in m.get_matching_blocks():
        for t in range(1,n+1):check(T[S[i],p1+t]==T[S[j],p2+t],i,j,p1+t,p2+t)
tsv('导出误拆.tsv',mis)
tsv('选项.tsv',choices)
tsv('标题元数据.tsv',titles)
tsv('补充.tsv',extra)
tsv('名字框.tsv',names)
materials=[h.parent/'H02/冻结-r02.json',h.parent/'H03/冻结.json',h.parent/'隼人尾声/冻结.sha256']
digests=[sha(f)for f in materials]
check(digests==['640fa7e25602d7c11bc183dbe539bfb03ba8f99d25623e7296bc58a3a3fefac5','b315fd8183a7d0b95e9b45c2a7db4917cade05b8a75a5b8fc346612c2db6d6f9','57e9e9a345f71ad2cf718db6724870aae1bcc6f4142090097af97429ca5af20f'],'parent')
hashes={s:v['candidate_sha256'] for f in materials[:2] for s,v in json.loads(f.read_text('utf8'))['scenes'].items()}
hashes.update({Path(t).stem:a for a,t in [l.split('  ')for l in materials[2].read_text('utf8').splitlines()] if t.startswith('译稿/')})
orig=h/'原冻结件/译稿/ot'
delta=[['script','seq','id','jp','before','after','prev','next']]
backups={}
for f in sorted(orig.glob('*.txt')):
    s=f.stem; new=ot/f.name; raw={x['seq']:x for x in J(r/'OT'/f'{s}.jsonl')}
    check(sha(f)==hashes[s],s)
    prev=f.read_text('utf8').splitlines()
    after=new.read_text('utf8').splitlines()
    check(len(prev)==len(after) and b'\r' not in new.read_bytes(),s)
    backups[s]=dict(prior=sha(f),current=sha(new))
    ax=C[s]['lines']
    for n,(v,y) in enumerate(zip(prev,after),1):
        if v==y:continue
        q=raw[ax[n-1]['lineno']]
        check(y and y.count('“')==y.count('”') and y.count('‘')==y.count('’') and y.count(chr(92))==v.count(chr(92)) and re.findall('[！？]{2,}',q['jp'])==re.findall('[！？]{2,}',y),s,n,y)
        delta.append([s,n,q['id'],q['jp'],v,y,after[n-2],after[n] if n<len(after) else ''])
check(len(delta)==42 and len(backups)==11,'delta',len(delta),len(backups))
tsv('前后包差量.tsv',delta)
check(all((ot/(s+'.txt')).read_text('utf8').splitlines()[-2:]==[T[S[51],366],T[S[51],367]]for s in S[49:]+['s03_19a']),'ending')
evidence=dict(scene_ot_sha256=sha(b),scenes=stats,total=len(T),related=digests,delta=backups,other_sha256={n:sha(h/n) for n in ['自验.py','前后包差量.tsv','导出误拆.tsv','选项.tsv','梗与疑点.md','标题元数据.tsv','补充.tsv','名字框.tsv']})
prove(h/'冻结.json',json.dumps(evidence,ensure_ascii=False,indent=2))
print('H04 OK',len(T),len(extra)-1,sha(h/'冻结.json'))
