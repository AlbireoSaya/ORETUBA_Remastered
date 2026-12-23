"""Check the actual dynamic/still preference buttons and the CG M hotkey."""
from win_probe import *
from overlay import read
if __name__=='__main__':
    source=original_gallery().split('func run_case()->void:',1)[0]+read('wingswitch.gdpart')
    options={}
    if len(sys.argv)>2:
        import re
        assert re.fullmatch('[a-zA-Z0-9_-]+',sys.argv[2])
        change=QA/'map'/(sys.argv[2]+'.pck')
        assert change.resolve(True)==change
        source=edit(source,'\tdata.merge({"mode":run_mode','\tif not ProjectSettings.load_resource_pack("'+change.as_posix()+'"):\n\t\tget_tree().quit(81)\n\t\treturn\n\tdata.change="'+digest(change)+'"\n\tdata.merge({"mode":run_mode')
        options['WFO_MOUNT']='1'
    result=run_case(sys.argv[1],'switch',source.encode(),105,extra=options)
    if options:assert result['change']==digest(change)
    assert result['checks'].get('released')
    print(result['modes'])
