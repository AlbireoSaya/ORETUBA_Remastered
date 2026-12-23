"""Frozen 16-group regression inputs for gate.accept."""
import copy, json

def suite(path):
 sample=json.loads((path/'sample.json').read_bytes());base=(sample['core'],sample['terminals'],sample['expected'])
 groups=[]
 def add(i,payload,want=False):groups.append((i,payload,want))
 def edit(i,fn,want=False):
  x=copy.deepcopy(base)
  fn(x[0],x[1]);add(i,x,want)
 def mutate(i,container,key,values):
  for v in values:edit(i,lambda c,t:container(c,t).__setitem__(key,v))
  edit(i,lambda c,t:container(c,t).pop(key))
 def positive():
  c,t,_=copy.deepcopy(base);h='a7'*32;c['sha256']=h
  for k,v in list(c['results'].items()):
   label='复测_'+v['case']
   c['results'][label]=c['results'].pop(k)
   if k in t:
    t[label]=t.pop(k);t[label]['pck']=h;t[label]['desktop_name']='d77_private_'+v['case']
   if 'music' in v:v['music'].update(poem_ms=2,native_ms=3)
   if 'frame_deltas' in v:v['frame_deltas']={kk:0 for kk in v['frame_deltas']}
  c['results']=dict(reversed(c['results'].items()))
  return c,t,h
 add(1,base,True);add(2,positive(),True)
 edit(3,lambda c,t:c['results'].update({'extra':{'case':'extra','stage':False}}),True)
 edit(3,lambda c,t:c.pop('i9'),True)
 edit(3,lambda c,t:t.update({'unused':{'returncode':1}}),True)
 for v in (None,False,[],{},0,'ok'):
  add(4,(v,base[1],base[2]));add(4,(base[0],v,base[2]));add(4,(base[0],base[1],v))
 mutate(4,lambda c,t:c,'results',[{},[],None])
 for bad in ('0'*63,'g'*64,'A'*64,'',None,False,'x'*65):
  c,t,_=copy.deepcopy(base);c['sha256']=bad
  for row in t.values():row['pck']=bad
  add(5,(c,t,bad))
 mutate(5,lambda c,t:c,'sha256',['b'*64])
 for case in ('personal-early','loglong','titlelong'):
  lab='h-'+case; get=lambda c,t:c['results'][lab];term=lambda c,t:t[lab]
  mutate(6,term,'pck',['b'*64,None]);mutate(6,term,'case',['other'])
  edit(7,lambda c,t:t.pop(lab));edit(7,lambda c,t:c['results'].pop(lab))
  edit(7,lambda c,t:(c['results'].update({'copy':get(c,t)}),t.update({'copy':term(c,t)})))
  for k,values in {'desktop_name':['default','d77_private_',None],'desktop_owned':[False,1],'desktop_mode':['current']}.items():mutate(8,term,k,values)
  for k,values in {'returncode':[1,False,0.0],'cleanup_ok':[False,1],'timed_out':[True,0],'desktop_closed':[False],'desktop_handle_opened':[False],'desktop_handle_closed':[False],'terminal_status':['running']}.items():mutate(9,term,k,values)
  for k,values in {'errors':[['e'],False],'launch_error':['failed'],'observer_errors':[['e'],{}]}.items():mutate(10,term,k,values)
  if case!='titlelong':
   mus=lambda c,t:get(c,t)['music']
   mutate(11,mus,'bad_starts',[1,False,-1,'0'])
   mutate(11,mus,'poem_ms',[0,-1,True,1.0,999999])
   mutate(11,mus,'native_ms',[1,False,None,99999.0])
   edit(11,lambda c,t:mus(c,t).update(native_ms=mus(c,t)['poem_ms']))
   mutate(12,mus,'early',[case!='personal-early',int(case=='personal-early')])
  for name,seq in get(*base[:2])['stage'].items():
   stage=lambda c,t:get(c,t)['stage']
   if len(seq)==3:
    mutate(13,stage,name,[[seq[0],False,seq[2]],[seq[0],True,not seq[2]],[seq[0],1,seq[2]]])
    mutate(14,stage,name,[[seq[0]+1,True,seq[2]],[float(seq[0]),True,seq[2]],None,seq+[False]])
   else:mutate(16,stage,name,[['wrong',True],[seq[0],False]])
  for key in get(*base[:2])['frame_deltas']:
   mutate(15,lambda c,t:get(c,t)['frame_deltas'],key,[1e-9,-0.1,False,'0',None,float('nan'),float('inf')])
  if case=='titlelong':
   mutate(16,lambda c,t:get(c,t)['actions'],'s01_04a',[[],[11212.0],[11211],['11212'],None])
   edit(16,lambda c,t:get(c,t)['actions'].update(s01_04a=[123,11212]),True)
 return groups
