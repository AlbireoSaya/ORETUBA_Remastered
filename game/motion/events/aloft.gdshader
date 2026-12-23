shader_type canvas_item;
render_mode unshaded;
uniform vec4 cg_sheet;
uniform sampler2D cg_lookup : filter_nearest, repeat_disable;
uniform vec4 cg_gesture[10];
uniform int cg_eye_count;
uniform int iris_slot = 0;
uniform int iris_fringe = 0;
uniform sampler2D iris_patch : source_color, filter_linear, repeat_disable;
uniform vec4 iris_crop;
vec4 contour_at(float x, int i) {
	vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
	float pct = clamp((x-b.x)/(b.y-b.x),0.,1.)*16.;
	int ix = min(int(pct),15);
	float within = pct-float(ix);
	if (true) {
		int n = i*4;
		if(x>=texelFetch(cg_lookup,ivec2(n+2,13),0).x) { n+=2; }
		if(x>=texelFetch(cg_lookup,ivec2(n+1,13),0).x) { n++; }
		vec4 part = texelFetch(cg_lookup,ivec2(n,13),0);
		int j = x>=part.z ? 2 : 0;
		if(x>=part[j+1]) { j++; }
		ix = (n-4*i)*4+j;
		float upper = b.y;
		if(j<3) { upper = part[j+1]; }
		else if(ix<15) { upper = texelFetch(cg_lookup,ivec2(n+1,13),0).x; }
		within = clamp((x-part[j])/max(.001,upper-part[j]),0.,1.);
	}
	return mix(texelFetch(cg_lookup,ivec2(17*i+ix,12),0),texelFetch(cg_lookup,ivec2(17*i+ix+1,12),0),within);
}
vec3 nearby_ink(sampler2D plate, vec2 p, int i) {
	vec2 u = texelFetch(cg_lookup,ivec2(i,5),0).zw;
	vec2 page = (u*p.x + vec2(-u.y,u.x)*p.y)/max(.0001,dot(u,u));
	vec2 uv = (texelFetch(cg_lookup,ivec2(i,5),0).xy+page/texelFetch(cg_lookup,ivec2(i,7),0).xy-cg_sheet.xy)/cg_sheet.zw;
	return textureLod(plate,uv,0.).rgb;
}
float cg_ink_width(int eye, int index) {
    int pos=clamp(index,0,8)+3;
    return texelFetch(cg_lookup,ivec2(eye*3+pos/4,19),0)[pos%4];
}
float cg_pressure(int eye, float u) {
    float xx=clamp(u*8.,0.,8.);
    int ix=min(7,int(xx));
    float t=xx-float(ix);
    float a=cg_ink_width(eye,ix-1);
    float b=cg_ink_width(eye,ix);
    float c=cg_ink_width(eye,ix+1);
    float d=cg_ink_width(eye,ix+2);
    float nib=b+.5*t*(c-a+t*(2.*a-5.*b+4.*c-d+t*(3.*(b-c)+d-a)));
    return clamp(nib,min(b,c),max(b,c));
}
uniform bool lf_valid = false;
uniform sampler2D lf_guide : filter_nearest, repeat_disable;

// The eye normal is defined by the same chart as the moving lashes.
// Rows store measured fold height and support, upper and lower cheek
// colours on this side of the fringe, and the crease pigment/pressure.
vec4 lf_column(int row, int j, float f) {
    return mix(texelFetch(lf_guide,ivec2(j,row),0),texelFetch(lf_guide,ivec2(j+1,row),0),f);
}

vec3 lf_follow(sampler2D lf_art, vec2 lf_uv, vec2 lf_step_x, vec2 lf_step_y, vec3 colour, int i, float u, float y, float center, float home, float radius, float w, float t) {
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
        if(below.r<-.5) {
        vec2 motion=lf_step_x*below.g+lf_step_y*below.b;
        vec2 upper_uv=lf_uv-motion*(y-path.x+path.y*1.045);
        vec2 lower_uv=lf_uv-motion*(y-path.x-path.y*1.045);
        vec3 high=textureLod(lf_art,upper_uv,0.).rgb;
        vec3 low=textureLod(lf_art,lower_uv,0.).rgb;
        vec3 original=textureLod(lf_art,lf_uv,0.).rgb;
        float t0=smoothstep(-1.19,1.19,dist);
        // A cast shadow that continues through the fold must retain its
        // edge. Select the side whose local colour matches that shadow.
        float mismatch=length(high-low);
        float split=smoothstep(.094,.28,mismatch);
        vec3 ref=original+vec3(.047,.071,.055);
        float favour=length(high-ref)-length(low-ref)+.105*dist;
        float bank=mix(t0,smoothstep(-.052,.052,favour),split);
        vec3 restored=mix(high,low,bank);
        float layer=1.-smoothstep(.085,.248,length(original-colour));
        float collision=length(restored-original);
        // Require agreement between independent banks before removing
        // a strong stroke. A single dark centre can have more contrast
        // than either flank, so a raw RGB distance rejects the wrong pixels.
        float same=1.-smoothstep(.11,.39,mismatch);
        float under=smoothstep(.34,.77,min(high.r,low.r));
        float tint=smoothstep(.20,.47,original.r);
        float supported=max(same,.78*under);
        float p0=.405+.38*max(tint,supported);
        float p1=.722+.44*max(tint,supported);
        float fine=1.-smoothstep(p0,p1,collision);
        fine*=1.-smoothstep(.267,.483,original.g-restored.g);
        float delta=restored.r-original.r;
        float belongs=1.-smoothstep(.32+.188*same+.128*tint,.572+.208*same+.126*tint,delta);
        float shade=smoothstep(.17,.69,restored.r);
        float light=smoothstep(.063,.214,original.g-restored.g);
        float narrow=1.-smoothstep(.612,1.21,abs(dist));
        float old=path.z*start*narrow*layer*fine*belongs;
        float strength=mix(.968,1.,shade);
        old*=1.-light*split*.59;
        if(below.r < -1.48) {
            // The artist drew the crease across these specific strands.
            // Sample the clean, upper section along its measured bearing.
            // Do not average a skin bank into the neighbouring lock.
            float core=1.-smoothstep(.628,1.166,abs(dist));
            float near_lash=smoothstep(.51*radius,1.23*radius,center-y);
            float front=1.-smoothstep(.60,.93,length(high-original));
            float valid=1.-smoothstep(.85,1.30,length(high-colour));
            float solid=mix(.76,1.,front);
            float lift=mix(.67,1.,valid);
            float keep=smoothstep(.105,.527,dist)*smoothstep(.49,.90,length(high-low));
            restored=mix(high,restored,.118*keep);
            old=path.z*start*core*near_lash*solid*lift;
            strength=1.;
        }
        colour=mix(colour,restored,old*strength);
        } else {
        // Respect local colour stops. Do not pull the pink of a cheek
        // across a blue lock, brow or rim of the moving upper lid.
        vec3 skin=mix(above.rgb,below.rgb,smoothstep(-1.1,1.11,dist));
        float opaque=smoothstep(max(.24,skin.r-.44),max(.39,skin.r-.262),colour.r);
        opaque*=smoothstep(-.053,.055,colour.r-colour.b+.045);
        float band=1.-smoothstep(.56,1.27,abs(dist));
        colour=mix(colour,skin,band*start*path.z*opaque);
        }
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

vec3 iris_local(sampler2D plate, vec3 source, vec2 p, int i, float shut) {
    vec4 b = texelFetch(cg_lookup,ivec2(i,6),0);
    vec4 chart = texelFetch(cg_lookup,ivec2(i,5),0);
    vec2 metric = texelFetch(cg_lookup,ivec2(i,7),0).xy;
    vec2 axis = chart.zw;
    vec2 diff = (p-chart.xy)*metric;
    vec2 point = vec2(dot(diff,axis),dot(diff,vec2(-axis.y,axis.x)));
    float weight = b.z;

    if(point.x<b.x-1.54*weight-3. || point.x>b.y+1.54*weight+3.) {return source;}
    vec4 curve=contour_at(point.x,i);
    float y=point.y;
    bool lf_skip=y<curve.x-2.*weight-3.;
    if((lf_skip && (!lf_valid || y<curve.x-4.*weight-5.)) || y>max(curve.w,curve.z)+weight*1.94+4.) {return source;}
    vec2 uv=(p-iris_crop.xy)/iris_crop.zw;
    bool donor=984==491||984==492;
    if(uv.x<0. || uv.y<0. || uv.x>1. || uv.y>(donor?.5-1./float(textureSize(iris_patch,0).y):1.)) {if(!lf_valid){return source;} lf_skip=true;}
    vec4 pigment=textureLod(iris_patch,uv,0.);

    lf_skip=lf_skip || pigment.a<.001;
    if(lf_skip && !lf_valid) {return source;}

    float u=clamp((point.x-b.x)/(b.y-b.x),0.,1.);
    float x=2.*u-1.;
    float wing=abs(x);
    float arc=max(0.,1.-x*x);
    float outer=(i%2==0)? -x:x;
    float a=.5*(curve.x+curve.y);
    float w0=max(.28*weight,curve.y-curve.x);
    float h=max(weight,curve.z-curve.x);
    float aa=clamp(weight*.105,.68,1.72);
    float travel=smoothstep(.0,.89,shut);

    float depth=clamp((y-curve.x)/h,0.,1.);
    float width_swing=sin(3.14159265*shut);
    float tilt=(.21*outer-.13)*wing;
    float midpoint=contour_at(mix(b.x,b.y,.50),i).w;
    float left_height=contour_at(mix(b.x,b.y,.22),i).w;
    float right_height=contour_at(mix(b.x,b.y,.78),i).w;
    float pitch=(right_height-left_height)/1.12;
    float bent=(midpoint-.5*(left_height+right_height))/.3136;
    float bow=clamp(bent,.49*weight,2.7*weight);
    float goal=midpoint+clamp(pitch,-weight,weight)*x-bow*x*x;
    float meet=mix(curve.w,goal,.78)+weight*arc*(.34+tilt);
    float native_y=(984==491?49.:29.)+(i==0 ? -.093:.062)*point.x;
    native_y-=(i==0?.00098:.00135)*point.x*point.x;
    if(donor){meet=mix(meet,native_y,smoothstep(.31,.89,shut));}
    // The crown keeps its arch until the tarsus rolls over. The slanted side
    // tapers on a different schedule, avoiding a horizontal bar at mid-blink.
    float crown=arc*(.78+.19*outer)*weight;
    bool kob=984==546||984==547||984==550||984==552||984==575||984==576||984==1071;

    if(kob) {
        // Five local samples soften an angular change where the original
        // rim meets the bangs. Do not move either temporal endpoint.
        float pitch_x=(b.y-b.x)*.074;
        vec4 ca=contour_at(max(b.x,point.x-pitch_x),i);
        vec4 cb=contour_at(min(b.y,point.x+pitch_x),i);
        vec4 cc=contour_at(max(b.x,point.x-pitch_x*1.73),i);
        vec4 cd=contour_at(min(b.y,point.x+pitch_x*1.73),i);
        vec4 sm=.18*curve+.25*(ca+cb)+.16*(cc+cd);
        a=mix(a,.5*(sm.x+sm.y),smoothstep(.02,.15,shut));

        aa*=1.23;
    }

    float center=mix(a,meet,shut)-crown*width_swing;
    float pressure=.92-.12*x*x+.12*outer+.135*sin(4.8*u+.6);
    float width=mix(w0,weight*pressure,travel);
    width*=1.-.48*smoothstep(.65,1.,wing);
    float radius=max(.23,.5*width);
    if(lf_skip) {return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),source,i,(point.x-b.x)/(b.y-b.x),y,center,.5*(curve.x+curve.y),radius,weight,shut);}
    float taper_entry=1.;

    radius*=taper_entry;
    float top=1.-smoothstep(center-.69*aa,center+.69*aa,y);
    // Lift the lower rim continuously. Exposed sclera, pupil and highlights
    // remain on their original UV, including when reopening.
    vec4 slit=texelFetch(cg_lookup,ivec2(i,18),0);
    float t=(point.x-slit.x)/max(.001,slit.y);
    float bowl=max(0.,1.-t*t);
    if(slit.y<.01){bowl=arc;}
    float roll=smoothstep(.15,.87,shut);
    float native_floor=curve.z;

    float depth_at_rest=abs(slit.z);
    if(depth_at_rest<=.001) {depth_at_rest=.49*h;}
    float lower_angle=(.15-.19*x)*weight*arc;
    float clearance=1.9*depth_at_rest*pow(max(0.,1.-shut),1.12);
    clearance*=1.-smoothstep(.69,.878,shut);
    float arch=bowl*(.88+.12*sqrt(bowl));
    float opening=clearance*arch;
    float lower_path=center+radius+opening+lower_angle*(1.-roll);
    if(donor) {
        // The native closed stroke ends inside both open canthi. Narrow
        // the visible iris to match those endpoints as they slide inward.
        float aspect=(i==0?1.25:1.31);
        float slide=(i==0?.063:-.084)+(984==492?(i==0?.105:-.047):0.);
        float travel_x=(x-slide)*aspect;
        float pupil=max(.0,1.-travel_x*travel_x);
        float donor_floor=center+clearance*pupil+.52*weight;
        donor_floor-=smoothstep(.77,1.,abs(travel_x))*2.*weight;
        lower_path=mix(lower_path,donor_floor,smoothstep(.09,.34,shut));
    }
    float gap=lower_path-native_floor;
    float transition=donor?smoothstep(.13,.314,shut):smoothstep(.182,.445,shut);
    // In the first part of the stroke the lower lash remains attached to
    // its drawing. Then a smooth arc takes over, including the two corners.
    if(kob) {
        transition=smoothstep(.083,.331,shut);
        lower_path-=smoothstep(.65,.97,wing)*weight*.78;
    }

    float floor_y=mix(native_floor,lower_path,transition);
    floor_y-=smoothstep(.77,.89,shut)*(radius+aa);
    float bottom=smoothstep(.14,.31,shut)*smoothstep(floor_y-aa,floor_y+aa,y);

    float cover=max(max(top,bottom),smoothstep(.79,.90,shut));
    vec3 skin=pigment.rgb;
    // Lid relief is confined to the moving margin. The gradient and the
    // discontinuities of the painted shadow come from the original chart.
    float margin=(center-y)/max(weight,.01);
    float relief=smoothstep(.02,.52,shut)*smoothstep(.05,.27,depth)*arc;
    float fold=1.-smoothstep(.035,.195,abs(margin-1.11-.09*outer));
    if(lf_valid) {fold=0.;}
    float shade=1.-smoothstep(.15,1.28,abs(margin-.38));
    skin*=vec3(1.)-relief*(vec3(.007,.029,.022)*shade+vec3(.044,.126,.10)*fold);
    vec3 result=mix(source,skin,cover);
    float pen=max(0.,cg_pressure(i,u));
    float low_nib=max(.08*weight,min(.73,pen)*weight*(1.-.60*roll));
    float lower=(1.-smoothstep(.34*low_nib,.74*low_nib+aa,abs(y-floor_y+.32*low_nib)));

    lower*=smoothstep(.17,.39,shut)*(1.-smoothstep(.60,.83,shut));
    lower*=smoothstep(aa,2.8*aa,opening)*smoothstep(.02,.45,bowl);
    vec3 lower_color=texelFetch(cg_lookup,ivec2(3*i,19),0).rgb;
    if(dot(lower_color,lower_color)<.0001){lower_color=vec3(.22,.082,.064);}
    result=mix(result,lower_color,lower*(.28+.62*smoothstep(.0,.35,pen)));

    // Keep the actual upper-lash colour gradient. Only neighbouring samples
    // inside the measured band may influence the bristles, never the iris.
    float dx=clamp(point.x,b.x,b.y);
    float q=clamp((y-center)/max(1.,width),-.52,.52);
    vec3 stroke=nearby_ink(plate,vec2(dx,mix(curve.x,curve.y,.52+.34*q)),i);
    float anchor=mix(b.x,b.y,clamp(.50+.46*x,.14,.86));
    vec4 band=contour_at(anchor,i);
    vec3 middle=nearby_ink(plate,vec2(anchor,mix(band.x,band.y,.52)),i);
    float valid=1.-smoothstep(.27,.57,middle.g);
    vec4 near_a=contour_at(mix(b.x,b.y,.396),i);
    vec4 near_b=contour_at(mix(b.x,b.y,.616),i);
    vec3 ink_a=nearby_ink(plate,vec2(mix(b.x,b.y,.396),mix(near_a.x,near_a.y,.55)),i);
    vec3 ink_b=nearby_ink(plate,vec2(mix(b.x,b.y,.616),mix(near_b.x,near_b.y,.55)),i);
    vec3 guide=min(ink_a,ink_b);
    guide=mix(guide,lower_color*.68,smoothstep(.26,.47,guide.g));
    vec3 ink=mix(guide,middle,valid*(1.-smoothstep(.075,.24,distance(guide,middle)))*.64);
    float clean=1.-smoothstep(.16,.405,stroke.g);
    ink=mix(ink,stroke,clean*(.46-.19*travel)*(1.-smoothstep(.08,.29,distance(ink,stroke))));
    ink=max(ink,lower_color*.26);
    float sweep=smoothstep(.48,.97,wing);
    vec3 rust=mix(lower_color,vec3(.42,.205,.17),.48);
    ink=mix(ink,rust,sweep*(.65+.19*outer));
    float root=1.-smoothstep(.80,1.01,wing);
    if(kob) {root=1.-smoothstep(.737,.978,wing);}

    float ink_edge=abs(y-center)-radius;
    float core=(1.-smoothstep(-aa,aa,ink_edge))*root;
    // Several fine, tapered filaments terminate the wide brush. Each is
    // attached to its own side of the moving curve.
    float ends=0.;
    float z=(1.-wing)*.5*(b.y-b.x)/weight;
    float height=(y-center)/weight;
    float tip_fade=clamp(.5+.4*outer,.15,.91);

    if(kob) {tip_fade*=.53;}

    for(int f=0; f<4; f++) {
        float n=float(f);
        float along=(z-.11-.24*n)/.91;
        float taper=smoothstep(.0,.87,along)*(1.-smoothstep(.68,1.28,along));
        float stem=height-(.76-.42*along-.075*n)*(.82+.18*outer);
        float fibre=1.-smoothstep(.055*taper,.11*taper+aa/weight,abs(stem));
        ends=max(ends,fibre*taper);
    }
    float reflect=1.-smoothstep(.044,.147,length(vec2((x+.213)*1.4,q*.7)));
    reflect+=1.-smoothstep(.035,.123,length(vec2((x-.325)*1.5,q*.72)));
    float gloss=smoothstep(.23,.94,shut)*mix(.37,.71,smoothstep(6.,17.,weight));

    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);
    result=mix(result,ink,max(core,ends*tip_fade*travel));
    if(donor) {
        // HIY13B supplies the original closing brush, ink reflections and
        // crease. Register that tiny region to the moving margin.
        vec2 shift=(native_y-center)*vec2(-axis.y,axis.x)/max(.00001,dot(axis,axis))/metric;
        vec2 donor_uv=uv+shift/iris_crop.zw+vec2(0.,.5);
        vec4 painted=textureLod(iris_patch,donor_uv,0.);
        float brush=step(.232,shut);
        float replace=brush;
        float underneath=smoothstep(-.20*weight,.34*weight,y-center);
        // The only highlights surrounded by ink are the original two
        // glints. Restrict their mask to their donor-space footprints.
        vec2 src_xy=((p+shift)-vec2(100.,0.))/vec2(.75,1.);
        vec2 s1=i==0?vec2(265.4,292.7):vec2(431.4,263.7);
        vec2 s2=i==0?vec2(290.2,286.1):vec2(462.,261.7);
        float d1=length((src_xy-s1)/vec2(6.9,4.4));
        float d2=length((src_xy-s2)/vec2(6.1,4.4));
        float gleam=1.-smoothstep(.7,1.08,min(d1,d2));
        float nib=max(gleam,1.-smoothstep(.21,.51,painted.g));
        float lower_fringe=1.-underneath*(1.-nib);
        painted.a*=mix(lower_fringe,1.,smoothstep(.744,.854,shut));
        // Match the translated brush in its own alpha. Eliminate the
        // procedural line behind the reflected ink before contact.
        float edge_side=abs(x-(i==0?.061:-.078));
        float seal=smoothstep(.63,.785,edge_side)*smoothstep(.16,.335,shut);
        vec3 ground=mix(source,pigment.rgb,max(seal,max(top,bottom)));
        ground=mix(ground,pigment.rgb,smoothstep(.735,.86,shut));
        result=mix(result,ground,replace);

        result=mix(result,painted.rgb,painted.a*brush);
    }

    if(!donor) {
        // Project the overhanging locks in front of the moving upper
        // stroke, including its very first narrow step.
        float fringe=1.-smoothstep(.45,.735,max(pigment.r,pigment.g));
        float front=fringe*(1.-smoothstep(.30,.72,depth));
        if(iris_fringe>0||984==576||984==1071) {
            front=1.-smoothstep(.24,.60,pigment.r);
        }
        float at_lash=1.-smoothstep(.14,.75,ink_edge/aa);
        vec3 bridge=mix(pigment.rgb,min(pigment.rgb,result),at_lash*(1.-smoothstep(.51,.93,front)));
        bool overlap=kob||984==195||984==196||984==197||984==201||984==464||984==537||984==469||984==470||984==476||984==477;
        if(overlap) {
            // A lock only appears below the brush after the brush has
            // travelled past it. Do not draw the antialiasing halo twice.
            float trail=1.-smoothstep(-.24,.30,(y-center)/weight);
            front*=mix(trail,1.,smoothstep(.18,.43,shut));
            float veil=smoothstep(.12,.38,shut);
            float contact=1.-smoothstep(.14,1.5,ink_edge/aa);
            bridge=mix(bridge,min(pigment.rgb,result),contact*(1.-veil));
        }

        result=mix(result,bridge,front);
    }
    // Tighten the last fibers against steeply sloped side locks. The
    // brush must disappear behind the hair even at the fully closed angle.

    float same=1.-smoothstep(.009,.06,distance(source,pigment.rgb));

    float below=smoothstep(.28,.66,(y-center)/max(1.,weight));
    // These five patches already contain the painted blush down to the
    // outer edge. Mixing in the open drawing would reintroduce old nibs.
    bool baked_cheek=984==546||984==547||984==550||984==552||984==1071;
    // Keep the open lash halo off the painted cheek.

    // Coloured light on the cheek, away from moving ink.

    if(!donor&&!baked_cheek){result=mix(result,source,same*below*smoothstep(.64,.92,depth));}
    float uncover=smoothstep(.0,.086+.135*smoothstep(.70,.99,wing),shut);

    return lf_follow(plate,(p-cg_sheet.xy)/cg_sheet.zw,chart.zw/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),vec2(-chart.w,chart.z)/(max(.00001,dot(chart.zw,chart.zw))*metric*cg_sheet.zw),mix(source,result,pigment.a*uncover),i,(point.x-b.x)/(b.y-b.x),y,center,.5*(curve.x+curve.y),radius,weight,shut);
}
uniform sampler2D perf_map : filter_linear, repeat_disable;
uniform vec4 perform_a;
uniform vec4 perform_b;
uniform vec4 perform_c;
// Five role weights on the existing lattice. Sheet UV and the ocular chart
// stay in source space, including the OTA offset. Shared vertices preserve
// all contacts between the radio, hands and the intersecting pairs of legs.
void vertex() {
	vec2 scene = cg_sheet.xy + UV*cg_sheet.zw + vec2(4.,.5);
	vec2 index_uv = (scene*.2+.5)/vec2(162.,244.);
	vec4 weights = textureLod(perf_map,index_uv,0.);
	float right_front = textureLod(perf_map,index_uv+vec2(0.,.5),0.).r;
	vec2 offset = perform_a.xy*weights.r+perform_a.zw*weights.g;
	offset += perform_b.xy*weights.b+perform_b.zw*weights.a+perform_c.xy*right_front;
	vec2 border = min(UV,1.-UV)*cg_sheet.zw;
	offset *= clamp(border/vec2(8.,15.),vec2(0.),vec2(1.));
	VERTEX += offset/cg_sheet.zw;
}
// The two ends of a lock range over different colours, including a
// dark contour, an intermediate shade and sometimes a rim light.
// Project that cross-section to the nib of the individual lock.
vec3 lf_tip(sampler2D art, vec3 dst, vec4 scale_origin, vec2 loc, float shut, vec3 line0, vec4 tip) {
    float depth=tip.y-line0.z;
    float t=(loc.y-line0.z)/depth;
    if(t<0. || t>1.06) {return dst;}
    float curve=(1.-t)*t*4.;
    float x0=mix(line0.x,tip.x,t)+curve*(tip.z-.024*depth);
    float x1=mix(line0.y,tip.x,t)+curve*(tip.z+.026*depth);
    float edge=min(loc.x-x0,x1-loc.x);
    if(edge < -1.38) {return dst;}
    float a=clamp((loc.x-x0)/max(1.2,x1-x0),.0,1.);
    float src=mix(line0.x+.31,line0.y-.31,a);
    vec2 q=(vec2(src,line0.z)+scale_origin.zw)/scale_origin.xy;
    vec3 lead=textureLod(art,q,0.).rgb;
    float contour=1.-smoothstep(.14,1.92,edge);
    lead*=1.-.107*contour*smoothstep(.01,.49,t);
    float gate=smoothstep(-1.19,.97,edge)*smoothstep(.0,.29,tip.y-loc.y+.20);
    gate*=smoothstep(.0,.24,t)*smoothstep(.013,.187,shut);
    // Preserve the travelling brush while the margin still touches it.
    gate*=max(smoothstep(.12,.37,shut),smoothstep(.076,.314,dst.r));
    return mix(dst,lead,gate*tip.w);
}
// Side of a face, in the cross section of a lock at a clean point of
// the temple. Lock x at y is independent of where the current lash lies.
vec3 lf_side(sampler2D art,vec3 dst,vec4 scale_origin,vec2 loc,float shut,vec4 edge,vec4 from) {
    float t=(loc.y-edge.y)/(edge.w-edge.y);
    float x=mix(edge.x,edge.z,t)+4.*(1.-t)*t*from.z;
    float d=(loc.x-x)*sign(from.w);
    if(t<-.04 || t>1.04 || d< -1.32 || d>abs(from.w)+1.) {return dst;}
    float width=smoothstep(-.97,1.2,d)*(1.-smoothstep(abs(from.w)-2.,abs(from.w)+1.,d));
    float mask=width*smoothstep(.0,.20,t)*(1.-smoothstep(.78,1.0,t));
    vec2 row=vec2(from.x+(loc.x-x),from.y);
    vec3 lead=textureLod(art,(row+scale_origin.zw)/scale_origin.xy,0.).rgb;
    float lift=smoothstep(.008,.224,shut);
    return mix(dst,lead,mask*lift);
}
vec3 lf_touch(sampler2D art,vec3 dst,vec4 scale_origin,vec2 loc,float shut,vec4 el,vec4 from) {
    vec2 d=loc-el.xy;
    d.x-=from.z*d.y;
    float r=length(d/el.zw);
    if(r>1.1) {return dst;}
    vec2 row=from.xy+d*vec2(.34,.21);
    vec3 lead=textureLod(art,(row+scale_origin.zw)/scale_origin.xy,0.).rgb;
    float weight=1.-smoothstep(.43,1.078,r);
    return mix(dst,lead,weight*smoothstep(.104,from.w,shut));
}
void fragment() {
	vec4 ink = textureLod(TEXTURE,UV,0.);
	vec2 landmark = cg_sheet.xy+UV*cg_sheet.zw;
	if (iris_crop.z>0. && iris_crop.w>0. && all(lessThan(abs(landmark-vec2(312.,181.)),vec2(61.,41.)))) {
		for (int i=0; i<cg_eye_count; i++) {
			float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
			if (shut>.0001) {
				ink.rgb = iris_local(TEXTURE,ink.rgb,landmark,i,shut);
                if(iris_slot==984 && i==1) {
                    vec4 lf_ref=vec4(1440.56274,1080.,550.10206,266.97182);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    ink.rgb=lf_tip(TEXTURE,ink.rgb,lf_ref,lf_at,shut,vec3(12.,24.18,35.),vec4(23.85,46.38,0.37,0.95));
                    ink.rgb=lf_tip(TEXTURE,ink.rgb,lf_ref,lf_at,shut,vec3(28.36,34.1,35.),vec4(35.32,42.65,0.07,0.95));
                    ink.rgb=lf_tip(TEXTURE,ink.rgb,lf_ref,lf_at,shut,vec3(39.,46.,36.),vec4(46.6,45.8,0.,0.95));
                }
                if(iris_slot==984 && i==0) {
                    vec4 lf_ref=vec4(1440.56274,1080.,505.10206,276.97182);
                    vec2 lf_at=UV*lf_ref.xy-lf_ref.zw;
                    ink.rgb=lf_tip(TEXTURE,ink.rgb,lf_ref,lf_at,shut,vec3(21.,33.96,33.),vec4(34.44,42.6,0.32,0.95));
                    ink.rgb=lf_tip(TEXTURE,ink.rgb,lf_ref,lf_at,shut,vec3(37.,40.,33.),vec4(42.1,41.8,0.02,0.95));
                }
			}
		}
	}
	COLOR = ink;
}
