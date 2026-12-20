"""Child process for one B0 rule on one instance. Reads instance and start plan on stdin.

Started by experiments.b0.run_isolated with python -I, an empty working
directory, a scrubbed environment and, on POSIX, CPU, memory and file-size
limits. It prints one JSON line. The parent re-validates the plan itself.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.b0 import RuleError, eliminate, load_rule  # noqa: E402


def main():
    task = json.loads(sys.stdin.read())
    try:
        rank = load_rule(sys.argv[1])
        res = eliminate(task["instance"], task["start"], rank)
    except (RuleError, Exception) as e:  # a rule may raise anything
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}))
        return
    print(json.dumps(res))


if __name__ == "__main__":
    main()
