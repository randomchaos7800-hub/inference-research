#!/usr/bin/env python3
"""The --ram-gib the official Strata 0.2.35 launcher would pass for one GTX 1080 Ti right now (nemochonk_fit.launch_plan with live RAM). usage: ramarg.py Compact|Ultra"""
import sys, json
sys.path[:0] = ["/home/dino/engines/strata-0235/src/terminal", "/home/dino/engines/strata-0235/src/terminal/tools"]
from strata_control import nemochonk_fit as N, split_engine
total, avail = split_engine.ram_gib()
p = N.launch_plan(sys.argv[1], [{"index": 0, "vram_gb": 10.91, "compute_cap": "6.1"}], total, ram_available_gib=avail, dmtp5=None, dmtp5_path=None, vision=False, ctx=32768)
print(json.dumps(dict(total_gib=round(total, 2), avail_gib=round(avail, 2), args=p["args"], memory_args=p["memory_args"], mode=p["mode"], tier=p["tier"]), separators=(",", ":")), file=sys.stderr)
print(p["memory_args"][p["memory_args"].index("--ram-gib") + 1])
