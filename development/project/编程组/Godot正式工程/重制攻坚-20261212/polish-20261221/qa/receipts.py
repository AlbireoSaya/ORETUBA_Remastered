"""Re-read issued private-session receipts only. Never launches a game or reads player data."""
from pathlib import Path
import hashlib,json,re,sys
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
T=ROOT/'临时/Wingless-Polish-20261221'
def read(path):
    if not path.is_relative_to(T) or path.resolve(strict=True)!=path or not path.is_file():raise ValueError('path')
    return path.read_bytes()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def decode(path):return json.loads(read(path))
def check(ok):
    if not ok:raise ValueError('receipt mismatch')
def run(name):
    check(bool(re.fullmatch('[a-z]+[0-9]{2}',name)))
    root=T/'qa'/name
    raw=read(root/'complete.json')
    ticket=read(root/'run.json')
    scope=json.loads(ticket)
    rec=json.loads(raw)
    check(sha(ticket)==rec['run'] and scope['label']==name and rec['exit']==0)
    job=root/scope['case']
    for f,v in rec['receipt'].items():check(sha(read(job/f))==v)
    details=decode(job/'result.json')
    check(details['pin']==scope['pack'] and details['ok'] and not details['errors'] and all(details['checks'].values()) and details['profile']=='cleared' and details['all_ages']==True)
    result={'complete':sha(raw),'result':rec['receipt']['result.json'],'pck':scope['pack'],'runner':scope['runner'],'probe':scope['probe'],'case':scope['case']}
    if 'samples' in details:
        groups=details['index']
        check(groups['count']==groups['display'])
        result.update(entries=groups['count'],groups=groups['groups'])
        if 'witness' in scope:
            registered=(HERE/(name+'.json')).read_bytes()
            check(sha(registered)==scope['witness'])
            expected=json.loads(registered)
            check(expected['pck']==result['pck'] and expected['cg_count']==groups['count'])
            check(set(expected['cards'])==set(groups['targets'])=={v['id'] for v in details['samples'].values()})
        eyes=0
        flags=[]
        for label,x in details['samples'].items():
            check(x['open']==x['return'] and x['half']!=x['open'] and x['open']!=x['closed'])
            if 'eyes' in x:
                check(expected['cards'][x['id']]==[label,x['source']])
                check(len(x['eyes'])==len(expected['eyes'][x['id']]))
                for idx,test in enumerate(x['eyes']):
                    eyes+=1
                    if test['sha'][0]==test['sha'][-1]:flags.append([label,idx+1])
                    check(f'{label}-eye{idx+1:02d}.png' in rec['receipt'])
            if 'mode_off' in x:
                check(x['mode_off']=='original' and x['mode_again']=='playing' and x['unbound'])
        result.update(cards=len(details['samples']),eyes=eyes,unchanged_eye_strips=flags)
        if 'controls' in details:result['navigation']=details['controls']
    if 'motion' in details:
        result['story']=[]
        for x in details['motion']:
            phases=[value for _,value in x['channels']]
            check(x['count_live']==1 and x['enabled'] and x['registered'] and x['marked'] and x['size']=='(1600.0, 1200.0)' and max(phases)>.85 and phases[-1]==0.)
            result['story'].append([x['use_id'],x['where'][2],x['shader'],len(phases),max(phases)])
    if details.get('visits'):
        result['performance']={k:row.get('hit') for k,row in details['visits'].items()}
        check(all(result['performance'].values()) and details['visits']['ot']['loaded'])
    return result
if __name__=='__main__':
    check(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)>1)
    for arg in sys.argv[1:]: print(arg,json.dumps(run(arg),sort_keys=True,separators=(',',':')))
