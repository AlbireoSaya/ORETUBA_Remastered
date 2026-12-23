"""Bound generated numeric data-array initializers for native TJS serialization.

Only lossless integer-array literals in declared data-only generated inputs are
extracted. Decoded text outside these literal spans is preserved unchanged.
This does not parse/translate source-game control or change its words/offsets.
"""
from pathlib import Path
import argparse,hashlib,json,mmap,re,struct,sys
sys.dont_write_bytecode=True
INTEGER=re.compile(r'[+-]?(?:0[xX][0-9a-fA-F]+|[0-9]+)\Z')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):
 p=Path(p);return {'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size}
def literal_arrays(text):
 """Scan bracket spans while excluding quoted strings and both comment forms."""
 stack=[];i=0
 while i<len(text):
  ch=text[i]
  if ch in ('"',"'"):
   quote=ch;i+=1
   while i<len(text):
    if text[i]=='\\':i+=2;continue
    if text[i]==quote:i+=1;break
    i+=1
   else:raise ValueError('UNTERMINATED_DATA_STRING')
   continue
  if text.startswith('//',i):
   end=text.find('\n',i);i=len(text)if end<0 else end+1;continue
  if text.startswith('/*',i):
   end=text.find('*/',i+2)
   if end<0:raise ValueError('UNTERMINATED_DATA_COMMENT')
   i=end+2;continue
  if ch=='[':stack.append(i)
  elif ch==']':
   if not stack:raise ValueError('UNBALANCED_DATA_BRACKET')
   start=stack.pop();body=text[start+1:i]
   tokens=[x.strip()for x in body.split(',')]
   if tokens and all(INTEGER.fullmatch(x)for x in tokens):yield start,i+1,tokens
  i+=1
 if stack:raise ValueError('UNBALANCED_DATA_BRACKET')
def transform(text,identity,chunk_size=512):
 if not 32<=chunk_size<=1024:raise ValueError('BOUNDED_INTEGER_CHUNK_SIZE_REQUIRED')
 prefix='ProductNativeData_'+identity[:16]+'_'
 if prefix in text:raise ValueError('GENERATED_HELPER_NAME_COLLISION')
 spans=sorted((a,b,t)for a,b,t in literal_arrays(text)if len(t)>chunk_size)
 if any(spans[i][1]>spans[i+1][0]for i in range(len(spans)-1)):raise ValueError('NESTED_NUMERIC_TRANSFORM_CONFLICT')
 output=[];functions=[];names=[];proof=[];cursor=0
 for number,(start,end,tokens)in enumerate(spans):
  name=prefix+str(number);names.append(name);parts=[]
  for index in range(0,len(tokens),chunk_size):
   child=name+'_c'+str(index//chunk_size);names.append(child);parts.append(child)
   functions.append('function '+child+'() { return ['+','.join(tokens[index:index+chunk_size])+']; }\n')
  body=['function '+name+'() { var result=[]; var piece; var i;']
  for child in parts:body.append('piece='+child+'(); for(i=0;i<piece.count;i++) result.push(piece[i]);')
  body.append('return result; }\n');functions.append('\n'.join(body))
  output.extend([text[cursor:start],name+'()']);cursor=end
  canonical=','.join(tokens)
  proof.append({'start_character':start,'end_character':end,'integers':len(tokens),'chunks':len(parts),
   'original_literal_sha256':hashlib.sha256(text[start:end].encode('utf-8')).hexdigest(),
   'ordered_integer_tokens_sha256':hashlib.sha256(canonical.encode('ascii')).hexdigest(),
   'new_token_sequence_equal':','.join(t for j in range(0,len(tokens),chunk_size)for t in tokens[j:j+chunk_size])==canonical})
 output.append(text[cursor:])
 # Definitions are initialized by the native script's ordinary declaration
 # mechanism before its top-level data statement, just like normal functions.
 bounded=''.join(functions)+''.join(output)+'\n'
 bounded+='\n'.join('delete global.'+name+';'for name in names)+'\n'
 return bounded,{'schema':'bounded-native-data-transform/1','input_utf8_sha256':hashlib.sha256(text.encode('utf-8')).hexdigest(),
  'chunk_size':chunk_size,'transformed_arrays':proof,'generated_helpers':len(names),
  'all_original_integer_tokens_preserved':all(p['new_token_sequence_equal']for p in proof),
  'outside_literal_spans_unchanged':True,'source_game_control_rewritten':False,
  'runtime_equivalence':'must compare actual original and bounded initializer outputs before runtime binding'}
def audit_bytecode(path,fixed_identity=None):
 """Read the documented native serialization widths; never execute a blob."""
 with Path(path).open('rb')as source:
  with mmap.mmap(source.fileno(),0,access=mmap.ACCESS_READ)as data:
   return _audit_bytecode_view(data,path,fixed_identity)
def _audit_bytecode_view(b,path,fixed_identity):
 i32=lambda p:struct.unpack_from('<i',b,p)[0]
 if b[:8]!=b'TJS2100\0'or i32(8)!=len(b):raise ValueError('UNRECOGNIZED_NATIVE_BYTECODE')
 off=20;arrays={}
 for name,size in [('byte',1),('short',2),('integer',4),('int64',8),('real',8)]:
  n=i32(off);off+=4;arrays[name]=n;off+=(n*size+3)//4*4
 n=i32(off);off+=4;arrays['string']=n
 for _ in range(n):length=i32(off);off+=4+(length*2+3)//4*4
 n=i32(off);off+=4;arrays['octet']=n
 for _ in range(n):length=i32(off);off+=4+(length+3)//4*4
 area=12+i32(16)
 if b[area:area+4]!=b'OBJS':raise ValueError('NATIVE_OBJECT_TABLE_MISSING')
 count=i32(area+12);off=area+16;contexts=[]
 for _ in range(count):
  if b[off:off+4]!=b'TJS2':raise ValueError('NATIVE_CONTEXT_TAG_MISSING')
  length=i32(off+4);p=off+8+48;positions=i32(p);p+=4+positions*8
  words=i32(p);p+=4+(words*2+3)//4*4;data=i32(p)
  contexts.append({'data_area':data,'code_words':words})
  # Native object length excludes its leading TJS2 tag and length word.
  off+=length+8
 # The frozen native writer/reader use signed int16 for data references and
 # pool indices. Conservatively refuse oversized contexts before execution.
 # Total code length is int32. Only operands/relative jump distances are
 # serialized int16; a long straight-line data initializer is not itself an
 # invalid jump. Runtime execution/equivalence remains an independent check.
 compatible=all(x['data_area']<=32767 for x in contexts)and all(n<=32767 for n in arrays.values())
 identity=fixed_identity if fixed_identity is not None else pin(path)
 if identity.get('bytes',len(b))!=len(b):raise ValueError('NATIVE_FIXED_OBJECT_SIZE_DRIFT')
 reasons=[]
 if any(x['data_area']>32767 for x in contexts):reasons.append('SIGNED_INT16_DATA_AREA_REFERENCE_OVERFLOW_RISK')
 if any(n>32767 for n in arrays.values()):reasons.append('SIGNED_INT16_CONSTANT_POOL_INDEX_OVERFLOW_RISK')
 return {'schema':'native-data-layout-audit/1','bytecode':identity,'constant_arrays':arrays,
  'contexts':contexts,'object_count':count,'data_and_pool_reference_width_compatible':compatible,
  'risk_codes':reasons,'metadata_only':fixed_identity is not None,
  'full_sha_reused_from_fixed_proof':fixed_identity is not None,
  'runtime_execution_verified':False}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True)
 p.add_argument('--input-sha256',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 if sha(a.input)!=a.input_sha256:raise ValueError('FIXED_GENERATED_DATA_PIN_DRIFT')
 roots=(Path(r'E:\ZCode Workspace\Galgame'),Path(r'D:\E盘暂存\codex借用'))
 if not any(a.input.resolve().is_relative_to(r)for r in roots):raise ValueError('DATA_INPUT_OUTSIDE_PROJECT_OR_BORROWED')
 if not a.out.is_absolute()or not a.out.resolve().is_relative_to(roots[1]):raise ValueError('FRESH_BORROWED_OUTPUT_REQUIRED')
 text=a.input.read_bytes().decode('utf-8');bounded,proof=transform(text,a.input_sha256)
 a.out.mkdir();(a.out/'bounded-data.tjs').write_bytes(bounded.encode('utf-8'))
 proof.update(input=pin(a.input),output=pin(a.out/'bounded-data.tjs'),transformer=pin(Path(__file__)))
 with(a.out/'transform-proof.json').open('x',encoding='utf-8')as f:json.dump(proof,f,ensure_ascii=False,indent=2);f.write('\n')
 print(json.dumps({'output':proof['output'],'proof':pin(a.out/'transform-proof.json'),
  'arrays':len(proof['transformed_arrays']),'helpers':proof['generated_helpers']},ensure_ascii=False))
if __name__=='__main__':raise SystemExit(main())
