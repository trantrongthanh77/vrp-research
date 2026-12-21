# VRP Research

**Can an AI-designed heuristic improve a strong routing solver on instances it has never seen?**

This repository uses the Vehicle Routing Problem (VRP) to study algorithm design and evaluation. It combines small problems with known answers, road networks in Vietnam, solver benchmarks with up to 1,000 stops, and an interactive route editor.

The current experiments establish baselines with PyVRP and Google OR-Tools. [W2](docs/experiments/W2.md) evaluates model-generated merge priorities on fresh delivery days. The results below come from a hand-specified route elimination algorithm.

[Quick start](#quick-start) · [Latest results](#latest-results) · [Research directions](#research-directions) · [Experiment index](#experiment-index)

## Quick start

The local playground runs on Python 3.10+ using the standard library. The sample routes and maps are included.

```sh
git clone https://github.com/trantrongthanh77/vrp-research.git
cd vrp-research
python playground.py
```

The launcher opens [localhost on port 8766](http://127.0.0.1:8766/). Try moving a stop between two vehicles in the Ho Chi Minh City sample. Compare arrival times and insertion costs, then undo the move or export the plan as CSV.

To inspect the larger benchmarks, open [R12.html](docs/experiments/R12.html) locally after cloning, or serve the reports from the repository root.

```sh
python -m http.server 8767 --bind 127.0.0.1 --directory docs/experiments
```

Open [the R12 dashboard](http://127.0.0.1:8767/R12.html). Select S5, the second consolidation step, and vehicle 8 to see which orders joined its route. The dashboards and detailed experiment notes are in Vietnamese.

## Latest results

**Can a fleet serve the same 500 orders with fewer trips?** R12 tries to remove one route at a time by inserting its orders into other routes. It keeps up to 12 candidate assignments per step and accepts a move only when total cost falls. An independent check verifies that each order is served exactly once and that every vehicle respects both weight and volume limits.

The table shows the lowest-cost plan found for each scenario and its original solver output. Both use a mixed fleet of 0.5, 1 and 2 tonne vehicles.

| Scenario | PyVRP seed | Trips before → after | Cost before → after (VND) | Distance saved | Cost saved |
| --- | ---: | ---: | ---: | ---: | ---: |
| S4 · Urban | 43 | 44 → 42 | 26,145,508 → 26,004,457 | 9.244 km | 0.54% |
| S5 · Urban and intercity | 42 | 46 → 44 | 38,217,705 → 37,975,955 | 34.935 km | 0.63% |

Across all 16 starting plans, cost fell in **5 of 8 mixed-fleet runs** and **0 of 8 single-type runs**. On S5, the best plan redistributed 13 orders from one vehicle across eight others, then removed a second trip.

The solver ran for 20 seconds per configuration. Post-processing took another 7–159 ms. A [ten-seed rerun](docs/experiments/R12-seeds.md) shows the gain depends on a weak starting plan: on stronger 20-second plans from a faster machine, route elimination removed no trip in 40 of 40 runs, and a few more seconds of solver time saved more than R12. The two scenarios share one synthetic demand sample. Neither includes driver shifts, service times or truck access restrictions.

[All 16 results](docs/experiments/R12.csv) · [Route elimination code](experiments/r12.py) · [Validation code](experiments/r11.py) · [Experiment notes](docs/experiments/R12.md)

## Research directions

| Track | Question | Next experiment |
| --- | --- | --- |
| Applied optimization | Do cheaper plans still fit within a working day? | [R13](docs/experiments/R13.md) replayed R11 and R12 with service times and shift limits, then re-solved with hard shifts. Next, add delivery windows. |
| Automated algorithm discovery | Can a language model discover a heuristic that generalizes? | [B0](docs/experiments/B0.md) froze a first evaluator: 45 starting plans split by family and day, an independent validator and an isolated runner for insertion rules. A [B1 dry run](docs/experiments/B1-dry.md) found no post-processing rule that beat the baseline. A [warm-start run](docs/experiments/B1-warm.md) did: a classic savings start beat PyVRP's own start at equal total time, by 1.0% and 0.7% at 20 seconds on R11. [W0](docs/experiments/W0.md) packaged that setting; a cost-aware savings with or-opt then beat savings by 0.2–0.7%, but not under 8-hour shifts. [W2](docs/experiments/W2.md) compares 20 model-generated rules with that baseline. |
| External benchmarks | Do improvements transfer to standard problems with time windows? | Validate the scoring rules on public test instances and publish a reproducible solver baseline before attempting a competition submission. |

The [research roadmap](docs/roadmap.md) connects [applied optimization](docs/roadmap.md#a-applied-optimization), [automated algorithm discovery](docs/roadmap.md#b-automated-algorithm-discovery) and [external benchmarks](docs/roadmap.md#c-external-benchmarks). Start with the [first research cycle](docs/roadmap.md#first-research-cycle).

## Why distance estimates matter

In [E00](cases/E00.json), two trucks leave depot K and return after delivering two orders each. Every order weighs 500 kg and each truck carries 1,000 kg. A and B represent administrative areas. L and R identify branches of the road.

```text
                     4 km       1 km
                 ┌──────── A-L ───── B-L
K ─── 150 km ─── J
                 └──────── A-R ───── B-R
                     4 km       1 km
```

If each area uses its left-hand stop as a representative, grouping by area appears to save 2 km. Replaying both plans on the full network reverses the decision.

| Assignment | Estimated distance | Actual distance |
| --- | ---: | ---: |
| One truck per area | 618 km | 636 km |
| One truck per branch | 620 km | 620 km |

Now increase A-L to 550 kg and reduce A-R to 450 kg. The left branch totals 1,050 kg. Serving both branches becomes necessary. This small example illustrates why the evaluator checks feasibility before comparing distances.

## Experiment index

| Experiments | Focus | Artifacts |
| --- | --- | --- |
| [R0](docs/experiments/R0.md) | Exact checks on small instances | [E00 input](cases/E00.json) |
| [R1](docs/experiments/R1.md) | Directed road distances and geographic aggregation | [Results](docs/experiments/R1.csv) |
| [R2–R7](docs/experiments/R2-R7.md) | Route editing, fleet selection, tuning and robustness | [18-stop optimality certificate](docs/experiments/evidence/certificate.json) |
| [R8](docs/experiments/R8.md) · [R9](docs/experiments/R9.md) | Solver comparison and initialization across 200–1,000 stops | [Dashboard](docs/experiments/R8.html) · [R9 results](docs/experiments/R9.csv) |
| [R10](docs/experiments/R10.md) | Six spatial distributions | [Dashboard](docs/experiments/R10.html) |
| [R11](docs/experiments/R11.md) | Mixed fleets, payload and volume | [Dashboard](docs/experiments/R11.html) · [Vehicle loads](docs/experiments/R11-trucks.csv) |
| [R12](docs/experiments/R12.md) | Multi-order route elimination | [Dashboard](docs/experiments/R12.html) · [Results](docs/experiments/R12.csv) |
| [R13](docs/experiments/R13.md) | Shift limits: audit of R11 and R12 plans, then re-solve with hard shifts | [Audit](docs/experiments/R13.csv) · [Vehicles](docs/experiments/R13-trucks.csv) · [R12 moves](docs/experiments/R13-moves.csv) · [Re-solve](docs/experiments/R13-solve.csv) |
| [R12 seeds](docs/experiments/R12-seeds.md) | Is the R12 gain larger than run-to-run noise? Ten seeds, solver budgets from 2 to 40 seconds | [Runs](docs/experiments/R12-seeds.csv) · [Summary](docs/experiments/R12-seeds-summary.csv) · [20 s + R12 vs 40 s](docs/experiments/R12-seeds-time.csv) |
| [B0](docs/experiments/B0.md) | Reproducible benchmark for generated heuristics: fixture, validator, pluggable insertion rule, isolated runner | [Fixture](cases/b0) · [Smoke run](docs/experiments/B0.csv) |
| [B1 dry run](docs/experiments/B1-dry.md) | Ten candidate insertion rules through the B0 protocol, against equal extra solver time | [Scores](docs/experiments/B1-dry.csv) · [Solver arm](docs/experiments/B1-dry-solver.csv) · [Beam width](docs/experiments/B1-dry-width.csv) |
| [B1 warm start](docs/experiments/B1-warm.md) | Initial-plan constructors for PyVRP at equal total time, dev/val/test protocol, then the full R11 instances | [Summary](docs/experiments/B1-warm.csv) · [R11 transfer](docs/experiments/B1-warm-r11.csv) |
| [W0](docs/experiments/W0.md) | Warm-start benchmark with savings as the baseline: fresh days, real coordinates, R11 transfer with and without R13 shifts | [Selection](docs/experiments/W0.csv) · [R11](docs/experiments/W0-r11.csv) · [R11 with shifts](docs/experiments/W0-shift.csv) |
| [W1](docs/experiments/W1.md) | Shift-aware constructors for S5 with the R13 8-hour shift | [Selection](docs/experiments/W1.csv) · [Intervals](docs/experiments/W1-ci.csv) |
| [W2](docs/experiments/W2.md) | Local model search for S5 merge priorities under an 8-hour shift | [Rules](cases/w2/rules.json) · [Summary](docs/experiments/W2.csv) · [Runs](docs/experiments/W2-runs.csv) |
| [W3](docs/experiments/W3.md) | AI versus uniform random search with 20 candidates per arm and equal solver budgets | [Rules](docs/experiments/W3-rules.json) · [Comparison](docs/experiments/W3-result.json) · [Runs](docs/experiments/W3-runs.csv) |
| [W4](docs/experiments/W4.md) | Model and random search over clustering, remote insertion, order transfers and vehicle assignment | [Strategies](docs/experiments/W4-rules.json) · [Comparison](docs/experiments/W4-result.json) · [Runs](docs/experiments/W4-runs.csv) |
| [W5](docs/experiments/W5.md) | Paired removal of construction steps and PyVRP progress after 1, 5, 10 and 20 seconds | [Dashboard](docs/experiments/W5.html) · [Contrasts](docs/experiments/W5.csv) · [Runs](docs/experiments/W5-runs.csv) |
| [Review guide](docs/review-2026-12-20.md) | What each of the 20 December branches changed, and which results are solid | |
| [C0](docs/experiments/C0.md) | Solomon-format VRPTW reader, independent checker and PyVRP baseline; instance files not yet downloaded | [Tests](tests/test_c0.py) |

## Running the checks

```sh
python -m vrp
python -m unittest -v
```

The first command runs the small reference cases. Tests that require optional research dependencies may be skipped. For solver experiments, install the [research dependencies](requirements-research.txt) in a virtual environment and follow the [reproduction guide](docs/reproduce.md) and the individual experiment notes.

The repository includes reports and sample data. Full road graphs, distance matrices and raw solver runs are generated locally. Rebuilding the Vietnam routing graph requires Docker and the [R1 setup instructions](docs/experiments/R1.md). R12 also needs the R10 matrices and all 16 original R11 plans. The R13 shift audit runs from a fresh clone, while the R13 re-solve with hard shift limits needs the R10 matrices.

## Data and attribution

The Vietnam experiments use synthetic orders, vehicle capacities and prices. Road distances and travel times come from OSRM using its car profile and the December 18, 2026 Vietnam extract from [Geofabrik](https://download.geofabrik.de/asia/vietnam.html). Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
