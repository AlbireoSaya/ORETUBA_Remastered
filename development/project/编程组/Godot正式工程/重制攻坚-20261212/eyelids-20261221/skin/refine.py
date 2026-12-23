"""Precisely bounded foreground and donor traces in original gallery pixels."""
import numpy as np
def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t)
def mix(a,b,t):return a+(b-a)*t[...,None]
def curve(x,points):
 return np.interp(x,*np.array(points).T)
# Material limits follow the local perspective of the hairline and face.
# Values are y,x pairs in gallery pixels. These masks affect the eyelid only.
lefts={
 (662,0):[(133,224),(141,225.5),(146,226.8),(150,228.8),(154,230.5),(160,233.4),(164,235.6),(169,238.8)],
 (663,0):[(173,814),(185,818.6),(196,821.3),(205,824.2),(214,827.)],
 (933,0):[(173,424),(184,420.7),(194,417.1),(206,414.8),(217,413.9),(237,413.)],
 (1018,0):[(188,158),(198,159.7),(204,160.7),(210,163.2),(216,169.2),(224,176.5)],
 (534,1):[(156,216),(170,219.7),(185,220.5),(200,220.7)],
 (618,0):[(186,187),(201,186.8),(207,188.9),(219,194.2),(228,201.5),(236,207.)],
 (672,0):[(178,471.8),(187,470.6),(199,469.6),(211,468.6),(224,467.3)],
 (195,0):[(162,130),(171,133.5),(176,137.5),(181,142)],
 (196,0):[(162,131.5),(170,132.5),(176,136.5),(181,141)],
 (197,0):[(162,131.5),(170,132.5),(176,136.5),(181,141)],
 (537,0):[(159,179),(166,180),(170,180.5),(174,182.5),(181,191.5)],
 (587,0):[(159,120),(168,123.5),(177,126.5),(184,130.5)],
 (861,0):[(238,169),(257,170),(266,171),(274,175),(282,182)],
 (862,0):[(238,169),(257,170),(266,171),(274,175),(282,182)],
 (201,1):[(88,513),(99,512),(109,512),(118,509)],
 (232,0):[(155,456),(170,455),(183,453),(205,450)],
 (464,0):[(165,144),(177,148),(184,148.6),(188,150.1),(191,153.3),(194,156.4)],
 (469,0):[(174,280.8),(179,281.8),(184,283.6),(191,287.7),(197,290.8),(201,293.4)],
 (470,0):[(171,280),(183,284),(189,287.2),(195,290.5),(202,294.)],
 (476,0):[(204,167),(216,171.7),(221,173.4),(226,176),(231,179.8),(240,187.8)],
 (477,0):[(204,167),(216,171.7),(221,173.4),(226,176),(231,179.8),(240,187.8)],
 (476,1):[(120,284),(137,283),(148,281),(165,280)],
 (477,1):[(120,284),(137,283),(148,281),(165,280)],
 (495,0):[(188,115),(197,117),(205,120),(212,126),(220,132)],
 (496,0):[(188,115),(197,117),(205,120),(212,126),(220,132)],
 (497,0):[(188,115),(197,117),(205,120),(212,126),(220,132)],
 (662,2):[(147,584),(155,584),(167,585),(180,584)],
 (674,0):[(156,528),(167,529),(182,530)],
 (735,0):[(110,126),(119,128),(124,132),(130,137)],
 (798,0):[(201,451),(217,451.5),(231,452.4),(245,455)],
 (981,0):[(334,174),(345,177),(355,177),(362,180)],
 (981,2):[(152,451),(165,451),(182,452),(192,456),(203,467)]}
rights={
 (1095,0):[(140,434),(150,440.6),(161,448.4),(172,453.5),(189,462.3)],
 (196,1):[(115,208.1),(120,209.3),(125,210.6),(130,212.1),(136,214.9),(141,217.3)],
 (197,1):[(115,208.7),(120,209.9),(125,211.2),(130,212.7),(136,215.5),(141,217.9)],
 (188,1):[(143,324),(170,329),(192,334)],
 (1015,1):[(173,391),(205,398),(232,404)],
 (615,1):[(261,537),(282,536.5),(297,535),(329,530)],
 (618,1):[(104,407.5),(113,408.2),(119,409.4),(130,411),(135,412.1),(143,412.8),(157,413.3)],
 (652,1):[(183,435),(189,436.8),(201,438.4),(215,437.2),(227,435.7)],
 (653,1):[(189,435),(201,438),(217,438),(231,434)],
 (670,1):[(214,645),(233,639),(245,635),(259,625)],
 (672,1):[(232,637),(244,636),(256,630),(268,619)],
 (1089,1):[(206,590),(225,594),(253,594)],
 (201,0):[(95,259),(106,260),(117,262),(126,264)],
 (201,1):[(90,543),(99,546.7),(106,549),(116,551.4),(125,553.1)],
 (232,1):[(225,625),(253,621),(264,613),(279,599)],
 (469,1):[(113,421),(129,423.7),(143,424.5),(163,422.7)],
 (470,1):[(113,421),(129,423.7),(143,424.5),(163,422.7)],
 (476,1):[(106,357),(119,362),(125,365),(143,372),(159,377)],
 (477,1):[(106,357),(119,362),(125,365),(143,372),(159,377)],
 (495,3):[(94,546),(105,548),(122,550)],
 (496,3):[(94,546),(105,548),(122,550)],
 (497,3):[(94,546),(105,548),(122,550)],
 (798,1):[(225,597),(239,608),(247,614),(258,620),(267,616),(280,609)],
 (981,1):[(269,298),(282,302),(292,304),(313,309)],
 (1085,1):[(203,735),(214,726.7),(218,725),(224,722),(232,718.3),(239,715.7),(242,714.6),(252,708)],
 (1088,1):[(203,735),(214,726.7),(218,725),(224,722),(232,718.3),(239,715.7),(242,714.6),(252,708)]}
def boundary(s,i,x,y,pic,mask,skin):
 key=s,i
 for points,side in ((lefts,1.),(rights,-1.)):
  if key not in points:continue
  edge=curve(y,points[key])
  dist=side*(x-edge)
  clip=smooth(-.52,.56,dist)
  if key==(933,0):
   j=np.clip(np.rint(y-y[0,0]-15.).astype(int),0,y.shape[0]-1)
   k=np.clip(np.rint(x-x[0,0]+4.5).astype(int),0,x.shape[1]-1)
   skin=mix(pic[j,k],skin,clip)
   slip=smooth(188.,193.,y)*(1.-smooth(201.,207.,y))*smooth(-5.5,-2.,dist)*(1.-smooth(.0,.8,dist))
   mask=np.maximum(mask*clip,slip)
   continue
  if key==(1095,0):
   j=np.clip(np.rint(y-y[0,0]-6.).astype(int),0,y.shape[0]-1)
   k=np.clip(np.rint(x-x[0,0]+5.).astype(int),0,x.shape[1]-1)
   skin=mix(pic[j,k],skin,clip)
   short=smooth(147.,153.,y)*(1.-smooth(166.,170.,y))*smooth(-8.,-5.,dist)*(1.-smooth(.0,.75,dist))
   mask=np.maximum(mask*clip,short)
   continue
  if key==(618,1):
   # A wide blue-green lock crosses the canthus. Trace every streak from
   # unpainted rows just above and below the old overhanging brush.
   def stripe(row):
    j=np.clip(round(row-y[0,0]),0,y.shape[0]-1)
    ex=np.clip(np.rint(curve(row,points[key])-dist-x[0,0]).astype(int),0,x.shape[1]-1)
    return pic[j,ex]
   strand=mix(stripe(105.),stripe(144.),smooth(104.,144.,y))
   old=smooth(-14.5,-11.,dist)*(1.-smooth(-.2,.6,dist))*smooth(104.,110.,y)*(1.-smooth(130.,136.,y))
   skin=mix(strand,skin,clip)
   mask=np.maximum(mask*clip,old)
   continue
  if key==(618,0):
   ex=np.clip(np.rint(x-x[0,0]-7.).astype(int),0,x.shape[1]-1)
   ey=np.clip(np.rint(y-y[0,0]-3.).astype(int),0,y.shape[0]-1)
   lock=pic[ey,ex]
   slip=smooth(-8.,-4.,dist)*smooth(204.,211.,y)*(1.-smooth(222.,226.,y))
   skin=mix(lock,skin,clip)
   mask*=np.maximum(clip,slip)
   continue
  if key in [(615,1),(618,1),(653,1),(670,1),(672,1),(1089,1),(1085,1),(1088,1),(469,0),(470,0),(476,0),(477,0),(464,0)]:
   # These corners were inked OVER the side-lock. Restore its visible
   # continuation in the tiny strip between the locking edge and old ink.
   q=np.clip(np.round(edge-side*5.-x[0,0]).astype(int),0,x.shape[1]-1)
   lock=pic[np.arange(pic.shape[0])[:,None],q]
   v=pic.mean(-1)
   area=smooth(-5.,-2.,dist)*smooth(8.,26.,lock.mean(-1)-v)
   area*=1-smooth(115.,145.,lock.mean(-1))
   if s in (469,470):area=np.maximum(area,smooth(-4.5,-1.,dist)*smooth(178,186,y)*(1.-smooth(193,198,y)))
   if s in (476,477):area=np.maximum(area,smooth(-3.6,-1.,dist)*smooth(218,223,y)*(1.-smooth(227,231,y)))
   if key in ((1085,1),(1088,1)):
    # The old outer bristles extend over this oblique lock. Follow its
    # streaks along the original tangent, preserving the bright ridge.
    dx=np.maximum(13.+dist*.12,0.)
    xx=np.clip(np.rint(x-x[0,0]+dx*.84).astype(int),0,x.shape[1]-1)
    yy=np.clip(np.rint(y-y[0,0]+dx*.45).astype(int),0,x.shape[0]-1)
    lock=pic[yy,xx]
    footprint=smooth(211,216,y)*(1.-smooth(236,240,y))*smooth(-15.,-11.,dist)
    area=np.maximum(area,footprint)
   if key in ((615,1),(1089,1),(618,1),(670,1),(672,1),(653,1)):
    ex=np.clip(np.rint((edge-x[0,0]+10.)/(x[0,1]-x[0,0])).astype(int),0,x.shape[1]-1)
    lock=pic[np.arange(pic.shape[0])[:,None],ex]
    if key==(1089,1):
     lock=mix(pic[int(205-y[0,0])][None,:,:],pic[int(242-y[0,0])][None,:,:],smooth(208,241,y))
     area=np.maximum(area,smooth(-14.,-9.,dist)*smooth(208,215,y)*(1.-smooth(234,238,y)))
    area=np.maximum(area,smooth(-11.,-6.,dist)*smooth(4.,17.,lock.mean(-1)-v))
   shade=lock*(.83+.17*smooth(.3,3.,-dist))[...,None]
   if key in ((1089,1),(1085,1),(1088,1)):
    extension=area*(1.-smooth(-.8,.3,dist))
    if s==1089:extension*=smooth(208.,215.,y)*(1.-smooth(234.,238.,y))
    if s in (1085,1088):extension*=smooth(211.,216.,y)*(1.-smooth(236.,240.,y))
    mask=np.maximum(mask,extension)
   if s in (469,470):
    # The highlight at the lock/cheek junction is a thin reflected strip.
    # It is much darker next to the side lock than on the cheek itself.
    shade=mix(shade,skin*.90,smooth(-1.2,1.8,dist)*.34)
    clip=smooth(-.15,1.08,dist)
   skin=mix(shade,skin,clip)
   clip=np.maximum(clip,area)
  mask*=clip
 return skin,mask
def hiyori(x,y,i):
 if i==0:
  upper=curve(x,[(225,284),(237,279),(259,279),(274,275),(293,268),(309,262),(325,265)])
  lower=curve(x,[(225,305),(241,311),(268,304),(287,298),(309,290),(325,290)])
  left,right=226.,325.
 else:
  upper=curve(x,[(394,257),(413,248),(438,249),(455,249),(476,242),(489,241),(502,247)])
  lower=curve(x,[(394,277),(410,277),(437,273),(458,273),(478,268),(502,269)])
  left,right=395.,502.
 span=smooth(left-2.,left+2.,x)*(1.-smooth(right-1.,right+2.,x))
 if i==1:
  span*=1-smooth(-1.85,-.55,x-curve(y,[(233,508),(244,505),(256,500),(265,496),(282,487)]))
 else:
  span*=1-smooth(-2.,0.,x-curve(y,[(261,335),(286,342),(302,355)]))
 pen=smooth(upper-2.,upper+1.,y)*(1.-smooth(lower-1.,lower+1.,y))
 return span*pen
def donor_bound(i,x,y):
 if i:
  boundary=curve(y,[(191,522),(214,513),(226,510),(232,509),(238,507),(244,505),(250,502),(256,500),(262,497.7),(268,494.5),(275,491),(284,485)])
  return 1.-smooth(-.6,.45,x-boundary)
 boundary=curve(y,[(216,200),(245,206),(263,209),(283,213),(298,217),(313,224)])
 return smooth(-.40,.65,x-boundary)

