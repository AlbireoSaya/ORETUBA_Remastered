"""Controlled negative test, using only the listed face components in the transient workspace."""
from trial import *
BASE={"face.gd":"754e055b785de768724a41a4c6de5b4ea153db050a94a15e3112b9b4706fd751","portrait.gdshader":"c5a454ba3eecaf5e79fa1a93ff1261af34e86243411afdf63291cabf003ecd72","eyes.gdshaderinc":"e4d7da5102bb02062201575d7c460444ba9d2ea46aa52a8ea00aeea4eb7abcfb","lids.json":"e833937c350470cfc5dc9fc3ca66a0357dc5f9f3a6d22b17e1e6816011385d62","joins.json":"5addf51fa5525f194b3f11eb39b1dbaf84617d4074ac5913560436aa7e2159f4","companion.gd":"b811ecd4b8a08097c72a35adab7a44fb00941259306381beb93673f585d78e10","speech.gd":"52e92c62c9e129e3e5cb176032d4475182a05b410207972a764b8f49e990f433"}
SAFE={'face.gd':('safe01','5dc5ab869f6164c706d10e7d513c6bce6219bf07a26cbbd9d04bc5ac075ba22f'),
      'speech.gd':('safe02','b6cbf62c3bb4ef60943c6ccdfb1f137eeb145bb6b6c221d219e78486f94c1427')}
def run(label,candidate):
    directory=U.parent/'renderer/eyes'
    files=dict(BASE)
    assert sha(COMBO/'motion/faces/speech.json')=='8b4c52392c06159e787c05443cee7e1b0fdb2f7d1fc6e18ebcc9f881036bdbdd'
    if candidate:
        for key,(sub,h) in SAFE.items():
            src=directory/sub/key
            assert physical(src) and sha(src)==h
            copy=U/'history'/(h+'.gd')
            assert copy.resolve()==copy
            if not copy.exists():put(copy,src.read_bytes())
            assert sha(copy)==h
            files[key]=h
    items={'motion/faces/'+k:(h+Path(k).suffix,h) for k,h in files.items()}
    with replace(directory/'safe01',items):dispatch(label,'safety')
if __name__=='__main__':
    assert sys.argv[2] in ['before','after']
    run(sys.argv[1],sys.argv[2]=='after')

