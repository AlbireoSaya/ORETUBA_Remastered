from measure import *
# A historical bitmap enters the exact bucket only if its input pixels,
# byte receipts, source member, person and native dimensions agree.
np_detail={}
for row in s:
 if row['来源']!='NP':continue
 key=row['原始资源键'];t=orig['NP',key];name=t['name'];q=view(row);now=q[9][0]
 match=[h for h in byrgba[row['原始RGBA摘要']] if h['actor']==row['人物']]
 ans={'name':name,'exact':[],'family':[]}
 for h in match:
  raw=certified(h)
  if list(image(raw,row['原始RGBA摘要']).shape[:2][::-1])!=q[4]:continue
  ans['exact'].append(dict(name=h['selected_name'],file=rel(oldfile(h)),id=h['id'],sha=h['sha256'],size=h['size'],ratio=h['size'][0]/q[8][2],active=h['sha256'] in row['初始物件摘要']))
 if name.endswith('s') and npfamily(name) and (not ans['exact'] or row['配方']=='np_sidecar'):
  ans['family']=calibrated(row,name,npfamily(name))
 np_detail[key]=ans
jsonout(z/'np.json',np_detail)
print('NP',Counter((len(w['exact']),len(w['family']))for w in np_detail.values()))
