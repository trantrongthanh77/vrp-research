"""Bundle the offline comparison and required source, excluding unrelated runs."""

from zipfile import ZIP_DEFLATED, ZipFile

from experiments.r8_package import package
from experiments.r10 import HOME, LIMIT, ROOT, SCENARIOS, configs


def build():
    package()
    target = ROOT / "runs/VRP-R10.zip"
    files = [HOME / "geometry.json", ROOT / "data/graph.json"]
    files.extend((ROOT / "experiments").glob("r10*.*"))
    files.extend((ROOT / "docs/experiments").glob("R10.*"))

    for name in SCENARIOS:
        files.append(HOME / name / "500.npz")
        files.extend(HOME / name / f"{LIMIT}s/500-{cfg}.json" for cfg in configs(name))
    with (
        ZipFile(target, "w", ZIP_DEFLATED) as dest,
        ZipFile(ROOT / "runs/VRP-intercity.zip") as source,
    ):
        for path in source.namelist():
            if path != "README.txt":
                dest.writestr(path, source.read(path))
        for path in files:
            dest.write(path, path.relative_to(ROOT))
        dest.writestr(
            "README.txt",
            "Open docs/experiments/R10.html offline. See docs/experiments/R10.md for replay. Map data © OpenStreetMap contributors, ODbL. https://www.openstreetmap.org/copyright",
        )
    with ZipFile(target) as check:
        assert check.testzip() is None
    print(target, target.stat().st_size)


if __name__ == "__main__":
    build()
