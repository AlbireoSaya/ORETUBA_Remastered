from pathlib import Path
import hashlib,json,wave
EXPECTED='ee05acfcc5dc0df7ab12da46b2d83ffa22a4140e8b143dc8824cf4f26945d60e'
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def validate(root):
    root=Path(root).resolve();manifest=root/'manifest-r03.json'
    if sha(manifest)!=EXPECTED:raise ValueError('SE exact-loop manifest drift')
    data=json.loads(manifest.read_text('utf-8'))
    if data['entry_count']!=122 or len(data['entries'])!=122:raise ValueError('SE exact-loop denominator drift')
    for row in data['entries']:
        if not 0<=row['loop_start_inclusive']<row['loop_end_exclusive']<=row['source_count']:raise ValueError('SE loop interval invalid')
        for name,expected in [(row['wav_name'],row['wav_sha256']),(row['sli_name'],row['sli_sha256'])]:
            path=(root/name).resolve()
            if not path.is_relative_to(root) or not path.is_file() or sha(path)!=expected:raise ValueError('SE exact-loop cache missing/mismatch:'+name)
        with wave.open(str(root/row['wav_name']),'rb') as wav:
            if (wav.getnframes(),wav.getframerate(),wav.getnchannels(),wav.getsampwidth())!=(row['source_count'],row['rate'],row['channels'],2):raise ValueError('SE exact PCM header mismatch')
        expected=f"LoopStart={row['loop_start_inclusive']}\nLoopLength={row['loop_length']}\n".encode('ascii')
        if (root/row['sli_name']).read_bytes()!=expected:raise ValueError('SE loop SLI interval mismatch')
    return {'schema':'s2905-exact-loop-cache-preflight/1','root':str(root),'manifest_sha256':EXPECTED,'resource_pairs':122,'sha_verified':True,'copied_media_bytes':0}
