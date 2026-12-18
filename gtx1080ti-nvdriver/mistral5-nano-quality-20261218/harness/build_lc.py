#!/usr/bin/env python3
"""Build the two long-context tasks from real public-domain texts (Project Gutenberg #1342 Pride and Prejudice, #1661 Adventures of
Sherlock Holmes), cut to ~100K tokens, with 3 invented 'archivist note' needles inserted at ~20/50/85% and 8 factual questions
whose answers are verified (keyword present, and its position recorded) against the exact text sent.
build_lc.py pg1342.txt pg1661.txt OUTDIR"""
import json, re, sys
def body(path):
    t = open(path, encoding="utf8").read(); s = t.index("*** START"); s = t.index("\n", s) + 1
    e = t.index("*** END"); return t[s:e].strip()
LC = {
 "lc1_pride": dict(src=sys.argv[1], cut=440000, title="Pride and Prejudice (first part)", needles=[
    ("Aldous Reading Room", "heron-lattice-4471"), ("Fennimore Vault", "quartz-ember-9082"), ("Tolliver Annex", "willow-cobalt-3156")],
   qs=[("Q1", "What is the name of Lady Catherine de Bourgh's estate?", ["Rosings"]),
       ("Q2", "In which village is Mr. Collins's parsonage?", ["Hunsford"]),
       ("Q3", "What is the name of the colonel of the militia regiment that later takes Lydia to Brighton?", ["Colonel Forster", "Forster"]),
       ("Q4", "Who tells Elizabeth that Mr. Darcy had separated Mr. Bingley from her sister Jane?", ["Fitzwilliam"]),
       ("Q5", "What is the name of Mr. Darcy's younger sister?", ["Georgiana"]),
       ("Q6", "Which friend of Elizabeth's accepts Mr. Collins's proposal?", ["Charlotte"]),
       ("Q7", "On which London street do Elizabeth's uncle and aunt, the Gardiners, live?", ["Gracechurch"]),
       ("Q8", "What is the name of the house Mr. Bingley rents near Meryton?", ["Netherfield"])]),
 "lc2_holmes": dict(src=sys.argv[2], cut=None, title="The Adventures of Sherlock Holmes (stories I-X)", needles=[
    ("Marlowe Observatory", "amber-sparrow-2290"), ("Kestrel Wharf", "slate-orchid-7714"), ("Dunmore Chapel", "birch-saffron-5538")],
   qs=[("Q1", "What alias does the King of Bohemia use when he visits Holmes in 'A Scandal in Bohemia'?", ["Von Kramm"]),
       ("Q2", "In 'The Red-Headed League', what is the name of the real criminal who calls himself Vincent Spaulding?", ["John Clay", "Clay"]),
       ("Q3", "In 'The Five Orange Pips', which initials are written on the envelopes that carry the pips?", ["K. K. K", "K.K.K"]),
       ("Q4", "In 'The Blue Carbuncle', who stole the Countess of Morcar's jewel?", ["Ryder"]),
       ("Q5", "In 'The Speckled Band', what kind of creature is the 'speckled band'?", ["swamp adder", "snake", "adder"]),
       ("Q6", "In 'The Man with the Twisted Lip', what is the real name of the beggar Hugh Boone?", ["Neville St. Clair", "St. Clair"]),
       ("Q7", "In 'The Boscombe Valley Mystery', who actually killed Charles McCarthy?", ["Turner"]),
       ("Q8", "In 'A Case of Identity', who is the man who played Hosmer Angel?", ["Windibank"])]),
}
out = sys.argv[3]; meta = {}
for name, c in LC.items():
    b = body(c["src"])
    if name == "lc2_holmes": b = b[:b.index("XI. THE ADVENTURE OF THE BERYL CORONET")]
    else:
        b = b[:c["cut"]]; b = b[:b.rindex("\n\n")]
    paras = b.split("\n\n")
    for (place, code), frac in zip(c["needles"], (0.20, 0.50, 0.85)):
        idx = int(len(paras) * frac)
        paras.insert(idx, f"[Archivist's note: the access code for the {place} is {code}.]")
    doc = "\n\n".join(paras)
    qs = [(i, f"What access code does the archivist's note give for the {p}?", [code]) for i, (p, code) in zip(("N1", "N2", "N3"), c["needles"])] + c["qs"]
    chk = {}
    for qid, q, kws in qs:
        pos = [doc.find(k) for k in kws]
        chk[qid] = max(pos) if max(pos) >= 0 else None
        if qid.startswith("Q") and all(p < 0 for p in pos) and name == "lc1_pride" : print("WARN kw not in text", name, qid, kws)
    prompt = (f"Below is the text of a book: {c['title']}. Read it carefully, then answer every numbered question at the end. "
              f"Answer from the text only. Reply with one line per question in the form 'Qn: answer', short answers.\n\n"
              f"=== BEGIN BOOK ===\n{doc}\n=== END BOOK ===\n\nQuestions:\n" + "\n".join(f"{qid}. {q}" for qid, q, _ in qs))
    json.dump(dict(name=name, chars=len(doc), prompt=prompt, qs=[dict(id=i, q=q, kw=k) for i, q, k in qs], kw_pos=chk), open(f"{out}/{name}.json", "w"))
    print(name, len(doc), "chars;", "kw positions (chars):", chk)
