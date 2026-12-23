"""Use the approved closed drawing when it has a registered eyelid stroke.
The CG and title use the same local coordinates; no derivative texture is written.
"""
from __future__ import annotations
from finish import replacement,TITLE,TITLE_SHA
from agenda import BROWSER,PINS,read,sha
import json

PAIRS={78:79,130:131,133:134,180:183,185:186}
PILOT=[1,9,44,45,47,75,78,79,89,90,91,100,101,107,130,131,133,134,
       157,160,165,180,183,185,186,203,211,214,221,233,236,237]
CLOSED="""
const ApprovedMedia := preload("res://motion/asset_io.gd")
const LASH_PAIR := @PAIRS@

func _lash_reference(card:Dictionary) -> void:
	var ref:Dictionary=LASH_PAIR.get(card.get("sha256",""),{})
	var lens:Texture2D=null
	var start:=Time.get_ticks_usec()
	if not ref.is_empty():
		lens=ApprovedMedia.texture(ref)
		if lens!=null and lens.get_size()!=Vector2(card.size[0],card.size[1]):
			lens=null
	_mat.set_shader_parameter(&"cg_original_lid",lens)
	_mat.set_shader_parameter(&"cg_has_lid",lens!=null)
	_detail.closed_brush=ref.id if lens!=null else ""
	_detail.lid_us=Time.get_ticks_usec()-start if lens!=null else 0

"""

# Local sample is confined to the aligned closed lash, without copying
# the original donor's eyebrows, cheek or expression lines across the face.
MOVE="""
    if (cg_has_lid) {
        vec2 ends=b.xy;
        float toward=cg_margins[i].z;
        if (style==2) { ends=vec2(77.,357.); }
        if (style==5) { ends=toward<0. ? vec2(88.,270.) : vec2(391.,572.); }
        if (style==6) { ends=toward<0. ? vec2(84.,303.) : vec2(471.,716.); }
        if (style==10) { ends=toward<0. ? vec2(120.,352.) : vec2(490.,729.); }
        float u_lid=smoothstep(ends.x-1.5,ends.x+5.,point.x)*(1.-smoothstep(ends.y-5.,ends.y+1.5,point.x));
        float vertical=y-center;
        if (style==10 && toward<0.) {
            u_lid*=smoothstep(125.,146.,point.x+min(0.,vertical)*.44);
        }
        float longitudinal=abs(vertical)/max(1.,weight);
        float narrow=1.-smoothstep(.64,1.03,longitudinal);
        if (style==5 && toward>0.) {
            // The alternative face has comic stress lines atop the eyelid.
            narrow=1.-smoothstep(.38,.59,longitudinal);
        }
        vec3 authored=nearby_ink(cg_original_lid,vec2(point.x,curve.w+vertical),i);
        // Remove uncovered skin outside the brush, not its narrow light streaks.
        float arc=1.-smoothstep(.28,.49,longitudinal);
        float mark=max(arc,1.-smoothstep(.50,.92,authored.r));
        float transfer=u_lid*narrow*mark*strength;
        float approach=smoothstep(.05,.30,shut);
        vec3 inherited=mix(out_rgb,authored,transfer);
        out_rgb=mix(mix(out_rgb,ink,lash*strength),inherited,approach);
    } else if (style==1 || style==3 || style==4 || style==7 || style==11 || style==12) {
        // Reuse the very same chart-dependent manual lash routine as the
        // approved matching title. No title highlight goes on other CGs.
        float lead=(2.*u-1.)*cg_margins[i].z;
        float taper=(1.-.31*wing*wing)*(1.-smoothstep(.82,1.06,wing));
        float depth=max(0.,mix(curve.y-curve.x,weight*taper,shut));
        vec3 original_brush=cg_title_lashes(out_rgb,point,depth,lead,shut,center,aa,weight,style);
        out_rgb=mix(out_rgb,original_brush,strength);
    } else {
        // Each other eligible eye supplies its own ink and warm edge.
        // Keep a narrow core through the edges. Avoid sampling the iris white.
        float x_lid=clamp(point.x,b.x,b.y);
        float close=smoothstep(.08,.66,shut);
        float tip=smoothstep(.48,1.,wing);
        float lip=smoothstep(.4,.98,wing);
        float core=.5*width*(1.-.22*lip*close);
        float fine=(1.-smoothstep(-aa,aa,abs(y-center)-core))*(1.-smoothstep(.87,1.02,wing));
        vec3 line_colour=nearby_ink(plate,vec2(x_lid,mix(curve.x,curve.y,.60)),i);
        float confidence=1.-smoothstep(.26,.53,max(max(line_colour.r,line_colour.g),line_colour.b));
        vec3 pigment=mix(ink,line_colour,confidence*(.45+.22*tip));
        float edge=(y-center)/max(.62,.5*weight);
        pigment*=1.+.13*tip*smoothstep(-.4,.84,edge);
        out_rgb=mix(out_rgb,pigment,mix(lash,fine,close)*strength*(1.-.11*tip));
    }"""


def bind(overlay,shader,linked,rows):
    assert sha(BROWSER)==PINS[BROWSER] and sha(TITLE)==TITLE_SHA
    published=read(BROWSER)['cg']
    pairs={}
    for active,mate in linked.items():
        first,second=(published[n-1] for n in [active,mate])
        a,b=(rows[n-1] for n in [active,mate])
        assert first['id']==a['id'] and second['id']==b['id'] and first['sha256']==a['sha256'] and second['sha256']==b['sha256']
        assert first['eligible'] and second['eligible'] and a['eyes']>0 and b['eyes']==0
        assert first['size']==second['size'] and a['size']==b['size']
        assert second['file']=='res://motion/assets/'+second['sha256']+'.blob'
        pairs[first['sha256']]={k:second[k] for k in ('id','file','sha256','eligible')}
    compact=json.dumps(pairs,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    overlay=replacement(overlay,'func bind_art(',CLOSED.replace('@PAIRS@',compact)+'func bind_art(')
    overlay=replacement(overlay,'\tvar pose: Array = card.get("people",[])','\t_lash_reference(card)\n\tvar pose: Array = card.get("people",[])')
    overlay=replacement(overlay,'Vector4(pad[0],pad[1],0.,0.)','Vector4(pad[0],pad[1],e.get("side",0.),0.)')
    title=TITLE.read_text('utf8')
    brush=title[title.index('float oval('):title.index('// Both Misaki paintings')]
    brush=brush.replace('oval(','cg_lash_oval(').replace('stroke(','cg_lash_stroke(')
    brush=brush.replace('vec3 paint_lashes(','vec3 cg_title_lashes(')
    brush=replacement(brush,'float center, float aa) {','float center, float aa, float weight, int style_id) {\n\tfloat joy=0.;')
    # The title renderer uses a smile ramp, which is not driven by an event.
    # Preserve its neutral value here.
    head,tail=shader.split('vec3 blend_fringe(',1)
    head=replacement(head,'uniform bool cg_wire;','uniform bool cg_wire;\nuniform bool cg_has_lid;\nuniform sampler2D cg_original_lid : source_color, filter_linear, repeat_disable;')
    head=replacement(head,'vec3 finish_eye(',brush+'vec3 finish_eye(')
    head=replacement(head,'\tout_rgb = mix(out_rgb,ink,lash*strength);',MOVE)
    return overlay,head+'vec3 blend_fringe('+tail


def runtime_probe(src,linked,rows):
    names={str(a):rows[b-1]['id'] for a,b in linked.items()}
    text=src.decode('utf8')
    text=replacement(text,'var total := 0','var total := 0\nconst PARTNERS := '+json.dumps(names,separators=(',',':')))
    text=replacement(text,'\t\tline.decode_ms=current.decode_ms',"""		line.decode_ms=current.decode_ms
		line.lid_reference=current.get("closed_brush","")
		line.lid_us=current.get("lid_us",0)
		expect(line.lid_reference==PARTNERS.get(str(n),""),mid+" registered lid source")""")
    return text.encode('utf8')

