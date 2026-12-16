#!/usr/bin/env python3
# Builds tasks.json: 20 tasks (7 code with hidden tests, 7 math with exact answers, 6 needle summaries). Answers computed here, not by a model.
import json, math, random, itertools, glob, re
random.seed(12)
T = []
CODE = [
 ("ipv4", "Write a Python function `is_valid_ipv4(s: str) -> bool` that returns True only for a dotted-quad IPv4 address: exactly four decimal fields 0-255, no leading zeros (except a lone '0'), no spaces, no signs, digits only.",
  "assert is_valid_ipv4('192.168.1.1')\nassert is_valid_ipv4('0.0.0.0')\nassert is_valid_ipv4('255.255.255.255')\nassert not is_valid_ipv4('256.1.1.1')\nassert not is_valid_ipv4('01.2.3.4')\nassert not is_valid_ipv4('1.2.3')\nassert not is_valid_ipv4('1.2.3.4.5')\nassert not is_valid_ipv4('1.2.3.-4')\nassert not is_valid_ipv4(' 1.2.3.4')\nassert not is_valid_ipv4('1..3.4')\nassert not is_valid_ipv4('a.b.c.d')\nassert not is_valid_ipv4('1.2.3.4 ')"),
 ("roman", "Write two Python functions: `int_to_roman(n: int) -> str` for 1 <= n <= 3999 using standard subtractive notation, and `roman_to_int(s: str) -> int` as its inverse.",
  "assert int_to_roman(4)=='IV'\nassert int_to_roman(9)=='IX'\nassert int_to_roman(14)=='XIV'\nassert int_to_roman(1994)=='MCMXCIV'\nassert int_to_roman(3999)=='MMMCMXCIX'\nassert roman_to_int('MCMXCIV')==1994\nassert roman_to_int('XLII')==42\nassert all(roman_to_int(int_to_roman(i))==i for i in range(1,4000))"),
 ("intervals", "Write a Python function `merge_intervals(intervals)` that takes a list of [start, end] pairs (unsorted, possibly touching or nested) and returns the merged list of [start, end] lists sorted by start. Intervals that touch (end == next start) must be merged. Do not mutate the input.",
  "assert merge_intervals([[1,3],[2,6],[8,10],[15,18]])==[[1,6],[8,10],[15,18]]\nassert merge_intervals([[1,4],[4,5]])==[[1,5]]\nassert merge_intervals([])==[]\nassert merge_intervals([[5,6],[1,2],[2,3]])==[[1,3],[5,6]]\nassert merge_intervals([[1,10],[2,3],[4,5]])==[[1,10]]\nx=[[3,4],[1,2]]\nmerge_intervals(x)\nassert x==[[3,4],[1,2]]"),
 ("lcs", "Write a Python function `lcs(a: str, b: str) -> str` returning one longest common subsequence of a and b (any one if several exist). Use dynamic programming.",
  "r=lcs('AGGTAB','GXTXAYB'); assert r=='GTAB'\nassert lcs('','abc')==''\nassert lcs('abc','abc')=='abc'\nr=lcs('ABCBDAB','BDCABA'); assert len(r)==4\ndef issub(s,t):\n    it=iter(t); return all(c in it for c in s)\nassert issub(r,'ABCBDAB') and issub(r,'BDCABA')\nassert lcs('abc','def')==''"),
 ("duration", "Write a Python function `parse_duration(s: str) -> int` that converts strings like '1h30m15s', '45s', '2d', '1d2h3m4s' into total seconds. Units: d=86400, h=3600, m=60, s=1, each at most once and in that order, case-insensitive. Raise ValueError for an empty string, an unknown unit, a repeated or out-of-order unit, or a number without a unit.",
  "assert parse_duration('1h30m15s')==5415\nassert parse_duration('45s')==45\nassert parse_duration('2d')==172800\nassert parse_duration('1d2h3m4s')==93784\nassert parse_duration('1H')==3600\ndef bad(x):\n    try: parse_duration(x)\n    except ValueError: return True\n    return False\nassert bad('')\nassert bad('5x')\nassert bad('1s1s')\nassert bad('1s2m')\nassert bad('15')\nassert bad('h')"),
 ("flatten", "Write a Python function `flatten(d: dict, sep: str = '.') -> dict` that flattens nested dictionaries into one level with keys joined by `sep`. Non-dict values (including lists and empty dicts) are kept as leaf values; an empty nested dict is kept as a leaf value {}.",
  "assert flatten({'a':{'b':1,'c':{'d':2}},'e':3})=={'a.b':1,'a.c.d':2,'e':3}\nassert flatten({})=={}\nassert flatten({'a':{}})=={'a':{}}\nassert flatten({'a':{'b':[1,2]}})=={'a.b':[1,2]}\nassert flatten({'a':{'b':1}},sep='/')=={'a/b':1}"),
 ("toposort", "Write a Python function `toposort(graph: dict) -> list` where graph maps each node to a list of nodes it depends on (its prerequisites); nodes that appear only as prerequisites must also appear in the output. Return an order in which every node comes after all of its prerequisites. Raise ValueError if there is a cycle. Break ties alphabetically so the output is deterministic (always choose the alphabetically smallest available node).",
  "assert toposort({'a':['b','c'],'b':['c'],'c':[]})==['c','b','a']\nassert toposort({'x':[]})==['x']\nassert toposort({'a':['b']})==['b','a']\nassert toposort({'d':['b','c'],'b':['a'],'c':['a'],'a':[]})==['a','b','c','d']\ntry:\n    toposort({'a':['b'],'b':['a']}); raise SystemExit('no cycle error')\nexcept ValueError: pass\nassert toposort({})==[]"),
]
for name, prompt, tests in CODE:
    T.append(dict(id="code_"+name, kind="code", max_tokens=1200,
        prompt=prompt+"\n\nReply with a single Python code block containing the complete implementation (imports and helpers inside it). No tests, no example usage.", tests=tests))

def ways(total, coins):
    dp=[1]+[0]*total
    for c in coins:
        for i in range(c,total+1): dp[i]+=dp[i-c]
    return dp[total]
MATH = [
 ("change", "In how many different ways can you make exactly 100 cents using any number of pennies (1), nickels (5), dimes (10), quarters (25) and half-dollars (50)? Order does not matter.", ways(100,[1,5,10,25,50])),
 ("digitsum", "What is the sum of the decimal digits of 2^100?", sum(map(int,str(2**100)))),
 ("lcm", "What is the least common multiple of all the integers from 1 to 20?", math.lcm(*range(1,21))),
 ("count35", "How many integers from 1 to 5000 inclusive are divisible by 3 or by 5 but not by 15?", sum(1 for i in range(1,5001) if (i%3==0 or i%5==0) and i%15!=0)),
 ("zeros", "How many trailing zeros does 250! (250 factorial) have when written in decimal?", sum(250//5**k for k in range(1,5))),
 ("trains", "A freight train leaves a depot at 48 km/h. Three hours later a passenger train leaves the same depot on the same track at 84 km/h. How many kilometres from the depot does the passenger train catch the freight train?", 48*84*3//(84-48)),
 ("powmod", "What is the remainder when 7^2024 is divided by 13?", pow(7,2024,13)),
]
for name, q, a in MATH:
    T.append(dict(id="math_"+name, kind="math", max_tokens=1500, answer=str(a),
        prompt=q+"\n\nWork it out step by step, concisely. End your reply with a final line of exactly the form `ANSWER: <integer>`."))

# needle summaries: real prose from public repo docs, with made-up facts inserted
docs=sorted(glob.glob('/home/dino/work/strata-2card/docs/*.md'))
def paras(path):
    t=open(path,errors='ignore').read()
    return [p.strip() for p in t.split("\n\n") if len(p.strip())>200 and not p.strip().startswith(("|","```","#"))]
pool=[]
for d in docs: pool+= [(d,p) for p in paras(d)]
random.shuffle(pool)
NEEDLES = [
 (1500, [("The archive door at the Marlowe depot opens with the code 48213-Q.", "48213-Q")], "What is the code for the archive door at the Marlowe depot?"),
 (3000, [("Inspector Halloran's report states the bridge inspection was moved to the 19th of March.", "19th of March")], "What date was the bridge inspection moved to, according to Inspector Halloran's report?"),
 (3000, [("The colour of the spare key tag in drawer nine is teal.", "teal"), ("The ferry to Orcas leaves from pier 14.", "pier 14")], "What colour is the spare key tag in drawer nine, and from which pier does the ferry to Orcas leave?"),
 (6000, [("Per the steering note, the budget cap for the Juniper project is 731,000 dollars.", "731,000")], "What is the budget cap for the Juniper project?"),
 (6000, [("The night-shift supervisor at the Corvid plant is named Ysolde Brandt.", "Ysolde Brandt"), ("Sample tray Z-77 must be stored at minus 18 degrees.", "minus 18")], "Who is the night-shift supervisor at the Corvid plant, and at what temperature must sample tray Z-77 be stored?"),
 (12000, [("The wifi password for the east annex is lantern-4471-moss.", "lantern-4471-moss")], "What is the wifi password for the east annex?"),
]
for i,(ntok, needles, q) in enumerate(NEEDLES):
    out=[]; est=0; k=i*40
    while est < ntok:
        out.append(pool[k % len(pool)][1]); est += len(out[-1])//4; k+=1
    for j,(n,_) in enumerate(needles):
        pos = int(len(out)*(0.25+0.4*j+0.1*(i%3)))
        out.insert(min(pos,len(out)), n)
    text="\n\n".join(out)
    T.append(dict(id=f"needle_{i+1}_{ntok}", kind="needle", max_tokens=400, needles=[x[1] for x in needles],
        prompt="Below is a long document. Read it, then (1) summarize its main themes in two or three sentences, and (2) answer this question about a fact stated somewhere in it: "+q+"\n\nDOCUMENT:\n\n"+text+"\n\nNow give the summary and then the answer, labelled 'Summary:' and 'Answer:'."))
json.dump(T, open("tasks.json","w"), indent=1)
print(len(T), [ (t["id"], len(t["prompt"])) for t in T if t["kind"]=="needle"])
