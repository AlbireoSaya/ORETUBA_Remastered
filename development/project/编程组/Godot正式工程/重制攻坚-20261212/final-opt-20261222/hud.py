"""Only update changed dialogue button styles. Keep replay, hover, focus,
tooltips, disability, favorites, choice-jump and hotkey bookkeeping live.
"""
from overlay import edit

def install(src,new):
    k='dialogue/dialogue_controls.gd'
    text=new.get(k,src[k]).decode()
    assert 'func set_selection(favorite:bool,mode:String)' in text
    text=edit(text,'var _night := true','''var _night := true
var _button_styles:Dictionary={}
var _marker_tone:=-1''')
    text=edit(text,'func configure(values:Dictionary) -> void:\n','''func configure(values:Dictionary) -> void:
	_button_styles.clear()
	_marker_tone=-1
''')
    text=edit(text,'\t\tvar ink:=Color.WHITE if dark else H.INK','''		# State changes include every source action and automatic wait.
		# The visual properties depend only on these three bits. A fresh
		# button, a palette change or a configuration refresh reapplies all.
		var style:=int(active)+2*int(dark)+4*int(b.text.is_empty())
		var id:=b.get_instance_id()
		if _button_styles.get(id,-1)==style:continue
		_button_styles[id]=style
		b.begin_bulk_theme_override()
		var ink:=Color.WHITE if dark else H.INK''')
    text=edit(text,'\t\tb.add_theme_stylebox_override("normal",normal)\n\t_buttons[1].icon',
        '\t\tb.add_theme_stylebox_override("normal",normal)\n\t\tb.end_bulk_theme_override()\n\t_buttons[1].icon')
    text=edit(text,'\t_marker.add_theme_color_override("font_color",Color.WHITE if _night else H.MUTED)',
        '''	if _marker_tone!=int(_night):
		_marker_tone=int(_night)
		_marker.add_theme_color_override("font_color",Color.WHITE if _night else H.MUTED)''')
    new[k]=text.encode()
