"""Replace the single shared-shader reference with a native two-frame capture on the frozen package."""
from pathlib import Path
import sys,re,argparse,csv,io
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
import ordinary_index as proof
from ordinary import W,T,checked,digest,need,read,candidate
checked(Q/'ordinary_match.py','d5e370caeef97be4f497685ec50fc09ca6f60818da451be733a29d659851732e')
def main(n,label):
    need(re.fullmatch('[0-9]{2}',n) and re.fullmatch('ordinary'+n+'[a-z]',label),'target')
    source=read(W/('ordinary-match'+n+'.json'))
    meta=candidate('rev'+n)
    need(meta==source['candidate'] and digest(Q/'ordinary_match.py')==source['proof'],'candidate binding')
    need(len(source['review'])==58 and [r['slot']for r in source['review']if 'other' in r['scope']]==[729],'expected exception')
    base=checked(W/'ordinary52.tsv',source['table'])
    pk,s,z,screen,proof_pin=proof.pair(T,label)
    need(s['pck']==meta['pack'] and list(s['slots'].values())==[729] and len(z)==1,'direct case')
    tag=next(iter(z));sample=z[tag]
    need(tag=='s0729_YY_02' and sample['changed'] and sample['shader']=='res://motion/events/paper.gdshader','wrong frames or shader')
    A=screen(tag+'-a.png',sample['a']);B=screen(tag+'-b.png',sample['b'])
    rows=list(csv.reader(base.read_text('utf-8-sig').splitlines(),delimiter='\t'))
    need(len(rows)==59 and len({r[0]for r in rows})==59,'input rows')
    i=next(i for i,row in enumerate(rows)if row[0]=='729')
    old=rows[i]
    need(old[1]==sample['title'] and old[2]=='YY_02' and old[3]==sample['mode'],'source title')
    rows[i]=old[:4]+[label,A[0],B[0],A[1],B[1],proof_pin,'当前候选直接实拍，原生鉴赏 100%，两帧不同']
    out=io.StringIO(newline='')
    csv.writer(out,delimiter='\t',lineterminator='\n').writerows(rows)
    path=W/('ordinary'+n+'.tsv');data=out.getvalue().encode('utf-8-sig')
    if path.exists():need(path.read_bytes()==data,'index drift')
    else:
        with path.open('xb')as stream:stream.write(data)
    print(path,digest(path),len(rows)-1,'rows',proof_pin,A,B)
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('target');cli.add_argument('label')
    a=cli.parse_args()
    main(a.target,a.label)
