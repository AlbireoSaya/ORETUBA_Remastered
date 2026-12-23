"""Only blend to the unmodified cheek after the live lower-lash AA footprint ends."""
import source as b

def apply(out):
    key=b.PREFIX+'paired.gdshader'
    text=out[key].decode()
    for old,new in [
        ('float retain=smoothstep(edge_y-3.6,edge_y+2.3,px.y);','float retain=smoothstep(edge_y+1.68,edge_y+5.3,px.y);'),
        ('smoothstep(edge_y-.42,edge_y+1.46,px.y)','smoothstep(edge_y+1.09,edge_y+1.9,px.y)'),
        ('remove*=1.-turn_side;', '''float temple=i==0?1.-smoothstep(162.9,166.03,px.y):1.-smoothstep(189.4,194.3,px.y);
  remove*=1.-turn_side*temple;'''),
        ('float cap=1.-smoothstep(161.76,167.11,px.y);','float cap=1.-smoothstep(162.68,165.32,px.y);'),
        ('detail*=mix(side,1.,smoothstep(.835,.972,t));','detail*=mix(side,1.,smoothstep(.73,.89,t));')]:
        assert text.count(old)==1,old
        text=text.replace(old,new)
    out[key]=text.encode()
