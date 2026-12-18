#!/usr/bin/env python3
"""Run unmodified nauta_kit.py with 3 Strata chunk/ub arms x 3 interleaved rounds."""
import importlib.util, sys

ARM = {
    "ub256":  ["-ub", "256"],
    "ub512":  ["-ub", "512"],
    "ub1024": ["-ub", "1024"],
}
ROUNDS = [
    ("ub256", "ub512", "ub1024"),
    ("ub1024", "ub256", "ub512"),
    ("ub512", "ub1024", "ub256"),
]

def main():
    argv = sys.argv[1:]
    i = argv.index("--kit"); kit_path = argv[i + 1]; del argv[i:i + 2]
    rounds = ROUNDS
    if "--rounds" in argv:
        j = argv.index("--rounds"); n = int(argv[j + 1]); del argv[j:j + 2]; rounds = ROUNDS[:n]
    spec = importlib.util.spec_from_file_location("nauta_kit", kit_path)
    kit = importlib.util.module_from_spec(spec); spec.loader.exec_module(kit)
    kit.ARMS = [(a, "round%d" % (r + 1), ARM[a]) for r, row in enumerate(rounds) for a in row]
    print("arms:", [(a, r) for a, r, _ in kit.ARMS], flush=True)
    sys.argv = [kit_path] + argv
    kit.main()

if __name__ == "__main__":
    main()
