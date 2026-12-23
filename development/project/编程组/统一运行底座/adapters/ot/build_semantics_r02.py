"""Small U1 -> S2902 source overlay; U1 files and release ZIP stay unchanged."""
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent
def write(path,text):
    tmp=path.with_suffix(path.suffix+".tmp");tmp.write_text(text,encoding="utf-8");tmp.replace(path)

# Existing source-backed app-state pair: wiring only, not a rewritten setter.
for name in ["ot_source_app_state45_context_native.tjs","ot_source_app_state45_native.tjs","ot_source_app_state45_adapter.tjs"]:
    source=HERE.parents[2]/"原作忠实层/OT"/name
    target=HERE/"runtime"/name
    data=source.read_bytes();tmp=target.with_suffix(".tjs.tmp");tmp.write_bytes(data);tmp.replace(target)

bridge=(HERE/"runtime/ot_scene_bridge.tjs").read_text(encoding="utf-8")
needle='''        if (!OTK10Missing(control))
        {
            if (control == 1)'''
replacement='''        if (!OTK10Missing(control))
        {
            if (OTCallControllerReady == 1)
            {
                var action = OTCallControl(control, lastPc);
                if (action == 1)
                {
                    callStack = OTK10VMCallStack;
                    continue;
                }
                if (action == 2) return OTK10Status;
            }
            if (control == 1)'''
assert bridge.count(needle)==1
bridge=bridge.replace(needle,replacement)
bridge=bridge.replace('var message = OTK10ExceptionText(e);','var message = OTK10ExceptionText(e);\n            if (OTCallControllerReady == 1) OTCallReason = message;')
bridge='var OTCallControllerReady = 0;\n'+bridge
write(HERE/"runtime/ot_scene_bridge_r02.tjs",bridge)

adapter=(HERE/"adapter.tjs").read_text(encoding="utf-8")
adapter=adapter.replace('var storage = "" + path;','var storage = "" + path;\n    if (storage == "ot_scene_bridge.tjs") storage = "ot_scene_bridge_r02.tjs";')
adapter=adapter.replace('OTUMode != "voice-demand-probe" && OTUMode != "input-probe")',
                        'OTUMode != "voice-demand-probe" && OTUMode != "input-probe" && OTUMode != "system-family" && OTUMode != "config-family-probe" && OTUMode != "call-family-probe")')
adapter=adapter.replace('    OTUAttach();\n    return %[entry:',
                        '''    OTUAttach();
    OTUExec("ot_source_app_state45_context_native.tjs");
    OTK10SourceAppState45ContextInstall();
    OTUExec("ot_source_app_state45_native.tjs");
    OTUExec("ot_source_app_state45_adapter.tjs");
    OTUExec("ot_config_getter_data_r02.tjs");
    OTUExec("ot_config_getter_r02.tjs");
    OTConfigGetterInstall();
    OTUExec("ot_call_controller_r02.tjs");
    OTCallInstall(host, request);
    return %[entry:''')
adapter=adapter.replace('function OTUStart(host, request)','function OTUStartR01(host, request)')
adapter=adapter.replace('function OTUPoll(host)\n{','function OTUPoll(host)\n{\n    if (OTCallControllerReady == 1 && OTUMode != "voice-demand-probe") return OTCallPoll(host);')
adapter=adapter.replace('    OTUStopped = 1;','    OTUStopped = 1;\n    OTCallControllerReady = 0;')
adapter=adapter.replace('try { OTK10BgmBuffer.stop(); } catch (eBgm) { }',
                        'try { if (typeof OTK10BgmBuffer != "void" && OTK10BgmBuffer !== null) OTK10BgmBuffer.stop(); } catch (eBgm) { }')
adapter=adapter.replace('version:"ot-unified-r01"','version:"ot-unified-r02-s2902"')
adapter=adapter.replace('source_baseline:"R19-candidate", system_provider:"unavailable"','source_baseline:"U1-OT1+original-OT-request-guest9", system_provider:"OT-source-dispatcher-r02"')
new_start='''
function OTUStart(host, request)
{
    if (OTUMode == "call-family-probe")
    {
        OTUExec("ot_call_probe_data_r02.tjs");
        OTUExec("ot_call_probe_r02.tjs");
        return OTCallFamilyProbe(host);
    }
    if (OTUMode == "config-family-probe") return OTConfigGetterProbe(host);
    if (OTUMode != "system-family" && OTUMode != "first-scene-seam")
        return OTUStartR01(host, request);
    var result = OTK10LoadCatalogScene(1757735989);
    if (result != "waiting_input") throw new Exception("OTCALL_ROOT_ENTRY:" + result);
    for (var i = 0; i < 55; i++)
    {
        if (OTK10Status != "waiting_input" || OTK10Bundle.scene.module != "s01_01a.sob") break;
        OTK10RequestAdvance("s2902-first-scene-pending-token");
    }
    return OTUPoll(host);
}
'''
adapter=adapter.replace('UHRegisterAdapter(%[',new_start+'\nUHRegisterAdapter(%[',1)
write(HERE/"adapter-r02.tjs",adapter)
profile=json.loads((HERE/"profile-r01.json").read_text(encoding="utf-8"))
profile.update(version="r02-s2902",adapter="adapter-r02.tjs",request={"mode":"system-family"},timeoutMs=60000)
write(HERE/"profile-r02.json",json.dumps(profile,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"bridge_sha256":hashlib.sha256(bridge.encode()).hexdigest(),"adapter_sha256":hashlib.sha256(adapter.encode()).hexdigest()}))
