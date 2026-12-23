"""Build a versioned overlay. Run python -B build.py rNN."""
from atlas import *
def gen(key):
 s=(E/(key+'.gdshader')).read_text('utf8')
 body=(D/'lid.gdshaderpart').read_text('utf8')
 for a,legacy,paper in [
 ('BOUNDS','i,6','cg_bounds[i]'),('CHART','i,5','cg_chart[i]'),
 ('METRIC','i,7','cg_metrics[i]'),('APERTURE','i,18','cg_aperture[i]'),
 ('LOWER','3*i,19','cg_edge_ink[3*i]')]:
  t=paper if key=='paper'else 'texelFetch(cg_lookup,ivec2('+legacy+'),0)'
  body=body.replace(a,t+{'LOWER':'.rgb','METRIC':'.xy'}.get(a,''))
 old=s[s.index('void fragment() {'):]
 tex='texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);'
 assert old.count(tex)==1
 old=old.replace('if(shut>.0001) {','''if(shut>.0001) {
            if(iris_crop.z>0. && iris_crop.w>0.) {
                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);
            } else {''').replace(tex,tex)
 ix=old.index('\n        }',old.index(tex))
 old=old[:ix]+'\n            }'+old[ix:]
 assert old.count('{')==old.count('}')
 return (s[:s.index('void fragment() {')]+body+'\n'+old).encode()
def shaders(dest):
 a=dest/'project/motion/events';a.mkdir(exist_ok=True,parents=True)
 for key in ['basic','custom','paper']:
  code=gen(key);(a/(key+'.gdshader')).write_bytes(code)
def emit(dest):
 assert not dest.exists()
 build(dest);shaders(dest)
 files={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(dest.rglob('*'))if p.is_file()}
 (dest/'manifest.json').write_text(json.dumps(files,indent=1)+'\n',encoding='utf8')
 print(files)
if __name__=='__main__':emit(D/sys.argv[1])

