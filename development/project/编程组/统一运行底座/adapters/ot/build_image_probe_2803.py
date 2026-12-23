"""Generate an isolated diagnostic adapter from frozen OT1, same public host."""
from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
base=HERE/'adapter.tjs';raw=base.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='aec6be361a36038e9d52214f2153c0111eb9d21ff6b352c0cfbe7c52389c76d4'
text=raw.decode('utf8').replace('function OTUStart(host, request)','function OTUStartOriginalImage(host, request)')
text=text.replace('OTUMode != "voice-demand-probe" && OTUMode != "input-probe")',
                  'OTUMode != "voice-demand-probe" && OTUMode != "input-probe" && OTUMode != "image-resource-probe")')
needle='    OTUAttach();\r\n    return %[entry:'
if needle not in text:needle=needle.replace('\r\n','\n')
assert text.count(needle)==1
text=text.replace(needle,'    OTUAttach();\n    OTUExec("ot_source_image_2803.tjs");\n    OTSourceImageInstall(host, request);\n    return %[entry:')
text=text.replace('version:"ot-unified-r01"','version:"ot-source-image-2803-r01"')
text=text.replace('source_baseline:"R19-candidate", system_provider:"unavailable"','source_baseline:"U1-OT1+original-image-consumers", system_provider:"not-in-resource-probe"')
text=text.replace('try { OTK10BgmBuffer.stop(); } catch (eBgm) { }','try { if(typeof OTK10BgmBuffer!="void" && OTK10BgmBuffer!==null) OTK10BgmBuffer.stop(); } catch(eBgm) { }')
start='''function OTUStart(host, request)
{
    if(OTUMode!="image-resource-probe")throw new Exception("OT_IMAGE_ISOLATED_PROBE_MODE_REQUIRED");
    OTUExec("ot_source_image_probe_2803.tjs");
    return OTSourceImageRunProbe(host,request);
}
'''
text=text.replace('UHRegisterAdapter(%[',start+'\nUHRegisterAdapter(%[',1)
(HERE/'adapter-image-2803-r01.tjs').write_text(text,encoding='utf8',newline='\n')
profile=json.loads((HERE/'profile-r01.json').read_text(encoding='utf8'))
profile.update(version='image-2803-r01',adapter='adapter-image-2803-r01.tjs',prepareHook={'path':'prepare_image_2803.py','function':'prepare'},timeoutMs=60000,
               request={'mode':'image-resource-probe','imageSemantics':{'enabled':True,'assets':['EC1_NAME','RULE000']}})
profile.pop('interactiveRequest',None)
profile['unsupported']=['cold ELG decoder','flags2 region pool','renderer/draw','story/route/AV acceptance']
profile['sourcePins'].extend([str(HERE/'resource-index-r02.json')])
(HERE/'profile-image-2803-r01.json').write_text(json.dumps(profile,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({'adapter_sha256':hashlib.sha256((HERE/'adapter-image-2803-r01.tjs').read_bytes()).hexdigest()}))
