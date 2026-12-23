"""Horizontal hair shadows and flare continuity in HIY04 and HIY06."""
import brow,marginal,forelocks
from positions import *

def sweep(b,n,i,box,lit,shade,edge):
    x0,y0,x1,y1=box
    p=forelocks.vec((x0,y0,x1,y1))
    b.code(n,i,"""        {
            vec4 rim="""+p+""";
            vec2 inside=min(loc-rim.xy,rim.zw-loc);
            if(min(inside.x,inside.y)>.0 && colour.r>.777) {
                vec4 shadow="""+forelocks.vec(edge)+""";
                float q=loc.x-shadow.x-(loc.y-shadow.y)*shadow.z;
                vec2 warp=vec2(.033,.047)*(loc-(rim.xy+rim.zw)*.5);
                vec3 bank0=textureLod(lf_art,("""+forelocks.vec(shade)+"""+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bank1=textureLod(lf_art,("""+forelocks.vec(lit)+"""+warp+panel.zw)/panel.xy,0.).rgb;
                vec3 bloom=mix(bank0,bank1,smoothstep(-shadow.w,shadow.w,q));
                float mask=smoothstep(.0,12.,inside.x)*smoothstep(.0,16.,inside.y);
                mask*=smoothstep(.777,.941,colour.r);
                colour=mix(colour,bloom,mask*free_top*.952);
            }
        }""")
def hiy(b,j):
    # The late-afternoon light brightens toward the ear on both poses.
    sweep(b,480,2,(31.,102.,168.,180.),(117.,105.),(49.,124.),(90.,119.,-.72,11.81))
    sweep(b,481,2,(37.,83.,167.,157.),(111.,92.),(48.,110.),(86.,106.,-.67,12.77))
    sweep(b,480,1,(54.,105.,162.,161.),(151.,150.),(49.,129.),(89.,125.,-.24,12.48))
    sweep(b,481,1,(48.,89.,155.,149.),(144.,120.),(48.,106.),(74.,111.,-.33,13.11))
    # The inner corner meets a warm shadow. These four donor points are
    # outside the ink, and are different in each of the four images.
    j.spot(481,1,(41.22,144.93),(13.78,8.73),(41.,153.),.014,.19,-1.09)
    j.spot(481,1,(34.76,156.04),(5.79,6.03),(41.,153.),.02,.23,.51)
    j.spot(480,1,(33.46,168.96),(7.05,10.19),(29.7,165.67),.022,.21,-1.59)
    j.spot(480,1,(43.23,168.69),(5.07,8.73),(31.3,165.4),.08,.26,-1.02)
    j.spot(481,2,(31.57,154.64),(6.59,10.43),(22.6,151.14),.005,.24,-1.67)
    j.spot(481,2,(40.15,144.32),(7.49,6.48),(31.17,140.84),.02,.23,-1.11)
    j.spot(480,2,(29.11,171.29),(8.36,11.83),(19.01,171.16),.025,.24,-1.59)
    j.spot(480,2,(38.62,160.89),(5.17,5.77),(18.04,167.35),.032,.273,-1.12)
    b.area(481,1,(125.66,103.52,17.35,8.85,115.38,96.12,.12,.985))
    b.lock(481,1,
       (90.47,114.28,76.,104.22,123.09,99.34,116.08,111.85),
       (115.21,127.12,90.,124.23,132.26,100.04,138.57,106.77),across=True)
    b.lock(480,1,(88.14,146.71,94.91,120.94,143.18,138.1,138.92,155.61),
        (96.23,114.12,73.22,110.26,120.37,94.38,131.86,109.55),across=True)
    for n,x,y in [(480,0.,0.),(481,2.,-16.)]:
        b.lock(n,2,
           (117.10+y,145.9+y,23.3+x,141.6+y,156.8+y,50.59+x,165.17+y,72.4+x),
           (150.91+y,157.28+y,22.37+x,161.6+y,166.91+y,40.85+x,172.11+y,57.3+x),
           (103.21+y,121.59+y,49.88+x,122.34+y,132.11+y,76.75+x,139.47+y,90.14+x),across=True)
    # Red companion strokes on the two rightmost crossings of HIY04.
    b.area(477,1,(118.67,117.33,16.1,7.94,114.,110.,-.235,.995),
           (139.18,113.3,11.52,5.38,142.08,120.05,-.147,.939))
    b.lock(477,1,(112.29,120.54,102.28,123.69,132.47,114.06,138.82,126.03))
    b.area(476,1,(123.,129.65,18.26,7.1,108.,117.4,-.186,.981))
    b.lock(476,1,(117.35,131.76,112.4,131.07,139.02,125.12,145.35,137.46))
    for n in [465,466]:
        b.lock(n,1,(78.65,91.37,119.,74.51,83.37,138.19,73.43,154.18),
               (115.02,124.5,115.71,110.9,117.25,132.55,111.12,145.86),
               (141.91,151.98,124.41,140.96,146.77,141.18,141.37,157.52))
    b.lock(467,1,(41.91,52.23,101.1,41.12,47.29,121.51,42.74,143.95),
        (67.28,75.81,98.45,66.34,72.64,109.33,66.83,122.82))
    b.area(467,1,(89.33,117.58,19.34,7.69,84.3,107.41,.417,.866))
    b.lock(468,1,(67.26,80.97,118.08,63.27,73.13,136.38,60.79,154.43),
        (101.38,109.51,123.45,98.88,105.32,138.5,98.66,155.66),
        (130.45,138.24,130.,129.76,134.53,149.93,128.37,166.14),
        (147.58,153.13,129.2,144.19,148.2,146.52,142.3,162.45))

def buildall():
    b,j=marginal.buildall()
    brow.wipe(b)
    hiy(b,j)
    return b,j
def compose(b,j):
    return marginal.sidelocks.prior()+b.entries()+marginal.reveal.relief()+j.edits()+marginal.lashes()+brow.continuous()
def edits():return compose(*buildall())