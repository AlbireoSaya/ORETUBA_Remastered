"""Source-locked profile for the no-pair cut. No raster is stored or generated."""
import math
import numpy as np

AI='a59cf82ed66cebbfd5e564c8fdc084d269fee9c99b455959cbda38dfc53ab8e4'
ID='picture:800x600:4a88303d9edd40396e497d7a57f116b2924d5125a5884805f94bf8a4c9408c34'
PROFILES={
 AI: [
   # In a local frame aligned with the corners. Center height, slant,
   # quadratic sag, sign of outer canthus. Hair dx/dy is also local.
   ([21.7,1.2,11.3,-1.], [.08,.15,12.5,.98],
    [-3,-8.8,-12.3,-14.9,-16.9,-18.4,-19.1,-19.7,-19.9,-19.5,-18.5,-17.4,-16.7,-15,-12.4,-9.6,-3.],
    [3,11,18,23,31,33,35,35,36,36,36,37,37,37,33,17,3]),
   ([12.8,.2,10.6,1.], [-.04,-.33,18.5,.995],
    [-4.9,-15.5,-19.5,-22.9,-24.9,-25.5,-26.6,-27.5,-27.5,-27.2,-26.3,-24.7,-22,-19.6,-16.3,-10.7,-4.3],
    [3,13,25,26,26,26,26,26,26,27,27,27,24,20,16,11,4]),
  ]
}

def sample(im,p):
 x,y=np.round(p).astype(int)
 a=im[y-1:y+2,x-1:x+2,:3]
 assert a.shape==(3,3,3)
 return np.median(a,axis=(0,1))

def calibrated(rec,card,img):
 if card['sha256'] not in PROFILES:return card
 assert rec['id']==ID and card['group']=='AI_04' and card['size']==[800,600]
 assert img.shape==(600,800,3) and img.dtype==np.uint8
 eyes=[eye for person in card['people'] for eye in person['eyes']]
 assert len(eyes)==len(PROFILES[AI])==2
 for i,(eye,(arc,flow,top,floor)) in enumerate(zip(eyes,PROFILES[AI])):
  angle=eye['angle'];u=np.array([np.cos(angle),np.sin(angle)]);v=np.array([-u[1],u[0]])
  x=np.array(eye['knots']);assert len(x)==17 and np.allclose(np.diff(x),x[1]-x[0],atol=.001)
  # Read the original cheeks at three positions *outside* the lower lash.
  tones=[]
  for j in (3,8,13):
   color=sample(img,np.array(eye['origin'])+u*x[j]+v*(floor[j]+4.0))
   assert 245<=color[0] and 188<=color[1] and color[2]<color[1]
   tones+=np.round(color/255.,6).tolist()+[0.]
  q=card['finish'][str(i)]
  q.update(brush=arc+flow,pen=tones)
  assert len(q['brush'])==8 and len(q['pen'])==12
  for j,row in enumerate(eye['line']):
   assert top[j]<floor[j]
   row[0]=float(top[j]);row[2]=float(floor[j]);row[1]=min(row[2],max(row[0],row[1]))
   s=(j-8)/8;row[3]=round(arc[0]+arc[1]*s-arc[2]*s*s,5)
 return card


# Bound by both the exact ordinary gallery presentation and object identity.
ADMITTED = {
 "picture:800x600:a806adcc16961cb479108df2b486335e03355af977f1df99e4444dc297ed5416": [
  "KOB67",
  "95e98085915a9aef8005a03b1b43f1f53538888f03361c22cf6326e154dff553"
 ],
 "picture:800x600:c200bce93ebd89497a83e25f989838c777fc7e4fe4d3e231e3fa9c00007fc39a": [
  "KOB67A",
  "3dda88ded91b6ac39f7f1353142b4f5ada82604cc2bbc426ee8937489c6f877d"
 ],
 "picture:800x600:9310216c01997544efd353ce4f317b6496019867301b7832df7cf9601eaa0c31": [
  "KOB16",
  "4961b73f495a38435d56d9fad615dcce3d94aa5dc298de153460e05a203328d8"
 ],
 "picture:800x600:707a24ece82d115a637fee02e443bed8c13e884af13f1178c8b167c0e1601736": [
  "MIS55",
  "32a72818fc0811ca0c26afeb052f72e16d4e40830b94755783ccd7a32ae1a67f"
 ],
 "picture:1280x720:e0ccabeb0f443f3b050ec46c2c4791b370e50ed19250ab9422050c089f0a67d5": [
  "ORE15A",
  "909c5f8733df0ff28f9bf59718fa535673f75d6f21a49b9747ba84dcc7cb1945"
 ],
 "picture:1280x720:96dc38e0b840bd753fcd2ad2afd007ac9ffaf815aad32d42ff759ff139fd7433": [
  "ORE15B",
  "fbaf7e7f4ac3440aa117710111935a052e0e39e79b9eb15069053585f5c9a098"
 ],
 "picture:1280x720:b8bf3067a3fe276c2e8d44d96649d1d353f8bc995405e01a40af256e664345e0": [
  "ORE16A",
  "ced8184388e4d8e032ef93ed60b59c4a4b285052fb19bd9196ebb4fde7dd716b"
 ],
 "picture:800x600:3e2dd7c5eab5b6e326e7cbdc0c1b6b88af700952638bdc887e7c1e24adb59eb8": [
  "MIS52",
  "d33dd7463cf0083bdc9c8783a720863693ef3880ec617555f662443529f124a1"
 ],
 "picture:1280x720:3813f71bcd916c700f6c057c286c42e1b75cc69a4e9e5e93c985b0dd47895759": [
  "ORE07A",
  "1d8abbc8793e6b67e80f4498f3e13dd16729920f592bf0b06e19dd064926e72d"
 ],
 "picture:800x600:1e15e75b23ac174d73346ad89b41a3baaf5d7df5cda8c47df2181275f2bb518f": [
  "MIY01",
  "dd904b1dffd21bb59c95a79e971c80333a718becc18951734883a9831216d8e8"
 ],
 "picture:800x600:2dcb378f8b85ee88e8def2671de5cb66c4bc093254be70e843b08dec59a2862a": [
  "MIY54",
  "2694f26571c8be2ea6e1bdd5f4e557c2358e8aa9afbfb283e1120c1c6fc445ab"
 ],
 "picture:800x600:296a2c8a7883df07914df622eb791d52013272413bd1fcd5c775366a05078e30": [
  "NAR16",
  "80dc74a08dca3cde11a4dd4508fc181d4dc1463a4aaa468d37a1a7a01f279fa8"
 ],
 "picture:800x600:3851ff279b329c49273a42dada76d9a157f79b2d0086bae878c31fdd8f419715": [
  "NAR26",
  "91ef9674b69d02e5bf39e357ab199aff890733e261c4210e9dc476b15cb3fb37"
 ],
 "picture:800x600:47c4775c2610efa1fab5cb097430fa03ea5e90c2971fd0139fe6345693410d6a": [
  "NAR26A",
  "08fd52ce742442aae66e35857f90420fd352aafd5f316b7737ab21258739b21b"
 ],
 "picture:800x1200:036610a872d975cedd725986c204715aab346cb87f8a79127c416b6a531fcbb0": [
  "NAR69",
  "50e42afed3b85ca91cec48f7f1648c417fc62ece7767fc4ebfa0b69e4323e0cc"
 ],
 "picture:800x600:eecb6dd66efcb23c6f03e93d3495ebf6111c170ebbe5ac794a51f1811489d8fa": [
  "XX_61",
  "8e3afc5e9be7f340eee1ecacf9d1f945d5ce6270a49e309b8f1406c1f10a7a91"
 ],
 "picture:800x600:6e77570e7612b6f11642c94784d66c7cd9ea1a20498e431d1066aec3f68ca576": [
  "XX_66",
  "b6ea1afdac58eb75d078544c270cf8f5ba5f63089aedd100b8600b712a78c49e"
 ],
 "picture:800x600:0424536d8c1d9c97e47724454e8fa55e8bb25a7341ef4533a69c1ef683f470db": [
  "MIS61",
  "beec3e5d8a43f8d4de240f9ca205eb88f4b1e94d81b5ed2d35b570c2f7d76d0f"
 ],
 "picture:800x600:d63a505d4bb06435305290512ad4c4e9b01e41626fe8acee5072b142aa099730": [
  "MIS61B",
  "0bb6a10dc5ab4afd87378f4204341e263d3e5999229fc249431381b534ddc307"
 ],
 "picture:800x600:f4f8fb99d1da84e0fa7132d5d0ab1de660fa033cc28d9cce6ecfbcf2c5408587": [
  "NAR04",
  "2cb28e17a83b921d64e154dbff8fe93523b922b2073251e9a7c80470139904ee"
 ],
 "picture:800x600:4a88303d9edd40396e497d7a57f116b2924d5125a5884805f94bf8a4c9408c34": [
  "AI_04",
  "a59cf82ed66cebbfd5e564c8fdc084d269fee9c99b455959cbda38dfc53ab8e4"
 ],
 "picture:800x600:31e8effcd80779ab66a318707819503ade7c74336e24a4984d110dc42b6b5664": [
  "AI_34",
  "93217c4e84ef350bc2f09b5f5fea92c74f88b2ae0ab041ef2629b2ffc7803d9f"
 ],
 "picture:800x600:77393c75f966e20413b917ecd36ee27b5e409dbded483191a00b520930f8f7dd": [
  "ASU01",
  "05aac926e6ec3331ef434156a61e34af7ac240ead4098bc6b99e8c13bd00a421"
 ],
 "picture:800x600:0e4f7251e22f907a3ef05d5b57b4a25a83f19646141528b793b0114eed704543": [
  "ASU06",
  "5127c4ffb6e8f6da203dcf56e42054977effd061a714d785091707a70e105199"
 ],
 "picture:800x600:7a6b639bfbfc6012db35585e8b772c279b6ef60384cb3ef9872c5f95bb4bb38a": [
  "ASU08A",
  "ebb9d0a0ac7a165a9e46f251c6d5abaa7f543209e76db837e58f00afe2a67dfe"
 ],
 "picture:800x600:a49d41f84e926dcf8b96ffed76d674800926dc58d9b51c3a4b9de8f5e7b4089d": [
  "ASU53",
  "743904dd828f6135dfa77e8a9b16abc18132c2649429f400f975c5694b74a9b3"
 ],
 "picture:800x600:3b6624b7979860e1e8e6e33893b1a78bae60d5cda71e3ae1231f271e941aadf9": [
  "ASU64",
  "c8d4236e662859ee39efaa15d4420e869d72040ecb70ebb14d5cb9ff5a365761"
 ],
 "picture:800x600:1e6d03e8e9380f84c83a2f0a31bcfff3e800b288d2dbe7bdfae7c27980b0363b": [
  "ASU64A",
  "fef2b564c111fb20924d7dcee139b9e185e05b490e0ce14464205281fac6824a"
 ],
 "picture:800x600:e0090ccdcc85cf1cf55e8876299d6253ef900cdcf72555d946fa5987d709e9f6": [
  "ASU64B",
  "0275c1450b9a0b2f5a5b83d57ba83f600f55ddbad6f5445e342f25b19c4af627"
 ],
 "picture:800x600:cc85fea2c21525981c7f0aaba31e108bd78617e2c0800fd779ce570c8ba91f21": [
  "HIY03",
  "be191c71664dbfa194ea2da85939c07926b52b1bf21c386256060c327a9f9bea"
 ],
 "picture:800x600:9f438160e85af0084c92d3c5ea0f96cc037edf3da419e46086d43c8731eb61f8": [
  "HIY06",
  "5f76135652d06021b954056f418b6ed7872fe94759299231421f4b2cee08413d"
 ],
 "picture:800x600:669ec0ff4b52082fbf8b2b3dbbde1d46e8d562777c906f60e07c23f51eac492b": [
  "HIY06A",
  "086d75e91a4d1ecf45df1cf339e17a296dd2eb4447e7d47ee251c6708d07d1fe"
 ]
}
def clean(a):return np.round(a,5).tolist()
def smooth_samples(eye,im,theta,wing):
 x=np.array(eye['knots']);center=np.array(eye['origin'])*np.array(eye['metric'])
 angle=eye['angle'];u=np.array([np.cos(angle),np.sin(angle)]);v=np.array([-u[1],u[0]])
 a=np.array(eye['line']);top=a[:,0];bottom=a[:,2];lash=eye['weight'];w=x[-1]-x[0]
 assert np.allclose(np.diff(x),x[1]-x[0],atol=.001)
 # Fit the resting curve to each eye's local height and the common face angle,
 # never to the individual segments joining manually sampled lash corners.
 height=np.percentile(bottom-top,90)
 mid=np.median(bottom[6:11])-.245*height
 sag=min(.140*w,.220*height)
 slope=np.clip(.34*w*math.tan(theta-angle),-.09*w,.09*w)
 arc=clean([mid,slope,sag,wing])
 skin=np.array(eye['skin'])*255.
 def look(j,d):
  k=np.rint(center+x[j]*u+(bottom[j]+d)*v-.5).astype(int)
  return im[np.clip(k[1],0,im.shape[0]-1),np.clip(k[0],0,im.shape[1]-1)].astype(float)
 tones=[]
 for segment in (3,8,13):
  values=[skin]
  for j in range(segment-2,segment+3):
   for offset in (lash*.68+1.5,lash+2,lash*1.45+1.5):
    c=look(j,offset)
    if c[0]>=233 and 7<=c[1]-c[2]<=50 and abs(c[1]-skin[1])<40:values.append(c)
  tones+=clean(np.median(values,axis=0)/255.)+[0.]
 # Keep coverage to the registered lower rim plus the dark ink immediately
 # attached to it. Detached marks on cheek, hair and clothing stay outside.
 for j,line in enumerate(eye['line']):
  extra=0.
  if 1<=j<=15:
   for d in np.arange(0,lash*.64+.4,.5):
    c=look(j,d)
    if c[0]<139 and c[1]<108:extra=d
    elif d>extra+1.:break
  line[2]=round(float(bottom[j]+extra),4)
  s=(j-8)/8
  line[3]=round(float(mid+slope*s-sag*s*s),5)
 # Near the upper rim, retain a graded trace of the original local colour.
 drift=np.clip(math.tan(angle-theta)*.67,-.55,.55)
 return dict(brush=arc+clean([drift,drift,min(.20*height,1.65*lash),.99]),pen=tones)

def eyelash(eye,img,q):
 theta=eye['angle'];u=np.array([np.cos(theta),np.sin(theta)]);v=np.array([-u[1],u[0]])
 o=np.array(eye['origin'])*np.array(eye['metric'])
 inks=[]
 for j in range(2,15):
  line=eye['line'][j];x=eye['knots'][j]
  for y in np.linspace(line[0],line[1],6):
   a,b=np.rint(o+u*x+v*y-.5).astype(int)
   inks.append(img[np.clip(b,0,img.shape[0]-1),np.clip(a,0,img.shape[1]-1)])
 values=np.array(inks,dtype=float)
 picked=values[np.argsort(values.mean(axis=-1))[:16]]
 ink=np.clip(np.median(picked,axis=0)/255.,.008,.24)
 q['pen'][3::4]=clean(ink*.75+np.array([.017,.009,.009]))

def profile(rec,card,img):
 label,sha=ADMITTED[rec['id']]
 assert (card['group'],card['sha256'])==(label,sha)
 assert img.shape==(card['size'][1],card['size'][0],3) and img.dtype==np.uint8
 if sha==AI:
  calibrated(rec,card,img)
  for n,e in enumerate(card['people'][0]['eyes']):eyelash(e,img,card['finish'][str(n)])
  return card
 i=0
 for p in card['people']:
  eyes=p['eyes']
  if not eyes:continue
  assert len(eyes)<=2
  if len(eyes)==2:
   lr=np.diff([np.array(e['origin'])*e['metric'] for e in eyes],axis=0)[0]
   theta=math.atan2(lr[1],lr[0])
  else:theta=eyes[0]['angle']
  for k,e in enumerate(eyes):
   wing=(-1 if k==0 else 1) if len(eyes)>1 else (-1 if label in ('ASU06','MIS61','MIS61B') else 1)
   q=card['finish'][str(i)]
   q.update(smooth_samples(e,img,theta,wing))
   eyelash(e,img,q)
   i+=1
 assert 0<i<=8 and i==len(card['finish'])
 return card

# Guides on the *original plate*, in native pixels. Retain the hair side of
# each tangent. The screen-space inspection was only needed at calibration.
GUARDS = {
 'XX_03#1':[[549.542,375,542.878,429.444]],
 'XX_64#3':[[670.606,203.889,681.713,250.556]],
 'AI_37#0':[[706.148,365,708.369,430.556]],
 'AI_37#1':[[857.2,381.667,860.532,432.778]],
 'ASU11#1':[[1362.949,378.416,1349.954,412.416]],
 'NAR26#3':[[735.702,301.389,730.704,335.833]],
 'NAR26A#3':[[735.702,301.389,730.704,335.833]],
 'YY_08#0':[[250.77,218.333,275.205,278.333]],
 'YY_11#0':[[803.561,284.5,825.553,345.5],[899.524,288.5,907.52,325.5]],
 'AI_04#0':[[412.773,202.778,412.217,224.444]],
 'AI_04#1':[[617.693,226.667,599.367,262.222]],
 'AI_34#0':[[381.674,92.222,372.788,126.111]],
 'AI_34#1':[[507.18,141.667,488.299,162.222]],
 'AI_34#3':[[632.687,317.778,634.353,341.667],[634.353,336.667,618.248,352.778],[619.914,352.222,587.704,372.778]],
 'ASU01#0':[[181.752,235.556,203.965,253.889]],
 'ASU01#1':[[330.583,145.556,338.357,197.222]],
 'ASU01#2':[[731.537,57.778,741.533,108.333]],
 'ASU06#0':[[193.969,256.111,192.859,290]],
 'ASU08A#0':[[597.145,142.222,609.918,125]],
 'ASU08A#1':[[661.009,171.667,663.23,189.444],[663.23,189.444,651.568,203.889]],
 'ASU53#1':[[685.999,152.778,689.331,171.111]],
 'ASU64#0':[[131.771,362.778,145.655,377.222]],
 'ASU64#1':[[238.396,284.444,246.727,305.556]],
 'ASU64#2':[[358.905,152.222,372.233,163.889]],
 'ASU64#3':[[472.194,75.556,477.192,93.889]],
 'ASU64A#0':[[136.214,365.556,146.766,377.222]],
 'ASU64A#1':[[237.841,288.889,245.616,310.556],[225.346,283.833,234.787,286.833]],
 'ASU64B#0':[[136.214,365.556,146.766,377.222]],
 'ASU64B#1':[[241.173,286.111,248.393,308.889],[227.012,283.278,237.008,284.889],[240.896,283.611,248.115,300.278]],
 'HIY06#1':[[281.991,191.389,291.987,178.611]],
 'ASU64B#3':[[472.194,75,478.858,97.222]],
 'KOB67#0':[[158.983,273.333,175.643,284.444]],
 'KOB67#1':[[277.27,152.222,293.375,183.889]],
 'KOB67A#0':[[162.87,272.222,180.086,281.111]],
 'KOB67A#1':[[277.27,155.556,291.154,182.778]],
 'MIS55#1':[[499.406,142.778,511.623,180]],
 'MIY01#0':[[362.792,115.556,375.565,134.444],[375.565,134.444,390.559,177.778]],
 'MIY54#0':[[532.726,128.333,532.171,163.333]],
 'NAR16#1':[[273.383,155.556,281.158,180]],
 'NAR26#1':[[523.84,147.778,526.617,167.222],[526.895,155.278,516.899,176.389]],
 'NAR26A#1':[[524.951,146.667,526.617,166.111]],
 'XX_61#0':[[111.224,176.667,110.669,205.556],[156.206,167.778,163.426,193.889]],
 'XX_61#1':[[221.736,189.444,230.066,210],[228.4,211.667,211.74,241.667]],
 'XX_61#3':[[443.872,238.889,444.982,267.778]],
 'XX_66#1':[[414.439,230,402.777,256.667]],
 'ORE15A#0':[[257.039,194.667,261.481,218.667]],
 'ORE15A#1':[[447.186,80,455.183,120]],
 'ORE15B#0':[[257.039,194.667,261.481,218.667]],
 'ORE15B#1':[[447.186,80,455.183,120]],
 'ORE16A#0':[[257.039,194.667,261.481,218.667]],
 'ORE16A#1':[[447.186,80,455.183,120]],
}

def cover(card):
 k=0
 for p in card['people']:
  for e in p['eyes']:
   guides=GUARDS.get(card['group']+'#'+str(k),[])
   k0=k;k+=1
   if not guides:continue
   q=card['finish'][str(k0)]
   paths=q['roots']=[]
   theta=e['angle'];axis=np.array([np.cos(theta),np.sin(theta)])
   normal=np.array([-axis[1],axis[0]])
   o=np.array(e['origin'])*np.array(e['metric'])
   for a,b,c,d in guides:
    n=np.array([b-d,c-a],float);n/=np.linalg.norm(n)
    offset=np.dot(n,np.array([a,b])-o)
    if offset>0:n=-n;offset=-offset
    assert offset<-1.
    paths.append(clean([np.dot(n,axis),np.dot(n,normal),offset,np.clip(.37*e['weight'],1.15,3.5)]))
   assert len(paths)<=5
 return card

def hair(e,q,img):
 # Follow only dark strands already visible *above* the upper lash. A single
 # horizontal lash, brow or fold must never become a second stationary lid.
 u0=e['lo'];u1=e['hi'];width=u1-u0;w=e['weight']
 angle=e['angle'];basis=np.array([[math.cos(angle),math.sin(angle)],[-math.sin(angle),math.cos(angle)]])
 center=np.asarray(e['origin'])*e['metric']
 def sample(x,y):
  p=(np.stack((x,y),axis=-1)@basis+center-.5)
  i=np.clip(np.floor(p[...,0]).astype(int),0,img.shape[1]-2)
  j=np.clip(np.floor(p[...,1]).astype(int),0,img.shape[0]-2)
  ax=(p[...,0]-i)[...,None];ay=(p[...,1]-j)[...,None]
  return ((img[j,i]*(1-ax)+img[j,i+1]*ax)*(1-ay)+(img[j+1,i]*(1-ax)+img[j+1,i+1]*ax)*ay)
 xs=np.linspace(u0,u1,max(49,round(width*2.25)))
 step=xs[1]-xs[0]
 top=np.interp(xs,e['knots'],np.array(e['line'])[:,0])
 # Restrict the guide to the true hair side. The rows above the root must
 # carry the same value band over a sufficient length of the projected strand.
 y=top-max(1.9,w*.47)
 raw=sample(xs,y)
 skin=np.array(e['skin'])*255.
 def darkness(c):
  gap=(skin[0]-c[...,0])*.57+(skin[1]-c[...,1])*.43
  return (np.clip((gap-34.)/83.,0.,1.)+np.clip((skin[0]-c[...,0]-65.)/135.,0.,1.))*.5
 signal=darkness(raw)
 middle=.5*(xs[0]+xs[-1]);valid=abs(xs-middle)<width*.436
 prior=np.mean(q['brush'][4:6])
 dist=max(3.75,1.47*w)
 slopes=np.linspace(-.90,.90,37)
 levels=np.array([.26,.46,.70,.90,1.07])[:,None,None]*dist
 samples=sample(xs[None,None,:]-levels*slopes[None,:,None],y[None,None,:]-levels+0.*slopes[None,:,None])
 confidence=darkness(samples).mean(axis=0)
 # Match the silhouette using the contrast from both sides, not area alone.
 score=-abs(signal[None,:]-confidence)+.38*signal[None,:]*confidence
 scores=(score*valid).sum(axis=1)/max(1,valid.sum())-.075*(slopes-prior)**2
 index=np.argmax(scores)
 slope=slopes[index];f=confidence[index]
 yes=(signal>.15)&(f>.18)&valid
 ends=np.where(np.diff(np.r_[0,yes,0].astype(int)))[0]
 runs=[]
 h=np.ptp(np.array(e['line'])[:,0]);depth=np.max(np.array(e['line'])[:,2]-np.array(e['line'])[:,0])
 for l,r in zip(ends[::2],ends[1::2]):
  length=(r-l)*step
  if length<max(.85,.11*w) or length>width*.42: continue
  a=(xs[l]+xs[r-1])*.5
  c=float(signal[l:r].mean()*f[l:r].mean())
  # A thick lock tapers over more pixels than a fine strand.
  extent=min(depth*.36, max(w*1.1,length*.73+w*.78))
  if c<.105 or extent<1.2:continue
  runs.append([a,.5*length,slope,extent])
 runs.sort(key=lambda z:-z[1])
 return runs[:6]

STOCK = {
 "NAR07": [
  "1524021d8ef3237c4974e0088c4101a7891e22993b4b1acd0c6cdd08f3ca6b8e",
  "60865097e5532ad814080bc2f36304cac19e43bc71df6178506176707807ce4e"
 ],
 "ASU05": [
  "1ca29d27e6b5b91cc4db53799d39d5d1afe22c284b00961e853740c72088c72c",
  "c72452a2712458e77cc380ebed3cfd158b12875ac5f67ec6749167169b9f195b"
 ],
 "XX_02": [
  "1e2165182c870b6c75402009e4c3405eddea530f9db83e1e940f45784d667324",
  "0e466539d5e004f3c66b7620eb8b99a84288f411499cd155f8b1e560c6661742"
 ],
 "HIY61": [
  "2a552e845ad7c7f6e9bd00a6961bfb615276d7330faacbc43fbc8b756ec17b93",
  "edeecf97b2a43a06871b90e77acd7abc975effb26e331ca718e169f218e5c27f"
 ],
 "XX_05": [
  "3b28eb9416dc796c5a3042a7e21770099fa217ac4ad035c987ba2b188a065dc7",
  "d34a918d939c78fee2d7b1fc5c5425b494c2993588e134141266dcef5959fa3c"
 ],
 "ASU11": [
  "42e85506548f572295bdb7f92b68cfba774f6d28cad2625b6660a71b02000e23",
  "b83f6f39b8c2ebe01c4a72d45ac3ec4966c36babf9cbb163987f8a6a7a7d8456"
 ],
 "AI_37": [
  "6cfdc9e582215b0f0c32077598a32fa4f6420960438b84ff2028cd498ee8cfe2",
  "b1d4400cd57d796431eb9b8f79e767b38c9b218203cd36beac77998eef958f9e"
 ],
 "YY_08": [
  "7e5b08f02b0bef3aad46332e64df6156a50bc078f35e222ede1afef9c5a5cf6d",
  "4a6218c7b667c081ba9cd4c98bf7bc4f1da8e2a699a3777740f89d2977d009a3"
 ],
 "NAR62": [
  "86bb398308c6d074a4044c79186d4c0b86c3e431567342b7984e4cd8c4383c31",
  "c946919979457131802cd7c98d7856d76268f0d95ec8b7262f468618f886dc32"
 ],
 "XX_64": [
  "98170d2f9580a9226dc387afd392226b5418b4dcbca9ef2c3b1bb22bcf68aac0",
  "904e7c42069f9dc717ce2f544721ca4a1029a50da1b32f363c57ed7a81e12e6c"
 ],
 "AI_39": [
  "a3f3aa17e7348119acfd09bfa874bf126a05c5e792f97c00d035ab9e487099c4",
  "cb8a5d513b44b0e9d2a46aa8f4102a4616158f8714eaf2dd0544a199c442e0ba"
 ],
 "XX_03": [
  "b27282f59d3a7edb4ee34e2e08b4661381584f02d0b0335aa77a3772b2347bb6",
  "5b19c44ba7099c7289e51e09d4811936a44ded5cc4a4ad13b0e85d9df54eca33"
 ],
 "YY_11": [
  "be4fd68be782189aa00a7451b738d846f150a196329b0206b6cda0db59b72726",
  "d9a83293ed15be44a0261af746a48e1b021d4137805f24cbb9716dcf56f9c7cc"
 ],
 "XX_71": [
  "d0287eb4665fde67188027747b6ef0d7e6e92318bea402e10594917f6a6be601",
  "b26852fb0f08c089338fb79266ff9e24756850bb22acaa40971d1958772247ab"
 ],
 "MAS72": [
  "fb2ede6709e11d2d51942d8cf871c05d1ec86f4ac5c8cd0a083e569e4f8839bc",
  "d784a2c559bba2ade428a7441b88d321a82e43ef3a1fe4c1815690b5b3cae465"
 ]
}

# Upper edges traced from the original, fully open phase, in native local
# coordinates. Retain the existing lower edge, fixed pupil and final pose.
OUTER = {"ASU64A#0":[-0.04,-10.64,-15.58,-18.92,-21.28,-22.97,-24.63,-25.69,-26.76,-27.24,-27.7,-27.79,-27.76,-26.92,-25.66,-15.88,-8.2],
 "ASU64A#1":[-1.46,-10.14,-12.47,-14.38,-15.46,-16.54,-17.62,-18.3,-18.93,-19.52,-19.53,-19.54,-19.45,-18.87,-18.3,-17.31,-16.1],
 "ASU64B#0":[-0.03,-10.99,-15.05,-16.87,-18.43,-20.14,-21.04,-21.58,-22.13,-22.41,-22.56,-22.7,-22.5,-21.92,-21.34,-15.65,-4.1],
 "ASU64B#1":[-2.53,-9.9,-11.91,-13.65,-14.64,-15.64,-16.64,-17.17,-17.51,-17.84,-18.05,-17.8,-17.55,-17.1,-16.21,-15.33,-13.45],
 "ASU64B#2":[-1.46,-5.28,-7.73,-9.45,-10.72,-11.99,-13.17,-14.06,-14.96,-15.65,-16.14,-16.62,-16.94,-17.02,-16.82,-16.11,-14.68],
 "ASU64B#3":[-0.93,-5.75,-7.6,-9.4,-11.01,-12.62,-13.19,-13.75,-14.32,-14.91,-15.28,-15.17,-15.2,-14.94,-14.5,-13.88,-12.75],
 "ASU64#0":[-4.18,-9.91,-14.58,-16.54,-18.49,-20.26,-21.57,-22.87,-23.75,-24.17,-24.58,-24.84,-24.88,-24.4,-22.96,-16.86,-0.83],
 "ASU64#1":[-2.05,-8.11,-10.71,-13.01,-13.93,-14.86,-15.69,-16.26,-16.83,-17.07,-16.9,-16.72,-16.55,-15.82,-14.94,-13.59,-11.72],
 "ASU64#2":[-0.03,-8.55,-13.41,-16.61,-18.47,-20.34,-21.78,-23.04,-24.3,-25.24,-25.85,-26.46,-26.3,-25.17,-23.41,-21.24,-13.31],
 "ASU64#3":[-0.1,-5.82,-9.96,-12.31,-13.97,-15.62,-17.23,-17.88,-18.53,-19.18,-19.78,-19.42,-19.06,-18.7,-17.65,-16.39,-15.35]}
def touch_off(card):
 for k,e in enumerate([e for p in card['people'] for e in p['eyes']]):
  key=card['group']+'#'+str(k)
  if key in OUTER:
   for row,top in zip(e['line'],OUTER[key],strict=True):
    row[0]=top
    row[1]=min(row[2],top+1.13*e['weight'])
   # The last bit of dark paint here belongs to the original lash, not to
   # the hair next to it. Let the eye cover its own tapered outer corner.
   if k%2==1:
    for guard in card['finish'][str(k)].get('roots',[])[:1]:guard[2]-=3.2
  if key=='HIY06#0':
   e['line'][-1][0]=-24.
   e['line'][-1][1]=-17.
def accents(card,img):
 cover(card)
 touch_off(card)
 n=0
 for person in card['people']:
  for e in person['eyes']:
   q=card['finish'][str(n)];rays=hair(e,q,img)
   label=card['group']
   if label in ('HIY06','HIY06A','ASU64A','ASU64B','ASU64','ASU06'):
    # Warm folds and the dark upper stroke on these profiles are too close
    # in value to the nearby fringe. Never extend a horizontal fold.
    rays=[r for r in rays if abs(r[0])>.27*(e['hi']-e['lo']) and abs(r[2])<.49]
   if label in ('NAR07','YY_11'):rays=[r for r in rays if r[1]>1.8]
   if label in ('ASU64','ASU64A','ASU64B','YY_08','YY_11'):rays=[]
   # Smooth analytic contours half way through the stroke. Keep the original
   # local contour at touch-off and the calibrated closed gaze at contact.
   lines=np.asarray(e['line'])
   s=np.linspace(-1.,1.,17)
   upper=.5*(lines[:,0]+lines[:,1])
   depth=float(np.median(lines[6:11,2]-upper[6:11]))
   assert depth>0.
   a,b,c=np.polyfit(s[2:15],upper[2:15],2)
   q.update(pad=clean([c,np.clip(b,-.18*depth,.18*depth)]),brow_width=round(depth,5))
   lift=0.
   if label in ('HIY06','HIY06A'):lift=2.35 if n==1 else .75
   flank=0.
   if label in ('ASU64','ASU64A','ASU64B'):
    lift=0.24
    flank=4.3 if n%2==1 else 1.4
   if label=='HIY06' and not n:flank=3.3
   if label=='NAR07' and n==0:lift=1.
   # Do not project dark paint at the outer angle as a rigid lock.
   if label in ('MIS61','MIS61B'):
    # Native bright right temple in these two registered variants.
    # Three lower cheek anchors and lash pigment remain unmodified.
    e['skin']=clean(np.array([255.,255.,237.])/255.)
   if label=='MIS52':
    if n==0:lift=2.3
    else:
     rays=[a for a in rays if a[0]<12.]
     lift=1.2
   if label=='KOB16':
    if n==0:lift=2.3
    else:
     rays=[a for a in rays if a[0]<15.]
     lift=.7
   if label=='MIS55' and n==1:
    rays=[];lift=.9
    for bound in q['roots']:bound[2]-=1.6
   if label=='AI_34' and n==1:
    rays=[a for a in rays if a[0]<15.]
   if label in ('NAR26','NAR26A') and n==2:
    rays=[a for a in rays if a[0]>-6.]
   q['brush'][4:7]=clean([lift,flank,np.clip(a,.15*depth,.56*depth)])
   if label=='YY_08':rays=[[-12.,7.5,.03,6.5],[-5.2,1.8,.09,5.2],[-20.,4.2,.11,7.3]]
   if label=='YY_11':rays=[[-30.,2.3,.32,5.8],[-17.2,2.25,.19,6.9]]
   if label in ('YY_08','YY_11'):q['brush'][5]=-1.
   rays=clean(np.array(rays+[[0.,0.,0.,0.]]*(6-len(rays))).flatten())
   q.update(left=rays[0:8],right=rays[8:16],brow=rays[16:24])
   n+=1
 assert n>0 and n==len(card['finish'])
 return card

def apply(rec,card,img):
 profile(rec,card,img)
 return accents(card,img)

def apply_stock(card,img):
 assert STOCK[card['group']]==[card['sha256'],card['legacy_sha']]
 assert img.ndim==3 and img.shape[2]==3 and img.dtype==np.uint8
 return accents(card,img)
