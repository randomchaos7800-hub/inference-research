"""runs the model's code against fixed tests. usage: code_test.py result.json. Each answer runs in its own python -I, no network (unshare -rn), 10 s, in an empty folder"""
import json,re,subprocess,sys,tempfile
T={"intervals":"""
a=[[5,7],[1,3],[2,4]]; b=[list(x) for x in a]
assert [list(x) for x in merge_intervals(a)]==[[1,4],[5,7]]; assert a==b
assert [list(x) for x in merge_intervals([])]==[]
assert [list(x) for x in merge_intervals([[1,2],[2,3]])]==[[1,3]]
assert [list(x) for x in merge_intervals([[1,10],[2,3],[4,5]])]==[[1,10]]
a=[[1,2],[2,9]]; merge_intervals(a); assert a==[[1,2],[2,9]]""",
"lru":"""
c=LRUCache(2); c.put(1,1); c.put(2,2); assert c.get(1)==1; c.put(3,3); assert c.get(2) is None and c.get(1)==1 and c.get(3)==3
c.put(1,10); c.put(4,4); assert c.get(3) is None and c.get(1)==10 and c.get(4)==4
z=LRUCache(0); z.put(1,1); assert z.get(1) is None""",
"duration":"""
for s,v in (("1h30m",5400),("45s",45),("2d4h",187200),("1d1h1m1s",90061),("0s",0)): assert parse_duration(s)==v,s
for s in ("","5","h","1m1h","1h1h","1x","1h 30m x","-1h","1.5h","1h30"):
    try: r=parse_duration(s)
    except ValueError: continue
    raise AssertionError((s,r))""",
"calc":"""
for s,v in (("1+2*3",7),("(1+2)*3",9),("-4+2",-2),("2*-3",-6),("8/4/2",1),("10-3-2",5)," -(2+3) * 2 ".strip() and ("-(2+3) * 2",-10),("1.5*2",3),("--2",2)): assert abs(calc(s)-v)<1e-9,s
for s in ("","1+","(1","1)","2 3","a","1**2"):
    try: r=calc(s)
    except ValueError: continue
    raise AssertionError((s,r))""",
"bugfix":"""
assert find_first([1,2,2,2,3],2)==1; assert find_first([],1)==-1; assert find_first([5],5)==0; assert find_first([1,3,5],4)==-1; assert find_first([1,3,5],5)==2; assert find_first([2,2],2)==0; assert find_first([1,3],0)==-1"""}
j=json.load(open(sys.argv[1])); out=[]
for r in j["code"]:
    m=re.findall(r"```(?:python|py)?\s*\n(.*?)```",r["text"],re.S); src=(m[-1] if m else r["text"])
    with tempfile.TemporaryDirectory() as d:
        open(d+"/t.py","w").write(src+"\n"+T[r["name"]]+"\nprint('PASS')\n")
        try: p=subprocess.run(["unshare","-rn",sys.executable,"-I","t.py"],cwd=d,capture_output=True,text=True,timeout=10); ok=p.stdout.strip().endswith("PASS"); e=(p.stderr.strip().splitlines() or [""])[-1][:140]
        except subprocess.TimeoutExpired: ok,e=False,"timeout"
    out.append(dict(name=r["name"],think=r["think"],passed=ok,error=e)); print(r["name"],"think" if r["think"] else "direct","PASS" if ok else "FAIL",e,"tokens",r["n"],r["finish"])
json.dump(out,open(sys.argv[1].replace("result.json","code_results.json"),"w"),indent=1)
