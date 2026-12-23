"""Run one or more release-regression groups, sequentially, through the private Windows runner."""
import argparse,datetime,sys,subprocess,json,re,os
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
WORK=ROOT/'临时/翼重制后端-20261216/exec'
GROUPS={
    'opening':'personal-early loglong titlelong',
    'jumps':'flowhead bankprev priorlong personal-j1 legacy',
    'slots':'saveload domain navigation integrity personal-align',
    'stage':'single poses personal-pose released independent owners preludes',
    'catalog':'audit runtime menus slots',
}
def invoke(tool,*args):
    subprocess.run([sys.executable,'-B',str(HERE/tool),*args],cwd=ROOT,check=True,creationflags=subprocess.CREATE_NO_WINDOW,
                   env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'})
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('revision')
    cli.add_argument('group',choices=['all','baseline',*GROUPS])
    cli.add_argument('--label',default=datetime.datetime.now().strftime('reg-%Y%m%d-%H%M%S'))
    args=cli.parse_args()
    assert not sys.flags.optimize and os.name=='nt' and re.fullmatch(r'r[0-9]+',args.revision)
    assert re.fullmatch(r'[a-zA-Z0-9-]+',args.label)
    if args.group=='baseline':
        for label,case in [('base01','cleared'),('base03','loglong'),('base04','long')]:
            if not (WORK/label).exists():invoke('run.py','base',case,label)
        from verify import baseline
        print(json.dumps(baseline(),indent=2))
        return
    for group,cases in GROUPS.items():
        if args.group not in ('all',group):continue
        labels=[]
        for case in cases.split():
            label=args.label+'-'+case
            invoke('run.py',args.revision,case,label)
            labels.append(label)
        invoke('verify.py',args.revision,args.label+'-'+group,*labels)
if __name__=='__main__':main()
