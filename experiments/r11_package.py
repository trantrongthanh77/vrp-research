"""Bundle the offline comparison and required source, excluding unrelated runs."""

from zipfile import ZIP_DEFLATED, ZipFile

from experiments.r10 import ROOT
from experiments.r10_package import build as package


def build():
    package()
    target = ROOT / "runs/VRP-R11.zip"
    files = [ROOT / "tests/test_r11.py", ROOT / "runs/r11/geometry.json"]
    files.extend((ROOT / "experiments").glob("r11*.*"))
    files.extend((ROOT / "docs/experiments").glob("R11*.*"))
    for scenario in ("S4", "S5"):
        files.extend((ROOT / "runs/r11").glob(f"{scenario}-*.json"))
    with (
        ZipFile(target, "w", ZIP_DEFLATED) as dest,
        ZipFile(ROOT / "runs/VRP-R10.zip") as source,
    ):
        for path in source.namelist():
            if path != "README.txt":
                dest.writestr(path, source.read(path))
        for path in files:
            dest.write(path, path.relative_to(ROOT))
        dest.writestr(
            "README.txt",
            "Open docs/experiments/R11.html offline. See docs/experiments/R11.md for replay. Map data © OpenStreetMap contributors, ODbL. https://www.openstreetmap.org/copyright",
        )
    with ZipFile(target) as check:
        assert check.testzip() is None
    print(target, target.stat().st_size)


if __name__ == "__main__":
    build()
