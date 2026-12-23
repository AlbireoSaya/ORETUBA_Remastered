"""Extract only geometry from the approved r12 design, without embedding web code."""
from pathlib import Path
import json, re, shutil
here = Path(__file__).resolve().parent
p = here.parents[3]
ui = p/'UI组/六套界面体验稿-r01'
source = (ui/'终版-r12/core.js').read_text(encoding='utf-8')
dest = here/'project/formal/ui'
icons = dict(re.findall(r"\b([a-zA-Z0-9_]+):'(M[0-9][^']*)'",source[source.index('const icons='):source.index('const cast=')]))
assert 'mail' in icons and 'help' in icons and len(icons)>40
quill = re.search(r"const quill=.*?path d=\"([^\"]+)\"",source).group(1)
rose = re.search(r"const rose='.*?>(.*?)</svg>",source).group(1).replace('currentColor','#fff')
city = re.search(r"const city='(.*?)';",source).group(1)
flake, spoke = re.search(r"const flake=.*?=>'(.*?)'\+Array.*?=>'(.*?)'\)\.join",source).groups()
spokes = ''.join(spoke.replace("'+i*60+'",str(i*60)) for i in range(6))
snow = ''.join(flake.replace("'+x+'",str(x)).replace("'+y+'",str(y)).replace("'+s+'",str(s))+spokes+'</g>' for x,y,s in [(22,61,.78),(375,19,.7),(403,37,.32),(459,148,1),(83,162,.54)])
dots = ''.join(f'<circle fill="white" opacity="{.26+(i%6)/10:.2f}" cx="{(i*i*73+789*i+311)%496}" cy="{(i*47+13)%224}" r="{[.65,1,1.3,1.8][i%4]}"/>' for i in range(123))
art = city + '<g transform="translate(496 0) scale(-1 1)">'+city+'</g>'+dots+'<g opacity=".53">'+snow+'</g><path fill="none" stroke="currentColor" opacity=".55" d="M240 19h118M246 17h83M260 21h59"/>'
out = 'extends RefCounted\n# r12 core.js · native vector data only, see generate_art.py.\nconst PATHS = '+json.dumps(icons,indent='\t')+'\n'
for name,data in [('QUILL',quill),('SEAL',rose),('CITY',art.replace('currentColor','#4778a1'))]:
    assert "'" not in data
    out += f"const {name} = '{data}'\n"
(dest/'h12_vectors.gd').write_text(out,encoding='utf-8',newline='\n')
print('Converted',len(icons),'paths')
