#!/usr/bin/env python3
import sys
sys.path.insert(0, "/home/dino/work/tom-sfnx-inkling-20261222/src/front")
from tokenizer_inkling import InklingTokenizer

gguf = sys.argv[1]
out = sys.argv[2]
tok = InklingTokenizer(gguf)
prompts = [
    ("reason", "A bat and a ball cost $1.10 total. The bat costs $1.00 more than the ball. How much does the ball cost? Reason briefly, then give the answer."),
    ("code", "Write a Python function named fib that returns the nth Fibonacci number using a loop. Keep it under 15 lines."),
    ("fact", "What is the capital city of Australia? Answer in one sentence."),
    ("arith-17x23", "What is 17 times 23? Reply with the number only."),
    ("arith-precedence", "What is 7 + 8 * 2? Reply with the number only."),
    ("arith-percent", "What is 15 percent of 80? Reply with the number only."),
    ("arith-pow", "What is 2 to the power of 10? Reply with the number only."),
    ("arith-frac", "What is 1/2 + 1/3? Reply with a fraction in lowest terms."),
]
for name, text in prompts:
    ids = tok.encode_chat(
        [{"role": "user", "content": text}],
        reasoning_effort="none",
        add_generation_prompt=True,
    )
    path = f"{out}/{name}.ids"
    with open(path, "w") as f:
        f.write(",".join(str(i) for i in ids))
    print(f"{name} n={len(ids)} tail={ids[-6:]}")
