"""Do not perturb the verified per-slot fingerprints of the first exposure pass."""
import expose,walls
def edits():
    out=walls.edits()
    old=expose.edits()
    extra=[]
    for i,d in enumerate(out[:len(old)]):
        if d==old[i] or 'float margin=smoothstep(' not in d['after']:continue
        last=old[i]
        start=d['after'].index('if(')+3
        end=d['after'].index(' || '+last['after'][start:].split(') {\n')[0])
        section=d['after'][:end]+last['after'][last['after'].index(') {\n'):]
        extra.append(dict(files=d['files'],slots=sorted(set(d['slots'])-set(last['slots'])),before=d['before'],after=section))
        out[i]=last
    return out+extra
