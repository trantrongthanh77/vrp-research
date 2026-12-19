"""Create an offline benchmark archive. Exclude private edits and other runs."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def package():
    destination = ROOT / "runs/VRP-intercity.zip"
    included = [
        "requirements-research.txt",
        "experiments/__init__.py",
        "experiments/verify_r1.py",
        "docs/experiments/R1.md",
        "docs/experiments/R1.csv",
        "docs/roadmap.md",
        "experiments/r1_hybrid.py",
        "experiments/r8_intercity.py",
        "experiments/r8_report.py",
        "experiments/r8_replay.py",
        "experiments/r8_package.py",
        "experiments/r8_view.html",
        "experiments/r8_explorer.html",
        "experiments/r8_explorer.js",
        "experiments/r8_map.py",
        "experiments/r8_check.cjs",
        "experiments/r8_base.py",
        "runs/r8/map.json",
        "runs/r8/base.json",
        "tests/__init__.py",
        "tests/test_intercity.py",
        "vrp/__init__.py",
        "vrp/score.py",
        "vrp/model.py",
        "docs/experiments/R8.md",
        "docs/experiments/R8.csv",
        "docs/experiments/R8.html",
    ]
    for n in (200, 500, 1000):
        included += [f"runs/r1/mixed-{n}-42/result.json", f"runs/r8/{n}.npz"]
    with ZipFile(destination, "w", ZIP_DEFLATED) as out:
        out.writestr(
            "README.txt",
            "VRP Playground - R8\nOpen docs/experiments/R8.html locally. See docs/experiments/R8.md for method and replay instructions.\nMap data: © OpenStreetMap contributors (ODbL), Vietnam 2026-12-18.\nhttps://www.openstreetmap.org/copyright\n",
        )
        for name in included:
            out.write(ROOT / name, name)
        for folder, pattern in [
            ("vrp/r1", "*.py"),
            ("runs/r8/30s", "*.json"),
            ("runs/r8/120s", "*.json"),
        ]:
            for path in sorted((ROOT / folder).glob(pattern)):
                out.write(path, path.relative_to(ROOT))
    print(destination, destination.stat().st_size)


if __name__ == "__main__":
    package()
