import json, sys
sys.path[:0]=["/home/dino/engines/strata-0235/src/terminal","/home/dino/engines/strata-0235/src/terminal/tools"]
import nemochonk_tokenizer as T
t = T.load_hf("/home/dino/models/nemochonk-strata-0235/tokenizer/tokenizer.json")
ref = json.load(open(sys.argv[1]))["tokenization_checks"]
ok = 0
for k, v in ref.items():
    for ps in (v["parse_special"],):
        ids = t.encode(v["text"], parse_special=ps)
        m = ids == v["ids"]; ok += m
        print(k, ps, len(ids), len(v["ids"]), "MATCH" if m else "DIFF")
print(ok, "/", len(ref))
