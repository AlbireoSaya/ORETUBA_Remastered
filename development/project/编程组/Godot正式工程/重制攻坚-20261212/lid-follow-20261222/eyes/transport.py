"""Local-coordinate skin restoration and direct transport with the upper rim."""
from measure import pin,cfg

COMMON="""uniform bool lf_valid = false;
uniform sampler2D lf_guide : filter_nearest, repeat_disable;

// The eye normal is defined by the same chart as the moving lashes.
// Rows store measured fold height and support, upper and lower cheek
// colours on this side of the fringe, and the crease pigment/pressure.
vec4 lf_column(int row, int j, float f) {
    return mix(texelFetch(lf_guide,ivec2(j,row),0),texelFetch(lf_guide,ivec2(j+1,row),0),f);
}

vec3 lf_follow(vec3 colour, int i, float u, float y, float center, float home, float radius, float w, float t) {
    if(!lf_valid || u<-.14 || u>1.14 || y>center-.30*radius) {return colour;}
    float tx=clamp((u+.14)*50.,0.,64.);
    int j=min(63,int(tx));
    float f=tx-float(j);
    vec4 path=lf_column(4*i,j,f);
    vec4 above=lf_column(4*i+1,j,f);
    vec4 below=lf_column(4*i+2,j,f);
    vec4 pen=lf_column(4*i+3,j,f);
    float dist=(y-path.x)/max(.001,path.y);
    float start=smoothstep(.001,.080,t);
    if(path.z>.001 && abs(dist)<1.31) {
        // Respect local colour stops. Do not pull the pink of a cheek
        // across a blue lock, brow or rim of the moving upper lid.
        vec3 skin=mix(above.rgb,below.rgb,smoothstep(-1.1,1.11,dist));
        float opaque=smoothstep(max(.24,skin.r-.44),max(.39,skin.r-.262),colour.r);
        opaque*=smoothstep(-.053,.055,colour.r-colour.b+.045);
        float band=1.-smoothstep(.56,1.27,abs(dist));
        colour=mix(colour,skin,band*start*path.z*opaque);
    }
    if(pen.a>.001) {
        // At opening the original arc retains its inflection. As the
        // eyelid rolls, the pen rides directly on the real lash centre.
        float relax=smoothstep(.035,.50,t);
        float gap=mix(home-path.x,above.a,relax);
        gap=max(radius+.38*w,gap);
        float z=(y-center+gap)/max(.001,path.w);
        float tint=smoothstep(.37,.84,colour.r)*smoothstep(-.063,.069,colour.r-colour.b+.024);
        float stroke=1.-smoothstep(.063,1.085,abs(z));
        float glint=1.-smoothstep(.0,.854,abs(z+.86));
        float strength=start*pen.a*tint*mix(1.,below.a,relax);
        colour=clamp(colour+(vec3(.043,.054,.044)*glint-pen.rgb*stroke)*strength,vec3(0.),vec3(1.));
    }
    return colour;
}
"""

def changes(guides,rev='r01'):
    out=[]
    for program in ('soft_lids','live','basic','paper','custom','aloft'):
        soft=program in ('soft_lids','live')
        slots=sorted({row['slot'] for row in cfg if program in row['programs'] and row['card'] in guides})
        if not slots:continue
        name=program+'.gdshader'
        body=pin(name).decode()
        signature=('vec3 finish_eye' if soft else 'vec3 iris_local')+'(sampler2D plate, vec3 source, vec2 p, int i, float shut) {'
        start=body.index(signature)
        fn=body[start:body.index('\n}',start)]
        def replace(a,b):
            nonlocal body
            assert a!=b and body.count(a)==1,(name,a[:95],body.count(a))
            out.append(dict(files=[name],slots=slots,before=a,after=b))
            body=body.replace(a,b)
        def exact(starts):
            found=[line for line in fn.splitlines() if line.strip().startswith(starts)]
            assert len(found)==1,(starts,found)
            return found[0]
        header=COMMON
        if rev>='r03' and program in ('paper','basic'):
            header=header.replace('float strength=start*pen.a*tint*mix(1.,below.a,relax);',
                '''float strength=start*pen.a*tint*mix(1.,below.a,relax);
        if(iris_slot==491 || iris_slot==492) {strength*=1.-smoothstep(.117,.347,t);}''')
        pass_args=''
        if rev>='r05':
            import weft
            header=weft.expand(header)
            pass_args=weft.prefix(soft)
            if rev>='r06':
                import seam
                header=seam.shader(header)
            if rev>='r07':
                import spans
                header=spans.mode(header)
        replace(signature,header+'\n'+signature)
        if soft:
            exit_uv=exact('if (min(tile.x')
            replace(exit_uv,' bool lf_skip=min(tile.x,tile.y)<0. || max(tile.x,tile.y)>1.;\n if(lf_skip && !lf_valid) {return source;}')
            exit_alpha=exact('if(fill.a<=')
            replace(exit_alpha,' lf_skip=lf_skip || fill.a<=.0001;\n if(lf_skip && !lf_valid) {return source;}')
            edge=exact('if(!high_tip &&')
            replace(edge,edge.replace('{return source;}','{if(!lf_valid){return source;} lf_skip=true;}'))
            args='i,u,y,center,painted,radius,w,shut'
            final='mix(source,result,fill.a*soft)'
        else:
            edge=exact('if(y<curve.x-2.')
            replace(edge,'    bool lf_skip=y<curve.x-2.*weight-3.;\n'+edge.replace('y<curve.x-2.0*weight-3.', '(lf_skip && (!lf_valid || y<curve.x-4.*weight-5.))'))
            exit_uv=exact('if(uv.x<0.')
            replace(exit_uv,exit_uv.replace('{return source;}','{if(!lf_valid){return source;} lf_skip=true;}'))
            exit_alpha=exact('if(pigment.a<')
            replace(exit_alpha,'    lf_skip=lf_skip || pigment.a<.001;\n    if(lf_skip && !lf_valid) {return source;}')
            args='i,(point.x-b.x)/(b.y-b.x),y,center,.5*(curve.x+curve.y),radius,weight,shut'
            final='mix(source,result,pigment.a*uncover)'
        radius=exact('float radius=')
        replace(radius,radius+'\n    if(lf_skip) {return lf_follow('+pass_args+'source,'+args+');}')
        fold=exact('float fold=')
        replace(fold,fold+'\n    if(lf_valid) {fold=0.;}')
        old='return '+final+';'
        replace(old,'return lf_follow('+pass_args+final+','+args+');')
        assert body.count('{')==body.count('}') and body.count('(')==body.count(')')
    return out
