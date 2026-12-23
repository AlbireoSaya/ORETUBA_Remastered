"""Follow-up fits after the 12-pose r03 gallery and story captures."""
from lines import insert
from fringe import anchors,Edge,fade
import tuck

def tuned(k):
    c=anchors(k)
    if k in (192,(192,8548)):
        df=(0,0) if k==192 else (3,3)
        c.edge(1,(25,17,81,55),[(36,51),(49,40),(56,35),(71,35),(79,36)],[
             [(24,20,28.2),(33.,26.3,33.5),(41.,33.1,38.3),(48.5,40.1,40.1)],
             [(24,33.,44.),(39,40.,46.),(50.3,47.1,47.1)],
             [(19,55.,58.),(30.,59.,61.),(34.8,62.4,62.4)],
             [(19,66.,78.),(28,70.8,78.4),(36.,78.1,78.1)]],
             extend=True,shift=df,matte=lambda x,y:fade(37.9,40.3,y+.496*(x-20))*(1.-fade(75.,81.,x-.6*(y-28))))
    if k in (196,197):
        df=(2,-7) if k==196 else (4,-7)
        c.edge(1,(24,8,70,46),[(34,29),(51,31),(60,35)],[
            [(12,13.2,23.7),(27,27.9,34.1),(37.2,38.,38.)],
            [(12,53.,60.8),(24,59.7,64.),(40.8,68.1,68.1)]],
            extend=True,shift=df,feather=3.6,
            matte=lambda x,y:fade(24.,27.,x-.11*(y-25.))*(1.-fade(63.,68.,x-.4*(y-20.))))
    if k==577:
        c.edge(2,(104,46,126,83),[(108,75),(106,62)],[
              [(47,110.9,128.2),(61,111.7,122.7),(72.,114.9,114.9)]],
              matte=lambda x,y:1.-fade(119.,126.,x+.28*(y-67.)))
        c.edge(4,(80,33,122,78),[(84,52),(94,69),(107,71)],[
             [(34,82.,89.8),(47.,80.1,80.1)],
             [(34,97.5,101.),(47.7,90.4,90.4)],
             [(34,106.4,125.4),(52.,99.4,112.6),(65.,91.1,91.1)]],
             matte=lambda x,y:1.-fade(115.,121.,x+.49*(y-44.)))
    if k==578:
        c.edge(1,(30,18,96,61),[(43,47),(63,52),(76,49),(92,37)],[
             [(19,20.,38.),(30,31.6,47.9),(41,44.9,54.6),(48.6,61.7,61.7)],
             [(19,37.,58.),(30,46.,62.2),(45.,67.2,67.2)],
             [(19,65.,76.1),(30.,74.8,84.),(41.1,89.3,89.3)]],
             matte=lambda x,y:fade(29.,35.,x-.43*(y-31.))*(1.-fade(86.,94.,x-.78*(y-34.))))
        c.edge(2,(63,24,152,69),[(74,54),(91,50),(103,44),(119,60),(136,47)],[
             [(25,65.1,84.1),(41.,72.9,85.6),(55.,88.7,88.7)],
             [(25,89.4,95.7),(34.3,96.9,96.9)],
             [(25,99.7,124.2),(36.,106.7,124.),(48.6,124.9,124.9)],
             [(25,129.9,151.),(31.6,134.,154.8),(43.2,151.,151.)]],
             matte=lambda x,y:1.-fade(144.,152.,x-.57*(y-34.)))
    return c

def retouch(rows):
    def replace(slot,anchor,start,end):
        hits=0
        for item in rows:
            if slot in item['slots'] and item['before']==anchor:
                assert start in item['after']
                item['after']=item['after'].replace(start,end)
                hits+=1
        assert hits==1,(slot,anchor)
    hair=' result=mix(result,fill.rgb,fringe);'
    replace(192,hair,' result=mix(result,fill.rgb,fringe);',""" if(iris_slot==192 && i<2) {
  fringe*=1.-smoothstep(-1.02,-.49,(y-center)/w);
 }
 result=mix(result,fill.rgb,fringe);""")
    replace(192,hair,'float coverage=mix(reveal_tip,1.,smoothstep(.15,.50,t));',
            'float coverage=1.-smoothstep(-1.02,-.47,depth_lock);')
    for s in (192,578):
        hit='        result=mix(result,bridge,front);'
        replace(s,hit,'float emerging=mix(swept_tip,1.,smoothstep(.16,.525,shut));',
                'float emerging=1.-smoothstep(-1.05,-.49,eyelash_at);')
    tear='    return mix(source,result,pigment.a*uncover);'
    for a,b in [
        ('float ry=hq.y-94.;','float ry=hq.y-94.;'),
        ('34.6+.693*ry+.00095*ry*ry','33.8+.731*ry+.00041*ry*ry'),
        ('float along=clamp((hq.y-70.)/28.,0.,1.);','float along=clamp((hq.y-70.)/16.,0.,1.);'),
        ('32.9+35.2*along-2.7*along*along','32.9+29.2*along-1.3*along*along'),
        ('56.8+10.8*along-2.3*along*along','56.8+5.8*along-1.8*along*along'),
        ('tip*=smoothstep(70.,79.,hq.y)*(1.-smoothstep(96.,99.,hq.y));',
         'tip*=smoothstep(70.,76.,hq.y)*(1.-smoothstep(84.,87.,hq.y));\n                tip*=1.-smoothstep(-1.08,-.49,(y-center)/weight);'),
        ('219.7+.158*dl+.0049*dl*dl','219.7+.432*dl+.0057*dl*dl'),
        ('255.2-.098*dl-.0017*dl*dl','255.2-.18*dl-.0019*dl*dl'),
        ('taper*=1.-smoothstep(77.,84.,hq.y);','taper*=1.-smoothstep(60.,65.,hq.y);\n                taper*=1.-smoothstep(-.97,-.46,(y-center)/weight);'),
        ('244.2-.138*dl-.0008*dl*dl','244.2-.062*dl+.00145*dl*dl'),
        ('result=mix(result,fore,taper*gate*(1.-sparkle));','result=mix(result,fore,taper*gate*(1.-sparkle));')]:
        replace(999,tear,a,b)
    rows+=[insert('basic',[577],'    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);',"""    if(iris_slot==577) {
        float side_end=smoothstep(.59,.91,wing)*smoothstep(.134,.476,shut);
        tip_fade*=1.-.955*side_end;
        core*=1.-.35*side_end;
    }"""),
           insert('paper',[578],'    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);',"""    if(iris_slot==578) {
        float side_end=smoothstep(.59,.91,wing)*smoothstep(.134,.476,shut);
        tip_fade*=1.-.95*side_end;
        core*=1.-.46*side_end;
    }""")]
    rows+=tuck.changes()
    return rows

def kobota(k):
    c=Edge(k)
    df=(0,0) if k==615 else (11,13)
    c.edge(1,(46,31,93,83),[(58,62),(79,60)],[
       [(32,50.,63.7),(55,58.7,67.8),(73.,70.4,70.4)],
       [(32,78.8,86.3),(50.8,91.,91.)]],shift=df)
    c.edge(1,(89,24,197,72),[(100,52),(132,55),(161,55),(188,60)],[
       [(25,103.,131.),(37,114.,132.4),(54.1,133.7,133.7)],
       [(25,140.,149.),(44.,149.,149.)],
       [(25,153.,177.),(38,164.,181.),(52.1,185.,185.)]],
       shift=df,matte=lambda x,y:fade(91.,97.,x-.62*(y-33.))*(1.-fade(184.,193.,x-.74*(y-40.))))
    c.edge(2,(61,25,189,66),[(79,50),(110,39),(134,52),(161,50),(180,61)],[
       [(26,64.,76.),(40.,63.,72.7),(55.,65.9,65.9)],
       [(26,97.5,103.),(44.,98.,98.)],
       [(26,112.8,122.4),(46.,112.5,112.5)],
       [(26,136.8,155.),(37.,137.7,149.3),(50.,139.2,139.2)],
       [(26,176.8,188.),(42.,176.4,185.),(61.,175.7,175.7)]],shift=df)
    return c