#!/usr/bin/env python3
"""Run Nauta's nauta_kit.py (unmodified) with our own arm list: 3 placements, 3 interleaved rounds, each round in a different order.

Usage: python3 -I rounds.py --kit /path/to/nauta_kit.py [--rounds N] [nauta_kit options...]
Only the kit's ARMS list is replaced; analyze.py reads the result JSON.
"""
import importlib.util, sys

ARM = {"nc28ub512": ["-ncmoe", "28", "-ub", "512"],
       "nc28ub2048": ["-ncmoe", "28", "-ub", "2048"],
       "nc27ub2048": ["-ncmoe", "27", "-ub", "2048"]}
ROUNDS = [("nc28ub512", "nc28ub2048", "nc27ub2048"), ("nc27ub2048", "nc28ub512", "nc28ub2048"), ("nc28ub2048", "nc27ub2048", "nc28ub512")]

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
