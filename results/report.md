# Results report

Generated from results/ by `make reproduce`.

## Predicted versus observed

9 of 18 registered predictions held and 9 were refuted, by the criteria in PREDICTIONS.md.

| | prediction | observed | verdict |
|---|---|---|---|
| P0a | positive control: every fold recovers >= 4 of 6 | [6, 4, 4, 5, 5] | confirmed |
| P0b | negative control: MDL keeps <= 1 per fold | [0, 0, 0, 0, 0] | confirmed |
| P0c | ARC wake 0 fits 15-45, >= 1 fit-but-wrong | 26 fit, 1 wrong | confirmed |
| P1a | no search exceeds 2^bits evaluations | 0 of 17290 | confirmed (could not fail: the search order makes it true by construction) |
| P1b | median gap in [4, 12] bits | 5.86 [5.67, 6.04] | confirmed |
| P1c | median OE saving in [1, 4] bits, under half the gap | 0.18 [0.15, 0.27] | refuted |
| P2 | both slopes in [0.5, 1.0], within 0.3; r >= 0.8 | 0.60, 0.65; r = 0.97 | confirmed |
| P3a | ARC library-free tax in [0.3, 2.0], CI above 0 | 0.15 [0.05, 0.27] | refuted |
| P3b | learned weights refund >= 50% of it | -0.80 [-4.47, 0.81] | refuted |
| P3c | negative sweep: uniform slope 0.1-0.4 (falsified outside 0.05-0.6), learned < a third | 0.048 [0.028, 0.067]; 0.004 [-0.006, 0.014] | refuted |
| P4a | learned-weight regret of the MDL stop <= 0.25 in every source | real 0.53 [-0.30, 1.64]; positive 0.32 [0.19, 0.45]; negative 0.00 [0.00, 0.00] | refuted |
| P4b | uniform optimum <= MDL stop; uniform-code stop regret <= 0.25 | real argmin 3, regret 0.31 [-0.47, 1.40]; positive argmin 10, regret 0.43 [0.20, 0.67]; negative argmin 0, regret 0.00 [0.00, 0.00] | refuted |
| P5a | positive solve rate gain >= 30 points | 22.0 [16.5, 28.0] points | refuted |
| P5b | positive library-using tasks: change <= -2 bits | -4.34 [-4.78, -3.91] | confirmed |
| P6a | negative: library minus base within 0.25 bits, CI includes 0 | 0.00 [0.00, 0.00]; 0.00 [0.00, 0.00] | confirmed (could not fail once P0b held: with no abstractions the library cells are the base searches) |
| P6b | negative: weights alone change cost by -2.5 to -0.3 | -0.03 [-0.16, 0.10] | refuted |
| P7 | ARC wake-sleep: fits rise >= 2, final library has a mirror or stack | 26 -> 29; hcat(a, flip_lr(a)), vcat(a, flip_ud(a)) | confirmed |
| P8 | evaluation: base/uniform fits 5-25, lib/learned at least as many | 4 and 8 | refuted |

Verdicts score each prediction's stated range and conditions. Scoring by the falsification clauses instead, which allow for uncertainty, changes only P1c: its clause names just the half-the-gap condition, which held.

## ARC training: 400 held-out tasks

| cell | fit | solved | fit-but-wrong | mean bits | mean log2 E |
|---|---|---|---|---|---|
| base/uniform | 26 | 25 | 1 | 13.50 | 7.81 |
| base/learned | 27 | 27 | 0 | 11.47 | 7.31 |
| lib/uniform | 27 | 26 | 1 | 13.57 | 7.46 |
| lib/learned | 27 | 27 | 0 | 11.55 | 7.20 |

Mean bits: the 25 tasks fit in all four cells. Mean log2 E: the 28 tasks fit in any cell, unfit counted at 17.

| change in log2 E | all | uses library | library-free |
|---|---|---|---|
| library (uniform) | -0.37 [-1.01, 0.13] n=27 | -3.34 [-5.58, -1.15] n=4 | 0.15 [0.05, 0.27] n=23 |
| library (learned) | -0.11 [-0.82, 0.38] n=27 | -3.12 [-7.62, -0.61] n=3 | 0.26 [0.03, 0.55] n=24 |
| weights (base) | -0.50 [-0.97, -0.02] n=28 | -1.40 [-2.44, -0.14] n=4 | -0.35 [-0.83, 0.15] n=24 |
| both levers | -0.61 [-1.44, 0.10] n=28 | -3.74 [-7.46, -0.50] n=4 | -0.09 [-0.56, 0.40] n=24 |

## Positive control: 200 held-out tasks

| cell | fit | solved | fit-but-wrong | mean bits | mean log2 E |
|---|---|---|---|---|---|
| base/uniform | 156 | 156 | 0 | 16.18 | 10.36 |
| base/learned | 178 | 178 | 0 | 12.00 | 8.49 |
| lib/uniform | 200 | 199 | 1 | 12.40 | 6.87 |
| lib/learned | 200 | 200 | 0 | 9.47 | 5.93 |

Mean bits: the 156 tasks fit in all four cells. Mean log2 E: the 200 tasks fit in any cell, unfit counted at 17.

| change in log2 E | all | uses library | library-free |
|---|---|---|---|
| library (uniform) | -3.48 [-3.92, -3.06] n=200 | -4.32 [-4.73, -3.93] n=168 | 0.90 [0.73, 1.06] n=32 |
| library (learned) | -2.56 [-2.96, -2.18] n=200 | -3.18 [-3.59, -2.79] n=168 | 0.74 [0.59, 0.88] n=32 |
| weights (base) | -2.10 [-2.35, -1.86] n=178 | -2.39 [-2.67, -2.13] n=146 | -0.78 [-1.07, -0.45] n=32 |
| both levers | -4.43 [-4.88, -3.99] n=200 | -5.26 [-5.69, -4.85] n=168 | -0.04 [-0.34, 0.28] n=32 |

## Negative control: 200 held-out tasks

| cell | fit | solved | fit-but-wrong | mean bits | mean log2 E |
|---|---|---|---|---|---|
| base/uniform | 200 | 195 | 5 | 14.14 | 7.02 |
| base/learned | 200 | 194 | 6 | 12.11 | 6.99 |
| lib/uniform | 200 | 195 | 5 | 14.14 | 7.02 |
| lib/learned | 200 | 194 | 6 | 12.11 | 6.99 |

Mean bits: the 200 tasks fit in all four cells. Mean log2 E: the 200 tasks fit in any cell, unfit counted at 17.

| change in log2 E | all | uses library | library-free |
|---|---|---|---|
| library (uniform) | 0.00 [0.00, 0.00] n=200 | n/a n=0 | 0.00 [0.00, 0.00] n=200 |
| library (learned) | 0.00 [0.00, 0.00] n=200 | n/a n=0 | 0.00 [0.00, 0.00] n=200 |
| weights (base) | -0.03 [-0.16, 0.10] n=200 | n/a n=0 | -0.03 [-0.16, 0.10] n=200 |
| both levers | -0.03 [-0.16, 0.10] n=200 | n/a n=0 | -0.03 [-0.16, 0.10] n=200 |

## Tax and refund on library-free held-out tasks

Tax: change in log2 E, library at the MDL stop minus base, with uniform weights and, on the same tasks, with learned weights (the P3a and P3b definitions).

- real (registered), n=23: uniform weights 0.15 [0.05, 0.27], learned weights 0.28 [0.03, 0.56], refund -0.80 [-4.47, 0.81]
- real, folds that built a library (exploratory), n=11: uniform weights 0.32 [0.14, 0.51], learned weights 0.58 [0.09, 1.12], refund -0.80 [-4.23, 0.75]
- positive (P3 applied to a second source after the results), n=32: uniform weights 0.90 [0.73, 1.06], learned weights 0.74 [0.59, 0.88], refund 0.18 [0.00, 0.33]
- positive, resampling the five folds instead of tasks (exploratory): uniform 0.90 [0.67, 1.05], learned 0.74 [0.60, 0.84], refund 0.18 [-0.16, 0.36]; refund by fold: 1.29 (n=1), 0.07 (n=7), 0.30 (n=9), 0.36 (n=9), -0.53 (n=6)

## Library-size sweep

- real, 29 tasks fit at any size: k_MDL by fold [2, 2, 0, 0, 1], k_U by fold [2, 2, 0, 0, 2]; argmin uniform 3, learned 3
  - learned weights, stop at k_mdl: regret 0.53, vs best 0.53 [-0.30, 1.64]
  - uniform weights, stop at k_mdl: regret 0.43, vs best 0.43 [-0.42, 1.55]
  - uniform weights, stop at k_uniform: regret 0.31, vs best 0.31 [-0.47, 1.40]
  - slope per abstraction: uniform -0.265 [-0.737, 0.109], learned -0.229 [-0.718, 0.160]
- positive, 200 tasks fit at any size: k_MDL by fold [7, 5, 5, 7, 6], k_U by fold [6, 4, 7, 7, 8]; argmin uniform 10, learned 15
  - learned weights, stop at k_mdl: regret 0.32, vs best 0.32 [0.19, 0.45]
  - uniform weights, stop at k_mdl: regret 0.56, vs best 0.56 [0.31, 0.83]
  - uniform weights, stop at k_uniform: regret 0.43, vs best 0.43 [0.20, 0.67]
  - slope per abstraction: uniform -0.183 [-0.206, -0.161], learned -0.129 [-0.146, -0.112]
- negative, 200 tasks fit at any size: k_MDL by fold [0, 0, 0, 0, 0], k_U by fold [0, 0, 0, 0, 0]; argmin uniform 0, learned 0
  - learned weights, stop at k_mdl: regret -0.00, vs best 0.00 [0.00, 0.00]
  - uniform weights, stop at k_mdl: regret 0.00, vs best 0.00 [0.00, 0.00]
  - uniform weights, stop at k_uniform: regret 0.00, vs best 0.00 [0.00, 0.00]
  - slope per abstraction: uniform 0.048 [0.028, 0.067], learned 0.004 [-0.006, 0.014]

## Counting bound

- violations: 0 of 17290 distinct fit searches (18844 fit records; base searches recur across stages and folds)
- held-out 2x2 pairs: 1216; Pearson r(bits, log2 E) = 0.970
- median total: 5.86 [5.67, 6.04] bits
- median kraft: 4.70 [4.70, 4.82] bits
- median oe: 0.18 [0.15, 0.27] bits
- median within: 0.15 [0.11, 0.19] bits

## One currency (slope of change in log2 E on change in bits)

- library: 0.603 [0.564, 0.646]
- weights: 0.655 [0.612, 0.702]
- difference: -0.052 [-0.097, -0.008]
- pairs: {'library': 170, 'weights': 381}

## Wake-sleep on all 400 training tasks

| wake | fit | solved | fit-but-wrong | library after this wake |
|---|---|---|---|---|
| 0 | 26 | 25 | 1 | none |
| 1 | 26 | 26 | 0 | f1 = hcat(a, flip_lr(a)) (3 tasks) |
| 2 | 29 | 29 | 0 | f1 = hcat(a, flip_lr(a)) (6 tasks); f2 = vcat(a, flip_ud(a)) (6 tasks) |

Tasks using each abstraction of the final library:

- f1: 3af2c5a8, 62c24649, 67e8384a, 6d0aefbc, 8d5021e8, c9e6f938
- f2: 3af2c5a8, 62c24649, 67e8384a, 6fa7a44f, 8be77c9e, 8d5021e8

## Controls

- positive, hidden abstractions recovered: {0: ['mirror_h', 'mirror_v', 'rot90', 'rot180', 'tile_h', 'tile_v'], 1: ['mirror_h', 'mirror_v', 'tile_h', 'tile_v'], 2: ['mirror_h', 'mirror_v', 'tile_h', 'tile_v'], 3: ['mirror_h', 'mirror_v', 'rot180', 'tile_h', 'tile_v'], 4: ['mirror_h', 'mirror_v', 'rot90', 'tile_h', 'tile_v']}
- negative, MDL library size by fold: {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
- positive, solved share lib/learned minus base/uniform: 0.220 [0.165, 0.280]
- positive, uses library and fit by both: change in log2 E -4.34 [-4.78, -3.91]

## Exploratory analyses (not registered)

Tax on library-free tasks fit by both cells, predicted as the weights lever's exchange rate times the change in the base program's length, against the measured tax (bits of search); tax per node is the slope of the measured tax on program size:
- real, uniform, n=11: predicted 0.47 [0.33, 0.62], measured 0.32 [0.14, 0.51], measured minus predicted -0.15 [-0.22, -0.08], r = 0.94, tax per node 0.23 [0.20, 0.34] (predicted 0.17 [0.13, 0.20]); program sizes {2: 5, 3: 3, 4: 1, 5: 1, 6: 1}
- real, learned, n=11: predicted 0.29 [-0.06, 0.68], measured 0.58 [0.09, 1.12], measured minus predicted 0.28 [0.12, 0.46], r = 0.97, tax per node -0.14 [-0.46, 0.56] (predicted -0.10 [-0.34, 0.53]); program sizes {2: 5, 3: 3, 4: 1, 5: 1, 6: 1}
- positive, uniform, n=32: predicted 1.01 [0.93, 1.10], measured 0.90 [0.73, 1.06], measured minus predicted -0.12 [-0.22, -0.01], r = 0.82, tax per node 0.58 [0.39, 0.82] (predicted 0.34 [0.28, 0.40]); program sizes {2: 9, 3: 18, 4: 5}
- positive, learned, n=32: predicted 0.47 [0.36, 0.59], measured 0.74 [0.59, 0.88], measured minus predicted 0.27 [0.17, 0.37], r = 0.73, tax per node 0.17 [-0.06, 0.44] (predicted 0.16 [-0.03, 0.37]); program sizes {2: 9, 3: 18, 4: 5}

Sweep slope (bits per abstraction) on tasks that no (k, weighting) solves with an abstraction:
- real, n=21: uniform 0.222 [0.173, 0.271], learned 0.215 [0.127, 0.304]
- positive, n=8: uniform 0.062 [0.042, 0.076], learned 0.111 [0.069, 0.145]
- negative, n=78: uniform 0.139 [0.127, 0.152], learned 0.033 [0.023, 0.043]

Learned probability on abstractions at the MDL stop, and the base ops whose learned cost rises most (bits) once the library is in place:
- positive fold 0: 0.48 (uniform share 0.35); hcat +6.14, vcat +5.28, flip_lr +2.46, flip_ud +1.99
- positive fold 1: 0.32 (uniform share 0.28); hcat +6.36, vcat +3.24, top_half +0.64, left_half +0.57
- positive fold 2: 0.32 (uniform share 0.28); hcat +6.24, vcat +5.46, bottom_half +1.75, top_half +1.31
- positive fold 3: 0.41 (uniform share 0.35); hcat +6.08, vcat +5.62, flip_ud +4.45, bottom_half +1.74
- positive fold 4: 0.39 (uniform share 0.32); hcat +6.06, vcat +5.38, bottom_half +1.38, transpose +0.99
- real fold 0: 0.14 (uniform share 0.13); vcat +1.76, hcat +1.17, flip_ud +1.05, flip_lr +0.97
- real fold 1: 0.18 (uniform share 0.13); vcat +1.56, hcat +1.44, flip_lr +1.03, flip_ud +0.86
- real fold 4: 0.05 (uniform share 0.07); hcat +0.93, flip_lr +0.76, vcat +0.25, flip_ud +0.12

## Robustness and mechanism (exploratory)

Tax and refund with a library of exactly k abstractions (the P3 definitions; library-free means neither library search at that k used an abstraction):
- positive, k=5, n=42: uniform 0.87 [0.72, 1.02], learned 0.61 [0.45, 0.78], refund 0.30 [0.11, 0.47]
- positive, k=5, base fits within 64 evaluations, n=33: uniform 0.77 [0.60, 0.93], learned 0.59 [0.40, 0.79], refund 0.24 [-0.01, 0.46]
- positive, k=6, n=32: uniform 0.95 [0.78, 1.11], learned 0.75 [0.62, 0.89], refund 0.21 [0.05, 0.34]
- positive, k=6, base fits within 64 evaluations, n=27: uniform 0.89 [0.70, 1.07], learned 0.75 [0.61, 0.89], refund 0.15 [-0.04, 0.30]
- positive, k=7, n=24: uniform 0.93 [0.73, 1.12], learned 0.80 [0.67, 0.93], refund 0.14 [-0.12, 0.32]
- positive, k=7, base fits within 64 evaluations, n=22: uniform 0.91 [0.69, 1.11], learned 0.84 [0.70, 0.96], refund 0.07 [-0.22, 0.26]
- negative, k=5, n=139: uniform 1.13 [1.05, 1.21], learned 0.26 [0.21, 0.32], refund 0.77 [0.72, 0.81]
- negative, k=5, base fits within 64 evaluations, n=67: uniform 0.77 [0.69, 0.84], learned 0.16 [0.08, 0.24], refund 0.79 [0.68, 0.89]
- negative, k=6, n=129: uniform 1.29 [1.20, 1.37], learned 0.28 [0.22, 0.34], refund 0.78 [0.74, 0.83]
- negative, k=6, base fits within 64 evaluations, n=65: uniform 0.90 [0.81, 0.99], learned 0.19 [0.10, 0.28], refund 0.79 [0.69, 0.88]
- negative, k=7, n=124: uniform 1.44 [1.33, 1.54], learned 0.34 [0.27, 0.41], refund 0.76 [0.72, 0.81]
- negative, k=7, base fits within 64 evaluations, n=65: uniform 1.01 [0.91, 1.11], learned 0.24 [0.15, 0.33], refund 0.76 [0.68, 0.84]

Positive control, held-out 2x2 under five tie-break orders, libraries and weights fixed (order 0 repeats 800 of 800 searches exactly):
- order 0, 32 library-free tasks: uniform 0.90 [0.73, 1.06], learned 0.74 [0.59, 0.88], refund 0.18 [0.00, 0.33]; library-using tasks (n=168): -4.32 [-4.72, -3.92]
- order 1, 31 library-free tasks: uniform 0.71 [0.55, 0.87], learned 0.71 [0.58, 0.85], refund -0.00 [-0.29, 0.20]; library-using tasks (n=169): -4.17 [-4.61, -3.74]
- order 2, 31 library-free tasks: uniform 0.91 [0.82, 1.01], learned 0.80 [0.65, 0.94], refund 0.13 [-0.06, 0.29]; library-using tasks (n=169): -4.61 [-4.99, -4.22]
- order 3, 33 library-free tasks: uniform 0.89 [0.80, 0.98], learned 0.77 [0.62, 0.92], refund 0.14 [-0.02, 0.30]; library-using tasks (n=167): -4.45 [-4.89, -4.02]
- order 4, 33 library-free tasks: uniform 0.73 [0.64, 0.83], learned 0.73 [0.60, 0.87], refund -0.00 [-0.19, 0.18]; library-using tasks (n=167): -4.36 [-4.77, -3.96]

Positive control, library-free searches at the MDL stop: share of evaluated candidates that contain an abstraction (mean per task; pooled), and log2 of the evaluations of the other candidates minus log2 E of the base search:
- uniform weights: 0.43 [0.36, 0.50]; pooled 0.57; other candidates minus base -0.00 [-0.01, 0.00]
- learned weights: 0.52 [0.46, 0.57]; pooled 0.65; other candidates minus base -0.39 [-0.52, -0.26]

Small samples, mean with a t-interval:
- real, library-using tasks, library (uniform), n=4: -3.34 [-7.44, 0.75]

## Transfer to ARC-AGI-1 evaluation (one run)

| cell | fit | solved | fit-but-wrong | tasks fit |
|---|---|---|---|---|
| base/uniform | 4 | 3 | 1 | 60c09cac, 73182012, 9ddd00f0, be03b35f |
| base/learned | 7 | 6 | 1 | 0c786b71, 59341089, 60c09cac, 73182012, 833dafe3, 9ddd00f0, be03b35f |
| lib/uniform | 7 | 7 | 0 | 0c786b71, 59341089, 60c09cac, 73182012, 833dafe3, bc4146bd, be03b35f |
| lib/learned | 8 | 7 | 1 | 0c786b71, 59341089, 60c09cac, 73182012, 833dafe3, 9ddd00f0, bc4146bd, be03b35f |

Tasks solved, lib/learned minus base/uniform: 4 [1, 8]
(gained 0c786b71, 59341089, 833dafe3, bc4146bd; lost none; exact sign test p = 0.125; of the gained, solved by base/learned without the library: 0c786b71, 59341089, 833dafe3)

## Weights that look at the task (addendum)

Positive control, registered in PREDICTIONS.md before the searches ran. Cost to library-free tasks, saving on library-using tasks (log2 E), original tie-break order, 95% paired bootstrap intervals, then the range over five orders.

| weighting | cost | given back | refund | saving | mean log2 E, base / library |
|---|---|---|---|---|---|
| uniform | 0.90 [0.73, 1.06] (0.73 to 0.93) |  |  | 4.32 [3.93, 4.73] (4.21 to 4.65) | 10.36 / 6.87 |
| usage | 0.74 [0.59, 0.88] (0.72 to 0.78) | 0.16 [0.00, 0.32] (0.01 to 0.16) | 0.18 [0.00, 0.33] (0.01 to 0.18) | 3.18 [2.79, 3.59] (3.18 to 3.20) | 8.49 / 5.93 |
| by shape | 0.22 [0.10, 0.35] (0.21 to 0.26) | 0.68 [0.53, 0.83] (0.51 to 0.68) | 0.76 [0.63, 0.88] (0.70 to 0.76) | 3.18 [2.78, 3.60] (3.18 to 3.21) | 8.26 / 5.62 |
| by use | 0.11 [0.05, 0.18] (0.10 to 0.13) | 0.78 [0.64, 0.92] (0.63 to 0.80) | 0.87 [0.81, 0.94] (0.86 to 0.89) | 3.26 [2.85, 3.69] (3.26 to 3.28) | 8.37 / 5.64 |

| | prediction | observed | verdict |
|---|---|---|---|
| A1 | by-shape minus usage refund >= 0.20, CI above 0 | 0.58 [0.38, 0.79] (0.56 to 0.70) | confirmed |
| A2 | by-shape minus usage saving, CI above -0.25 | 0.00 [-0.07, 0.07] (0.00 to 0.02) | confirmed |
| A3 | by-use refund >= 0.50, CI above 0 | 0.87 [0.81, 0.94] (0.86 to 0.89) | confirmed |

Without a verdict: A1 in bits (usage cost minus by-shape cost) 0.52 [0.36, 0.66] (0.51 to 0.54); the by-shape cost, 0.22 [0.10, 0.35] (0.21 to 0.26), against the length arithmetic's 0.27.

Computed after the results (descriptions; the verdicts use the intervals above):
- held-out tasks by shape, library-using and library-free: larger 128 and 1, same 24 and 24, smaller 16 and 7
- the 32 library-free tasks form 23 groups that share a fold and a generating program; resampling groups instead of tasks: A1 0.58 [0.37, 0.83]; usage refund 0.18 [-0.05, 0.36]; by shape refund 0.76 [0.61, 0.89]; by use refund 0.87 [0.79, 0.96]

## Computed after the results (second addendum)

All exploratory: none of these was registered before the results. Positive control unless stated; refunds are 1 - mean learned cost / mean uniform cost.

**Five tie-break orders, registered split** (32 library-free tasks in every order, 5 folds). Each task's cost averaged over the orders; intervals resample tasks, then folds.

- uniform cost 0.84 [0.75, 0.94], folds 0.84 [0.71, 0.94]; by order 0.90, 0.76, 0.93, 0.88, 0.73
- usage: cost 0.75 [0.60, 0.89]; refund 11% [-5, 27], folds 11% [-10, 26]; given back 0.09 [-0.04, 0.23] bits, folds 0.09 [-0.07, 0.24]; refund by order 18%, 2%, 16%, 16%, 1%
- by shape: cost 0.22 [0.11, 0.35]; refund 73% [61, 86], folds 73% [65, 86]; given back 0.62 [0.53, 0.70] bits, folds 0.62 [0.49, 0.72]; refund by order 76%, 72%, 72%, 76%, 70%
- by use: cost 0.11 [0.05, 0.18]; refund 87% [80, 94], folds 87% [81, 91]; given back 0.73 [0.65, 0.81] bits, folds 0.73 [0.59, 0.81]; refund by order 87%, 87%, 86%, 89%, 86%
- saving on library-using tasks, uniform weights, by order: 4.32, 4.21, 4.65, 4.41, 4.33; mean 4.38

**The library-free tasks.** 32 tasks; generating program uses only rotations: 32; by fold [1, 7, 9, 9, 6]; no hidden abstraction of the generating program recovered in the task's fold: 26; generating program also generates a training task of the fold: 25 (all held-out tasks: 104 of 200).

**Split by the generator.** Positive: tasks whose generating program uses no hidden abstraction their fold recovered, n=26, costs averaged over the five orders: uniform 0.87 [0.77, 0.98], learned 0.77 [0.61, 0.93], refund 11% [-6, 28], folds 11% [-12, 28]; by order 20%, 5%, 16%, 14%, -2%.
Negative, library of 6 forced past MDL's stop (each abstraction used 2 to 13 times in its fold's training corpus; 71 held-out tasks found a program that uses one):
- all tasks, n=200: uniform 0.68 [0.48, 0.86], learned 0.07 [-0.03, 0.17], refund 89% [78, 105]
- found program uses no abstraction, n=129: uniform 1.29 [1.20, 1.37], learned 0.28 [0.22, 0.34], refund 78% [74, 83]
- generating program contains no abstraction body, n=180: uniform 0.85 [0.67, 1.02], learned 0.16 [0.07, 0.25], refund 81% [73, 90]

**Program length** (library-free tasks fit in all four cells, n=32): the found program lengthens by 1.55 [1.42, 1.68] bits with uniform weights and 0.71 [0.55, 0.89] with learned weights, a refund of 54% [42, 64] in length against 18% [0, 33] in search on the same tasks.

**Primitive operations** (original order; an abstraction candidate counts as one evaluation but runs its body's ops; base searches cost one op per evaluation):
- cost to library-free tasks, n=32: uniform 0.90 [0.73, 1.06] in evaluations, 1.23 [1.02, 1.42] in ops; learned 0.74 [0.59, 0.88], 1.02 [0.86, 1.18]
- change on library-using tasks, n=168: uniform -4.32 [-4.73, -3.93] in evaluations, -3.94 [-4.34, -3.55] in ops; learned -3.18 [-3.59, -2.79], -2.83 [-3.24, -2.44]
- refund: 18% [0, 33] in evaluations, 17% [5, 27] in ops; ops per evaluation, library-free uniform searches: 1.26 [1.22, 1.30]

**Where the learned-weight cost comes from.** The library searched with learned weights but every abstraction's count set to zero (the base ops keep their counts at the MDL stop), by order:
- minus base, learned weights (the base ops' reweighting): -0.45 [-0.58, -0.32]; -0.44 [-0.57, -0.31]; -0.42 [-0.55, -0.29]; -0.43 [-0.56, -0.30]; -0.43 [-0.56, -0.30]
- learned-weight library minus it (the abstractions' weight): 1.19 [1.03, 1.34]; 1.19 [1.03, 1.34]; 1.20 [1.05, 1.34]; 1.18 [1.03, 1.32]; 1.16 [1.01, 1.30]
- hcat costs 8.12 to 8.62 bits in these weights against 2.88 to 3.00 in base learned weights

**ARC.** Library-using tasks with a wrong program: 445eab21; saving on the other 3, uniform weights, t-interval: -4.36 [-9.11, 0.39]. Evaluation, lib/learned against base/learned: gained bc4146bd, lost none.

## By-use weights given to the wrong group (third addendum)

Positive control, registered in PREDICTIONS.md before the searches ran. Library at the MDL stop; each task's log2 E averaged over five tie-break orders; tasks not fit count as 17 bits. 200 tasks, 168 library-using; 0 of 1000 swapped searches did not fit. 95% intervals over tasks, then folds.

- G: library-free tasks, usage minus right group (bits): 1.30 [1.07, 1.53], folds [1.12, 1.40]
- L: library-using tasks, wrong group minus right group (bits): 1.87 [1.63, 2.10], folds [1.49, 2.27]
- L - G: 0.56 [0.24, 0.90], folds [0.15, 1.00]
- library-free tasks, wrong group minus usage (bits): 0.65 [0.52, 0.78], folds [0.49, 0.76]
- library-using tasks, usage minus right group (bits): 0.09 [0.05, 0.14], folds [0.02, 0.16]
- mean over all tasks: right group: 5.64 [5.19, 6.08], folds [5.39, 5.89]
- mean over all tasks: usage weights: 5.92 [5.51, 6.34], folds [5.71, 6.11]
- mean over all tasks: wrong group: 7.52 [7.09, 7.95], folds [7.23, 7.79]
- q*: break-even misrouting rate, every task: 0.15 [0.11, 0.19], folds [0.08, 0.19]
- q*: break-even misrouting rate, library-using tasks only: 0.18 [0.13, 0.25], folds [0.09, 0.25]

| | prediction | observed | verdict |
|---|---|---|---|
| R1 | L - G above 0 | 0.56 [0.24, 0.90], folds [0.15, 1.00] | confirmed |
| R2 | q* below 0.20 | 0.15 [0.11, 0.19], folds [0.08, 0.19] | confirmed |

## A learned router for the by-use weights (fourth addendum)

Positive control, registered in PREDICTIONS.md before the router was fit. A held-out task costs the by-use arm's five-order average if routed to its own group and the swapped arm's if not; no new search. 95% intervals over tasks, then folds. 200 tasks, 168 library-using. Perfect routing saves 0.29 [0.21, 0.37], folds [0.13, 0.40] bits per task over usage weights.

| router | misrouted | library-using sent free | library-free sent to library group | mean cost | saving over usage weights | share of the perfect saving |
|---|---|---|---|---|---|---|
| logistic | 0.110 [0.070, 0.155], folds [0.050, 0.170] | 11 | 11 | 5.81 [5.37, 6.25], folds [5.61, 6.02] | 0.12 [0.03, 0.21], folds [0.01, 0.23] | 0.40 [0.10, 0.66], folds [0.03, 0.68] |
| always library-using | 0.160 [0.110, 0.210], folds [0.090, 0.215] | 0 | 32 | 5.95 [5.53, 6.38], folds [5.76, 6.14] | -0.03 [-0.08, 0.03], folds [-0.08, 0.03] | -0.09 [-0.29, 0.12], folds [-0.33, 0.09] |
| by shape | 0.145 [0.100, 0.195], folds [0.080, 0.210] | 13 | 16 | 5.85 [5.41, 6.28], folds [5.70, 6.00] | 0.08 [-0.01, 0.16], folds [-0.04, 0.22] | 0.27 [-0.03, 0.54], folds [-0.21, 0.63] |

| | prediction | observed | verdict |
|---|---|---|---|
| T1 | router misroutes under 0.15 | 0.110 [0.070, 0.155], folds [0.050, 0.170] | inconclusive |
| T2 | routed search cheaper than usage weights | 0.12 [0.03, 0.21], folds [0.01, 0.23] | confirmed |

T1: the upper end over tasks is 0.155, 31 of 200 tasks, so the interval does not lie below 0.15. For 22 of 200 misrouted, the Wilson interval is [0.074, 0.161] and the exact binomial interval [0.070, 0.162].

Coefficients per fold (standardised features; positive favours library-using):
- fold 0 (151 of 160 training tasks library-using; shape rule {'larger': 'uses', 'same': 'uses', 'smaller': 'uses'}): intercept +4.86; output/input height +0.90, output/input width +1.02, output/input area +0.63, colours in input +0.24, colours in output +0.05, output left-right symmetric +0.17, output up-down symmetric -0.01, input left-right symmetric +0.92, input up-down symmetric -0.34, share of equal cells (same shape, else 0) -0.91
- fold 1 (121 of 160 training tasks library-using; shape rule {'larger': 'uses', 'same': 'free', 'smaller': 'free'}): intercept +2.76; output/input height +1.20, output/input width +1.24, output/input area +0.97, colours in input +0.22, colours in output +0.46, output left-right symmetric +1.16, output up-down symmetric +0.39, input left-right symmetric +0.34, input up-down symmetric -0.20, share of equal cells (same shape, else 0) -0.69
- fold 2 (123 of 160 training tasks library-using; shape rule {'larger': 'uses', 'same': 'free', 'smaller': 'free'}): intercept +2.72; output/input height +0.91, output/input width +1.15, output/input area +0.99, colours in input +0.33, colours in output +0.09, output left-right symmetric +0.97, output up-down symmetric +0.70, input left-right symmetric +0.02, input up-down symmetric -0.39, share of equal cells (same shape, else 0) -0.66
- fold 3 (142 of 160 training tasks library-using; shape rule {'larger': 'uses', 'same': 'uses', 'smaller': 'uses'}): intercept +3.36; output/input height +0.72, output/input width +0.96, output/input area -0.17, colours in input +0.12, colours in output -0.28, output left-right symmetric +0.52, output up-down symmetric +0.71, input left-right symmetric +0.46, input up-down symmetric +0.57, share of equal cells (same shape, else 0) -0.53
- fold 4 (134 of 160 training tasks library-using; shape rule {'larger': 'uses', 'same': 'uses', 'smaller': 'uses'}): intercept +3.62; output/input height +1.43, output/input width +1.11, output/input area +0.54, colours in input +0.33, colours in output +0.10, output left-right symmetric +0.96, output up-down symmetric +0.83, input left-right symmetric +0.36, input up-down symmetric -0.79, share of equal cells (same shape, else 0) -0.61
