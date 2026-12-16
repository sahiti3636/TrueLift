# Phase 2: which programmes increased gym visits?

Follows `docs/analysis_plan.md`. Run `make effects`. Every number is in `results/effects.csv`,
`results/effects_summary.json`, `results/ranking_comparison.csv` or `results/ranking_summary.json`.

## Findings

1. **Many programmes work, modestly.** Of 53 arms, 34 have p < 0.05 before correction, 32 pass
   Benjamini-Hochberg and 12 pass Holm. All significant effects are positive. Those passing Holm add 0.17 to
   0.31 visits per week.
2. **Adjusting for past visits removes over half the noise.** CUPED with one covariate cuts variance by 48%
   in the median arm. Regression adjustment cuts it by 57%: the same precision as difference in means with
   57% fewer people.
3. **The "winner" depends on the method.** Our top arm is Rigidity Rewarded a (+0.31, 95% CI 0.21 to 0.42). The
   paper's top arm, Bonus for Returning after Missed Workouts b, ranks 16th here (+0.16).
4. **We cannot name a single best arm.** The first and second arms differ by 0.02, with a standard error of 0.07.

None of these estimates is corrected for picking winners. That is Phase 3.

![Effect of each programme](../results/figures/effects_forest.png)

## Three estimators

People weights, weeks 1-4, 53 arms.

| Estimator | Median SE | p < 0.05 | Pass BH | Pass Holm | Top arm |
|---|---|---|---|---|---|
| Difference in means | 0.078 | 26 | 18 | 8 | Rigidity Rewarded a |
| CUPED | 0.057 | 28 | 26 | 11 | Rigidity Rewarded a |
| **Regression adjustment (main)** | **0.052** | **34** | **32** | **12** | **Rigidity Rewarded a** |

![Variance removed](../results/figures/variance_reduction.png)

## Sensitivity checks

All use regression adjustment.

| Version | Median SE | Pass BH | Pass Holm | Top arm | Correlation with main |
|---|---|---|---|---|---|
| Main | 0.052 | 32 | 12 | Rigidity Rewarded a | 1 |
| Without week -1 | 0.054 | 29 | 12 | Rigidity Rewarded a | 0.98 |
| Intended arm | 0.052 | 30 | 12 | Rigidity Rewarded a | 0.98 |
| Precision weights | 0.045 | 40 | 19 | Loss-Framed Micro-Incentives | 0.90 |
| Length weights (the authors') | 0.070 | 28 | 13 | Higher Incentives a | 0.79 |

The sign-up-day question and the misassignment bug make little difference. **Cohort weights do:** they change
the top arm.

Five arms pass Holm in all seven versions, including difference in means and CUPED: Exercise Encouraged with
Typed Pledge, Higher Incentives a, Higher Incentives b, Loss-Framed Micro-Incentives and Rigidity Rewarded a.
Three of them are among the few arms that pay around $1 or more per visit.

## Why our ranking differs from the paper (exploratory)

This section was not planned. We added it after seeing the difference.

Our main estimates correlate at only 0.51 with the paper's, although Phase 1 reproduced the paper exactly.
The data is the same; the averaging is not. There are two differences:

**1. Cohorts.** The paper weights them by recruitment time, and we weight them by people. Switching ours to
the paper's cohort weights raises the correlation to 0.79.

**2. People within a cohort.** The paper compares each person with their own past. Each person's total weight
is spread over their weeks of data, which has a side effect:

| Pre-programme history | Share of people | Approximate share of weight in the paper |
|---|---|---|
| None | 8% | 0% |
| 1-12 weeks | 16% | 36% |
| 13-51 weeks | 24% | 29% |
| 52 weeks | 52% | 35% |

A person with four weeks of history counts about 3.8 times as much as one with a full year. Applying these
weights to simple before-after changes gives estimates that correlate at 0.987 with the paper's.

| Paper's top five | Paper rank | Our rank |
|---|---|---|
| Bonus for Returning after Missed Workouts b | 1 | 16 |
| Higher Incentives a | 2 | 2 |
| Exercise Social Norms Shared (High and Increasing) | 3 | 22 |
| Free Audiobook Provided | 4 | 6 |
| Bonus for Returning after Missed Workouts a | 5 | 18 |

**This does not make the paper wrong.** If each programme had the same effect on everyone, both approaches
would estimate the same number. They answer different questions: ours describes the average participant, while
the paper's leans towards newer members and slower recruitment periods. Two explanations remain open:

- Programmes work differently for newer members. Phase 4 tests whether effects vary between people.
- The differences are largely noise. The ranks of close arms move easily when their standard errors are 0.05
  to 0.10.

Either way, **a top rank in one analysis is weak evidence**, which is the question Phase 3 takes up.

## Method notes

- Residual variance is pooled across cohorts within an arm, because over a quarter of arm-cohort cells have nine people or
  fewer.
- The intended-arm check drops 166 people whose intended arm (an Advice arm) had been removed from their cohort.
- Simulation tests confirm that all estimators are unbiased when arm odds differ by cohort, and that standard
  errors and the shared-control covariance are the right size.
