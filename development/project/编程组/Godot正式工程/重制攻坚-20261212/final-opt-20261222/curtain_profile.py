"""Isolated measurements. The helper never modifies a shipping file."""
from paths import *
from overlay import edit
from opening_lab import marks as spans

def instrument(label,base):
    pk,h,_=pck()
    delta=pk.parse((QA/'map'/(base+'.pck')).read_bytes()) if base!='live' else {}
    src=pk.parse((GAME/PCK).read_bytes())|delta
    def mark(script,entries):
        k=script+'.gd'
        t=delta.get(k,src[k]).decode()
        for tag,needle in entries.items():
            line=next(r for r in t.splitlines()if r.strip().startswith(needle))
            indent=line[:len(line)-len(line.lstrip())]
            t=edit(t,line,indent+'print("PART ",Time.get_ticks_usec()," '+tag+'")\n'+line)
        delta[k]=t.encode()
    spans(src,delta)
    mark("formal/session",{"try":"if not _main_product_entry_enabled() or not prepare_shared_data()", "entrance":"var first:=preload(\"res://fast/entrance.gd\")","take":"first.collect()", "flow":"if not _prepare_full_scripts():","line_sfx":"if not ot_line_sound.configure(", "chapter":"if FastArchive.file_exists(root.path_join(_chapter01_script.FILE)):", "finish":"_ot_host = full_ot_host","done":"_ready = true"})
    mark("formal/ot_opening_movie",{"check":"var media_receipt:=", "after":"plan=media_receipt.plan","picture":"var result:bool=await _op_stage", "first_audio":"_started=true","quit":"_finish(\"cancelled\",_sequence_skip)"})
    mark("formal/player",{"begin":"var opening: Dictionary = {}", "receipt":"presentation_completed.emit(receipt.duplicate(true))","present":"_show_line(state, restored)"})
    safe_write(QA/'map'/(label+'.pck'),pk.encode(h,delta))
if __name__=='__main__':instrument(*sys.argv[1:])
