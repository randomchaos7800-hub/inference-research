#!/usr/bin/env python3
"""Run Nauta's nauta_kit.py (unmodified) with a longer arm list: -ub 256/512/1024/2048, 3 interleaved rounds.

Usage: python3 -I sweep.py --kit /path/to/nauta_kit.py [nauta_kit options...]
The kit's own measurement code (server start, warm-up, 3x128 decode at empty context, prefill at depth,
2x64 decode at depth, OOM detection) runs as-is; only its ARMS list is replaced. Its closing summary
expects the 4-arm control/aa/test layout, so it is ignored here; analyze.py reads the result JSON.
"""
import importlib.util, sys

ROUNDS = [(512, 1024, 256, 2048), (2048, 256, 1024, 512), (1024, 512, 2048, 256)]

def main():
    argv = sys.argv[1:]
    if "--kit" not in argv:
        sys.exit("--kit PATH required")
    i = argv.index("--kit"); kit_path = argv[i + 1]; del argv[i:i + 2]
    rounds = ROUNDS
    if "--rounds" in argv:
        j = argv.index("--rounds"); n = int(argv[j + 1]); del argv[j:j + 2]; rounds = ROUNDS[:n]
    spec = importlib.util.spec_from_file_location("nauta_kit", kit_path)
    kit = importlib.util.module_from_spec(spec); spec.loader.exec_module(kit)
    kit.ARMS = [("ub%d" % ub, "round%d" % (r + 1), ["-ub", str(ub)]) for r, row in enumerate(rounds) for ub in row]
    print("arms:", [(a, r) for a, r, _ in kit.ARMS], flush=True)
    sys.argv = [kit_path] + argv
    kit.main()

if __name__ == "__main__":
    main()
