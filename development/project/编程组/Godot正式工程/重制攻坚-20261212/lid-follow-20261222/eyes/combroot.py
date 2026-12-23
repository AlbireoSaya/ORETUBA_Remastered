"""Earth-toned locks on HIY06. Root cross sections never meet eyelash ink."""
import veils
from positions import *
def buildall():
    b,j,v=veils.buildall()
    for n in [480,481]:
        b.parts[n,1]=[row for row in b.parts[n,1] if row[0]!='join']
    b.lock(480,1,(94.67,122.52,72.42,114.82,131.42,95.12,140.24,111.29),
            (100.36,111.27,98.88,111.57,119.55,113.15,127.1,132.9),across=True)
    b.lock(481,1,(80.89,99.28,89.75,97.32,105.17,106.47,110.81,118.91),across=True)
    for n,dx,dy in [(480,0.,0.),(481,2.,-16.)]:
        # The narrow lower strand should remain a single unbroken point.
        b.lock(n,2,(153.84+dy,162.7+dy,22.12+dx,161.71+dy,167.86+dy,39.39+dx,173.35+dy,58.94+dx),across=True)
    j.spot(480,1,(49.23,137.77),(5.1,4.27),(49.09,130.73),.042,.19,-.65,.97)
    j.spot(481,1,(45.11,151.17),(7.37,11.86),(41.,151.9),.115,.35,-1.18,.94)
    return b,j,v
def edits():return veils.compose(*buildall())