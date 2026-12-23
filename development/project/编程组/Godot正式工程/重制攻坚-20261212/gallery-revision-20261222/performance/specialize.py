"""Specialise only the two new shaders. Never edit shared eye rendering."""
import re

# For a condition which contains "iris_slot", treat all unknown tests as
# possibly true. Remove the block only if every alternative is still false.
def possible(expr,slot):
    expr=expr.strip()
    if not expr or '!' in expr:
        return True
    if expr.startswith('(') and close(expr,0,'(',')')==len(expr)-1:
        return possible(expr[1:-1],slot)
    for op,join in (('||',any),('&&',all)):
        depth=0
        start=0
        parts=[]
        for i,c in enumerate(expr):
            depth+=int(c=='(')-int(c==')')
            if not depth and expr[i:i+2]==op:
                parts.append(expr[start:i])
                start=i+2
        if parts:
            return join(possible(p,slot) for p in parts+[expr[start:]])
    m=re.fullmatch(r'iris_slot\s*==\s*(\d+)',expr)
    return not m or int(m[1])==slot


def close(source,at,left,right):
    assert source[at]==left
    level=0
    for i in range(at,len(source)):
        level+=int(source[i]==left)-int(source[i]==right)
        if level==0:
            return i
    raise ValueError('Unbalanced shader block')


def discard(body,slot):
    hits=[]
    clipped=0
    result=[]
    for cond in re.finditer(r'(?m)^[ \t]*if\s*\(',body):
        if cond.start()<clipped:
            continue
        end=close(body,cond.end()-1,'(',')')
        condition=body[cond.end():end]
        if 'iris_slot' not in condition or possible(condition,slot):
            continue
        start=body.index('{',end)
        assert not body[end+1:start].strip()
        last=close(body,start,'{','}')
        assert not body[last+1:].lstrip().startswith('else')
        result.append(body[clipped:cond.start()])
        hits.append(condition)
        clipped=last+1
    result.append(body[clipped:])
    assert len(hits)>30
    return ''.join(result),len(hits)


def prepare(program,name):
    # The motion-specific plates never call field_at/actor_at. Their
    # coverage and movement live in the four dedicated fragment programs.
    live=name=='live'
    slot=1143 if live else 984
    header='''shader_type canvas_item;
render_mode unshaded;
uniform vec4 cg_sheet;
uniform sampler2D cg_lookup : filter_nearest, repeat_disable;
uniform vec4 cg_gesture[10];
uniform int cg_eye_count;
uniform int iris_slot = 0;
uniform int iris_fringe = 0;
uniform sampler2D iris_patch : source_color, filter_linear, repeat_disable;
uniform vec4 iris_crop;
'''
    functions=(['vec4 local_outline(','vec3 finish_eye('] if live else
               ['vec4 contour_at(','vec3 nearby_ink(','float cg_ink_width(',
                'float cg_pressure(','vec3 iris_local('])
    result=header
    for tag in functions:
        start=program.index(tag)
        last=close(program,program.index('{',start),'{','}')
        result+=program[start:last+1]+'\n'
    result,count=discard(result,slot)
    if live:
        assert count==40
        result=result.replace('bool high_tip=(iris_slot==481 && i==0);','bool high_tip=false;')
        result=result.replace('taper*(iris_slot==739?1.22:1.0)','taper')
        assert result.count('iris_slot')==1
        assert result.count(' vec3 skin=fill.rgb;')==result.count(' result=mix(result,fill.rgb,fringe);')==1
    else:
        # In this shot both eyes share the standard lower stroke and atlas.
        # Let the shader compiler remove the few mixed residual expressions.
        first=result.index('vec3 iris_local(')
        result=result[:first]+result[first:].replace('iris_slot','984')
    assert result.count('{')==result.count('}') and 'void vertex()' not in result
    return re.sub(r'\n{3,}','\n\n',result)
