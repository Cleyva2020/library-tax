# Results report

Generated from results/ by `make reproduce`.

## Predicted versus observed

9 of 18 registered predictions held and 9 were refuted, by the criteria in PREDICTIONS.md.

| | prediction | observed | verdict |
|---|---|---|---|
| P0a | positive control: every fold recovers >= 4 of 6 | [6, 4, 4, 5, 5] | confirmed |
| P0b | negative control: MDL keeps <= 1 per fold | [0, 0, 0, 0, 0] | confirmed |
| P0c | ARC wake 0 fits 15-45, >= 1 fit-but-wrong | 26 fit, 1 wrong | confirmed |
| P1a | no search exceeds 2^bits evaluations | 0 of 18844 | confirmed |
| P1b | median gap in [4, 12] bits | 5.86 [5.67, 6.04] | confirmed |
| P1c | median OE saving in [1, 4] bits, under half the gap | 0.18 [0.15, 0.27] | refuted |
| P2 | both slopes in [0.5, 1.0], within 0.3; r >= 0.8 | 0.60, 0.65; r = 0.97 | confirmed |
| P3a | ARC library-free tax in [0.3, 2.0], CI above 0 | 0.15 [0.05, 0.27] | refuted |
| P3b | learned weights refund >= 50% of it | -0.80 [-4.47, 0.81] | refuted |
| P3c | negative sweep: uniform slope in [0.05, 0.6], learned < a third of it | 0.048 [0.028, 0.067]; 0.004 [-0.006, 0.014] | refuted |
| P4a | learned-weight regret of the MDL stop <= 0.25 in every source | real 0.53 [-0.30, 1.64]; positive 0.32 [0.19, 0.45]; negative 0.00 [0.00, 0.00] | refuted |
| P4b | uniform optimum <= MDL stop; uniform-code stop regret <= 0.25 | real argmin 3, regret 0.31 [-0.47, 1.40]; positive argmin 10, regret 0.43 [0.20, 0.67]; negative argmin 0, regret 0.00 [0.00, 0.00] | refuted |
| P5a | positive solve rate gain >= 30 points | 22.0 [16.5, 28.0] points | refuted |
| P5b | positive library-using tasks: change <= -2 bits | -4.34 [-4.78, -3.91] | confirmed |
| P6a | negative: library minus base within 0.25 bits, CI includes 0 | 0.00 [0.00, 0.00]; 0.00 [0.00, 0.00] | confirmed |
| P6b | negative: weights alone change cost by -2.5 to -0.3 | -0.03 [-0.16, 0.10] | refuted |
| P7 | ARC wake-sleep: fits rise >= 2, final library has a mirror or stack | 26 -> 29; hcat(a, flip_lr(a)), vcat(a, flip_ud(a)) | confirmed |
| P8 | evaluation: base/uniform fits 5-25, lib/learned at least as many | 4 and 8 | refuted |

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

Tax: change in log2 E, library at the MDL stop minus base, same weighting.

- real, n=23: uniform weights 0.15 [0.05, 0.27], learned weights 0.28 [0.03, 0.56], refund -0.80 [-4.47, 0.81]
- positive, n=32: uniform weights 0.90 [0.73, 1.06], learned weights 0.74 [0.59, 0.88], refund 0.18 [0.00, 0.33]
- real, folds that built a library (exploratory), n=11: uniform weights 0.32 [0.14, 0.51], learned weights 0.58 [0.09, 1.12], refund -0.80 [-4.23, 0.75]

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

- violations: 0 of 18844 fit records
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
- real, uniform, n=11: predicted 0.47 [0.33, 0.62], measured 0.32 [0.14, 0.51], measured minus predicted -0.15 [-0.22, -0.08], r = 0.94, tax per node 0.23 [0.20, 0.34] (predicted 0.17 [0.13, 0.20])
- real, learned, n=11: predicted 0.29 [-0.06, 0.68], measured 0.58 [0.09, 1.12], measured minus predicted 0.28 [0.12, 0.46], r = 0.97, tax per node -0.14 [-0.46, 0.56] (predicted -0.10 [-0.34, 0.53])
- positive, uniform, n=32: predicted 1.01 [0.93, 1.10], measured 0.90 [0.73, 1.06], measured minus predicted -0.12 [-0.22, -0.01], r = 0.82, tax per node 0.58 [0.39, 0.82] (predicted 0.34 [0.28, 0.40])
- positive, learned, n=32: predicted 0.47 [0.36, 0.59], measured 0.74 [0.59, 0.88], measured minus predicted 0.27 [0.17, 0.37], r = 0.73, tax per node 0.17 [-0.06, 0.44] (predicted 0.16 [-0.03, 0.37])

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

## Transfer to ARC-AGI-1 evaluation (one run)

| cell | fit | solved | fit-but-wrong | tasks fit |
|---|---|---|---|---|
| base/uniform | 4 | 3 | 1 | 60c09cac, 73182012, 9ddd00f0, be03b35f |
| base/learned | 7 | 6 | 1 | 0c786b71, 59341089, 60c09cac, 73182012, 833dafe3, 9ddd00f0, be03b35f |
| lib/uniform | 7 | 7 | 0 | 0c786b71, 59341089, 60c09cac, 73182012, 833dafe3, bc4146bd, be03b35f |
| lib/learned | 8 | 7 | 1 | 0c786b71, 59341089, 60c09cac, 73182012, 833dafe3, 9ddd00f0, bc4146bd, be03b35f |

Tasks solved, lib/learned minus base/uniform: 4 [1, 8]
