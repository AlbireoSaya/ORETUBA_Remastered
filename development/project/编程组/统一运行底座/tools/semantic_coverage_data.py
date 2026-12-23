"""Read generated TJS *data literals*, never evaluate TJS code or a VM.

Used only for the already exported bundle/catalog interchange data. Unknown
expressions are explicit parse errors, not guessed values or skipped records.
"""
from __future__ import annotations
import re
_HEX=re.compile(r'[0-9A-Fa-f]{1,4}')
_KEY=re.compile(r'[A-Za-z_$][A-Za-z0-9_$]*|[0-9]+')
_NUMBER=re.compile(r'[+-]?(?:0[xX][0-9A-Fa-f]+|[0-9]+(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?)')


class LiteralError(ValueError):
    pass


class LiteralReader:
    def __init__(self, text: str, pos=0):
        self.text, self.pos, self.nodes = text, pos, 0

    def skip(self):
        s=self.text
        while self.pos<len(s):
            if s[self.pos].isspace(): self.pos+=1
            elif s.startswith('//',self.pos):
                end=s.find('\n',self.pos);self.pos=len(s) if end<0 else end+1
            elif s.startswith('/*',self.pos):
                end=s.find('*/',self.pos+2)
                if end<0: raise LiteralError('unterminated data comment')
                self.pos=end+2
            else: break

    def string(self):
        s=self.text;quote=s[self.pos];self.pos+=1;out=[]
        escapes={'n':'\n','r':'\r','t':'\t','b':'\b','f':'\f','v':'\v','0':'\0'}
        while self.pos<len(s):
            ch=s[self.pos];self.pos+=1
            if ch==quote:return ''.join(out)
            if ch!='\\':out.append(ch);continue
            if self.pos>=len(s):break
            ch=s[self.pos];self.pos+=1
            if ch=='x':
                m=_HEX.match(s,self.pos)
                if not m:raise LiteralError('invalid TJS hex escape')
                out.append(chr(int(m.group(),16)));self.pos+=len(m.group())
            elif ch=='u':
                # Some historical generators used JSON spelling. Preserve data
                # interpretation, but this reader makes no TJS loadability claim.
                part=s[self.pos:self.pos+4]
                if not re.fullmatch('[0-9A-Fa-f]{4}',part):raise LiteralError('invalid historical unicode data escape')
                out.append(chr(int(part,16)));self.pos+=4
            elif ch in ('\\','"',"'"):out.append(ch)
            elif ch in escapes:out.append(escapes[ch])
            else:raise LiteralError('unknown data escape '+repr(ch))
        raise LiteralError('unterminated data string')

    def value(self,depth=0):
        self.skip();self.nodes+=1
        if depth>96 or self.nodes>3000000:raise LiteralError('bounded data nesting/node limit')
        s=self.text;p=self.pos
        if p>=len(s):raise LiteralError('unexpected end of data')
        if s[p]=='(':
            # Historical byte-image generators split long strings using a
            # parenthesized sequence of string literals. Lookup, call and
            # arithmetic remain rejected.
            self.pos+=1;self.skip()
            if self.pos>=len(s) or s[self.pos] not in ('"',"'"):raise LiteralError('only parenthesized literal strings are accepted')
            parts=[self.string()]
            while True:
                self.skip()
                if self.pos<len(s) and s[self.pos]==')':self.pos+=1;return ''.join(parts)
                if self.pos>=len(s) or s[self.pos]!='+':raise LiteralError('nonliteral string concatenation')
                self.pos+=1;self.skip()
                if self.pos>=len(s) or s[self.pos] not in ('"',"'"):raise LiteralError('nonliteral concatenation operand')
                parts.append(self.string())
        if s[p] in ('"',"'"):return self.string()
        dictionary=s.startswith('%[',p)
        if dictionary or s[p]=='[':
            self.pos+=2 if dictionary else 1
            out={} if dictionary else []
            self.skip()
            if self.pos<len(s) and s[self.pos]==']':self.pos+=1;return out
            while True:
                self.skip()
                if dictionary:
                    if s[self.pos] in ('"',"'"):key=self.string()
                    else:
                        m=_KEY.match(s,self.pos)
                        if not m:raise LiteralError('nonliteral dictionary key at '+str(self.pos))
                        key=m.group();self.pos+=len(key)
                    self.skip()
                    if s.startswith('=>',self.pos):self.pos+=2
                    elif s.startswith(':',self.pos):self.pos+=1
                    else:raise LiteralError('missing data key separator at '+str(self.pos))
                    if key in out:raise LiteralError('duplicate data key '+str(key))
                    out[key]=self.value(depth+1)
                else:out.append(self.value(depth+1))
                self.skip()
                if self.pos>=len(s):raise LiteralError('unterminated data collection')
                if s[self.pos]==']':self.pos+=1;return out
                if s[self.pos]!=',':raise LiteralError('nonliteral collection expression at '+str(self.pos))
                self.pos+=1;self.skip()
                if self.pos<len(s) and s[self.pos]==']':
                    # Array trailing commas are not silently normalized: TJS
                    # can create an extra void slot, which changes denominators.
                    if not dictionary:raise LiteralError('ambiguous trailing comma in data array')
                    self.pos+=1;return out
        m=_NUMBER.match(s,p)
        if m:
            word=m.group();self.pos+=len(word)
            if word.lower().lstrip('+-').startswith('0x'):return int(word,16)
            return float(word) if any(c in word for c in '.eE') else int(word,10)
        for word,value in [('void',None),('null',None),('true',True),('false',False)]:
            if s.startswith(word,p) and (p+len(word)==len(s) or not (s[p+len(word)].isalnum() or s[p+len(word)]=='_')):
                self.pos+=len(word);return value
        raise LiteralError('nonliteral value at '+str(p)+': '+s[p:p+24])


def parse_at(text,pos):
    reader=LiteralReader(text,pos);value=reader.value();return value,reader.pos


def assigned_data(text,name):
    """Read known generated initial array/dict and literal push statements."""
    escaped=re.escape(name)
    match=re.search(r'(?m)^[ \t]*(?:var\s+|global\.)?'+escaped+r'\s*=(?!=)\s*',text)
    if not match:raise LiteralError('missing generated data '+name)
    value,_=parse_at(text,match.end())
    pushes=list(re.finditer(r'(?m)^[ \t]*(?:global\.)?'+escaped+r'\.push\s*\(',text))
    if pushes:
        if not isinstance(value,list):raise LiteralError('push target is not data array')
        for item in pushes:
            row,end=parse_at(text,item.end())
            if text[end:].lstrip()[:1]!=')':raise LiteralError('push includes executable expression')
            value.append(row)
    return value


def dictionary_assignments(text,name):
    """Read generated table['literal-key']=<literal> records, not functions."""
    pattern=r'(?m)^[ \t]*(?:global\.)?'+re.escape(name)+r'\s*\['
    result={}
    for match in re.finditer(pattern,text):
        key,end=parse_at(text,match.end())
        tail=re.match(r'\s*\]\s*=(?!=)\s*',text[end:])
        if not tail:continue
        value,_=parse_at(text,end+tail.end())
        if str(key) in result:raise LiteralError('duplicate generated table key '+str(key))
        result[str(key)]=value
    return result
