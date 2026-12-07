import json, random, sys, time, urllib.request
random.seed(7)
target = int(sys.argv[1])
subjects = ["The river","A farmer","The old bridge","Our committee","The orchestra","A small bakery","The library","The night train","A local school","The harbor"]
verbs = ["reported","noted","discussed","celebrated","reviewed","postponed","measured","repaired","announced","questioned"]
objs = ["the spring schedule","a change in water levels","the annual budget","new lighting on Main Street","the price of flour","an unusual bird sighting","the parking rules","a broken signal near the depot","the volunteer roster","the winter storm warning"]
def para(i):
    return " ".join(f"{random.choice(subjects)} {random.choice(verbs)} {random.choice(objs)} on day {i*7+j}." for j in range(6))
needles = {0.10: "The secret code for the blue door is 4817.",
           0.50: "The capital of the fictional country Varnell is Osterby.",
           0.90: "Marta's favorite tool is a brass caliper she calls Wren."}
n = int(target * 4.0 / len(para(0)))
paras = [para(i) for i in range(n)]
for frac, txt in sorted(needles.items(), reverse=True):
    paras.insert(int(len(paras) * frac), txt)
doc = "\n".join(paras)
q = ("Read the document above. Answer three questions, one per line, with just the answer:\n"
     "1. What is the secret code for the blue door?\n2. What is the capital of Varnell?\n"
     "3. What is Marta's favorite tool, and what does she call it?")
body = json.dumps({"messages": [{"role": "user", "content": doc + "\n\n" + q}], "max_tokens": 200, "temperature": 0,
                   "cache_prompt": False, "chat_template_kwargs": {"enable_thinking": False}}).encode()
t0 = time.time()
r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8099/v1/chat/completions", body,
                                                  {"Content-Type": "application/json"}), timeout=3600)
d = json.load(r); wall = time.time() - t0; t = d.get("timings", {}); u = d.get("usage", {})
print("prompt_tokens=%d prefill=%.1f tok/s (%.0f s) gen=%.1f tok/s wall=%.0f s" % (
    u.get("prompt_tokens", 0), t.get("prompt_per_second", 0), t.get("prompt_ms", 0) / 1000,
    t.get("predicted_per_second", 0), wall))
print("ANSWER:", (d["choices"][0]["message"].get("content") or "").strip().replace("\n", " | "))
