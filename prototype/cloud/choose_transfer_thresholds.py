import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aggregate_benchmark as ab

RULES = {"ears_c1": "ears_c1_k", "rt_growth": "rt_q"}


def choose(amoc, target=1.0):
    main = amoc[amoc["family"] == "main"]
    out = {}
    for rule, key in RULES.items():
        rows = main[main["rule"] == rule]
        out[key] = ab._choose(rows, target)
        out[f"{key}_seeds"] = int(rows["seed"].nunique())
        out[f"{key}_cities"] = int(rows["city"].nunique())
    return out


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    chosen = choose(ab.load(root)[1])
    chosen["source"] = str(root)
    out.write_text(json.dumps(chosen, indent=2), encoding="utf-8")
    print(json.dumps(chosen))


if __name__ == "__main__":
    main()
