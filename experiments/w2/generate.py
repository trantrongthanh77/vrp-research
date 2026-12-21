"""Generate independent, bounded merge priorities with a local Ollama model."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs" / "w2"
RULES = ROOT / "cases" / "w2" / "rules.json"
FEATURES = ["time_saved", "link_length", "link_time", "radial_gap", "remoteness",
            "asymmetry", "weight", "volume", "load_gap", "shift_slack"]
WEIGHTS = [-0.5, -0.25, -0.1, -0.05, 0.05, 0.1, 0.25, 0.5]
SCHEMA = dict(type="object", additionalProperties=False, required=["first", "a", "second", "b"],
              properties={k: dict(type="string", enum=FEATURES) if k in ("first", "second")
                          else dict(type="number", enum=WEIGHTS)
                          for k in ("first", "a", "second", "b")})
PROMPT = """Design one merge priority for mixed-fleet delivery with an eight-hour shift.
We maximize distance saved plus a * first + b * second. All features are normalized.
Choose two distinct features and signed weights. Higher priority merges earlier.
Feasibility and money savings are checked separately. Consider this objective: """
FOCUS = ["cluster remote stops", "avoid long links", "balance heavy loads",
         "reduce drive time", "avoid asymmetric detours", "protect shift slack",
         "pair bulky and light orders", "keep radial distances similar",
         "form dense short routes", "prioritize isolated customers"]


def validate(rule):
    if not isinstance(rule, dict) or set(rule) != set(SCHEMA["required"]):
        raise ValueError("Invalid rule fields")
    if rule["first"] == rule["second"]:
        raise ValueError("Repeated feature")
    for k, spec in SCHEMA["properties"].items():
        if rule[k] not in spec["enum"]:
            raise ValueError(f"Invalid {k}")
    return tuple(sorted(((rule["first"], rule["a"]), (rule["second"], rule["b"]))))


def generate(model, count, *, out=OUT, prompt=PROMPT, schema=SCHEMA,
             validator=validate, seed_start=2000, focuses=FOCUS):
    if not 20 <= count <= 30:
        raise ValueError("Expected 20 to 30 rules")
    out.mkdir(parents=True, exist_ok=True)
    path = out / "generated.json"
    if path.exists():
        raise FileExistsError(path)
    with urlopen("http://127.0.0.1:11434/api/tags", timeout=10) as response:
        digest = next((m["digest"] for m in json.load(response)["models"] if m["name"] == model), None)
    if not digest:
        raise ValueError(f"Model unavailable locally. Run ollama pull {model}")
    rules, attempts, seen = {}, [], set()
    for i in range(6 * count):
        seed = seed_start + i
        focus = focuses[i % len(focuses)]
        body = dict(model=model, stream=False, prompt=prompt + focus, format=schema,
                    options=dict(seed=seed, temperature=1.2, num_predict=96))
        req = Request("http://127.0.0.1:11434/api/generate", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
        with urlopen(req, timeout=180) as response:
            answer = json.load(response)
        record = dict(seed=seed, focus=focus, response=answer["response"],
                      tokens=answer.get("eval_count"), prompt_tokens=answer.get("prompt_eval_count"),
                      duration_ns=answer.get("total_duration"))
        attempts.append(record)
        try:
            rule = json.loads(answer["response"])
            key = validator(rule)
            if key in seen:
                raise ValueError("Duplicate formula")
        except ValueError as exc:
            record["error"] = str(exc)
        else:
            seen.add(key)
            name = f"ai{len(rules) + 1:02}"
            rules[name] = rule
            record["accepted"] = name
        result = dict(model=model, digest=digest, prompt=prompt, rules=rules, attempts=attempts)
        (out / "attempts.json").write_text(json.dumps(result, indent=2) + "\n")
        print(i + 1, len(rules), flush=True)
        if len(rules) == count:
            path.write_text(json.dumps(result, indent=2) + "\n")
            return
    raise RuntimeError("Too few distinct rules")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen2.5:0.5b")
    parser.add_argument("--count", type=int, default=20)
    args = parser.parse_args()
    generate(args.model, args.count)
