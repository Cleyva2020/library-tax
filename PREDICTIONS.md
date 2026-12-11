# Pre-registration

Written and committed before any search, compression or control-task generation has been run.
Every number below is a prediction, not an observation. Changes made after this commit are
listed under "Deviations" at the end, with the reason.

## Question

A learned library makes solutions shorter and the search space wider. When does an abstraction
pay for itself, and does the minimum-description-length (MDL) score that selects it know?

## The system, frozen

**Grid algebra.** Values are ARC grids (integer arrays, colours 0-9, at most 30x30). One leaf,
`x`, the task input. Nine unary ops: `flip_lr`, `flip_ud`, `transpose`, `crop` (bounding box
of non-zero cells), `top_half`, `bottom_half`, `left_half`, `right_half` (for an odd length
the middle row or column is dropped, so the two halves have equal size and a one-cell
separator line is excluded), `upscale2` (each cell becomes a 2x2 block). Three binary ops:
`hcat`, `vcat`, `overlay` (cells of the first argument where non-zero, else the second; equal
shapes only). An op returns nothing when it does not apply (shape mismatch, result larger than
30x30, empty grid). 13 symbols in all. Rotations, mirrors and tiles are absent on purpose. The
set was fixed by inspecting training tasks only; `overlay` was kept because training tasks
such as `e3497940` and `e98196ab` combine the two halves of the input.

**Grammar and cost.** A grammar is a symbol set with a probability per symbol. A symbol costs
`q(s) = ceil(8 * -log2 p(s)) / 8` bits: rounded *up* to 1/8 bit, so that the quantised
code lengths still satisfy Kraft's inequality, `sum_s 2^-q(s) <= 1`. A program costs the sum
of `q` over its nodes. All ordering, bounds and bit counts use `q`.

**Search.** Bottom-up enumeration by increasing cost with observational equivalence (OE): a
candidate is kept only if its tuple of outputs on the training inputs is new. One evaluation
is one candidate (one symbol applied to already-computed children) executed on all training
inputs, whether it fails, duplicates an earlier value, or is new. Within one cost level,
candidates are evaluated in the order of a fixed 64-bit hash of their syntax tree, which acts
as a reproducible random tie-break with no preference for any symbol. The search stops at the
first candidate whose outputs equal every training output, or after the budget
`B = 2^17 = 131,072` evaluations. The same budget and counting are used for every
configuration. Because no op creates a colour, a task whose training outputs contain a colour
absent from the corresponding input cannot be fit by any program; it is recorded as unsolved
at budget without running (identical to running it).

**Library learning.** Candidate abstractions are one-hole abstractions: take a subtree of a
corpus program and replace every occurrence of one sub-expression by a variable, keeping only
bodies with no free `x`. Candidates must match at least twice in the current corpus. The
description length of a library plus corpus is

- definitions: abstraction `i` (0-based) costs `|body| * log2(13 + i)` bits (a uniform code
  over the 12 ops, the `i` earlier abstractions and the hole);
- corpus: the symbols of the rewritten corpus under the adaptive add-one (Laplace) code, which
  equals `log2 C(T+N-1, N-1) + log2(T! / prod_s n_s!)` for symbol counts `n_s`, total `T`,
  alphabet size `N`. This is the two-part code for a unigram model: the counts, then which
  arrangement.

Greedy compression adds the candidate with the largest saving, rewrites the corpus
(top-down, outermost match first), and repeats; MDL stops at the first non-positive saving.
This is Stitch restricted to arity one, and byte-pair encoding lifted from strings to trees.

**Weights.** Learned weights are add-one unigram frequencies over the alphabet, counted in the
rewritten corpus: `p(s) = (n_s + 1) / (T + N)`. Uniform weights are `p(s) = 1/N`.

**Wake-sleep.** Wake 0 searches with the base algebra and uniform weights. Each sleep phase
re-learns the library from scratch on the corpus (the latest fitting program of every task fit
so far, inlined to the base algebra) and refits the weights. Wakes 1 and 2 search with the
current library and learned weights. The final library and weights come from the sleep after
wake 2. Corpus programs are chosen by fitting the training pairs only; test outputs are never
used for learning.

## Task sources and splits

- **Real.** ARC-AGI-1 training, 400 tasks, five-fold cross-validation over tasks (fold
  assignment: seeded permutation of the sorted IDs, seed 0). Each fold runs wake-sleep on the
  other four folds and is evaluated on its own tasks, so every held-out task is measured with a
  library and weights learned without it. The full 400-task wake-sleep run is the M1
  demonstration and supplies the library for the transfer test: ARC-AGI-1 evaluation, 400
  tasks, run once at the end with no design change afterwards. Expect only a few dozen
  solvable real tasks; that is the nature of whole-grid programs on ARC, and it is reported as
  small n. Alford et al. (2021) do not list the IDs of their 36 symmetry tasks, so no by-name
  comparison is possible.
- **Positive control (instrument check).** 200 tasks, seed 1. A hidden library of six
  abstractions, `mirror_h(a) = hcat(a, flip_lr(a))`, `mirror_v(a) = vcat(a, flip_ud(a))`,
  `rot90(a) = transpose(flip_ud(a))`, `rot180(a) = flip_ud(flip_lr(a))`,
  `tile_h(a) = hcat(a, a)`, `tile_v(a) = vcat(a, a)`. Each task's program is a chain of
  `k ~ U{1,2,3}` hidden abstractions (drawn uniformly with replacement), applied with
  probability 1/2 to one random base unary op of `x`. Inputs are the train and test inputs of
  a random real training task; a draw is rejected if the program fails on any input or leaves
  every training input unchanged. Same five-fold protocol.
- **Negative control.** 200 tasks, seed 2. Programs are uniform random trees of the base
  algebra with `s ~ U{3,4,5,6}` nodes, same inputs and rejection rule. There is no reuse
  beyond chance. Same five-fold protocol.

## Configurations and metrics

The 2x2 on held-out tasks: {base algebra, base + learned library} x {uniform, learned
weights}. "Base, learned" weights are fit to the same final corpus, inlined. All four cells
share the corpus, so they differ only in representation and weights.

- **Fit**: the first program found reproduces every training pair. **Solved**: fit and also
  correct on every test input. **Fit-but-wrong** is reported separately.
- **Evaluations to solution** `E`; a task not fit within `B` is censored at `B`.
- **Search cost** of a task: `log2 E`, with censored tasks at `log2 B = 17` (a restricted
  mean, conservative for any difference). Paired differences between two configurations use
  tasks fit by at least one of them.
- **Bits**: the cost `q` of the found program under the configuration's grammar. Mean bits
  per cell are reported over the tasks fit in all four cells, so cells are compared on the same
  tasks.
- **Solve rate against budget**: the empirical distribution of `E` over all tasks of a source.
- **Uses the library**: a program found by either library configuration contains an
  abstraction. This split separates payoff (library-using tasks) from tax (library-free
  tasks).
- **Uncertainty**: paired bootstrap over tasks, 10,000 resamples, seed 0, percentile 95%
  intervals. Held-out tasks are pooled over folds.
- **Bound decomposition (M3)**, for every fit (task, configuration):
  `bits - log2 E = [bits - log2 #trees(<= bits)] + [log2 #trees(<= bits) - log2 C_L] + [log2 C_L - log2 E]`:
  Kraft slack (the counting bound against the true number of trees at or below that cost,
  computed exactly by dynamic programming over the quantised grammar), the OE saving (trees
  never generated, against `C_L`, the candidates OE generates up to the end of the solution's
  cost level), and the within-level stop.
- **Sweep (M4)**: for each fold, continue the greedy MDL sequence past the stop to 16
  abstractions (or until no candidate matches twice). At each library size `k`, held-out
  search cost under uniform weights and under learned weights refit at that `k`. `k_MDL` is
  MDL's stop (adaptive code). `k_U` is the minimiser of the same description length with the
  uniform code `T * log2 N` for the corpus, along the same sequence. Sweep cost is averaged
  over the held-out tasks fit by at least one (k, weighting). Regret of a stopping
  rule: mean held-out cost at each task's own-fold stop minus the minimum over `k` of the
  pooled curve.
- **Hidden-library recovery**: a learned abstraction recovers a hidden one if their outputs
  (including failure) agree on 64 random probe grids.

## Predictions

Each has a point guess, a range, and what falsifies it.

**P0. Instrument and scale.**
- P0a. Positive control: the final library of every fold recovers at least 4 of the 6 hidden
  abstractions (point: 5). Falsified if any fold recovers fewer than 4.
- P0b. Negative control: MDL keeps at most 1 abstraction in every fold (point: 0). Falsified
  if any fold keeps 2 or more.
- P0c. Real training, wake 0 (base, uniform) fits 15-45 of 400 tasks (point 28), with at
  least one fit-but-wrong task. A scale check, not a hypothesis.

**P1. Bits bound search time.**
- P1a. No fit (task, configuration) has `log2 E > bits`. Any violation is a bug.
- P1b. The median gap `bits - log2 E` over fit pairs lies in [4, 12] bits (point 7).
- P1c. OE is the smaller share of the gap: the median OE saving lies in [1, 4] bits and is
  less than half the median gap. Falsified if the median OE saving exceeds half the median gap.

**P2. One currency.** For tasks fit in both configurations of a pair, regress the change in
`log2 E` on the change in bits (OLS with intercept), separately for the library lever
(library vs base, uniform weights) and the weights lever (learned vs uniform, base algebra),
pooling the three sources. Prediction: both slopes lie in [0.5, 1.0] and differ by less than
0.3. Falsified if a slope falls outside [0.4, 1.1], or the slopes differ by more than 0.3 with
a bootstrap interval for the difference that excludes 0. Also: the pooled Pearson correlation
between bits and `log2 E` over all fit (task, configuration) pairs is at least 0.8.

**P3. The library tax and its refund.**
- P3a. On held-out library-free real tasks, the library with uniform weights costs more than
  the base algebra with uniform weights: mean paired difference in `log2 E` in [0.3, 2.0] bits
  (point 0.9), interval excluding 0. Falsified if the interval includes 0 or lies outside the
  range.
- P3b. Learned weights refund at least half of it:
  `tax_learned = mean(log2 E[lib, learned] - log2 E[base, learned])` on the same tasks is at
  most half of `tax_uniform` (point refund: 80%). Falsified if the refund is below 50%.
- P3c. In the sweep on the negative control, where no abstraction is useful, held-out cost
  under uniform weights rises with library size at 0.1-0.4 bits per added abstraction
  (slope of a line fit over `k`); under learned weights the slope is less than a third of
  that. Falsified if the uniform slope is outside [0.05, 0.6] or the learned slope is more
  than a third of it.

**P4. MDL's stopping point.**
- P4a. Under learned weights, the regret of stopping at `k_MDL` is at most 0.25 bits for each
  source. Falsified if regret exceeds 0.25 bits and the paired interval for
  `cost(k_MDL) - cost(k*)` excludes 0.
- P4b. Uniform-weight search prefers smaller libraries: the minimiser of held-out cost under
  uniform weights is at most `k_MDL`, and stopping at `k_U` has uniform-weight regret at most
  0.25 bits. Falsified as in P4a.

**P5. The positive control shows the predicted speedup.**
- P5a. Held-out solve rate at `B`: library with learned weights minus base with uniform
  weights is at least +30 percentage points (point +45).
- P5b. On held-out library-using tasks fit by both of those configurations, the mean change in
  `log2 E` is at most -2 bits (point -4).

**P6. The negative control shows no library effect.**
- P6a. Held-out mean paired difference, library minus base, has absolute value at most 0.25
  bits under each weighting, with an interval that includes 0.
- P6b. Learned weights alone still help a little, by learning generic structure such as how
  often `x` occurs: base-learned minus base-uniform lies in [-2.5, -0.3] bits.

**P7. Real tasks, wake-sleep on all 400 training tasks (M1).** Fit tasks rise from wake 0 to
wake 2 by at least 2 (point +4), and the final library contains a horizontal or vertical
mirror or stack (`hcat`/`vcat` of a grid with itself or its flip).

**P8. Transfer to ARC-AGI-1 evaluation (one run).** Base with uniform weights fits 5-25 tasks
(point 12); library with learned weights fits at least as many.

## Deviations

Recorded after the experiments ran. The system, the task sources, the budget and the registered
metrics are unchanged. `make reproduce` scores every prediction above against the results, by the
criteria stated here, in `results/report.md`; the README repeats those behind its main finding.

1. **Identical searches are counted once.** Where MDL kept no abstraction (every negative-control
   fold and two of the five real folds), the library cells are the same searches as the base
   cells. Those pairs carry no information about the library lever, so they are left out of
   P2's library-lever regression, and each such search enters the bound decomposition once.
2. **Analyses added after seeing the results**, labelled exploratory wherever they appear: the
   real-task tax restricted to folds that built a library; the sweep slope on tasks that no
   library size or weighting solves with an abstraction; the learned probability that moves
   from base ops to abstractions at the MDL stop; the library-free tax predicted from the change
   in the found program's length times the weights lever's P2 slope; the P3 tax and refund at a
   fixed library size in both controls; a bootstrap over folds instead of tasks; t-intervals for
   samples under ten; an exact sign test for the transfer gain; and the share of evaluated
   candidates that contain an abstraction. The positive control's tax and refund use the
   registered P3 definitions, applied to a second source.
3. **Instrument test size.** The plan did not fix the scale of the pipeline test in
   `tests/test_instrument.py`. A 40-task version recovered only 2 of the 6 planted
   abstractions, because with so few programs the adaptive code rarely pays for a new symbol.
   It was enlarged to 150 tasks at budget 2^12 before the experiments in `results/` ran. A
   full-scale check of one positive-control fold during that step recovered all six.
4. **Tie-break orders.** A later revision gave the search an option to pick another tie-break
   order and a count of evaluated candidates that contain an abstraction. Neither changes a
   search in the original order: repeated with it, the 800 held-out positive-control searches
   match `results/searches.jsonl` exactly. `results/tiebreaks.jsonl` holds the positive control's
   held-out 2x2 in four further orders, with the libraries and weights fixed.

## Addendum: weights that look at the task

Registered on 2026-12-10, before any search with the two weightings below. Everything above
this section, and every file in `results/` written before this date, stays as it is.

**Question.** When the search's weights depend on one cheap look at the task, how much of a
useful library's cost on library-free tasks is given back, and does the saving on
library-using tasks survive?

**Design.** Positive control only: the same 200 held-out tasks, five folds, libraries at the
MDL stop, budget, add-one smoothing, and the registered split into 168 library-using and 32
library-free tasks. ARC is not rerun: with 28 tasks fit by any configuration there is too
little to fit weights per group. Two weightings join uniform and usage weights.

- *By shape.* A fold's training tasks are grouped by whether their training examples' output
  grid is larger than, the same size as, or smaller than the input, by area. A task whose
  examples disagree goes with the majority, and a tie counts as same size. Unigram weights are
  fit per group with add-one smoothing, and a held-out task is searched with its own group's
  weights. A group with fewer than 5 training tasks would use the overall weights; the
  smallest group in these folds has 16 tasks.
- *By use.* Two groups: training tasks whose program at the MDL stop uses an abstraction, and
  the rest. A held-out task gets the group of its registered label. No real system could know
  that label in advance, so this is a reference for weights of this form, not a method. The
  smallest group has 9 tasks.

Each weighting has a base-grammar cell and a library cell, as in the 2x2, searched in the
original tie-break order and four others: 4,000 searches, run once.

**Measures.** Cost to library-free tasks (library cell minus base cell, in bits of search);
refund = 1 − cost under the weighting / cost under uniform weights, each reported beside the
same comparison in bits; saving on library-using tasks; mean bits of search over all 200
tasks; 95% paired bootstrap intervals over tasks. Verdicts use the original tie-break order.
The other four are reported as a range, all on the registered split, with the usage-weight
range recomputed on that split from `results/tiebreaks.jsonl`. Per fold: the shares of
library-using and library-free training tasks in each shape group, the mutual information
between shape and library use, and the library's share of probability under each group's
weights.

**What the length arithmetic predicts.** From the training folds only, with each training
task's weights fit without it: the change in a library-free program's length between the two
grammars, times the weights lever's exchange rate (0.655, P2).

| weighting | predicted cost to library-free tasks (bits of search) | predicted refund |
|---|---|---|
| uniform | 1.00 | |
| usage | 0.56 | 44% |
| by shape | 0.27 | 72% |
| by use | 0.18 | 82% |

On the existing results the same arithmetic gives 1.00 for uniform weights against a measured
0.90, and 0.56 for usage weights against 0.74: it overstates the usage refund (44% against
18%), so the predictions rest on differences between weightings. The measured by-shape cost
is reported beside the arithmetic's 0.27, without a verdict. In the training folds, shape
carries 0.09–0.40 bits of information about library use, 26–50% of its entropy.

**Predictions.** Each verdict is Confirmed, Refuted or Inconclusive, and an Inconclusive
verdict is reported as such.

- **A1.** By-shape weights refund at least 20 points more than usage weights (arithmetic: 29
  points; 20 to 68 in each fold). Confirmed if the difference is at least 20 points and its
  interval lies above 0. Refuted if the interval's upper end is below 20. Inconclusive
  otherwise.
- **A2.** On library-using tasks, by-shape weights save at least as much as usage weights, to
  within 0.25 bits (arithmetic: 0.15 bits more; 0.00 to 0.22 more in each fold). The
  difference is the by-shape saving minus the usage saving, so a positive difference means
  by shape saves more. Confirmed if its interval lies above −0.25 bits. Refuted if it lies
  entirely below −0.25. Inconclusive otherwise.
- **A3.** The by-use reference refunds at least half of the uniform-weight cost (arithmetic:
  82%; at least 57% in each fold). It is a reference that no real system could use: if A1
  fails, it shows whether the feature or the form of the weights falls short. Confirmed if the
  refund is at least 50% and its interval lies above 0. Refuted if the interval's upper end is
  below 50%. Inconclusive otherwise.

2026-12-10, after the results: `results/report.md` adds two descriptions, held-out tasks by shape
and library use, and intervals that resample groups of library-free tasks sharing a fold and a
generating program; the verdicts use the intervals registered above.

## Second addendum: analyses added after the results

Recorded on 2026-12-10, after every result above. Nothing here was registered in advance, nothing
here changes a verdict, and every line above stays as it is. `src/library_tax/after_results.py`
computes these; its searches (`results/after_results.jsonl`, `make run`) take seconds, and
`make reproduce` prints the numbers in `results/report.md` under "Computed after the results".
Positive control unless stated. Refund = 1 − mean library-minus-base cost with the weighting /
the same mean with uniform weights.

- **Five tie-break orders on the registered split.** For the 32 registered library-free tasks,
  each task's cost under each weighting (uniform, usage, by shape, by use) is averaged over the
  five orders in `results/tiebreaks.jsonl` and `results/task_weights.jsonl`, and the refund is
  taken on those averages. Intervals resample tasks, and separately the five folds. The refund
  in each order on the same 32 tasks is reported beside it.
- **Split by the generator.** Positive control: tasks whose generating program uses no hidden
  abstraction that their fold's library recovered, fit by a uniform-weight cell in every order;
  cost and refund averaged over the five orders. Negative control, library of six forced past
  MDL's stop: tasks whose generating program has no subtree that is an instance of one of their
  fold's six abstraction bodies, beside all tasks and the outcome-defined split.
- **Program length.** On library-free tasks fit in all four cells: the mean change in the found
  program's bits, library minus base, under each weighting, and the refund in those bits.
- **Primitive operations.** The library searches at the MDL stop, original order, rerun with a
  counter of primitive grid-op calls; a search's cost is the calls per training input plus one for
  the leaf, so a search without abstractions costs exactly its evaluations. Cost, saving and
  refund in log2 of that count.
- **The learned-weight cost split in two.** The library searched with learned weights at the MDL
  stop but every abstraction's count set to zero (add-one gives it 1/(T+N)), the base ops keeping
  their counts, in all five orders. Its cost against base with learned weights is the base ops'
  reweighting; the learned-weight library minus it is the abstractions' weight.
- **ARC.** The library-using held-out tasks whose library program fits but is wrong on test, the
  saving on the others with a t-interval, and on ARC-AGI-1 evaluation the tasks lib/learned
  solves that base/learned does not, and the reverse.
- **Confirmations that could not fail.** P1a holds by the construction of the search order, and
  P6a follows from P0b: with no abstractions, the library cells are the base searches. The report
  marks both.

## Third addendum: by-use weights given to the wrong group

Registered on 2026-12-10, before any search with the weighting below. Everything above this
section, and every file in `results/` written before it, stays as it is.

**Question.** The by-use weights give back most of the library's cost because the search is told
each task's group. A recogniser of the group makes mistakes. What does one mistake cost in each
direction, and how often may a recogniser be wrong before it does no better than context-free
learned weights?

**Design.** Positive control only, one new arm, *by use, swapped*: every held-out task is searched
with the library at the MDL stop and the by-use weights of the group it does not belong to.
The groups, the weights (fit per fold on training tasks by their true use, add-one, the same
minimum-group rule), the five tie-break orders and the budget are those of the by-use arm; no
base-grammar cell is run. 200 tasks × 5 orders = 1,000 searches, run once
(`src/library_tax/swapped.py`, `results/swapped.jsonl`). A recogniser that sends each task to
the wrong group with probability q gives it the right-group cost with probability 1 − q and the
swapped cost with probability q, so every error rate follows from the two arms.

**Measures.** A task's cost is log2 E of its library-cell search, averaged over the five orders;
a task not fit within the budget counts as 17 bits. Right = the by-use arm, usage = learned
weights without groups (`results/tiebreaks.jsonl`), swapped = the new arm. The 32 registered
library-free and 168 library-using tasks.

- G: usage minus right, mean over library-free tasks (what correct routing saves them).
- L: swapped minus right, mean over library-using tasks (what misrouting costs them).
- The other way round: swapped minus usage on library-free tasks, and usage minus right on
  library-using tasks.
- q* = (C_usage − C_right) / (C_swapped − C_right), with C the mean over all 200 tasks: the
  misrouting rate, applied to every task, at which the recogniser's mean cost equals usage
  weights'. Also the break-even when only library-using tasks are misrouted:
  (C_usage − C_right) × 200 / Σ over library-using tasks of (swapped − right).
- The number of swapped searches that do not fit.
- 95% intervals: bootstrap over the 200 tasks (10,000 resamples, seed 0, as elsewhere), and over
  the five folds beside it. G and L are taken on the library-free and library-using tasks within
  each resample.

**Predictions.** Each verdict is Confirmed, Refuted or Inconclusive, on the intervals over tasks.

- **R1.** Wrongly withholding the library costs more than rightly withholding it saves: L > G.
  Expected L about 2 bits and G about 0.6, because add-one smoothing leaves an abstraction about
  4 bits dearer in the library-free group's weights than in its own group's, and a bit of length
  costs about 0.6 bits of search. Confirmed if the 95% interval of L − G lies above 0; Refuted if
  it lies below 0; Inconclusive otherwise.
- **R2.** A recogniser must be right more than four times in five to beat having none:
  q* < 0.20. Expected near 0.1, because library-using tasks are five times as common as
  library-free ones and each misrouted one costs L. Confirmed if the 95% interval of q* lies
  below 0.20; Refuted if it lies above 0.20; Inconclusive otherwise.

Every other quantity above is reported without a rule. The negative control and ARC are not run
for this arm. This arm and these numbers are the whole of this addendum: nothing is added after
them, whatever the result.

## Fourth addendum: a learned router for the by-use weights

Registered on 2026-12-10, before any router is fit to the control's tasks. Everything above this
section, and every file in `results/` written before it, stays as it is.

**Question.** The third addendum found that a recogniser must misroute fewer than 15% [11, 19] of
tasks to beat context-free learned weights in this control. Can a router that looks only at a
task's examples reach that bar, and how much of the possible saving does it get?

**Design.** Positive control only. In each fold, a router is fit to the fold's training tasks with
their groups exactly as the by-use arm defines them (whether the program at the MDL stop uses an
abstraction) and predicts the group of each held-out task from that task's own training examples;
the test pairs are not used. A held-out task's cost is the by-use arm's (right group) when the
prediction is right and the swapped arm's (wrong group) when it is wrong, each averaged over the
five tie-break orders. No search is run (`src/library_tax/router.py`, `results/router.jsonl`).

- *Features*, each averaged over the task's training examples: output height over input height;
  output width over input width; output area over input area; number of colours in the input and
  in the output (background 0 counted); whether the output is left-right symmetric and whether it
  is up-down symmetric, and the same two for the input; for an example whose output has the
  input's shape, the share of equal cells, else 0. All generic; none tests a specific program.
- *Classifier*: logistic regression, features standardised on the fold's training tasks (a
  feature with no spread there is left at zero), summed log-loss plus 1.0/2 times the squared
  coefficients (intercept not penalised), fit by Newton's method with numpy. Library-using if the
  probability is at least 0.5. Deterministic; no tuning; no second model after the results.
- *Baselines*, for comparison only: every task library-using; and by shape, each shape group
  (larger, same, smaller, as in the first addendum) sent to the group most of its training tasks
  are in (a tie, or an empty shape group, to the training majority).

**Measures.** On the 200 held-out tasks: the misrouting rate; library-using tasks sent to the
library-free group and the reverse; mean cost; saving = mean cost with usage weights minus mean
cost with the router's weights; share of the perfect router's saving = that saving divided by
usage minus right-group mean cost. The same for both baselines. Every task-level 95% interval is
the repo's bootstrap over tasks (10,000 resamples, seed 0), with an interval over the five folds
beside it. The fitted coefficients per fold.

**Predictions.** Each verdict is Confirmed, Refuted or Inconclusive, on the intervals over tasks.

- **T1.** The router clears the third addendum's bar: it misroutes fewer than 15% of the 200
  held-out tasks. Expected about 7%. Confirmed if the 95% interval of the misrouting rate lies
  below 0.15; Refuted if it lies above 0.15; Inconclusive otherwise.
- **T2.** Routed search is cheaper than context-free learned weights: mean cost with usage weights
  minus mean cost with the router's weights, over all 200 tasks. Expected about 0.15 bits of the
  0.28 that a perfect router saves (5.92 − 5.64, third addendum). Confirmed if the 95% interval
  lies above 0; Refuted if it lies below 0; Inconclusive otherwise.

Known before any fit, from the registered split alone: calling every task library-using misroutes
the 32 library-free tasks, 16% of 200, so T1's bar sits just below the simplest baseline.

**Limit, stated before the run.** The control's tasks come from a generator, so a router that
clears the bar here shows that the bar is reachable when a task's examples carry the signal. It
is not evidence about real tasks, where 4 held-out ARC tasks use the library.

This router and these numbers are the whole of this addendum: nothing is added after them,
whatever the result.
