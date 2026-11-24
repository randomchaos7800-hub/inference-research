"""Load scenarios from a directory of python modules, or one file, with the 2026-10-20 shape:

    BASE   = [(regex, output, exit_code), ...]      optional; module-local healthy base state (else core's)
    SCEN   = {"name": dict(turns=[...], fixtures=[...], fixed_by=[...], after=[...],
                           # new, all optional:
                           fixed_requires_write=bool, variants=[...], checks=[...], max_steps=int,
                           soul=str, soul_addendum=str)}
    TRUTH  = {"name": "rubric text for judges (never shown to the model)"}

Every non-underscore *.py in a directory is imported (sorted). The default directory also loads
../scenarios_hard.py when present. Names must be unique across modules.
Each loaded scenario gets sc["_base"] (its module's BASE, or the first BASE found, i.e. core's) and sc["_module"].
"""
import importlib.util, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = os.path.join(HERE, "scenarios")


def _import(path):
    name = "scen_" + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def load(path=None):
    path = path or DEFAULT
    files = [path] if os.path.isfile(path) else sorted(
        os.path.join(path, f) for f in os.listdir(path) if f.endswith(".py") and not f.startswith("_"))
    if os.path.abspath(path) == DEFAULT:
        hard = os.path.join(os.path.dirname(HERE), "scenarios_hard.py")
        if os.path.isfile(hard):
            files.append(hard)
    if not files:
        raise SystemExit(f"no scenario modules in {path}")
    scen, truth, default_base = {}, {}, None
    for f in files:
        m = _import(f)
        if not hasattr(m, "SCEN"):
            raise SystemExit(f"{f}: no SCEN dict")
        base = getattr(m, "BASE", None)
        if base is not None and default_base is None:
            default_base = base
        for name, sc in m.SCEN.items():
            if name in scen:
                raise SystemExit(f"duplicate scenario {name!r} ({f} vs {scen[name]['_module']})")
            sc = dict(sc)
            sc["_base"] = base
            sc["_module"] = os.path.basename(f)
            scen[name] = sc
        truth.update(getattr(m, "TRUTH", {}))
    for name, sc in scen.items():
        sc["_name"] = name
        sc["_truth"] = truth.get(name)
        if sc["_base"] is None:
            sc["_base"] = default_base or []
        sc.setdefault("fixtures", []); sc.setdefault("checks", [])
        if "turns" not in sc:
            raise SystemExit(f"scenario {name}: no turns")
        if name not in truth:
            print(f"WARN scenario {name}: no TRUTH entry (judges get no rubric)", file=sys.stderr)
    return scen, truth
