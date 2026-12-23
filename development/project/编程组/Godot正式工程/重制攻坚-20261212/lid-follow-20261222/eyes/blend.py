"""Transfer the native crease pigment without the card's ivory undercoat."""
from donor import changes as base
def changes():
    edits=base()
    for a in edits:
        if 'float tip_cover=' not in a['after']:continue
        a['after']='''        // The donor above the margin is a reddish pen painted on
        // ivory. Transfer only the pen density to the face behind the
        // lashes. Its light undercoat cannot occlude a foreground lock.
        float rim_height=(center-y)/weight;
        float pen_area=smoothstep(.546,.991,rim_height);
        float clear_base=smoothstep(.184,.459,painted.g);
        float air=max(pen_area,clear_base*smoothstep(.38,.71,rim_height));
        air*=1.-gleam;
        float ink_density=clamp(.966-painted.g,.0,.487);
        float blush=smoothstep(.065,.181,painted.r-painted.g);
        float showing=smoothstep(.503,.729,ground.r);
        float skin_ink=ink_density*blush*showing;
        vec3 creased=max(vec3(0.),ground-skin_ink*vec3(.59,.96,.91));
        painted.rgb=mix(painted.rgb,creased,air);
        result=mix(result,painted.rgb,painted.a*brush);'''
    return edits
