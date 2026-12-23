"""Join current eye configurations to verified legacy eye strips without copying media."""
from pathlib import Path
import csv,io,hashlib,json,re,collections
P=Path(__file__).resolve().parents[1]
D=P.parent; ROOT=next(x for x in P.parents if (x/'Galgame.md').is_file())
T=Path('E:/Wingless-LidFollow-20261222')
O=D/'eyelids-20261222b';S=D/'gallery-revision-20261222'
Y=Path('E:/Wingless-Gallery-20261222/qa')
E=Path('E:/Wingless-Eyelids-20261222b/qa')
def rows(p):return list(csv.DictReader(p.read_text('utf-8-sig').splitlines(),delimiter='\t'))
def main():
    base=json.loads((P/'integration/baseline.json').read_bytes())
    sweep={(int(z['槽位']),z['剧情调用']):z for z in rows(O/'integration/coverage/r16-全量定相.tsv')}
    recent={int(z['槽位']):z for z in rows(S/'reviews/r11-范围交叉.tsv')}
    out=io.StringIO(newline='')
    w=csv.writer(out,delimiter='\t',lineterminator='\n')
    w.writerow('编号 槽位 标题 原标签 负责人 入口 调用或别名 卡 眼数 批次 标签 lids目录 状态'.split())
    counts=collections.Counter()
    for r in base['configs']:
        if r['mode']!='motion' or r['slot']==981:continue
        s=r['slot'];kind=r['source'];calls=list(map(str,r['positions']))
        result=None
        if kind=='prelude':
            result=('','','','本轮另采眼区')
        elif s in recent:
            row=recent[s]
            choices=row['鉴赏实拍批次'] if kind=='gallery' else row['普通剧情定点请求及批次']
            for batch in re.findall('(gallery[0-9]+[a-z]?|story[0-9]+[a-z]?)',choices):
                if s==652:batch=batch.replace('11','12')
                spec=json.loads((Y/'spec'/(batch+'.json')).read_bytes())
                for uid,num in spec['slots'].items():
                    if num==s and uid in calls:
                        result=(batch,spec['tags'][uid],Y/batch/'lids','rev12沿用')
                        break
                if result:break
        if not result:
            row=sweep.get((s,'' if kind=='gallery' else calls[0]))
            if row and row['卡']==r['card'] and row['原图摘要']==r['sha']:
                if row['本轮批次']:
                    batch=row['本轮批次']
                    result=(batch,row['本轮标签'],E/batch/'lids','sweep16沿用')
                else:
                    v=row['基线证据版本'];batch=row['基线批次']
                    root=E if v=='blink05' else ROOT/'临时'/('Wingless-Eyelids-20261221' if v=='eyelids07' else 'Wingless-Eyelids-20261222')/'qa'
                    result=(batch,row['基线标签'],root/batch/'lids','sweep16前轮沿用')
        batch,tag,folder,status=result or ('','','','待补')
        if folder:
            full=json.loads((folder.parent/'complete.json').read_bytes())['receipt']
            for n in range(1,r['eyes']+1):
                f=folder/(tag+'-eye%02d.png'%n)
                if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=full.get(f.name):
                    print('BAD',r['config'],s,f)
                    status='待补'
        if status=='待补':print('missing',s,kind,calls)
        counts[status]+=1
        w.writerow([r['config'],s,r['title'],r['label'],r['owner'],kind,','.join(calls),r['card'],r['eyes'],batch,tag,folder,status])
    print(counts)
    if not counts['待补']:
        p=P/'qa/基线眼区.tsv'
        blob=out.getvalue().encode('utf-8-sig')
        if p.exists():assert p.read_bytes()==blob
        else:
            with p.open('xb')as f:f.write(blob)
        print(p,hashlib.sha256(blob).hexdigest())
if __name__=='__main__':main()
