"""Offline checks for S8-2. Does not launch Godot or render/modify pictures."""
import sys,json,itertools,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import P,root,pack,catalog,slot,digest
T=root/'临时/Wingless-Stage210-20261220'
def read(name):return (P/'project'/name).read_text('utf8')
cat=read(catalog);actor=read(slot)
base=json.loads((P/'r01.json').read_bytes())
for k,v in base['files'].items():
    assert digest((P/'project'/k).read_bytes())==v['sha256']and digest(pack[k])==v['base']
for k,v in base['dependencies'].items():assert digest(pack[k])==v
shader=pack['motion/actors/display.gdshader'].decode('utf8')
assert shader.index('ink = mix(ink, before')<shader.index('if (pc_color_word != 0')<shader.index('COLOR = vec4(ink.rgb*draw_tint')
assert cat.index('if not expected.is_empty():')<cat.index('var target: Image = OtPortraitEffects.raster(')<cat.index('filtered.set_meta(&"_baked_portrait_input"')
assert 'key == expected else null' in cat and 'weakref(original)'in cat
assert 'if baked > 0 and not data.get("facial",{}).is_empty()'in actor and 'read.is_valid() and baked <= 6' in actor
assert 'original.get_size() != source.get_size()'in actor and 'original.get_script() != null'in actor
assert 'item.source = source' in actor and 'if item.facial:'in actor and 'item.base = source'in actor
assert '_shown = _next\n\t_sync_tone()' in actor and '_canvas_word = word\n\t\t_sync_tone()' in actor
assert 'if tone != _word:'in actor
for i in range(1,7):assert 'pc_color_word == %d'%i in shader
def clamp(v):return max(0,min(255,math.floor(v+0.5)))
def law(px,word):
    r,g,b=px; l=clamp(r*.299+g*.587+b*.114)
    opts=[(r,g,b),(l,l,l),(l*152/128+24,l,l*107/128-4),(255-r,255-g,255-b),(r*128/255,g*128/255,b*128/255),(r*129/128+15,g,b*120/128),(r*126/128-7,g-7,b*115/128+25)]
    return tuple(map(clamp,opts[word]))
samples=list(itertools.product([0,1,7,15,48,63,97,126,128,129,180,211,254,255],repeat=3))
counts={}
for word in range(7):
    once=[law(x,word)for x in samples]
    if word==0:assert once==samples
    if word==1:assert all(r==g==b for r,g,b in once)
    diff=sum(p!=law(p,word)for p in once)
    if word in range(2,7):assert diff>0
    counts[word]=diff
# Activation and deactivation in the same slot, including changes while a pose is held.
def effective(baked,canvas=0,face=True,valid=True):
    if not face or not baked:return canvas
    if baked>6 or not valid:return None
    return baked
seq=[effective(1),effective(0),effective(0,1),effective(0,6),effective(0),effective(6),effective(1,face=False),effective(1,valid=False),effective(131073)]
assert seq==[1,0,1,6,0,6,0,None,None]
out={'pins':base,'rgb_samples_per_word':len(samples),'differences_if_repeated':counts,'effective_word_sequence':seq,'notes':'Structural, branch model and numeric regression checks. No runtime or image verification in this file.'}
path=T/'firstframe/tone-offline-r01.json'
b=(json.dumps(out,indent=1,sort_keys=True)+'\n').encode()
if '--save'in sys.argv:
    with path.open('xb')as rep:rep.write(b)
assert b==path.read_bytes()
print(digest(b),counts)