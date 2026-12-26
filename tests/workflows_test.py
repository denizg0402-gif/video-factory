"""Every workflow file must be readable for GitHub: a key written twice stops the whole workflow (26 Dec 2026: 'env' stood twice in a step)."""
import glob
import os
import sys

import yaml

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAILS = []


class Strict(yaml.SafeLoader):
    pass


def mapping(loader, node, deep=False):
    keys = [loader.construct_object(k, deep=True) for k, _ in node.value]
    twice = {str(k) for k in keys if keys.count(k) > 1}
    if twice:
        raise ValueError(f"line {node.start_mark.line + 1}: written twice: {', '.join(twice)}")
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


Strict.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
for f in sorted(glob.glob(".github/workflows/*.yml")):
    try:
        with open(f, encoding="utf-8") as fh:
            d = yaml.load(fh, Loader=Strict)  # noqa: S506  (our own files, and a SafeLoader)
        jobs = d["jobs"]
        assert (d.get(True) or d.get("on")) and all(j.get("steps") and j.get("runs-on") for j in jobs.values()), "no trigger, steps or machine"
        for j in jobs.values():
            assert all(n in jobs for n in ([j["needs"]] if isinstance(j.get("needs"), str) else j.get("needs") or [])), "needs a job that does not exist"
        print("PASS", f)
    except Exception as e:  # noqa: BLE001
        FAILS.append(f)
        print("FAIL", f, "->", e)
try:
    yaml.load("a: {env: 1, env: 2}", Loader=Strict)  # noqa: S506
    FAILS.append("double keys are not noticed")
except ValueError:
    print("PASS double keys are noticed")
print("workflows:", "ALL OK" if not FAILS else f"FAILED {FAILS}")
sys.exit(1 if FAILS else 0)
