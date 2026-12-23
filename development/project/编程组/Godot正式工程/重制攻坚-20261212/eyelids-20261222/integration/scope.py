"""Check local shader substitutions by removing provably inactive slot branches.

This is a lexical comparison, not a renderer. Unknown expressions are retained.
A conservative mismatch blocks evidence reuse, never silently expands the scope.
"""
import re
from functools import lru_cache


def match_end(text, start, left, right):
    assert text[start] == left
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == left) - (text[i] == right)
        if depth == 0:
            return i + 1
    raise ValueError('Unterminated ' + left)


def source_box(program, text):
    entry = {'soft_lids': 'finish_eye', 'paired': 'paired_eye'}.get(program, 'iris_local')
    start = text.index('vec3 ' + entry + '(')
    head = text.index('{', start)
    end = match_end(text, head, '{', '}')
    return text[:head + 1], text[head + 1:end - 1], text[end - 1:]


def split_level(expr, op):
    groups = []
    depth = 0
    begin = 0
    for pos, c in enumerate(expr):
        depth += (c == '(') - (c == ')')
        if not depth and expr.startswith(op, pos):
            groups.append(expr[begin:pos])
            begin = pos + len(op)
    return groups + [expr[begin:]]


def truth(expr, slot):
    """Ternary logic. Fold equality to the bound slot and boolean constants only."""
    while expr.startswith('(') and match_end(expr, 0, '(', ')') == len(expr):
        expr = expr[1:-1]
    if 'iris_slot' not in expr:
        return None
    for op, short in (('||', True), ('&&', False)):
        parts = split_level(expr, op)
        if len(parts) > 1:
            states = [truth(p, slot) for p in parts]
            if short in states:
                return short
            return None if None in states else not short
    found = re.fullmatch(r'iris_slot(==|!=)([1-9][0-9]*|0)', expr)
    if found:
        return (slot == int(found[2])) == (found[1] == '==')
    return None


@lru_cache(maxsize=32)
def tests(body):
    entries = []
    for m in re.finditer(r'\bif\s*\(', body):
        end = match_end(body, m.end() - 1, '(', ')')
        cond = re.sub(r'\s+', '', body[m.end():end - 1])
        if 'iris_slot' not in cond:
            continue
        tail = end
        while body[tail].isspace():
            tail += 1
        if body[tail] != '{':
            continue
        final = match_end(body, tail, '{', '}')
        if re.match(r'\s*else\b', body[final:]) or re.search(r'\belse\s*$', body[:m.start()]):
            continue
        entries.append((m.start(), final, cond))
    return entries


def simplify(body, slot):
    body = re.sub(r'//[^\n]*|/\*.*?\*/', ' ', body, flags=re.DOTALL)
    assert '#' not in body
    active = []
    pos = 0
    for begin, end, cond in tests(body):
        if begin >= pos and truth(cond, slot) is False:
            active.append(body[pos:begin])
            pos = end
    active.append(body[pos:])
    body = ''.join(active)

    def cheek(m):
        tail = re.sub(r'\s+', '', m[1])
        if not re.fullmatch(r'(iris_slot==[0-9]+)(\|\|iris_slot==[0-9]+)*', tail):
            return m[0]
        return 'baked_cheek=true;' if truth(tail, slot) else ''

    body = re.sub(r'\bbaked_cheek\s*=\s*baked_cheek\s*\|\|([^;]+);', cheek, body)
    return re.sub(r'\s+', ' ', body).strip()


def signatures(program, old, new, slots):
    import hashlib
    head, original, rest = source_box(program, old.decode())
    top, changed, tail = source_box(program, new.decode())
    assert (head, rest) == (top, tail), (program, 'outside eyelid function')
    assert 'if(shut>.0001)' in tail and 'void fragment()' in tail
    assert original.count('textureLod(') >= 1 or program == 'paired'
    tracked = {}
    for slot in slots:
        a = simplify(original, slot)
        b = simplify(changed, slot)
        if a != b:
            tracked[slot] = hashlib.sha256(b.encode()).hexdigest()
    return tracked
