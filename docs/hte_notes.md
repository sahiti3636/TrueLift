# Phase 4: do programme effects differ between people?

Follows `docs/analysis_plan.md`. Run `make hte`. Every number is in `results/hte_summary.json`,
`results/hte_tests.csv`, `results/hte_gates.csv`, `results/hte_toc.csv`, `results/hte_characteristics.csv` or
`results/hte_repeated_splits.csv`.

## Findings

1. **No planned test detects heterogeneity.** Neither the pooled comparison nor any of the four chosen arms
   passes the calibration test.
2. **The pooled comparison is borderline.** Effects of "any programme" may vary between people: the calibration
   slope is 0.56 (p = 0.07). One sensitivity model (T-learner) detects heterogeneity at p = 0.015, but the causal
   forest does not.
3. **Single arms show nothing.** Slopes range from -0.02 to 0.15, and every p-value is 0.52 or higher. The
   evaluation half has 80% power only for differences of about 0.38 visits per week, so this means "could not
   tell", not "everyone responds the same".
4. **Personalising among these arms is unlikely to help much.** The models' predicted effects vary a lot, but the
   variation does not line up with real effects. Phase 5 tests this directly.

## Setup

- **Training half** (30,663 people): chooses the arms, tunes and fits the models.
- **Evaluation half** (30,630 people): runs every test. No model has seen it.
- **Features**: the seven pre-treatment covariates plus cohort. The chance of treatment is each cohort's realised
  share.
- **Main model**: DR-learner with gradient boosting and 5-fold cross-fitting. The T-learner and causal forest are
  sensitivity checks.

**Arms chosen on the training half,** by empirical-Bayes posterior mean:

| Arm | Training posterior mean | Effect in evaluation half |
|---|---|---|
| Higher Incentives a | 0.197 | 0.313 (SE 0.071) |
| Rigidity Rewarded a | 0.195 | 0.314 (SE 0.062) |
| Asked Questions about Workouts | 0.185 | 0.063 (SE 0.058) |
| Loss-Framed Micro-Incentives | 0.178 | 0.219 (SE 0.069) |

Asked Questions about Workouts looked strong on the training half but was much weaker on the evaluation half.
That is the winner's curse from Phase 3 again.

## Calibration test (decides the answer)

The slope is 1 if predicted effects are right and 0 if they carry no information. Heterogeneity is detected if the
slope is positive with p < 0.05. For the four arms that is p after Holm correction.

| Comparison | Evaluation n (treated) | Average effect | Slope (SE) | p | Holm p | Detected |
|---|---|---|---|---|---|---|
| **Any programme (main)** | 30,630 (28,134) | 0.130 | 0.56 (0.31) | 0.07 | - | No |
| Higher Incentives a | 3,372 (876) | 0.313 | -0.02 (0.25) | 0.95 | 1.00 | No |
| Rigidity Rewarded a | 3,406 (910) | 0.314 | 0.14 (0.22) | 0.53 | 1.00 | No |
| Asked Questions about Workouts | 3,093 (597) | 0.063 | 0.12 (0.22) | 0.60 | 1.00 | No |
| Loss-Framed Micro-Incentives | 2,935 (439) | 0.219 | 0.15 (0.27) | 0.59 | 1.00 | No |

Each arm comparison includes the control group from cohorts where that arm ran.

## Effects by predicted fifth (GATES)

![Effects by fifth of predicted effect](../results/figures/hte_gates.png)

| Comparison | Highest fifth minus lowest (SE) | p |
|---|---|---|
| Any programme | 0.12 (0.075) | 0.10 |
| Higher Incentives a | 0.02 (0.19) | 0.91 |
| Rigidity Rewarded a | 0.17 (0.22) | 0.45 |
| Asked Questions about Workouts | 0.07 (0.20) | 0.75 |
| Loss-Framed Micro-Incentives | 0.10 (0.21) | 0.61 |

For the pooled comparison, the lowest fifth gains 0.04 visits (SE 0.05), while the other four gain 0.13 to 0.17.
That pattern is the main source of the borderline slope.

## Ranking curves (RATE)

These ask: if we treat people with the highest predicted effect first, do we gain more than by treating at random?

![Ranking curves](../results/figures/hte_toc.png)

| Comparison | AUTOC (SE) | p | Qini p |
|---|---|---|---|
| Any programme | 0.030 (0.022) | 0.17 | 0.22 |
| Higher Incentives a | -0.021 (0.062) | 0.73 | 0.62 |
| Rigidity Rewarded a | 0.030 (0.056) | 0.60 | 0.54 |
| Asked Questions about Workouts | 0.049 (0.057) | 0.39 | 0.38 |
| Loss-Framed Micro-Incentives | -0.007 (0.099) | 0.94 | 0.85 |

Intervals come from 1,000 bootstrap draws within arm x cohort cells.

## Sensitivity checks

**Other models** (calibration slope, p):

| Comparison | DR-learner (main) | T-learner | Causal forest |
|---|---|---|---|
| Any programme | 0.56, p = 0.07 | **0.32, p = 0.015** | 0.23, p = 0.76 |
| Higher Incentives a | -0.02, p = 0.95 | -0.03, p = 0.90 | 0.20, p = 0.87 |
| Rigidity Rewarded a | 0.14, p = 0.53 | 0.16, p = 0.50 | 0.26, p = 0.86 |
| Asked Questions about Workouts | 0.12, p = 0.60 | -0.31, p = 0.07 | 1.47, p = 0.21 |
| Loss-Framed Micro-Incentives | 0.15, p = 0.59 | 0.08, p = 0.71 | 0.81, p = 0.42 |

For the pooled comparison, the T-learner also has a significant top-minus-bottom gap (0.20, p = 0.008) and
ranking curve (AUTOC p = 0.025). The plan names the DR-learner as the deciding model before any results, so the
answer stays "not detected". The T-learner result is a reason to take the borderline pooled result seriously.

**50 new random splits.** Each one reruns the whole procedure: choose arms, tune, fit and test.

- **Any programme:** the slope is positive in 44 of 50 splits (median 0.24), but significant in only 3 (6%).
- **Single arms:** 0 of 200 tests are significant after Holm, and 1 before.
- **Arms chosen:** Rigidity Rewarded a in 46 of 50 splits, Higher Incentives a in 35, and 18 other arms at least
  once.

The splits reuse the same people, so they are not independent. Taken together, they suggest a small real
difference in who benefits from programmes in general. It is too weak to confirm with this sample.

**The effect models do not beat a constant.** On the training half, cross-validated error of the tuned effect
model is 0.06% to 0.65% *worse* than predicting the average effect for everyone. Most of the variation in
predicted effects is noise.

## Who has the lowest and highest predicted effect? (exploratory)

Pooled comparison, evaluation half. This is descriptive only, because the test above is not significant.

| Feature | Lowest fifth | Highest fifth | Everyone |
|---|---|---|---|
| Recent visits per week (weeks -4 to -1) | 0.93 | 2.26 | 1.27 |
| No gym history | 23% | 4% | 8% |
| Age | 32 | 41 | 39 |
| New member | 52% | 62% | 48% |

If the pooled pattern is real, programmes help least among people with no gym history, low recent attendance or
a younger age.

## What this means for Phase 5

- **Single-arm personalisation has little to work with.** Predicted differences between arms are mostly noise, so
  the best single arm will be hard to beat.
- **One arm was a false pick.** Asked Questions about Workouts was chosen on the training half but adds only 0.06
  on the evaluation half. Phase 5 uses the same four arms, as the plan requires.

## Method notes

- **Calibration regression:** includes cohort indicators and predicted visits without treatment, weighted by
  1 / (e (1 - e)), with robust errors. Simulation tests show it is unbiased, has a slope of 1 for true effects, and
  a 5% false-positive rate.
- **Causal forest:** estimates the chance of treatment itself (logistic regression with cohort indicators),
  because econml cannot use known probabilities. It is the most cautious model: its predicted effects vary least
  (SD 0.03 to 0.07, against 0.08 to 0.31 for the DR-learner). Its results can change in the second or third
  decimal on another machine or operating-system version: tiny floating-point differences change its tree
  splits. All other results reproduce to about 1e-13.
- **Repeated splits:** use the DR-learner and calibration test only, as logged in the plan.
- **Saved predictions:** DR-learner predictions for the evaluation half are in
  `data/processed/hte_predictions.parquet`, which is git-ignored.
