"""Review notes in original art coordinates. Only the transition seam moves."""
from contours import U, records, np

def cuts(table):
    def align(ids,side,points):
        for k in ids.split():
            entry=table.get('portrait:'+k)
            if entry is None:continue
            e=records(k)[side]
            x,y,w,h=e['rect']
            u=np.linspace(0,1,len(points))
            fitted=(np.interp(U,u,points)-y)/h
            assert fitted.min()>=-.38 and fitted.max()<.96,(k,side,fitted.min(),fitted.max())
            entry[side][0]=np.rint(fitted*1000.).astype(int).tolist()
    # The fitted angle edge ran across the top of the original outline.
    align('aki03g aki04g',0,[232,228,225,223,221,221,223,224,224,226,229])
    align('asu05g',0,[280,274,269,263,259,256,255,255,256,257,262])
    align('asu05g',1,[255,250,247,247,246,247,249,252,256,261,265])
    align('sak01h sak02h',0,[280,278,276,273,270,268,266,265,265,266,266])
    align('kan01b',0,[222,215,209,202,199,198,197,195,194,194,198])
    align('kan01b',1,[201,198,195,192,191,189,188,189,192,198,205])
    align('kaz01g kaz02g kaz03g',0,[197,197,196,195,195,195,196,198,198,199,201])
    align('kaz01g kaz02g kaz03g',1,[203,202,201,200,200,199,199,199,199,199,199])
    align('kaz01c kaz02c kaz03c',0,[196,196,196,196,196,196,197,199,199,201,202])
    align('kaz01c kaz02c kaz03c',1,[203,202,201,200,200,199,199,199,199,199,199])
    # Keep the end of the original eyebrow instead of an adjacent expression.
    align('eri01f',1,[281,281,281,280,279,277,275,273,272,273,276])
    align('hiy02c hiy07c hiy02d hiy07d',1,[268,268,267,266,265,265,265,266,267,267,268])
    align('bok01',0,[188.7,189.0,189.5,190.4,191.2,192.7,194,196,198,199,199.5])
    align('bok01',1,[199,198.8,197,194.8,193,190,188,187,187,187,187])
    align('aki01g aki02g',0,[235,231,226,222,220,219,219,219,219,222,223])
    align('aki01g aki02g',1,[219,216,212,210,208,208,208,210,212,214,217])
    align('har01g',0,[238,235,229,225,222,222,222,223,224,225,227])
    align('har02g',0,[245,239,236,233,231,229,229,230,232,232,234])
    align('har01g',1,[223,218,216,215,214,214,214,215,218,221,226])
    align('har02g',1,[229,224,222,221,221,221,222,223,224,227,232])
    align('hiy_c07x hiy_c22x',0,[370,365,359,354,349,345,343,341,341,342,348])
    align('hiy_c08x',0,[357,354,351,348,344,339,337,335,335,337,344])
    align('hiy_c08x hiy_c07x hiy_c22x',1,[286,278,271,263,258,255,255,258,261,263,267])
    align('sak01h sak02h',1,[248,246,243,241,240,239,238,237,237,237,238])
    align('kaz04g',0,[208,208,208,209,210,213,215,218,220,222,224])
    align('kaz04g',1,[251,250,249,248,248,248,248,249,250,251,252])
    align('extra_kaz_013_v60',1,[226,225,225,224,224,224,225,226,227,228,229])
    # Tight contact between brow and lash in the angry close-up.
    align('hiy_c07x hiy_c22x',0,[345,342,341,348,351,351,351,351,350,349,350])
    align('hiy_c07x hiy_c22x',1,[321,311,298,286,275,265,255,248,245,243,241])
    align('kaz04h',0,[223,223,225,226,228,230,231,233,236,239,241])
    align('asu03d asu04d',1,[209,212,215,216,217,218,219,220,220,221,222])
    align('asu07d asu08d',1,[211,211,211,212,212,212,212,212,212,212,212])
    align('hiy_c07x hiy_c22x hiy_c13x',0,[377,355,343,348,351,351,351,351,350,349,350])
    align('hiy_c13x',1,[321,311,298,286,275,265,255,248,245,243,241])
    align('extra_miy_002',0,[373,373,372,371,370,369.5,369,368,367.5,367,368])
    align('bok01a',0,[188.7,189.0,189.5,190.4,191.2,192.7,194,196,198,199,199.5])
    align('bok01a',1,[204,201,197,194.8,193,190,188,187,187,187,187])
    align('nar01f nar02f nar05f',0,[297,297,297,297,296.6,296.3,296,296,296.1,296.4,297])
    align('nar01f nar02f nar05f',1,[291,290,289,287,285,284,282,281,280,280,280])
    align('ten01d',0,[216,216,216,216,216,216,216,217,218,218,218])
    align('ten01d',1,[225,225,225,225,225,225,225,225,225,225,225])
    # The upper crease on the tightly shut eyes belongs to a different
    # expression. Sample below it when the two strokes are very close.
    for side,points in enumerate(([0,0,0,0,0,.05,.15,.27,.43,.54,.57],[.55,.47,.34,.26,.19,.11,.035,.02,0,0,0])):
        if 'portrait:ten01d' in table:
            table['portrait:ten01d'][side][2]=np.rint(1000*np.interp(U,np.linspace(0,1,11),points)).astype(int).tolist()
    # Only the front lock crosses the outer edge of this left eye.
    align('kaz04h',0,[221,221,222,222,223,225,228,231,235,239,243])
    # One expression has the same camera but the eyebrow rides 11-13
    # pixels lower. Scale each seam back to the measured native crop.
    align('hiy_c13x',0,[380,367,355,359,362,363,363,362,361,361,362])
    align('hiy_c13x',1,[332,322,309,297,286,276,266,259,256,254,252])
    align('hiy_c07l hiy_c22l',0,[389,372,366,367,369,369,369,369,369,369,369])
    align('hiy_c07l hiy_c22l',1,[349,346,338,330,322,315,308,303,298,294,291])
    align('hiy_c13l',0,[390,377,372,374,376,377,377,377,376,376,377])
    align('hiy_c13l',1,[356,353,345,337,329,322,315,310,305,301,298])
    align('hiy_c07s hiy_c22s',0,[393,382,378,378,379,379,379,379,379,379,379])
    align('hiy_c07s hiy_c22s',1,[362,359,354,348,342,337,332,328,325,322,320])
    align('hiy_c13s',0,[394,386,382,382,384,384,384,384,384,384,384])
    align('hiy_c13s',1,[367,364,359,353,347,342,337,333,330,327,325])
    return table
