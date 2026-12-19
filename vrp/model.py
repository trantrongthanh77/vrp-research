"""Validated, single-depot, delivery-only instances. All quantities are integers."""

from dataclasses import dataclass
import json
from pathlib import Path


def _uint(value, label):
    if type(value) is not int or value < 0:
        raise ValueError(f"{label} must be a nonnegative integer")


def _identifier(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid identifier: {value!r}")


@dataclass(frozen=True)
class Order:
    location: str
    kg: int
    liters: int
    ward: str = ""

    def __post_init__(self):
        _identifier(self.location)
        _uint(self.kg, "kg")
        _uint(self.liters, "liters")
        if not isinstance(self.ward, str):
            raise ValueError("ward must be a string")


@dataclass(frozen=True)
class Vehicle:
    max_kg: int
    max_liters: int
    closed: bool
    fixed_vnd: int
    vnd_per_km: int

    def __post_init__(self):
        for name in ("max_kg", "max_liters", "fixed_vnd", "vnd_per_km"):
            _uint(getattr(self, name), name)
        if type(self.closed) is not bool:
            raise ValueError("closed must be boolean")


@dataclass(frozen=True)
class Problem:
    depot: str
    orders: dict[str, Order]
    vehicles: dict[str, Vehicle]
    meters: dict[tuple[str, str], int | None]

    def __post_init__(self):
        _identifier(self.depot)
        if not self.vehicles:
            raise ValueError("At least one vehicle is required")
        for key in (*self.orders, *self.vehicles):
            _identifier(key)
        nodes = {self.depot} | {o.location for o in self.orders.values()}
        if self.meters.keys() != {(a, b) for a in nodes for b in nodes}:
            raise ValueError("Matrix must cover exactly the depot and all order locations")
        for (a, b), value in self.meters.items():
            if value is not None:
                _uint(value, f"{a}->{b}")
            if a == b and value != 0:
                raise ValueError("Matrix diagonal must be zero")


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def load(path: Path, matrix: str = "road") -> Problem:
    """Bind the selected directed matrix to location IDs, independent of order IDs."""
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    nodes = data["locations"]
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Expected a list of locations")
    for node in nodes:
        _identifier(node)
    if len(set(nodes)) != len(nodes):
        raise ValueError("Duplicate location")
    rows = data["meters"][matrix]
    if not isinstance(rows, list) or len(rows) != len(nodes) or any(
        not isinstance(row, list) or len(row) != len(nodes) for row in rows
    ):
        raise ValueError(f"Expected a square matrix with {len(nodes)} rows")
    return Problem(
        depot=data["depot"],
        orders={key: Order(**values) for key, values in data["orders"].items()},
        vehicles={key: Vehicle(**values) for key, values in data["vehicles"].items()},
        meters={(a, b): rows[i][j] for i, a in enumerate(nodes) for j, b in enumerate(nodes)},
    )
