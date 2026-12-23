"""Inverse playback of the same eyelid clock with a dense closing and reopening interval."""
import json,re
CLOSE=[0,8,17,25,30,35,40,45,50,55,60,65,70,75,85,100]
LEVELS=CLOSE+CLOSE[-2::-1]
def inv(value):
    if value in (0,1):return value
    a,b=0.,1.
    for i in range(50):
        x=.5*(a+b)
        if x*x*(3-2*x)<value:a=x
        else:b=x
    return x
def extra(body):
    rows=[];times=[]
    for i,k in enumerate(LEVELS):
        name=('open' if i==0 else 'return' if i==30 else 'closed' if i==15 else 'half' if i==8 else ('p' if i<15 else 'r')+f'{k:02d}')
        rows.append([name,k/100.])
        value=(.126*inv(k/100.) if i<15 else .15 if i==15 else .182+.238*inv(1-k/100.) if i<30 else .46)
        times.append([name,value])
    body=re.sub(r'var slot:int=\[.*?\.find\(where\)','var slot:int='+json.dumps([r[0] for r in rows[:-1]])+'.find(where)',body)
    body=re.sub(r'details\.phases_expected=.*','details.phases_expected='+json.dumps(rows),body)
    body=re.sub(r'for step:Array in .*:','for step:Array in '+json.dumps(times)+':',body)
    for a,b in (('r.size.x*4,r.size.y*3','r.size.x*6,r.size.y*5'),('slot%4','slot%6'),('slot/4.','slot/6.'),('if slot==11:','if slot==29:'),('.sha[9]', '.sha[15]'),('.sha[9 if','.sha[15 if')):
        if a not in body:raise ValueError('unknown phase template '+a)
        body=body.replace(a,b)
    return body
