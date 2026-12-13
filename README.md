# library-tax

**Abstract.** Program synthesis by search tries programs in order of cost until one reproduces a
task's examples. *Library learning* adds symbols that stand for reused pieces of programs, so the
programs that use them get shorter and are found sooner. Every added symbol also takes probability
from the others, so every program that does not use the library gets longer and is found later. This
repo measures that cost, the library tax, and what gives it back. In a synthetic control (200
held-out tasks generated from planted mirror, rotation and tile abstractions on ARC grids), the
learned library saves the 168 tasks that use it 4.4 bits of search (about 21 times fewer programs
tried) and costs the other 32 tasks 0.84 bits (about 1.8 times more), with equally weighted symbols.
Those 32 are rotation tasks, most of them rotations the learner failed to capture, not tasks
unrelated to the library. Learning one set of symbol weights from past solutions gives back little
of that cost: 11% [−5, 27] averaged over five orderings of equal-cost programs, 18% [0, 33] in the
single ordering that was registered (the averages, used for the figures above, were added after the
results). One set of weights gives an abstraction the same weight on every task. Weights that know
exactly which tasks use the library give back 87% [80, 94]. Telling which tasks those are is the job
of a recogniser that looks at the task, such as DreamCoder's recognition network or a language model
that proposes programs, and the job has a bar: in this control, where 168 of 200 tasks use the
library, a recogniser beats one shared set of learned weights only if it sends fewer than 15% [11,
19] of tasks to the wrong group. A simple learned recogniser erred on 11% [7, 15.5] of these
generated tasks, too close to the bar to call. On real ARC tasks the cost is positive but smaller
than predicted: 0.15 bits [0.05, 0.27] on the 23 registered tasks, and 0.32 [0.14, 0.51] on the 11
of them from folds that learned a library (the other 12 pay nothing by construction). The saving and
the refund on ARC are undetermined.

A symbol of probability p costs −log2 p bits, so a program's cost is its length in bits; the symbol
probabilities are the *weights*.

**Example.** On ARC grid puzzles, `hcat(x, flip_lr(x))` places a grid beside its mirror image.
Learned as an abstraction `f1`, that program shrinks from four symbols to two, `f1(x)`, and the
search reaches it sooner. Every other task pays for the new symbols. With 13 equally likely
symbols each costs log2 13 ≈ 3.70 bits; with 6 abstractions added, log2 19 ≈ 4.25 bits. The search
keeps costs in eighths of a bit, so it charges 3.75 and 4.25, and a program that does not use the
library, such as the three-symbol `crop(flip_ud(x))`, becomes 1.5 bits longer.

**Bits of search.** Search cost is log2 of the number of programs evaluated before a solution is
found, so one bit is a factor of two in evaluations. When the library changes, a bit of program
length costs about 0.6 bits of search here, so that program should take about 0.9 bits more
search: nearly twice the evaluations.

**Finding.** In a synthetic control (200 held-out tasks built from a planted library), the learned
library saves the 168 tasks that use it **4.4 bits** of search and costs the other 32 **0.84 bits**,
on average over five orderings of equal-cost programs (4.2–4.6 and 0.73–0.93 in single orderings),
about what the example predicts. Those 32 are rotation tasks, and in 26 of them the learner missed
the rotation, so they are tasks the library should have served, not tasks it has nothing to do with.
Split by the generating program instead of by the program the search found, the cost is 0.87 bits
[0.77, 0.98] on the 26 of those 32 tasks whose generating program uses no abstraction the learner
recovered. A broader sample comes from a control with no planted reuse: 0.85 [0.67, 1.02] on the 180
tasks whose generating program contains none of a forced library's six abstractions. Learning the
weights gives back **11%** of the cost averaged over the orderings (95% interval −5% to 27% over
tasks, −10% to 26% over folds; 18% [0, 33] in the registered ordering), which cannot be told from
zero, and the interval's upper end (27% over tasks, 26% over folds) is well below one half. The
learned weights shorten these tasks' programs, giving back 54% [42, 64] of the added length, but
barely shorten the search for them: a context-free prior gives a useful abstraction the same high
weight on every task. Weights fit separately for tasks whose output grid is larger than, the same
size as, or smaller than the input give back **73%** [61, 86] and save library-using tasks as much
as usage-based weights do; weights that knew exactly which tasks use the library give back 87% [80,
94].

A recogniser that sometimes sends a task to the wrong group pays for each mistake (registered before
it ran, [third addendum](PREDICTIONS.md)): a library-using task searched with the library-free
group's weights loses 1.87 bits [1.63, 2.10], more than the 1.30 [1.07, 1.53] that a library-free
task gains from its own group's weights over context-free learned weights. That gain exceeds the
library's whole cost to these tasks because the group's weights also favour the symbols its own
tasks use, so the search with the library and its own group's weights runs about half a bit faster
than the base search with learned weights. All 1,000 wrong-group searches still fit. Misrouting
every task at the same rate, the recogniser beats context-free learned weights only while it errs on
fewer than 15% [11, 19] of tasks (18% [13, 25] if only library-using tasks are misrouted); that
holds for this control, where 168 of 200 tasks use the library; if each task's costs stayed the
same, the break-even would rise as that share falls. A router that looks only at a task's examples,
a logistic classifier on generic grid features fit per fold on the training tasks, picks which
group's weights each held-out task is searched with; no new search is needed, because both groups'
costs are already measured (registered before it was fit, [fourth addendum](PREDICTIONS.md)). It
misroutes 22 of 200 tasks, 0.110 [0.070, 0.155]: the upper end is above the 15% bar, and so are the
Wilson and exact intervals, so whether it clears the bar is undecided. It still searches 0.116 bits
[0.025, 0.205] per task faster than context-free learned weights, about 40% [10, 66] of a perfect
router's 0.29. Sending every task to the library group misroutes 16% and saves nothing (−0.03
[−0.08, 0.03]). Routing by output shape misroutes 14.5% and saves 0.08 [−0.01, 0.16]. The router's
mistakes are rotations sent to the library group and, mostly, mirrors or tiles of a half or a crop
sent to the library-free group: tasks whose output has about the input's area, where output shape
gives little signal. In the same control, minimum description length (MDL), the usual rule for
choosing abstractions, stops adding them before held-out search cost stops falling. That is shown
only in a control whose programs chain 1 to 3 planted abstractions; on ARC the regret's interval
includes zero.

**How far to trust it.** The averages over orderings, the two broader estimates and the length
comparison were computed after the results ([second addendum](PREDICTIONS.md)). The task-shape
test was registered before it ran ([addendum](PREDICTIONS.md)), and each ordering gives 70–76%.
But in this control the output shape nearly decides whether the library is used: of the held-out
tasks whose output is larger than the input, 128 use the library and 1 does not, against 24 and 24
for outputs of the same size and 16 and 7 for smaller ones (counted after the results; every
library-free task is a rotation, which keeps a grid's area, though in 8 of the 32 it rotates a
half, a crop or an enlarged copy; the planted mirrors and tiles enlarge a grid). And 25 of the 32
share a generating program with a training task. So the 73% shows what weights of this form give
back when one look at the task is this informative; it is not evidence about real tasks. Real ARC
tasks, where the tests were registered, agree only in direction: the registered cost is 0.15 bits
[0.05, 0.27] (n = 23, below the 0.3–2.0 predicted), and the 11 of those tasks from folds that built
a library pay 0.32 bits [0.14, 0.51] (a split made after the results; the other 12 pay nothing by
construction). Of the 4 tasks that use the library, one (`445eab21`) fits its examples with a wrong
program; the saving on the other 3, −4.4 bits [−9.1, 0.4], could be zero, and the refund is
undetermined.

![Held-out search cost against library size](figures/sweep.png)

*Mean held-out search cost as abstractions are added in MDL's order, past its stop (dashed: median
stop; dotted: each fold), with 95% bootstrap bands. Left, ARC: 29 tasks; one fold's sequence ends
at 3. Centre: cost keeps falling past MDL's stop. Right: abstractions slow uniform-weight search;
learned weights flatten the average, though tasks that never use one still pay a little.*

| | ARC training | Positive control (planted library) | Negative control (no reuse) |
|---|---|---|---|
| Held-out tasks (fit by any configuration) | 400 (28) | 200 (200) | 200 (200) |
| Abstractions MDL keeps, by fold | 2, 2, 0, 0, 1 | 7, 5, 5, 7, 6 | 0, 0, 0, 0, 0 |
| Cost to tasks not using the library, uniform weights | +0.15 [0.05, 0.27], n = 23¹ | +0.90 [0.73, 1.06], n = 32 | +1.29 [1.20, 1.37], n = 129³ |
| The same tasks, learned weights | +0.28 [0.03, 0.56] | +0.74 [0.59, 0.88] | +0.28 [0.22, 0.34]³ |
| Share of that cost refunded by learned weights | undetermined: −80% [−447, 81] | 18% [0, 33]² | 78% [74, 83]³ |
| Saving on tasks using the library, uniform weights | −3.34 [−7.44, 0.75], n = 4⁴ | −4.32 [−4.73, −3.93], n = 168 | — |
| Cost per abstraction added past MDL's stop, uniform → learned | — | — | +0.048 → +0.004 |
| Regret of stopping where MDL does, learned weights | 0.53 [−0.30, 1.64], n = 29 | 0.32 [0.19, 0.45] | 0.00 |
| Tasks solved, base/uniform → library/learned | 25 → 27 | 156 → 200 | 195 → 194 |

*Bits of search per task, library minus the 13 base symbols, with 95% paired bootstrap intervals
over tasks; tasks not fit within the budget count as 17 bits. The control columns use the registered
tie-break order, so they differ from the Finding's averages over five orders. ¹ 12 of the 23 are
from the two folds that built no library and cost nothing by construction; on the other 11, +0.32
[0.14, 0.51]. ² Registered tie-break order, computed after the results; 1–16% under four other
orders, 11% [−5, 27] averaged over all five. ³ A library of 6 abstractions forced past MDL's stop
(exploratory), on tasks whose found program uses none of them; on the 180 whose generating program
contains none of them, +0.85 [0.67, 1.02]. ⁴ t-interval: four tasks are too few for a bootstrap; one
of the four (`445eab21`) is a wrong program, and on the other 3, −4.36 [−9.11, 0.39]. Regret: cost
at each fold's MDL stop minus the curve's minimum. Numbers: [results/report.md](results/report.md).*

## How it works

1. **Algebra.** Grids up to 30x30 and 13 symbols: `x`, nine unary ops (`flip_lr`, `flip_ud`,
   `transpose`, `crop`, four halves, `upscale2`) and `hcat`, `vcat`, `overlay`. There are no
   rotations, mirrors or tiles; a library has to invent them.
2. **Cost.** A symbol of probability p costs −log2 p bits, rounded up to 1/8 bit (Kraft holds).
3. **Search.** Bottom-up enumeration in cost order with observational equivalence. Each candidate
   executed is one evaluation. The budget is 2^17; ties break by a fixed hash of the tree. A
   program that reproduces a task's training examples *fits* it, and *solves* it if it is also
   right on the test inputs.
4. **Library.** Greedily add the one-hole abstraction (e.g. `hcat(a, flip_lr(a))`) that most
   shortens the definitions plus an adaptive unigram code of the solutions; MDL stops when none
   does. This is Stitch at arity one, or byte-pair encoding on trees. Weights are add-one unigram.
5. **Evaluation.** Three wake-sleep rounds; five-fold cross-validation on {base, library at MDL's
   stop} x {uniform, learned weights}, plus a sweep to 16 abstractions. Sources: 400 ARC-AGI-1
   training tasks and 200 + 200 control tasks on ARC inputs, from a planted library of mirrors,
   rotations and tiles (positive) or random base programs (negative); ARC-AGI-1 evaluation once.

## Predicted versus observed

Committed before any experiment ran ([PREDICTIONS.md](PREDICTIONS.md)): 9 of 18 held and 9 were
refuted (full table in [results/report.md](results/report.md)). Two of the nine could not have
failed: P1a holds by the construction of the search order, and P6a follows from P0b, because with
no abstractions the library cells are the base searches. An addendum registered three more
(A1–A3) after those results and before the task-shape searches, and all three held; a third
registered two more (R1, R2) before the searches with misrouted weights, and both held; a fourth
registered two more (T1, T2) before the router was fit: T2 held and T1 was inconclusive. Those
behind the finding:

| | Prediction | Observed | Verdict |
|---|---|---|---|
| P3a | ARC: cost to library-free tasks 0.3–2.0 bits, interval above 0 | 0.15 [0.05, 0.27] | refuted (smaller) |
| P3b | Learned weights refund at least half of it | −80% [−447, 81] | refuted (wide interval) |
| P3c | Negative control: 0.1–0.4 bits per abstraction (falsified outside 0.05–0.6), under a third of that with learned weights | 0.048 [0.028, 0.067]; 0.004 [−0.006, 0.014] | refuted (0.048 is below the falsifier's 0.05, and the whole interval is below the predicted 0.1–0.4) |
| P4a | Regret of MDL's stop at most 0.25 bits with learned weights, every source | positive control 0.32 [0.19, 0.45]; ARC 0.53 [−0.30, 1.64] | refuted |
| P4b | Uniform-weight optimum at or below MDL's stop | 10 against 5–7 (positive); 3 against 0–2 (ARC) | refuted |
| P5a | Positive control: at least +30 points of tasks solved | +22.0 [16.5, 28.0] | refuted |
| P5b | Positive control, library-using tasks: at most −2 bits | −4.34 [−4.78, −3.91] | confirmed |
| A1 | Positive control: weights fit by output shape refund at least 20 points more of the cost than usage weights | +58 points [38, 79] | confirmed |
| A2 | By-shape weights save library-using tasks as much as usage weights, to within 0.25 bits | 0.00 [−0.07, 0.07] | confirmed |
| A3 | Weights fit by library use, a reference no real system could use, refund at least half of the cost | 87% [81, 94] (registered ordering; [80, 94] averaged over five) | confirmed |
| R1 | By-use weights of the wrong group cost a library-using task more than the right group's save a library-free task | 0.56 [0.24, 0.90] bits more | confirmed |
| R2 | A recogniser must misroute fewer than one task in five to beat context-free weights | break-even 0.15 [0.11, 0.19] | confirmed |
| T1 | A router on the task's examples misroutes fewer than 15% of tasks | 0.110 [0.070, 0.155] | inconclusive |
| T2 | Routed search is cheaper than context-free learned weights | 0.116 [0.025, 0.205] bits | confirmed |

P5a missed because the base symbols already solve 78% of the control. The intervals for A1–A3
resample tasks, but the 32 library-free tasks form 23 groups that share a fold and a generating
program, often with equal costs. Resampling the groups instead gives A1 [37, 83] and A3 [79, 96]
(computed after the results; the verdicts use the registered intervals).

## More results

- **Where the cost comes from.** In the control's library-free searches, 43% of evaluated
  candidates contain an abstraction under uniform weights and 52% under learned weights (means per
  task). The rest take as many evaluations as the base search under uniform weights and 0.39 bits
  fewer under learned weights: the whole cost is trying abstractions, and learned weights raise it
  by giving the library 32–48% of the probability (uniform share 28–35%; exploratory). With the
  abstractions' learned counts set to zero and the base ops kept at their learned counts, the
  library costs these tasks −0.42 to −0.45 bits in every ordering: under learned weights the
  abstractions' weight costs them about 1.2 bits, and the base ops' own reweighting, under which
  `hcat` becomes dearer (8.1–8.6 bits against 2.9–3.0), saves them about 0.4 (computed after the
  results).
- **Rarely used abstractions are refunded.** With 6 abstractions in both controls, learned weights
  refund 78% [74, 83] of the cost when the generator plants no reuse (each abstraction is still
  used 2–13 times in its fold's training corpus) and 21% [5, 34] for the planted
  library; among tasks the base search solves within 64 evaluations, 79% and 15% (exploratory).
  The two figures also come from different tasks, random base programs against rotations, so the
  contrast does not isolate how often an abstraction is used.
- **The length arithmetic** (exploratory). Under uniform weights, 0.65 times each library-free
  program's change in length predicts 1.01 bits against 0.90 measured in the control (r = 0.82)
  and 0.47 against 0.32 on ARC (n = 11), but the cost rises with length faster than predicted
  (0.58 bits per symbol [0.39, 0.82] against 0.34). Under learned weights it predicts 0.47
  against 0.74: the target lengthens half as much (0.71 against 1.55 bits), but more of the search
  goes to abstractions.
- **Bits bound search time.** The counting bound holds, as it must by construction, on all 17,290
  distinct fit searches ([figures/bound.png](figures/bound.png)); of the median 5.86-bit gap, 4.70
  is Kraft slack and 0.18 observational equivalence. Bits predict log2 evaluations (r = 0.97) at
  0.60 bits of search per bit for the library (the example's rate) and 0.65 for the weights (the
  length arithmetic's).
- **The loop on all 400 training tasks** fits 26, 26, then 29 tasks and learns
  `hcat(a, flip_lr(a))` and `vcat(a, flip_ud(a))`, each used by 6. Searched once with them,
  ARC-AGI-1 evaluation gives 7 solved against 3 for base/uniform: 4 gained and none lost (exact
  sign test p = 0.125). Learned weights without the library also solve 3 of the 4, so against
  them the library adds one task, `bc4146bd`, and loses none.

## Limitations

- **Small n on real tasks.** 28 of 400 ARC training tasks are fit at all and 4 use the library;
  two folds built no library and the ARC sweep ends at 3. The controls carry the statistics.
- **The router is tested on generated tasks** (stated before it was fit). A router that cleared
  the bar here would show that the bar is reachable when a task's examples carry the signal, not
  that it is on real tasks, where 4 held-out ARC tasks use the library; this one did not clearly
  clear it.
- **Five libraries, one search order.** Intervals resample tasks within five learned libraries;
  resampling the folds widens the registered order's refund interval to [−16, 36]%. On the
  registered 32 tasks the five tie-break orders give costs of 0.73–0.93 bits (uniform weights)
  and refunds of 18%, 2%, 16%, 16% and 1%, and on the library-using tasks savings of 4.2–4.6.
- **One configuration:** one seed for folds and controls, one greedy order per fold, one budget
  (2^17), add-one smoothing, unigram weights, one-hole abstractions, and, in the positive control,
  library-free programs of only 2–4 nodes. Cost counts evaluations, not run time: an abstraction candidate is one
  evaluation but runs every op of its body. Counted in primitive operations (computed after the
  results), the control's cost is 1.23 bits [1.02, 1.42] instead of 0.90, the saving 3.94 instead
  of 4.32, and the refund 17% instead of 18%.
- **One search procedure.** Every search enumerates programs in cost order, so the low refund in
  search may belong to that procedure; no other was run.
- **Building the library is free.** The searches that built the library and the weights are
  charged to no arm; every held-out search has the same 2^17 budget.
- **The regret's minimum is chosen on the same data.** The regret subtracts the lowest point of the
  held-out curve, which biases it upward, and its bootstrap keeps that point fixed, so the interval
  leaves out the choice.
- **Symbols chosen on the same tasks.** The 13 symbols were picked by inspecting ARC training
  tasks, which are also the cross-validated tasks; that affects how many are fit and could affect
  which tasks fall in each group; the 2x2 compares its arms on the same tasks.
- **Outcome-defined split.** "Uses the library" depends on the programs found (the definition was
  registered); exploratory analyses came after the results (PREDICTIONS.md, Deviations). Split by
  the generating program instead, the positive control's cost hardly moves (0.87 bits on 26 of
  the same 32 tasks, against 0.84 on all 32, both averaged over orderings), but the negative
  control's falls from 1.29 to 0.85 bits.
- **Two conventions in the intervals.** A second implementation that shares no code with the
  package (`make recount`) reproduces the registered numbers and the main table from the raw
  results, P0a excepted (its probe grids are not stored), and found two choices the registration
  leaves open. In 5 of 10,000 resamples of P3b's
  refund on ARC the uniform-weight cost averages zero, so the refund is undefined; those draws are
  left out, and counted as minus infinity they would move the lower end from −447% to −449%. The
  t-interval for the 4 library-using ARC tasks uses the table quantile 3.182; the exact quantile
  changes its ends in the fourth decimal. No verdict changes.
- **Not done:** a by-name comparison with Alford et al. (2021), whose 36 task IDs could not be
  found.

## Related work and what this adds

- **The bound.** At most 1/p programs have probability p or more, so search in probability order
  reaches a program of probability p within 1/p evaluations (the counting behind Levin search;
  Levin, 1973). This repo measures how tight it is on held-out searches. Probe (Barke et al., 2020)
  rounds each rule's cost to the nearest integer and notes that its search then follows probability
  order only approximately; rounding to nearest, unlike rounding up, does not keep the Kraft sum at
  most one, so the bound need not hold there. Orseau et al. (2018, Theorem 3) prove the tree-search
  form: depth over probability.
- **Library and weights.** EC2's ablation, run without its recognition model, has weights only (62%
  of held-out list tasks) and library plus weights (79%) but no library-without-reweighting arm, the
  one that isolates this cost (Ellis et al., 2018). On ARC, Alford et al. (2021) report only
  DreamCoder's tasks solved per iteration (16 rising to 22 of 36 symmetry tasks). Bober-Irizar and
  Banerjee (2024) find that compression adds few ARC tasks and that tasks solved sometimes fall in
  later iterations, which they attribute to frequently used new primitives displacing simpler ones,
  so that solutions grow longer and more often fit the examples but fail the test.
- **The utility problem:** learned knowledge can slow a problem solver (Minton, 1990; Cropper,
  2020), but neither prices an abstraction against a reweighting refund.
- **Compression:** Stitch (Bowers et al., 2023) at arity one, or byte-pair encoding on trees (Gage,
  1994; Sennrich et al., 2016). MDL's stop has not, as far as could be found, been tested against
  held-out search cost.
- **Task-conditioned proposers.** DreamCoder's recognition network (Ellis et al., 2021) and
  language-model proposers such as LILO (Grand et al., 2024) condition on the task, which is the
  kind of prior that can refund this cost. As far as could be found, they report mainly tasks solved
  (and solve or search time), and neither isolates the cost to tasks that do not use the library or
  how accurate the conditioning has to be; the routing results here give that bar for one control.

## References

- Alford, S., Gandhi, A., Rangamani, A., Banburski, A., Wang, T., Dandekar, S., Chin, J., Poggio,
  T., and Chin, P. (2021). Neural-guided, bidirectional program search for abstraction and
  reasoning. Complex Networks 2021. arXiv:2110.11536.
- Barke, S., Peleg, H., and Polikarpova, N. (2020). Just-in-time learning for bottom-up enumerative
  synthesis. OOPSLA 2020. doi:10.1145/3428295. arXiv:2010.08663.
- Bober-Irizar, M., and Banerjee, S. (2024). Neural networks for abstraction and reasoning: Towards
  broad generalization in machines. Preprint. arXiv:2402.03507.
- Bowers, M., Olausson, T. X., Wong, L., Grand, G., Tenenbaum, J. B., Ellis, K., and Solar-Lezama,
  A. (2023). Top-down synthesis for library learning. Proceedings of the ACM on Programming
  Languages 7 (POPL), article 41, 1182–1213. doi:10.1145/3571234. arXiv:2211.16605.
- Cropper, A. (2020). Forgetting to learn logic programs. Proceedings of the AAAI Conference on
  Artificial Intelligence 34(4), 3676–3683. doi:10.1609/aaai.v34i04.5776. arXiv:1911.06643.
- Ellis, K., Morales, L., Sablé-Meyer, M., Solar-Lezama, A., and Tenenbaum, J. (2018). Learning
  libraries of subroutines for neurally-guided Bayesian program induction. Advances in Neural
  Information Processing Systems 31 (NeurIPS 2018).
- Ellis, K., Wong, C., Nye, M., Sablé-Meyer, M., Morales, L., Hewitt, L., Cary, L., Solar-Lezama,
  A., and Tenenbaum, J. B. (2021). DreamCoder: Bootstrapping inductive program synthesis with
  wake-sleep library learning. PLDI 2021. doi:10.1145/3453483.3454080.
- Gage, P. (1994). A new algorithm for data compression. C Users Journal 12(2), February 1994.
- Grand, G., Wong, L., Bowers, M., Olausson, T. X., Liu, M., Tenenbaum, J. B., and Andreas, J.
  (2024). LILO: Learning interpretable libraries by compressing and documenting code. ICLR 2024.
  arXiv:2310.19791.
- Levin, L. A. (1973). Universal sequential search problems. Problemy Peredachi Informatsii 9(3),
  115–116; English translation in Problems of Information Transmission 9(3), 265–266.
- Minton, S. (1990). Quantitative results concerning the utility of explanation-based learning.
  Artificial Intelligence 42(2–3), 363–391. doi:10.1016/0004-3702(90)90059-9.
- Orseau, L., Lelis, L. H. S., Lattimore, T., and Weber, T. (2018). Single-agent policy tree search
  with guarantees. NeurIPS 2018. arXiv:1811.10928.
- Sennrich, R., Haddow, B., and Birch, A. (2016). Neural machine translation of rare words with
  subword units. ACL 2016. arXiv:1508.07909.

## Data and licenses

The code is under the MIT License (see `LICENSE`). The ARC-AGI-1 tasks are not included.
`make data` downloads them from https://github.com/fchollet/ARC-AGI at commit `3990304`; they
are under the Apache License 2.0. `results/` holds ARC task IDs and the programs found, not
task grids.

## Reproduce

Needs Python 3.12 or later, `make` and `git`. From a fresh clone:

```bash
python3 -m venv .venv && .venv/bin/pip install -c constraints.txt -e ".[dev]"
make test        # lint and tests, about 40 s
make reproduce   # every figure, number and verdict from results/, without searching
make recount     # the same numbers from a second implementation, compared with results/
make run         # the experiments (about 40 min; needs `make data`)
make data        # clone ARC-AGI-1 at the pinned commit
```

To use another interpreter, pass it to make: `make test PY=python`. `make run` uses 8 processes.

`results/`: every search (`searches.jsonl`, `transfer.jsonl`, `tiebreaks.jsonl`,
`task_weights.jsonl`, `after_results.jsonl`, `swapped.jsonl`), the router's fits and predictions
(`router.jsonl`), each fold's library sequence (`runs.json`), the control tasks' generating
programs (`control_tasks.jsonl`), and the numbers and verdicts of each addendum
(`task_weights.json`, `after_results.json`, `swapped.json`, `router.json`).

## What next

- **Longer programs**, where the cost seems to grow faster than the length arithmetic predicts,
  and **more libraries** (wake-sleep under several seeds), so intervals cover both.
- **A stopping rule built for search**, such as MDL without the definition term.
- **A language model as the recogniser.** A model that reads the task and proposes programs
  conditions on the task, which is what refunds the cost here. The library then has to be shown to
  it, so the matching question is what library functions a task does not need do to that task when
  they sit in the prompt. Not measured here.

## Companion repositories

Three small studies of one question: how does what is placed in front of a model, or of a search,
shift what comes out, and what corrects the shift?

- library-tax (this repository): a learned library placed in front of a program search. In its
  control the library cost the searches that did not use it 0.84 bits on average; one set of learned
  weights gave little of that back, and weights that knew which tasks use the library gave back most
  of it.
- [review-vs-resolve](https://github.com/Cleyva2020/review-vs-resolve): a model's own answer placed
  in front of it. A review mostly handed the first answer back, right or wrong; a fresh attempt is
  an independent draw, and two of them can be compared.
- [skill-vs-harness](https://github.com/Cleyva2020/skill-vs-harness): instructions, or a program's
  questions, placed in front of a model that reviews a report. With no instructions the main error
  was the false alarm; a short guide removed nearly all of it for the strongest models, and the
  program was only as good as its list of claims.
