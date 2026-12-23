"""Bind independently verified old R writer profiles to bytes read exactly once per run."""
from pathlib import Path
import hashlib, json
# The original R3003 capture used a single source world sharing state.memory.
# Other files, including new saves, follow the ordinary v3 identity contract.
LEGACY={
    'fcf70a32f0e39ef9fc90144ab3d43f33167a6ab1e9269c96e12cb99b511ed6a7':81144,
    '55bb48531bf12f69cdefb18516f1834f68da4a0697b5ceccbedb0f1c53206c9f':80701,
}
def storage(file):
    s=file.resolve().as_posix()
    return 'file://./'+s[0].lower()+s[2:]
def prepare(runtime,request):
    slot=request.get('legacySlotPath')
    proof=None
    if slot:
        file=Path(slot).resolve(strict=True)
        if file.stat().st_size in LEGACY.values():
            with file.open('rb') as stream: data=stream.read(max(LEGACY.values())+1)
            digest=hashlib.sha256(data).hexdigest()
            if LEGACY.get(digest)==len(data):
                copy=runtime/'r-verified-slot.bin'
                with copy.open('xb') as f:f.write(data)
                proof=(storage(file),storage(copy),digest)
    config=runtime/'r-slot-proof.tjs'
    args=','.join(json.dumps(v,ensure_ascii=False) for v in proof) if proof else ''
    config.write_text('RSSRBindVerifiedSlot('+args+');\n',encoding='utf8')
    return {'resourceRoots':{'rSlotProof':str(runtime)}}

