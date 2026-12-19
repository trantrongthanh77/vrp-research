"""Bundle reproducible evidence for the offline dashboard (local files only)."""

import json

from vrp.r2.bench import ASSETS, ROOT, problem
from vrp.r2.search import improve
from vrp.score import score

from .r4_search import construct


def read(name):
    return json.loads((ROOT / "runs" / name).read_text(encoding="utf-8"))


def bundle():
    p = problem("city")
    baseline = read("r4/benchmark-42.json")
    trials = read("r4/ablation.json")
    alt = {
        "pyvrp": baseline["city"]["pyvrp"]["plan"],
        "alns": trials["adaptive"][0]["plan"],
        "cluster": construct(p, "cluster"),
        "detour": construct(p, "detour"),
    }
    scenarios = {k: improve(p, v) for k, v in alt.items()}
    for name in ["pyvrp", "alns"]:
        assert score(p, scenarios[name][0]["plan"]).valid
    evidence = {"scenarios": scenarios, "frontier": read("fleet.json")["SML"]["pareto"]}
    (ASSETS / "extra.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    benchmarks = {}
    for seed in (42, 43):
        records = read(f"r4/benchmark-{seed}.json")
        for key, row in records.items():
            for method in ("greedy", "ortools", "pyvrp"):
                if key == "city":
                    assert (
                        score(p, row[method]["plan"]).total_vnd == row[method]["cost"]
                    )
        benchmarks[seed] = dict(benchmark=records, alns=read(f"r4/long-{seed}.json"))
    folder = ROOT / "docs/experiments/evidence"
    folder.mkdir(parents=True, exist_ok=True)
    for key, obj in [
        ("benchmark", benchmarks),
        ("ablation", trials),
        ("tuning", read("tune.json")),
        ("stress", read("robust.json")),
        ("fleet", read("fleet.json")),
    ]:
        (folder / f"{key}.json").write_text(
            json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8"
        )


if __name__ == "__main__":
    bundle()
