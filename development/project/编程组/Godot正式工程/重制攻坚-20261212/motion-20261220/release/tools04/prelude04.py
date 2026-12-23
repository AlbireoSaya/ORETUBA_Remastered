"""Narrow checks for the ten append-only GDScript adapters, not a Godot parser."""
import re
from context04 import f,policy,require

# Match source order. A comment inside a quoted string and a line of a triple-
# quoted string must not create executable indentation or a synthetic binding.
TOKENS=re.compile(r'''(?P<comment>\#[^\n]*)|(?P<string>"""(?:\\[\s\S]|(?!""")[^\\])*"""|''' +
                  r"""'''(?:\\[\s\S]|(?!''')[^\\])*'''|""" +
                  r''' "(?:\\[\s\S]|[^"\\\n])*"|'(?:\\[\s\S]|[^'\\\n])*')''',re.X)
BINDINGS={
    'PortraitHooks':'motion/actors/hooks.gd',
    'PortraitPages':'motion/actors/pages.gd'
}


def code(source):
    def token(match):
        if match.lastgroup=="comment":
            return ""
        s=match.group()
        if "\n" in s:
            return '"..."'+"\n"*s.count("\n")
        if re.fullmatch(r'"res://motion/actors/(?:hooks|pages)\.gd"',s):
            return s
        return '"..."'
    return TOKENS.sub(token,source.decode('utf-8-sig')).splitlines()


def check_one(key,original,raw):
    require(key in policy.CANDIDATES and raw.startswith(original),key)
    policy.guard_member("actors",key,raw)
    old=code(original)
    require(any(line.startswith(" ") for line in old) and
            not any(line.strip() and "\t" in line[:len(line)-len(line.lstrip(" \t"))] for line in old),
            "unexpected original indentation: "+key)
    new=code(raw[len(original):])
    for no,line in enumerate(new,len(old)+1):
        if line.strip():
            require("\t" not in line[:len(line)-len(line.lstrip(" \t"))],f"inconsistent indentation {key}:{no}")
    rows=[line.rstrip() for line in new]
    for var,path in BINDINGS.items():
        require(rows.count(f'const {var} := preload("res://{path}")')==1,"missing binding "+var+" "+key)
    header="func rerender(index: int) -> void:"
    require(rows.count(header)==1,"missing rerender "+key)
    head=rows.index(header)+1
    end=next((i for i in range(head,len(rows)) if rows[i] and not rows[i].startswith(" ")),len(rows))
    require(sum(s.strip()=="super.rerender(index)" for s in rows[head:end])==1,"missing super call "+key)


def check(parts,base):
    require(policy.CANDIDATES.keys()<=parts.keys() and set(BINDINGS.values())<=parts.keys(),
            "incomplete Prelude candidate binding")
    for key in policy.CANDIDATES:
        check_one(key,base[key],parts[key])
