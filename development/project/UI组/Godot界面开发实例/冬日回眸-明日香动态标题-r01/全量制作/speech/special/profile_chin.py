"""Keep the oblique exposed lower edge at the original height in the two outfits."""
from rim import settled
from polish import gate

def locked_chin():
    rows=settled()
    for key in ['portrait:sak01c','portrait:sak02c']:
        r=rows[key]
        r.update(lift=1.0, rest=.77,
                 top=gate(r,[(214,356),(225,345),(232,338),(244,335),(257,337),(278,351)]),
                 gate=gate(r,[(214,0),(225,.62),(232,.90),(239,.94),
                              (251,.85),(262,.83),(269,.72),(278,0)]))
    return rows
