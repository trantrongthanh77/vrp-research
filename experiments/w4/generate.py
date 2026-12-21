"""Select combinations of routing operators with independent local model calls."""

import argparse

from experiments.w2.generate import ROOT, generate

OUT = ROOT / "runs" / "w4"
RULES = ROOT / "cases" / "w4" / "rules.json"
OPTIONS = {
    "start": ["savings", "cluster6", "cluster12", "remote_first",
              "remote_clusters", "farthest_insert"],
    "vehicles": ["load", "min_cost"],
    "transfer": ["none", "near6", "near16", "twice"],
    "or_opt": ["off", "before", "after", "both"],
}
SCHEMA = dict(type="object", additionalProperties=False, required=list(OPTIONS),
              properties={k: dict(type="string", enum=v) for k, v in OPTIONS.items()})
PROMPT = """Choose a routing pipeline for 400 deliveries, three truck sizes, 8h shifts.
Minimize fixed plus driving cost after 5s or 20s of PyVRP including construction.
Start with savings, geographic clusters, remote priority or farthest-first insertion.
Choose assignment by load or minimum cost. Transfer orders to nearby trucks
(none, 6 or 16 neighbors, or two passes). Or-opt reorders stops before/after transfer.
Use distinct operators efficiently. Consider this goal: """
FOCUS = ["group customers by road distance", "serve remote customers early",
         "reduce fixed costs", "balance driving and loads", "remove short routes",
         "spend less time building", "reduce long detours", "prioritize scattered stops"]


def validate(rule):
    if not isinstance(rule, dict) or set(rule) != set(OPTIONS):
        raise ValueError("Invalid strategy fields")
    if any(rule[k] not in values for k, values in OPTIONS.items()):
        raise ValueError("Invalid routing operator")
    if rule["transfer"] == "none" and rule["or_opt"] in ("before", "both"):
        raise ValueError("No transfer to precede")
    if rule == dict(start="savings", vehicles="load", transfer="none", or_opt="after"):
        raise ValueError("Identical to money_oropt")
    return tuple(rule[k] for k in OPTIONS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen2.5:0.5b")
    args = parser.parse_args()
    generate(args.model, 20, out=OUT, prompt=PROMPT, schema=SCHEMA, validator=validate,
             seed_start=4000, focuses=FOCUS)
