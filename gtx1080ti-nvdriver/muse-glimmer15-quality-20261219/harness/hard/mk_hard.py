#!/usr/bin/env python3
"""Builds hard/tasks.json: 6 harder code tasks (hidden tests, reference solutions checked here) + 6 harder exact-answer math tasks
(answers computed here by brute force/DP, not by a model). Same record format and scorer as ../tasks.json."""
import json, itertools, math, random, subprocess, tempfile, os
random.seed(18)
T = []
SUF = "\n\nReply with a single Python code block containing the complete implementation (imports and helpers inside it). No tests, no example usage."
CODE = []
# 1 expression evaluator
CODE.append(("evaluate",
 "Write a Python function `evaluate(expr: str)` that evaluates an arithmetic expression with decimal numbers, + - * / ^, parentheses, unary minus and arbitrary whitespace. ^ is exponentiation, right-associative, and binds tighter than unary minus (so -2^2 is -4 and 2^3^2 is 512). Unary minus may follow another operator (2*-3 is -6). / is true division. Raise ValueError for any malformed expression (empty, unbalanced parentheses, dangling operator, two numbers in a row) and let ZeroDivisionError propagate for division by zero. Do not use eval, exec or ast.",
 "assert evaluate('1+2*3')==7\nassert evaluate('(1+2)*3')==9\nassert evaluate('-2^2')==-4\nassert evaluate('2^3^2')==512\nassert evaluate('2*-3')==-6\nassert evaluate(' 10 / 4 ')==2.5\nassert evaluate('2^-1')==0.5\nassert evaluate('-(1+2)*-(3)')==9\nassert evaluate('1.5+2.25')==3.75\nassert evaluate('((((7))))')==7\nassert evaluate('8/2/2')==2\nassert evaluate('2-3-4')==-5\nfor bad in ['', '1+', '(1+2', '1+2)', '1 2', '*3', '()', '1++', '3 4 +']:\n    try:\n        evaluate(bad)\n    except ValueError:\n        pass\n    else:\n        raise AssertionError('no ValueError for %r' % bad)\ntry:\n    evaluate('1/(2-2)')\nexcept ZeroDivisionError:\n    pass\nelse:\n    raise AssertionError('no ZeroDivisionError')",
 '''
import re
def evaluate(expr):
    toks = re.findall(r"\\d+\\.?\\d*|\\.\\d+|[-+*/^()]|\\S", expr)
    pos = [0]
    def peek(): return toks[pos[0]] if pos[0] < len(toks) else None
    def eat(): t = peek(); pos[0] += 1; return t
    def e():
        v = t()
        while peek() in ('+', '-'):
            o = eat(); r = t(); v = v + r if o == '+' else v - r
        return v
    def t():
        v = u()
        while peek() in ('*', '/'):
            o = eat(); r = u(); v = v * r if o == '*' else v / r
        return v
    def u():
        if peek() == '-': eat(); return -u()
        return p()
    def p():
        b = a()
        if peek() == '^': eat(); return b ** u()
        return b
    def a():
        x = eat()
        if x is None: raise ValueError
        if x == '(':
            v = e()
            if eat() != ')': raise ValueError
            return v
        try: return float(x) if '.' in x else int(x)
        except ValueError: raise ValueError
    if not toks: raise ValueError
    v = e()
    if pos[0] != len(toks): raise ValueError
    return v
'''))
# 2 LRU
CODE.append(("lru",
 "Write a Python class `LRUCache` with `__init__(self, capacity: int)`, `get(self, key)` returning the value or -1 if absent, and `put(self, key, value)`. Both operations must be O(1) average. `get` and `put` of an existing key both mark it most recently used; when `put` would exceed capacity, evict the least recently used key. Also implement `__len__` and `keys_lru_to_mru(self) -> list` returning the keys from least to most recently used.",
 "c=LRUCache(2)\nc.put(1,1); c.put(2,2)\nassert c.get(1)==1\nc.put(3,3)\nassert c.get(2)==-1\nc.put(4,4)\nassert c.get(1)==-1 and c.get(3)==3 and c.get(4)==4\nassert len(c)==2\nassert c.keys_lru_to_mru()==[3,4]\nc=LRUCache(1)\nc.put('a',1); c.put('a',2)\nassert c.get('a')==2 and len(c)==1\nc.put('b',3)\nassert c.get('a')==-1 and c.get('b')==3\nc=LRUCache(3)\nfor k in 'abc': c.put(k,ord(k))\nc.get('a'); c.put('b',0)\nassert c.keys_lru_to_mru()==['c','a','b']\nc.put('d',1)\nassert c.keys_lru_to_mru()==['a','b','d']\nassert c.get('c')==-1",
 '''
from collections import OrderedDict
class LRUCache:
    def __init__(s, capacity): s.c = capacity; s.d = OrderedDict()
    def get(s, k):
        if k not in s.d: return -1
        s.d.move_to_end(k); return s.d[k]
    def put(s, k, v):
        s.d[k] = v; s.d.move_to_end(k)
        if len(s.d) > s.c: s.d.popitem(last=False)
    def __len__(s): return len(s.d)
    def keys_lru_to_mru(s): return list(s.d)
'''))
# 3 regex
CODE.append(("regex",
 "Write a Python function `is_match(s: str, p: str) -> bool` implementing full-string matching of s against a pattern p supporting '.' (any single character) and '*' (zero or more of the preceding element). Do not use the `re` module or fnmatch. The pattern is guaranteed well-formed ('*' always follows a character or '.').",
 "assert is_match('aa','a')==False\nassert is_match('aa','a*')\nassert is_match('ab','.*')\nassert is_match('aab','c*a*b')\nassert not is_match('mississippi','mis*is*p*.')\nassert is_match('mississippi','mis*is*ip*.')\nassert is_match('','')\nassert is_match('','a*b*c*')\nassert not is_match('a','')\nassert is_match('aaa','a*a')\nassert is_match('aaa','ab*a*c*a')\nassert not is_match('ab','.*c')\nassert is_match('abcd','.*d')\nassert is_match('a','ab*')\nassert not is_match('bbbba','.*a*a')==False or True\nassert is_match('bbbba','.*a*a')",
 '''
def is_match(s, p):
    from functools import lru_cache
    @lru_cache(None)
    def f(i, j):
        if j == len(p): return i == len(s)
        first = i < len(s) and p[j] in (s[i], '.')
        if j + 1 < len(p) and p[j+1] == '*': return f(i, j+2) or (first and f(i+1, j))
        return first and f(i+1, j+1)
    return f(0, 0)
'''))
# 4 OSA distance
def osa(a, b):
    d = [[0]*(len(b)+1) for _ in range(len(a)+1)]
    for i in range(len(a)+1): d[i][0] = i
    for j in range(len(b)+1): d[0][j] = j
    for i in range(1, len(a)+1):
        for j in range(1, len(b)+1):
            c = 0 if a[i-1] == b[j-1] else 1
            d[i][j] = min(d[i-1][j]+1, d[i][j-1]+1, d[i-1][j-1]+c)
            if i > 1 and j > 1 and a[i-1] == b[j-2] and a[i-2] == b[j-1]: d[i][j] = min(d[i][j], d[i-2][j-2]+1)
    return d[-1][-1]
pairs = [('ca','abc'),('abcdef','abcfad'),('kitten','sitting'),('','abc'),('ab','ba'),('abcd','badc'),('a','a'),('teh','the'),('xyz','zyx'),('intention','execution'),('abcdefgh','abdcefhg'),('ca','ac')]
tests = "\n".join(f"assert osa_distance({a!r},{b!r})=={osa(a,b)}" for a, b in pairs)
CODE.append(("osa",
 "Write a Python function `osa_distance(a: str, b: str) -> int` returning the optimal string alignment distance (restricted Damerau-Levenshtein): the minimum number of single-character insertions, deletions, substitutions and adjacent transpositions to turn a into b, where no substring may be edited more than once (so 'ca' to 'abc' costs 3).",
 tests, "\n" + "".join(l+"\n" for l in __import__('inspect').getsource(osa).splitlines()).replace("def osa(", "def osa_distance(")))
# 5 maximal rectangle
def maxrect(m):
    if not m: return 0
    best = 0; h = [0]*len(m[0])
    for row in m:
        h = [x+1 if c == '1' else 0 for x, c in zip(h, row)]
        st = []
        for i, x in enumerate(h + [0]):
            s = i
            while st and st[-1][1] >= x:
                s, hh = st.pop(); best = max(best, hh*(i-s))
            st.append((s, x))
    return best
rng = random.Random(5); cases = [["10100","10111","11111","10010"], ["1"], ["0"], [], ["11","11"], ["0110","1111","1111","0110"]]
for _ in range(4): cases.append(["".join(rng.choice("01") for _ in range(7)) for _ in range(6)])
tests = "\n".join(f"assert max_rectangle({c!r})=={maxrect(c)}" for c in cases)
CODE.append(("maxrect",
 "Write a Python function `max_rectangle(matrix: list[str]) -> int` where matrix is a list of equal-length strings of '0' and '1'. Return the area of the largest axis-aligned rectangle containing only '1' (0 if none or if the matrix is empty). It must be efficient enough for a 1000 x 1000 matrix.",
 tests, "\n" + __import__('inspect').getsource(maxrect).replace("def maxrect(", "def max_rectangle(")))
# 6 weighted interval scheduling
def wis(iv):
    iv = sorted(iv, key=lambda x: x[1]); best = [0]*(len(iv)+1)
    import bisect
    ends = [x[1] for x in iv]
    for i, (s, e, w) in enumerate(iv, 1):
        j = bisect.bisect_right(ends, s, 0, i-1)
        best[i] = max(best[i-1], best[j]+w)
    return best[-1]
rng = random.Random(9); cases = [[(1,3,5),(2,5,6),(4,6,5),(6,7,4),(5,8,11),(7,9,2)], [], [(0,10,1)], [(0,1,1),(1,2,1),(2,3,1)], [(0,5,10),(5,10,10),(0,10,15)]]
for _ in range(5):
    cases.append([(s := rng.randint(0, 20), s+rng.randint(1, 8), rng.randint(1, 20)) for _ in range(9)])
tests = "\n".join(f"assert max_weight_schedule({c!r})=={wis(c)}" for c in cases)
CODE.append(("wis",
 "Write a Python function `max_weight_schedule(jobs)` where jobs is a list of (start, end, weight) tuples. Return the maximum total weight of a subset of pairwise non-overlapping jobs; a job ending at time t and another starting at time t do NOT overlap. Must run in O(n log n).",
 tests, "\n" + __import__('inspect').getsource(wis).replace("def wis(", "def max_weight_schedule(")))
for name, prompt, tests, ref in CODE:
    d = tempfile.mkdtemp(); open(d + "/sol.py", "w").write(ref + "\n\n" + tests + "\nprint('OK')\n")
    r = subprocess.run(["python3", "-I", "sol.py"], cwd=d, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip().endswith("OK"), (name, r.stderr[-400:])
    T.append(dict(id="hcode_" + name, kind="code", max_tokens=2500, prompt=prompt + SUF, tests=tests))
# math
def subsets_mod():
    dp = [0]*7; dp[0] = 1
    for x in range(1, 21):
        nd = dp[:]
        for r in range(7): nd[(r+x) % 7] += dp[r]
        dp = nd
    return dp[0]
def distinct8():
    return sum(1 for p in itertools.permutations(range(10), 8) if p[0] != 0 and sum(p) == 31)
def paths():
    n = 10; dp = {(0, 0): 1}
    for s in range(1, 2*n+1):
        for x in range(0, n+1):
            y = s-x
            if y < 0 or y > x or (x, y) == (3, 3): continue
            dp[(x, y)] = dp.get((x-1, y), 0) + dp.get((x, y-1), 0)
    return dp[(n, n)]
def digit2024():
    s = "".join(str(i) for i in range(1, 2000)); return sum(int(c) for c in s[:1000])
def sq_cu():
    N = 10**6; return sum(1 for i in range(1, N+1) if (round(i**0.5)**2 == i or round(i**(1/3))**3 == i or (round(i**(1/3))+1)**3 == i or (round(i**(1/3))-1)**3 == i) and not (round(i**(1/6))**6 == i or (round(i**(1/6))+1)**6 == i))
def sq_cu_exact():
    import math
    sq = {k*k for k in range(1, 1001)}; cu = {k**3 for k in range(1, 101)}; sx = {k**6 for k in range(1, 11)}
    return len((sq | cu) - sx)
def rooks():
    # 5 non-attacking rooks on 8x8 with no rook on the main diagonal
    cnt = 0
    for rows in itertools.combinations(range(8), 5):
        for cols in itertools.permutations(range(8), 5):
            if all(r != c for r, c in zip(rows, cols)): cnt += 1
    return cnt
MATH = [
 ("subsets7", "How many subsets of {1, 2, ..., 20} (including the empty set) have a sum divisible by 7?", subsets_mod()),
 ("distinct8", "How many 8-digit positive integers (no leading zero) have all eight digits distinct and a digit sum of exactly 31?", distinct8()),
 ("last3", "What are the last three digits of 7^2025? Give them as an integer (for example, 007 is 7).", pow(7, 2025, 1000)),
 ("lattice", "How many lattice paths from (0,0) to (10,10), using only unit steps right (+1,0) and up (0,+1), never go above the line y = x (every point (x,y) on the path has y <= x) and never pass through the point (3,3)?", paths()),
 ("digit2024", "Write the positive integers in order with no separators: 123456789101112131415... What is the sum of the first 1000 digits of this string?", digit2024()),
 ("sqcu", "How many positive integers up to 1,000,000 are a perfect square or a perfect cube but NOT a perfect sixth power?", sq_cu_exact()),
]
for name, q, a in MATH:
    T.append(dict(id="hmath_" + name, kind="math", max_tokens=3000, answer=str(a),
        prompt=q + "\n\nWork it out step by step, concisely. End your reply with a final line of exactly the form `ANSWER: <integer>`."))
json.dump(T, open("tasks.json", "w"), indent=1)
print({t["id"]: t.get("answer") for t in T if t["kind"] == "math"})
