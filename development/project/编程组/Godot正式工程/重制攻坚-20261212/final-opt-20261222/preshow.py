"""Keep the clip program alive independently of the current actor and its parameters."""
import re
from overlay import edit,read

def install(src,new):
    k='formal/presentation_stage.gd'
    t=new.get(k,src[k]).decode()
    source,=re.findall(r'const CANVAS_CLIP_SHADER := """(.*?)"""',t,re.S)
    assert t.count('CANVAS_CLIP_SHADER')==2 and 'pc_color_word' in source
    new['fast/clip.gdshader']=source.encode()
    t=edit(t,'const CANVAS_CLIP_SHADER := """'+source+'"""','const CANVAS_CLIP_SHADER := preload("res://fast/clip.gdshader")')
    t=edit(t,'_canvas_clip_shader = Shader.new()\n\t\t\t_canvas_clip_shader.code = CANVAS_CLIP_SHADER','_canvas_clip_shader = CANVAS_CLIP_SHADER')
    new[k]=t.encode()
    shelf='fast/shelf.gd'
    new[shelf]=(new[shelf].decode()+'\n\n'+read('preshow.gdpart')).encode()
