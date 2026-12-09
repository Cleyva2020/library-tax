# library-tax

A learned library makes solutions shorter and the search space wider. When does an abstraction
pay for itself, and does the minimum-description-length (MDL) score that selects it know?

**Finding.** Learned weights refund the search cost of abstractions with no real reuse, but not of
the useful ones. On the positive control, a library that saves the tasks using it 4.3 bits of
search (about 20 times fewer evaluations) costs every other held-out task 0.90 bits under
uniform weights. Under learned weights the cost is still 0.74 bits. A context-free prior gives a
useful abstraction the same high weight on every task, including tasks that do not need it, and
takes that weight from the base ops the abstraction absorbs.

All costs below are the change in log2 evaluations per held-out task ("bits of search"), with
95% bootstrap intervals over tasks.

- **What a library costs.** Held-out tasks that do not use the library need more evaluations:
  - positive control: +0.90 [0.73, 1.06], or 1.9 times the evaluations (n = 32);
  - ARC training: +0.15 [0.05, 0.27] (n = 23).
  - Negative control: MDL adds no abstraction there. Each abstraction the sweep adds anyway
    raises the mean held-out cost by 0.048 [0.028, 0.067] under uniform weights.
- **What it buys.** Tasks that use the library save:
  - positive control: 4.32 [3.93, 4.73] (n = 168);
  - ARC training: 3.34 [1.15, 5.58] (n = 4).
  - Held-out tasks solved on the positive control rise from 156 to 200 of 200.
  - On ARC-AGI-1 evaluation, searched once, 7 tasks are solved against 3, a gain of 4
    [1, 8].
- **Do learned weights refund the tax? Only for abstractions with no real reuse.**
  - Negative control: the cost per added abstraction drops from 0.048 to 0.004
    [−0.006, 0.014].
  - Positive control: they refund 18% [0, 33] of a useful library's tax.
  - ARC training: none; the tax rises to 0.28 [0.03, 0.56].
- **Does MDL know when to stop? No, it stops early.**
  - Positive control: MDL keeps 5–7 abstractions while held-out cost keeps falling until 10–15.
    Stopping where MDL does costs 0.32 [0.19, 0.45] bits.
  - Negative control: MDL correctly keeps none.
  - ARC training: inconclusive, 0.53 [−0.30, 1.64] on 29 tasks.

![Held-out search cost against library size](figures/sweep.png)

*Held-out search cost (mean log2 evaluations, censored at 17) as abstractions are added in MDL
order, past MDL's stopping point (dashed: median over folds; dotted: each fold).*

- *Negative control (right):* every unused abstraction slows uniform-weight search, and learned
  weights remove that cost.
- *Positive control (centre):* cost keeps falling well past MDL's stop.
- *ARC training (left):* only 29 tasks are fit at any size, and one fold's sequence ends at 3
  abstractions.

*Bands: 95% bootstrap intervals over tasks.*

| | ARC training | Positive control | Negative control |
|---|---|---|---|
| Held-out tasks (fit by any cell) | 400 (28) | 200 (200) | 200 (200) |
| MDL library size, by fold | 2, 2, 0, 0, 1 | 7, 5, 5, 7, 6 | 0, 0, 0, 0, 0 |
| Tax on library-free tasks, uniform weights | +0.15 [0.05, 0.27], n = 23 | +0.90 [0.73, 1.06], n = 32 | no library |
| Same tasks, learned weights | +0.28 [0.03, 0.56] | +0.74 [0.59, 0.88] | no library |
| Share of the tax refunded | −80% [−447, 81] | 18% [0, 33] | no library |
| Payoff on library-using tasks, uniform weights | −3.34 [−5.58, −1.15], n = 4 | −4.32 [−4.73, −3.93], n = 168 | no library |
| Both levers on all tasks (lib/learned − base/uniform) | −0.61 [−1.44, 0.10] | −4.43 [−4.88, −3.99] | −0.03 [−0.16, 0.10] |
| Solved, base/uniform → lib/learned | 25 → 27 | 156 → 200 | 195 → 194 |
| Regret of MDL's stop, learned weights | 0.53 [−0.30, 1.64] | 0.32 [0.19, 0.45] | 0.00 |

*Changes are in bits of search per task (log2 evaluations), library at MDL's stop minus base
algebra. Pairs use tasks fit by at least one of the two cells, with unfit counted at 17.
"Uses the library" means a program found with the library contains an abstraction. Two of the
five ARC folds built no library; in the three that did, the tax is 0.32 [0.14, 0.51]
(exploratory, n = 11).*

**Why the refund fails for a useful library.** A unigram prior gives a useful abstraction a high
weight on every task, not only on the tasks that need it.

- **Positive control.** At MDL's stop the library holds 32–48% of the learned probability, more
  than its 28–35% share under uniform weights. Library-free searches therefore still try
  abstractions early.
- **The weight comes from the ops the abstractions absorb.** Against weights fit without the
  library, `hcat` costs 6.1–6.4 bits more and `vcat` 3.2–5.6 bits more.
- **ARC training.** The library holds 5–18% (uniform share 7–13%), and `hcat` and `vcat` rise by
  up to 1.8 bits.

Abstractions with no real reuse earn almost no weight and are tried late. On the negative
control, the per-abstraction slope on tasks that never use an abstraction falls from 0.139 to
0.033 (exploratory). See "Exploratory analyses" in [results/report.md](results/report.md).

## How it works

1. **Algebra.** Grids up to 30x30, with 13 symbols: `x`, nine unary ops (`flip_lr`, `flip_ud`,
   `transpose`, `crop`, four halves, `upscale2`) and `hcat`, `vcat`, `overlay`. There are no
   rotations, mirrors or tiles; the library has to invent them.
2. **Cost.** A symbol of probability p costs −log2 p bits, rounded up to 1/8 bit (Kraft holds).
3. **Search.** Bottom-up enumeration in cost order with observational equivalence. Each candidate
   executed is one evaluation. The budget is 2^17, and ties are broken by a fixed hash of the tree.
4. **Library.** Greedily add the one-hole abstraction (e.g. `hcat(a, flip_lr(a))`) that most
   shortens the definitions plus an adaptive unigram code of the solutions: Stitch at arity one,
   or byte-pair encoding on trees. The weights are add-one unigram; there are 3 wake-sleep rounds.
5. **Evaluation.** Five-fold cross-validation over tasks on {base, library at MDL's stop} x
   {uniform, learned weights}, plus a sweep to 16 abstractions. The sources are 400 ARC-AGI-1
   training tasks and 200 + 200 control tasks on real ARC inputs, built from a hidden library of
   mirrors, rotations and tiles (positive) or as random base programs (negative). ARC-AGI-1
   evaluation was searched once.

## Predicted versus observed

All predictions were committed before any experiment ran ([PREDICTIONS.md](PREDICTIONS.md)).

| | Prediction | Observed | Verdict |
|---|---|---|---|
| P0a | Positive control: every fold recovers ≥ 4 of 6 hidden abstractions | 6, 4, 4, 5, 5 | confirmed |
| P0b | Negative control: MDL keeps ≤ 1 abstraction per fold | 0 in every fold | confirmed |
| P0c | ARC wake 0 fits 15–45 of 400, with a fit-but-wrong case | 26 fit, 1 fit-but-wrong | confirmed |
| P1a | No search exceeds 2^bits evaluations | 0 of 18,844 fit searches | confirmed |
| P1b | Median gap bits − log2 E in [4, 12] | 5.86 [5.67, 6.04] | confirmed |
| P1c | Median OE saving in [1, 4] bits and under half the gap | 0.18 [0.15, 0.27]: under half, but far below 1 | refuted |
| P2 | Both levers' slopes (log2 E on bits) in [0.5, 1.0], within 0.3; r ≥ 0.8 | library 0.60 [0.56, 0.65], weights 0.66 [0.61, 0.70]; r = 0.97 | confirmed |
| P3a | ARC library-free tax in [0.3, 2.0] bits, interval excluding 0 | 0.15 [0.05, 0.27] | refuted (smaller) |
| P3b | Learned weights refund ≥ 50% of it | −80% [−447, 81] | refuted |
| P3c | Negative-control sweep: uniform slope 0.05–0.6 per abstraction, learned under a third of it | 0.048 [0.028, 0.067] and 0.004 [−0.006, 0.014] | refuted (narrowly, on the uniform slope) |
| P4a | Learned-weight regret of MDL's stop ≤ 0.25 bits in every source | ARC 0.53 [−0.30, 1.64]; positive 0.32 [0.19, 0.45]; negative 0.00 | refuted (positive control) |
| P4b | Uniform-weight optimum at or below MDL's stop, with uniform-code stop regret ≤ 0.25 | optimum 3 (ARC) and 10 (positive) against stops of 0–2 and 5–7; positive regret 0.43 [0.20, 0.67] | refuted |
| P5a | Positive control: solve rate +30 points or more (lib/learned vs base/uniform) | +22.0 [16.5, 28.0] | refuted |
| P5b | Positive library-using tasks: mean change ≤ −2 bits | −4.34 [−4.78, −3.91] | confirmed |
| P6a | Negative control: library − base within ±0.25 bits | 0.00, because MDL built no library | confirmed (trivially) |
| P6b | Negative control: learned weights alone help by 0.3–2.5 bits | −0.03 [−0.16, 0.10] | refuted |
| P7 | ARC wake-sleep: fits rise by ≥ 2, final library has a mirror or stack | 26 → 26 → 29; `hcat(a, flip_lr(a))`, `vcat(a, flip_ud(a))` | confirmed |
| P8 | Evaluation: base/uniform fits 5–25, lib/learned at least as many | base/uniform fits 4, lib/learned 8 | refuted (base fits fewer than 5) |

Notes on the refuted predictions:

- **P5a:** the base algebra already solves 78% of positive-control tasks. A single hidden
  abstraction is only 3–4 base nodes. In half of the solved tasks the search also found a
  shorter base program than the generating one, because hidden abstractions in a chain can cancel
  (rot180 applied twice is the identity). That leaves less room for a solve-rate gain than
  predicted.
- **P6b:** learned weights find nothing to exploit in random programs.
- **P1c:** most of the gap is Kraft slack (4.70 bits). Only a few percent of the code space at a
  given length is trees of that size; the rest goes to other sizes and to infinite trees,
  because the grammar branches more than once per node on average. Observational equivalence
  saves only 0.18 bits at the median, because most solutions are a handful of nodes deep.

## More results

**The loop (M1).** Wake-sleep on all 400 training tasks fits 26, 26 and then 29 tasks (25, 26, 29
solved). The final library has two abstractions:

- `f1 = hcat(a, flip_lr(a))`, used by 6 tasks;
- `f2 = vcat(a, flip_ud(a))`, used by 6 tasks.

Task IDs are in [results/report.md](results/report.md). In 2020–2021, DreamCoder on 36 ARC
symmetry tasks learned the same kind of flips and stacks.

**Bits bound search time (M3).** The counting bound holds: no fit search, out of 18,844, took
more than 2^bits evaluations. Across held-out (task, cell) pairs, bits predict log2 evaluations
with r = 0.97. One bit of description length is worth about 0.6 bits of search, whether it comes
from the library or from the weights: slopes 0.60 and 0.66.

![Description length against search cost](figures/bound.png)

*Every fit held-out (task, cell) pair. No point lies above the line y = x, which is the bound
2^bits. The gap is mostly Kraft slack (median 4.70 bits), not observational equivalence (median
0.18).*

**Solve rate against budget (M2).** [figures/solve_rate.png](figures/solve_rate.png) shows the
empirical distribution of evaluations to solution for each cell. On ARC training all four cells
end within two tasks of each other.

**Transfer to ARC-AGI-1 evaluation.** The library and weights learned on all 400 training
tasks were searched once on the 400 evaluation tasks. lib/learned solves 7 of them against 3
for base/uniform, a gain of 4 tasks [1, 8] (paired bootstrap; small n). base/learned and
lib/uniform solve 6 and 7.

## Limitations

- **Small n on real tasks.** Only 28 of 400 ARC training tasks are fit by any cell, and 4 of
  them use the library. Real-task intervals are wide; the controls carry the statistics.
  Whole-grid programs over this algebra reach only a few percent of ARC.
- **The ARC sweep is short.** One fold's greedy sequence ran out of abstractions used twice
  after 3, so the pooled ARC sweep stops at 3.
- **One configuration of everything.** One greedy order per fold, one seed for folds and
  control generation, one budget (2^17), one smoothing constant.
- **Narrow search.** Unigram weights only, and one-hole abstractions only.
- **Search cost counts evaluations, not time.** An abstraction is executed as its body, so its
  wall-clock cost is not counted.
- **The positive control's tax is measured on short programs.** Its 32 library-free tasks are
  2–4-node flip and transpose programs. The base search finds them in a median of 32 evaluations.
- **The library split is defined by outcomes.** "Uses the library" is defined by the programs
  found, so the tax/payoff split depends on outcomes. The definition was registered in advance.
  The exploratory analyses were added after the results and are labelled as such.
- **No by-name comparison with Alford et al.** Their 36 symmetry-task IDs are not listed in
  either paper, so that comparison is not made.
- **Cut for time:** task-conditional weights, the stretch experiment.

## Related work and what this adds

- **The bound is known.** Search in probability order finds a program of probability p within
  about 1/p steps: Levin (1973), with a modern proof for tree search in Orseau et al. (2018,
  Theorem 3).
  - This repo tests how tight the counting form is on held-out searches, and splits the gap into
    Kraft slack, the observational-equivalence saving and the stop within a cost level.
  - Probe (Barke et al., 2020) enumerates by cost level in the same way but rounds costs to the
    nearest integer, which can break the exact bound. Rounding up keeps it.
- **Library plus learned weights.** DreamCoder and EC2 learn both (Ellis et al., 2018; 2020).
  EC2's ablation separates "weights only" (62% of held-out list tasks) from "library plus
  weights" (79%). It has no arm with a library and no reweighting. That arm (lib/uniform) is
  what isolates the tax, and the 2x2 here adds it.
- **ARC.** DreamCoder on 36 ARC symmetry tasks with five grid primitives learned flips and stacks
  and went from 16 to 22 tasks solved (Banburski et al., 2020; Alford et al., 2021). Both report
  solve counts only. Bober-Irizar and Banerjee (2024) saw later library iterations sometimes
  lower performance on ARC, the closest prior sign of a tax.
- **The utility problem.** Learned control knowledge can slow a problem solver (Minton, 1988;
  1990). In ILP, forgetting learned programs helps at scale (Cropper, 2020). Neither measures a
  per-abstraction cost against a reweighting refund.
- **Compression.** Stitch (Bowers et al., 2023) learns multi-argument abstractions top-down; the
  compressor here is its arity-one case. Byte-pair encoding (Gage, 1994; Sennrich et al., 2016)
  and MDL lexicon induction (de Marcken, 1996; Goldsmith, 2001) are the string versions of the
  same greedy loop.
- **MDL's stopping point** has not, as far as could be found, been tested against held-out search
  cost before. Here it stops early. MDL charges for writing each definition down; search never
  pays that cost. Once learned weights make a rarely used abstraction cheap to carry, a larger
  library costs search little.

## Reproduce

```bash
make test        # lint and tests, about 30 s
make reproduce   # every figure and number from results/, without searching
make run         # the experiments (about 30 min on 8 cores; needs `make data`)
make data        # clone ARC-AGI-1 at the pinned commit
```

[results/report.md](results/report.md) lists every number quoted here, with its interval and n.
The raw results are in `results/`:

- `searches.jsonl`: one line per search;
- `runs.json`: each fold's library sequence and stopping points;
- `control_tasks.jsonl`: the generating program of every control task;
- `transfer.jsonl`: the evaluation-set searches.

## What next

- **Task-conditional weights.** The tax that survives reweighting comes from a prior that cannot
  tell which tasks need `hcat` raw and which need it inside a mirror. A prior conditioned on even
  one task feature, such as whether the output is larger than the input, is the smallest test of
  whether conditioning refunds a useful library's tax.
- **A stopping rule built for search.** For example, MDL without the definition term, or the
  held-out sweep itself.
- **Wider abstractions.** Multi-argument abstractions (Stitch) and larger budgets, to see whether
  the tax grows with the branching they add.
