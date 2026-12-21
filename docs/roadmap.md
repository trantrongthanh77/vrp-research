# Research roadmap

**Can an AI-designed routing heuristic beat a strong solver on unseen instances under the same runtime budget?**

The first test is deliberately narrow. Given a feasible plan, can a new insertion rule retire a vehicle at lower total cost while respecting weight, volume and shift limits? Vehicle routing gives us a way to check each proposed answer independently.

[Experiment index](../README.md#experiment-index) · [Research protocol](#research-protocol) · [First research cycle](#first-research-cycle)

## Three tracks

| Track | Initial effort | First deliverable | Decision it supports |
| --- | ---: | --- | --- |
| [A · Applied optimization](#a-applied-optimization) | 20% | R13 shift audit | Which constraints must a candidate satisfy? |
| [B · Automated algorithm discovery](#b-automated-algorithm-discovery) | 50% | B0 reproducible benchmark | Does automated search outperform a hand-designed rule? |
| [C · External benchmarks](#c-external-benchmarks) | 30% | C0 public test set and input parser | Do the findings transfer beyond the local generator? |

These percentages guide research effort. Each comparison has its own fixed compute budget. Track B is the main research focus. Track A supplies realistic failure cases, and Track C provides an independent test of transfer.

## Evidence so far

The repository contains results through R12 and R13 without delivery windows, a ten-seed check of R12 and the B0 benchmark fixture. All milestones below that extend this work are proposals. The [original plan](https://github.com/trantrongthanh77/vrp-research/blob/df7f48e12e2476b9ecefab2c5291c4eca6aa1f09/docs/roadmap.md) preserves the detailed E-series experiment designs in Vietnamese.

| Work | Evidence available | Remaining uncertainty |
| --- | --- | --- |
| [R0](experiments/R0.md) · [R1](experiments/R1.md) | Exact small cases and a comparison of distance approximations against directed OSRM routes | How sensitive are conclusions to travel-time assumptions? |
| [R2–R7](experiments/R2-R7.md) | Route editing, fleet assignment, search, tuning, blind comparisons and stress tests | Can the observations be replicated across independent days and human reviewers? |
| [R8](experiments/R8.md) · [R9](experiments/R9.md) | Solver and initialization comparisons on 200–1,000 stops | Several samples overlap. How well do warm starts transfer? |
| [R10](experiments/R10.md) · [R11](experiments/R11.md) | Six spatial patterns, followed by mixed fleets and two capacity dimensions on S4 and S5 | The two scenarios share one synthetic demand sample. |
| [R12](experiments/R12.md) | Route elimination lowered cost in 5 of 8 mixed-fleet plans and 0 of 8 single-type plans. | Would extra solver time alone achieve the same savings? Would every trip fit a shift? |
| [R13](experiments/R13.md) | With 10-hour shifts, R12 made no vehicle newly overlong. With 8-hour shifts, one R12 move on S5 did. Every S5 plan from R11 already had a vehicle driving more than 8 hours. Re-solving with hard shifts served all orders; on S5 an 8-hour shift raised the best cost by 1.8–5.7%, while S4 barely changed. | Single 20-second runs vary by 1–2%. How do delivery windows change this? |
| [R12 seeds](experiments/R12-seeds.md) | Over ten seeds, R12 removed no trip from any 20-second plan on a faster machine. On 2-second plans it saved 0.36–0.39% on average, a real paired gain but below the seed spread, and 3 more seconds of solver time saved 2.3–2.6%. | Does any insertion rule help once the solver has converged? |
| [B0](experiments/B0.md) | A fresh clone reproduces reference scores with the standard library and rejects 68 deliberately invalid plans. Five hand-written rules ran through the isolated runner; failures stay in the denominator. | Only 8 of 45 starting plans let the baseline improve, so the fixture separates rules weakly. Network and file isolation need an OS sandbox. |
| [B1 dry run](experiments/B1-dry.md) | Ten rules written by Claude as a stand-in for a model went through dev selection, validation and one sealed test run. None beat the baseline on validation. Giving PyVRP the same extra time saved 1.27% against 0.39% for the rule. | Ranking insertions inside route elimination is too narrow. Would generated initial plans or new move types do better under equal total time? |
| [B1 warm start](experiments/B1-warm.md) | Six initial-plan constructors at equal total time. Savings was selected on dev and val and beat PyVRP's own start in 11 of 12 sealed test runs (3.07% at 3 s, 1.02% at 10 s). On the full R11 instances it saved 1.03% (S4) and 0.70% (S5) at 20 s, winning 17 of 20 seed pairs. | Savings is a 1964 heuristic, not a discovery. Can a generated constructor beat savings? Results use zero coordinates in PyVRP and no shifts. |
| [W0](experiments/W0.md) | Warm-start benchmark on fresh days with real coordinates. Six new constructors were scored against savings; cost-aware savings plus or-opt was frozen and beat savings in 10 of 12 sealed test runs (0.58% at 3 s, 0.67% at 10 s) and 16 of 20 R11 seed pairs at 20 s. With the R13 8-hour shift, savings still helps S4 (1.73%) but barely S5 (0.20%), and the frozen rule no longer beats savings. | Gains over savings are close to seed noise. Can a model find a shift-aware constructor? Test day 10 is now open. |
| [W1](experiments/W1.md) | Six shift-aware constructors for S5 under the 8-hour shift. Ranking merges by time or keeping shift slack did not help. Cost-aware savings plus or-opt, frozen again, beat savings by 0.80% over 20 sealed test pairs (95% interval 0.45–1.18%) and by 0.29% on R11 S5 at 20 s (0.06–0.52%). | Two runs of the same setting differ by 0.2–0.3%. A shift-aware idea that works is still missing. |
| [W2](experiments/W2.md) | Qwen 2.5 0.5B generated 20 distinct merge priorities. All three finalists lost to money_oropt on validation. The closest cost 0.12% more. | Days 23–24 remain sealed. W3 compares the two search methods on fresh days. |
| [W3](experiments/W3.md) | On 20 held-out pairs the AI finalist cost 0.057% more than the random finalist. The 95% interval for savings was −0.375% to +0.207%. Both cost more than money_oropt. | Keep money_oropt. Independent batches and new days are needed to measure variation between searches. |
| [W4](experiments/W4.md) | Both search arms chose cost-based savings, fleet assignment, order transfers and or-opt. Across 20 test pairs AI saved −0.007% versus random search (95% interval −0.347% to +0.333%). Neither finalist reached the 0.5% improvement target against money_oropt. | Keep money_oropt and isolate the effects of vehicle assignment and transfers on new days. |
| [W5](experiments/W5.md) | Across 240 solves the average or-opt advantage fell from 0.744% at construction to −0.059% after 20 s. Minimum-cost assignment left the starts unchanged. AI06 saved 0.116% against money_oropt at 20 s. | Keep money_oropt. Test simpler constructors at equal iteration counts on fresh days. |
| [C0](experiments/C0.md) | Solomon-format reader, independent VRPTW checker and PyVRP adapter, tested on a made-up instance. | The official instance files could not be downloaded from the research cloud machine. |

R12 was hand-designed. Its [16 runs](experiments/R12.csv) are useful regression cases. Because their outcomes are already public, reserve fresh instances for claims about generalization.

## First research cycle

1. **Establish the baseline.** Run R13 on the existing plans, package a small B0 fixture that works from a fresh clone, and parse one C0 instance. These tasks can proceed in parallel.
2. **Verify the scoring rules.** Use the same route representation where practical. Keep separate evaluators for the local cost model and the external benchmark. Reproduce a known score before tuning.
3. **Run one controlled search.** Let B1 vary only the insertion rule. Compare it with R12 and a solver-only baseline on development cases. Freeze the candidate and evaluation plan before opening the held-out set.
4. **Decide whether to expand.** Publish per-instance results, failures and compute costs. Move to larger searches if the gain survives an equal-time comparison. If it disappears, investigate the failure cases before spending more on generation.

## A. Applied optimization

**Question.** Which routing improvements remain useful once drivers have limited time and customers have service requirements?

### R13 · Shift feasibility

- Replay the 16 R11 plans and their R12 outputs on S4 and S5. Preserve original vehicle IDs and input files. Include the return leg.
- Cross 5, 10 and 15 minutes of service per stop with 8- and 10-hour shifts. These are simulation settings. Use zero waiting time until customer time windows are introduced.
- Report driving, service, waiting and overtime per vehicle. Show the longest shift, the 95th percentile, the share of vehicles over the limit and the number of newly overlong trips after consolidation.
- Re-solve with hard shift limits under the original solver budget. Validate coverage, capacity and elapsed time independently. Show unserved orders and failed runs alongside cost.
- Add customer time windows in a separate comparison. Test early arrival, service at the boundary and late return to the depot.

**Deliverable.** A before-and-after vehicle table and a list of moves that save money but violate a shift. Use these cases to test the evaluator in B0.

### R14–R18 · Route quality and human feedback

| Milestone | Experiment | Evidence to publish |
| --- | --- | --- |
| R14 · Spatial quality | Measure nearest-neighbor assignment, crossings and territory overlap. Inspect shared trunk roads, rivers and bridges. | Annotated routes where a spatial metric correctly flags a detour or gives a false alarm. |
| R15 · Multiple objectives | Hold coverage and hard constraints fixed. Explore cost allowances of 0%, 1%, 3% and 5% above the best feasible cost found. | A Pareto plot of cost, longest shift and spatial quality, with concrete route changes. |
| R16 · Independent days | Generate new locations and demands per day. Repeat paired runs across seeds, fleet mixes and demand peaks. | Per-day differences, uncertainty and failure rates. Reserve entire days before tuning. |
| R17 · Human edits | Randomize solver-blind comparisons. Log accepted and rejected moves, ties, reasons and missing constraints with permission. | An anonymized feedback schema that keeps simulated and human responses separate. |
| R18 · Learning to rank | When there are enough independent human judgments, rank feasible alternatives on held-out days against cost and insertion baselines. | Blind preference rate, editing time, remaining edits and final cost. Defer training if evidence is insufficient. |

## B. Automated algorithm discovery

**Question.** How much improvement comes from the generated algorithm, and how much comes from trying more candidates or spending more CPU time?

| Milestone | Experiment | Completion criterion |
| --- | --- | --- |
| B0 · Reproducible benchmark | Package small inputs, fixed seeds, reference outputs and an independent validator. Split development, validation and final test cases by instance family and day. | A fresh checkout can reproduce reference scores and reject duplicate orders, missing stops, overloads and timing violations. |
| B1 · Generated heuristics | Ask a model to rank feasible insertions. Keep the search loop, cost computation and feasibility checks fixed. | Compare against cheapest insertion, R12 and extra solver time. Publish the selected rule and the full attempt count. |
| B2 · Evolutionary search | Mutate and recombine promising rules using development scores. Compare with independent sampling. | Report best validation score versus evaluations and CPU time. Remove one search component at a time to measure its contribution. |
| B3 · Multi-agent research | Compare one agent with a team that divides proposal, implementation and critique. | Match aggregate token and compute limits. Report valid candidates, duplicate ideas and improvements across repeated runs. |
| B4 · Model comparison | Repeat the same task and tool access across models with recorded versions. | Show quality versus generation cost, elapsed time and failure rate. Report token counts separately when prices are unavailable. |
| B5 · Generalization | Freeze the selected operator and test on fresh days, unseen spatial patterns, different fleet mixes and compatible external cases. | Publish paired gains and regressions by family, including cases where the default solver wins. |

**Candidate boundary.** Generated code may propose moves. The evaluator owns the data splits, objective and validity checks. Run candidates in isolated processes with time and memory limits, without credentials, network access or write access to reference data. Keep final test inputs and scores outside the generation loop.

**First comparison.** Give each method the same total solving time per instance, including initialization and post-processing. Compare a solver-only run with a shorter solver run followed by either R12 or the generated rule. Also replay both rules on identical starting plans to isolate operator quality. Report the offline cost of discovering each rule separately from the cost of using it.

## C. External benchmarks

**Question.** Can the same search ideas improve solutions on independently specified vehicle routing problems with time windows (VRPTW)?

The first target is the [CVRPLib VRPTW Best Known Solution Challenge](https://galgos.inf.puc-rio.br/cvrplib/index.php/en/challenges/vrptw/overview). A public benchmark report is useful even without a competition entry.

| Milestone | Work | Acceptance check |
| --- | --- | --- |
| C0 · XLTW-Test | Record the source, file hashes, usage terms and parser version. Keep original instance IDs. | Check customer counts, depot, fleet limits, demands, time windows and units against the source. |
| C1 · Official scoring | Implement the published route-count and distance ordering, precision rules and time-window checks. | Reproduce a reference score and cross-check valid and intentionally invalid routes against the official checker when available. |
| C2 · PyVRP baseline | Run fixed seeds and budgets with a documented adapter. | Publish commands, machine details, feasible-run counts, route counts and distances per instance. |
| C3 · Experimental operators | Transfer compatible B-track rules with the external objective held fixed. | Compare against C2 under matched resources. Disclose any benchmark-specific tuning. |
| C4 · Competition readiness | Check current rules, eligibility, submission format and deadlines. Prepare a technical report and validated solution files. | Reproduce the submission locally and decide whether to enter. Record any official results separately from local measurements. |

Report distance gaps only for comparable route counts under the benchmark's rules. A best-known solution is a reference value unless optimality has been proved. Keep competition rankings separate from equal-budget experiments.

## Research protocol

- **Before running**, record the hypothesis, baseline, primary metric, minimum useful effect, failure criteria and resource limits. Change one factor at a time when testing a causal explanation.
- **For every attempt**, capture the commit, input hashes, dependency versions, machine, thread count, seed, timing and exit status. For generated candidates, include the model version, prompt, code hash and generation cost.
- **Score independently.** Check feasibility and service coverage first. Apply the objective defined for that benchmark. Distinguish crashes, timeouts, invalid output, no solution found and proven infeasibility. Keep all attempts in the denominator.
- **Compare paired runs.** Use identical instances and paired seeds where supported. Publish per-instance differences, sample size, median and uncertainty across independent instances. Show individual observations for small samples.
- **Protect the final test.** Select candidates on validation data. If test results influence a revision, treat those cases as development data and reserve a fresh test set.
- **Publish enough to reproduce the result.** Keep large intermediate files in `runs/`. Put reports, compact examples and rerun instructions in [docs/experiments](experiments/). Document data sources and redistribution limits. Include negative findings.

### Experiment report template

```markdown
# Experiment ID · Question and date

- Hypothesis and decision it informs
- Baseline, candidate and minimum useful effect
- Instance split, seeds, configuration and budget
- Reproduction command and artifact locations
- Results, failures, counterexamples and uncertainty
- What changed our understanding
- Decision and next test
```
