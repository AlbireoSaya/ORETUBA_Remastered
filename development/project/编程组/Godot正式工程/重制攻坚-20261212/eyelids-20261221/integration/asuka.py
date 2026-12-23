from views import *
from copy import deepcopy
def calibrate(x,y,angle,w,top,bottom,skin,weight,meet,left=None,right=None):
    assert len(top)==len(bottom)==17
    line=[]
    for i,(u,b) in enumerate(zip(top,bottom)):
        t=(i-8)/8
        rim=.5*weight*(2-.7*t*t)
        line.append([u,round(min(u+rim,b-1),3),b,round(meet[0]+meet[1]*t-meet[2]*t*t,3)])
    eye=dict(origin=[x,y],angle=angle,lo=-w,hi=w,weight=weight,metric=[2,2],factor=1,style=0,knots=[(i-8)*w/8 for i in range(17)],line=line,skin=skin,shade=[0,-.022,-.034],fringe=[])
    adj=dict(code=1,aperture=[0,w*.91,-26,0],pen=[.108,.022,.018,0,0,0,.82,.85,.85,.81,0,0])
    if left:adj['left']=left
    if right:adj['right']=right
    return eye,adj
eye1,c1=calibrate(145,164,-.61,30,
  [-4,-8,-13,-19,-21,-22,-23,-24,-25,-25,-24,-23,-22,-20,-16,-13,-11],
  [6,14,18,24,30,33,33,32,32,31,31,31,30,25,12,6,1],
  [1,.958,.853],6.2,[12,-6,11],[-5,-30,5,-27,17,-26,33,-22],[-12,26,0,23,10,22,28,20])
eye2,c2=calibrate(191,131,-.61,41,
  [-11,-18,-22,-24,-26,-27,-27,-27,-26,-25,-24,-22,-20,-17,-13,-8,-5],
  [-2,4,18,30,31,30,30,30,30,30,30,29,25,20,17,14,9],
  [1,.902,.824],6.4,[9,3,11],[-20,-35,-5,-40,13,-38,32,-34],[-10,38,3,36,14,34,28,32])
eye3,c3=calibrate(244,114,-.39,34,
  [-17,-20,-23,-26,-27,-27,-27,-27,-26,-25,-23,-21,-19,-17,-13,-7,-3],
  [-11,-5,15,27,28,28,29,29,30,31,31,26,20,18,17,16,13],
  [1,.936,.817],6.7,[9,5,12],[-20,-31,-7,-30,13,-27,28,-26],[-15,26,0,33,14,30,31,27])
def row(label):return next(r for r in data if r['row']['label']==label)
def corrections(d):
    s=(P/'cg/r03/project/motion/events/surface.gd').read_text(encoding='utf8')
    return json.loads(s.split('"'+d['sha256']+'":',1)[1].splitlines()[0].rstrip(','))
d=deepcopy(row('ASU07A')['detail'])
im=row('ASU07')['row']['image']
d.update(finish=corrections(d),size=im['size'],sha256=im['sha256'],origin='measured:ASU07',variant='ASU07')
d['people'][0]['eyes']=[eye1,eye2]
d['finish'].update({'0':c1,'1':c2})
a=deepcopy(row('ASU09')['detail'])
a['finish']={'0':c3,'1':corrections(a)['0']}
a['people'][0]['eyes']=[eye3]
additions={'ordinary:'+d['sha256']:d,row('ASU09')['card']:a}
if __name__=='__main__':
 (W/'asuka.json').write_text(json.dumps(additions,ensure_ascii=False,indent=1),encoding='utf8')
