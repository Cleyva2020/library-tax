# library-tax

Program synthesis by search tries programs built from a fixed set of symbols, cheapest first,
until one reproduces a task's examples. A symbol of probability p costs −log2 p bits, so a
program's cost is its length in bits. *Library learning* adds new symbols that stand for common
pieces of programs. This repo measures what a library costs the searches that do not use it, and
whether learning the symbol probabilities (the *weights*) from past solutions refunds that cost.

**Example.** On ARC grid puzzles, `hcat(x, flip_lr(x))` places a grid beside its mirror image.
Learned as an abstraction `f1`, that program shrinks from four symbols to two, `f1(x)`, and the
search reaches it sooner. Every other task pays for the new symbols. With 13 equally likely
symbols each costs log2 13 ≈ 3.7 bits; with 6 abstractions added, log2 19 ≈ 4.2 bits. A program
that does not use the library, such as the three-symbol `crop(flip_ud(x))`, becomes 1.6 bits
longer.

**Bits of search.** Search cost is log2 of the number of programs evaluated before a solution is
found, so one bit is a factor of two in evaluations. A bit of program length costs about 0.65
bits of search here, so that program should take about 1 bit more search: twice the evaluations.

**Finding.** On 200 held-out tasks built from a planted library (a synthetic control), the learned
library saves the 168 tasks that use it **4.3 bits** of search each and costs the other 32
**0.9 bits** each, close to the example's estimate. Learning the weights refunds only **18%** of
that cost, because a context-free prior gives a useful abstraction the same weight on every task;
it does refund most of the cost of abstractions that nothing reuses. Real ARC tasks point the
same way on small samples (23 tasks for the cost, 4 for the saving), and in the control, minimum
description length (MDL), the usual rule for choosing abstractions, stops adding them before
held-out search cost stops falling.

![Held-out search cost against library size](figures/sweep.png)

*Mean held-out search cost as abstractions are added in MDL's order, past its stop (dashed: median
stop; dotted: each fold), with 95% bootstrap bands. Left, real ARC: 29 tasks, one fold's sequence
ends at 3. Centre, planted library: cost keeps falling past MDL's stop. Right, no reuse: each
abstraction slows uniform-weight search, and learned weights cancel that.*

| | ARC training | Positive control (planted library) | Negative control (no reuse) |
|---|---|---|---|
| Held-out tasks (fit by any configuration) | 400 (28) | 200 (200) | 200 (200) |
| Abstractions MDL keeps, by fold | 2, 2, 0, 0, 1 | 7, 5, 5, 7, 6 | 0, 0, 0, 0, 0 |
| Cost to tasks not using the library, uniform weights | +0.15 [0.05, 0.27], n = 23 | +0.90 [0.73, 1.06], n = 32 | — |
| The same tasks, learned weights | +0.28 [0.03, 0.56] | +0.74 [0.59, 0.88] | — |
| Share of that cost refunded by learned weights | −80% [−447, 81] | 18% [0, 33] | — |
| Saving on tasks using the library, uniform weights | −3.34 [−5.58, −1.15], n = 4 | −4.32 [−4.73, −3.93], n = 168 | — |
| Cost per abstraction added past MDL's stop, uniform → learned | — | — | +0.048 → +0.004 |
| Regret of stopping where MDL does, learned weights | 0.53 [−0.30, 1.64], n = 29 | 0.32 [0.19, 0.45] | 0.00 |
| Tasks solved, base/uniform → library/learned | 25 → 27 | 156 → 200 | 195 → 194 |

*Bits of search per task, library at MDL's stop minus the 13 base symbols, with 95% paired
bootstrap intervals over tasks; unsolved tasks count as 17 bits. Regret: cost at each fold's MDL
stop minus the curve's minimum. Every number and n: [results/report.md](results/report.md).*

## How it works

1. **Algebra.** Grids up to 30x30 and 13 symbols: `x`, nine unary ops (`flip_lr`, `flip_ud`,
   `transpose`, `crop`, four halves, `upscale2`) and `hcat`, `vcat`, `overlay`. There are no
   rotations, mirrors or tiles; a library has to invent them.
2. **Cost.** A symbol of probability p costs −log2 p bits, rounded up to 1/8 bit (Kraft holds).
3. **Search.** Bottom-up enumeration in cost order with observational equivalence. Each candidate
   executed is one evaluation. The budget is 2^17; ties break by a fixed hash of the tree.
4. **Library.** Greedily add the one-hole abstraction (e.g. `hcat(a, flip_lr(a))`) that most
   shortens the definitions plus an adaptive unigram code of the solutions; MDL stops when none
   does. This is Stitch at arity one, or byte-pair encoding on trees. Weights are add-one unigram.
5. **Evaluation.** Three wake-sleep rounds; five-fold cross-validation over tasks on {base,
   library at MDL's stop} x {uniform, learned weights}, plus a sweep to 16 abstractions. Sources:
   400 ARC-AGI-1 training tasks, and 200 + 200 control tasks on real ARC inputs, generated from a
   planted library of mirrors, rotations and tiles (positive) or as random base programs
   (negative). ARC-AGI-1 evaluation was searched once.

## Predicted versus observed

Committed before any experiment ran ([PREDICTIONS.md](PREDICTIONS.md)): 9 of 18 held and 9 were
refuted (full table in [results/report.md](results/report.md)). Those behind the finding:

| | Prediction | Observed | Verdict |
|---|---|---|---|
| P3a | ARC: cost to library-free tasks 0.3–2.0 bits, interval above 0 | 0.15 [0.05, 0.27] | refuted (smaller) |
| P3b | Learned weights refund at least half of it | −80% [−447, 81] | refuted |
| P3c | Negative control: 0.05–0.6 bits per abstraction, under a third of that with learned weights | 0.048 [0.028, 0.067]; 0.004 [−0.006, 0.014] | refuted (narrowly) |
| P4a | Regret of MDL's stop at most 0.25 bits with learned weights, every source | positive control 0.32 [0.19, 0.45] | refuted |
| P4b | Uniform-weight optimum at or below MDL's stop | 10 against 5–7 (positive); 3 against 0–2 (ARC) | refuted |
| P5a | Positive control: at least +30 points of tasks solved | +22.0 [16.5, 28.0] | refuted |
| P5b | Positive control, library-using tasks: at most −2 bits | −4.34 [−4.78, −3.91] | confirmed |

P3a is diluted by the two ARC folds that built no library (in the other three: 0.32 [0.14, 0.51],
exploratory, n = 11). P5a missed because the base symbols already solve 78% of the control.

## More results

- **Why reweighting cannot refund a useful library.** In the positive control the library holds
  32–48% of the learned probability (uniform share 28–35%), taken from the symbols it absorbs
  (`hcat` +6.1–6.4 bits, `vcat` +3.2–5.6), so searches that do not need it still try it early.
  Unused abstractions earn little weight: on negative-control tasks that never use one, each
  costs 0.139 bits under uniform weights and 0.033 under learned weights (exploratory).
- **The length arithmetic** (exploratory). Under uniform weights, 0.65 times each library-free
  program's change in length predicts 1.01 bits against 0.90 measured in the positive control
  (r = 0.82 over tasks) and 0.47 against 0.32 on ARC (n = 11). The cost rises with length faster
  than predicted: 0.58 bits per symbol [0.39, 0.82] against 0.34. Under learned weights the
  arithmetic predicts 0.47 against 0.74: reweighting adds search beyond what it adds to length.
- **Bits bound search time.** No fit search, out of 18,844, took more than 2^bits evaluations
  ([figures/bound.png](figures/bound.png)). Of the median gap of 5.86 bits, 4.70 is Kraft slack
  and 0.18 observational equivalence. Bits predict log2 evaluations with r = 0.97, at 0.60 bits
  of search per bit for the library and 0.65 for the weights (the rate used above: no library).
- **The loop on all 400 training tasks** fits 26, 26, then 29 tasks and learns
  `hcat(a, flip_lr(a))` and `vcat(a, flip_ud(a))`, each used by 6. Searched once with them,
  ARC-AGI-1 evaluation gives 7 solved against 3 for base/uniform, +4 [1, 8]
  ([figures/solve_rate.png](figures/solve_rate.png) shows solve rate against budget).

## Limitations

- **Small n on real tasks.** 28 of 400 ARC training tasks are fit at all and 4 use the library;
  two folds built no library and the ARC sweep ends at 3. The controls carry the statistics.
- **Short programs.** The positive control's library-free tasks are 2–4-node flip and transpose
  programs; longer programs are unmeasured.
- **One configuration:** one seed, one greedy order per fold, one budget (2^17), add-one
  smoothing, unigram weights, one-hole abstractions. Cost counts evaluations, not run time.
- **Outcome-defined split.** "Uses the library" depends on the programs found (the definition was
  registered); exploratory analyses came after the results (PREDICTIONS.md, Deviations).
- **Not done:** a by-name comparison with Alford et al. (2021), whose 36 task IDs could not be
  found; task-conditional weights, cut for time.

## Related work and what this adds

- **The bound.** Search in probability order finds a program of probability p in about 1/p steps
  (Levin, 1973; Orseau et al., 2018, Theorem 3); this repo measures how tight it is on held-out
  searches. Probe (Barke et al., 2020) rounds costs to the nearest integer, which can break it.
- **Library and weights.** EC2 compares weights only (62% of held-out list tasks) with library
  plus weights (79%), with no library-without-reweighting arm, the one that isolates this cost
  (Ellis et al., 2018). On ARC, DreamCoder reports solve counts only (Alford et al., 2021), and
  later library iterations sometimes hurt (Bober-Irizar and Banerjee, 2024).
- **The utility problem.** Learned knowledge can slow a problem solver (Minton, 1990; Cropper,
  2020); neither work prices an abstraction against a reweighting refund.
- **Compression.** The compressor is Stitch (Bowers et al., 2023) at arity one, or byte-pair
  encoding (Gage, 1994; Sennrich et al., 2016) on trees. MDL's stop has not, as far as could be
  found, been tested against held-out search cost; it stops early here, as it charges for writing
  definitions down, a cost search never pays.

## Reproduce

```bash
make test        # lint and tests, about 30 s
make reproduce   # every figure, number and verdict from results/, without searching
make run         # the experiments (about 30 min on 8 cores; needs `make data`)
make data        # clone ARC-AGI-1 at the pinned commit
```

`results/` holds every search (`searches.jsonl`, `transfer.jsonl`), each fold's library sequence
(`runs.json`) and the control tasks' generating programs (`control_tasks.jsonl`).

## What next

- **Task-conditional weights**, e.g. on whether the output is larger than the input: the smallest
  test of whether knowing where an abstraction applies refunds a useful library's cost.
- **Longer programs:** the cost on library-free programs of 5–10 symbols, where the short
  programs here suggest it grows faster than the length arithmetic predicts.
- **A stopping rule built for search**, such as MDL without the definition term.
