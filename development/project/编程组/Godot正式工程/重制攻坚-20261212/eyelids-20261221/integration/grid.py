from views import *
import numpy as np,math
def geom(x,y,a,w,name,src):
 r=next(r for r in data if r['row']['label']==src)
 im=Image.open(F/r['row']['image']['file']).convert('RGB')
 if src=='ASU09':im=Image.open(F/'image-library/objects/30/3004020e9dbc672734f6b8ba12ad85c69e743f026471e27b0ace890a50fd52bc.png').convert('RGB')
 f=im.width/800;co=math.cos(a);si=math.sin(a)
 mat=tuple(v*f/2 for v in [co/7,-si/7,x*2-co*60+si*48,si/7,co/7,y*2-si*60-co*48])
 out=im.transform((840,672),Image.Transform.AFFINE,mat,Image.Resampling.BICUBIC)
 d=ImageDraw.Draw(out,'RGBA')
 for j in range(17):
  xx=(60-w+w/8*j)*7;d.line((xx,0,xx,672),(10,218,230,85));d.text((xx,18),str(j))
 for j in range(-40,41,5):
  yy=(48+j)*7;d.line((0,yy,840,yy),(20,230,100,80));d.text((90,yy),str(j),fill='yellow')
 out.save(T/(name+'.png'))
geom(145,164,-.61,30,'f1','ASU07')
geom(191,131,-.61,41,'f2','ASU07')
geom(244,114,-.39,34,'f3','ASU09')
