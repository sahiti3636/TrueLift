# Analysis plan for Phases 2-6

Written 2026-12-16, after the replication (Phase 1) and before any Phase 2-6 result. Settings are in
`configs/config.yaml`. Any later change goes in the log at the end, with a reason.

## What was already known

This is not a blind pre-registration. When this plan was written we had seen:

- The paper, including its published effect for every arm
- Our replication of those effects on the full sample, with the authors' weights
- Covariate balance by arm
- For the design calculations below, outcomes of the **control group only**

We had not seen arm effects under any other weighting or adjustment, any shrunken estimate, any effect
by subgroup, or any policy value. The plan mainly protects against choosing methods, arms or models
because their results look good.

## Shared definitions

| Item | Choice |
|---|---|
| Sample | 61,293 participants, by arm received |
| Main outcome | Mean gym visits per week, weeks 1-4 |
| Later outcomes | Mean visits per week, weeks 5-8 (main) and weeks 5-14 |
| Comparison | Each of 53 arms against placebo control, within cohort |
| Uncertainty | 95% confidence intervals, two-sided tests at 5% |

**Covariates**, all pre-treatment: mean visits in weeks -4 to -1, mean visits over all available
history, no-history flag, weeks of history, new member, age, female. Missing pre-period weeks count as
zero visits.

### Cohort weights

Arm odds changed by cohort, so effects are estimated within cohorts and then averaged. The weights
decide whose average effect is reported.

| Weights | Cohort counts in proportion to | Median SE | Use |
|---|---|---|---|
| **People** | Its number of participants | 0.048 | **Main analysis, Phases 2-6** |
| Length | Its recruitment time (the authors' choice) | 0.063 | Comparison with the paper |
| Precision | How precisely it measures that arm | 0.042 | Sensitivity check |

Standard errors here are predictions from group sizes and control-group variance
(`make design`), with all covariates.

We chose people weights because they describe the average participant, and because every arm is judged
on the same mix of cohorts, which a fair ranking needs. Precision weights have smaller errors but give
each arm its own mix of cohorts. The two "Exercise Advice Solicited" arms exist only in cohorts 10-27
and are averaged over those.

If an arm has nobody in some cohort, as can happen in half-samples, that cohort is dropped from that
arm's comparison and the weights are rescaled.

## Phase 2: effect of each arm

Three estimators, all with people weights:

1. **Difference in means** within cohorts
2. **CUPED** with one covariate, mean visits in weeks -4 to -1, and one coefficient for all arms
3. **Regression adjustment** with all covariates and separate slopes per arm (Lin 2013). **Main estimator.**

Residual variance is estimated per arm and pooled across cohorts, because many arm-cohort cells are too
small to estimate it separately. Each estimator also returns the full 53 x 53 covariance matrix, since
all arms share one control group.

**Multiple testing:** the family is the 53 main-estimator effects on weeks 1-4. We report how many
survive Benjamini-Hochberg and Holm at 5%.

**Variance reduction:** one minus the ratio of squared standard errors against difference in means, as the
median over arms, with the equivalent saving in sample size.

**Sensitivity checks:** length and precision weights; intended arm; covariate window moved back to
weeks -5 to -2, with week -1 removed from every covariate, in case the sign-up day falls in week -1.

## Phase 3: winner's curse

**Full sample.** Fit an empirical-Bayes model to the main estimates: true effects are normal with mean
mu and variance tau^2, and errors have the full covariance matrix from Phase 2. Estimate mu and tau^2 by
restricted maximum likelihood. Report each arm's posterior mean and interval, and the top five before and
after. Repeat with independent errors, and on the paper's own estimates.

**Expected overstatement of the winner.** Draw 100,000 sets of true effects and estimates from the fitted
model. Report the average gap between the winning arm's estimate and its true effect. This depends on
the model but applies to the full sample.

**Split-sample check.** 1,000 random half-splits within arm and cohort. In each split:

1. Estimate effects on half A and pick the arm with the largest estimate.
2. Re-estimate that arm on half B, which had no part in picking it.
3. Compare A's raw and shrunken estimates with B's.

Report:

- Mean overstatement of the winner, raw and shrunken, with its spread across splits
- Mean squared error over all 53 arms
- How often B's estimate lies in A's interval, allowing for the error in B
- How often both halves pick the same winner

Half-samples are noisier than the full sample, so this overstatement is likely larger than the
full-sample one. Splits reuse the same people, so their spread is not a standard error.

**Business question:** does the recommended arm change, and what lift should a company expect from it?

## Phases 4-5: the locked split

Half the participants in each arm-cohort cell are for training and half for evaluation: 30,663 and 30,630
people. `results/split_summary.json` records the seed and a fingerprint, and the code stops if the split
would change.

The evaluation half was part of the published results, so it is not untouched data. To limit the damage,
arms, models, tuning and budget rules are chosen by code that reads only the training half.

**Arms:** control plus the four arms with the highest empirical-Bayes posterior means on the training half,
using the Phase 2 main estimator. The two Advice arms are not eligible because they are absent from cohorts 1-9.

## Phase 4: do effects differ between people?

**Power is low, and we know it in advance.** For a typical arm, the evaluation half has 80% power only if
the effect differs by about **0.38 visits per week** between two equal halves of participants. The largest
*average* effect in the paper is 0.40. For all arms pooled, the detectable gap is about **0.12**. A null for
single arms will therefore mean "could not tell", not "everyone responds the same".

**Two questions:**

1. **Main:** does the effect of *any programme* (all 53 arms pooled) against control vary between people?
2. Secondary: does the effect of each of the four chosen arms vary?

**Models:** DR-learner with gradient boosting (main), T-learner, and causal forest. Five-fold
cross-fitting, tuned on the training half. Features are the covariates above plus cohort. Assignment
probabilities are the realised shares within cohort.

**Tests on the evaluation half:**

- **Calibration test (best linear predictor).** The slope on predicted effects is the deciding test:
  heterogeneity is "detected" if it is positive with p < 0.05. Holm correction across the four arms.
- **Effects by predicted fifth (GATES),** with top-minus-bottom difference
- **Ranking curve (RATE)**

Only the DR-learner decides the answer. Other models and 50 repeated splits are sensitivity checks.

## Phase 5: personalised policy within a budget

**Policies:** control for all; equal random choice among the four arms; best single arm; personalised;
personalised within budget. Each is built on the training half. The budget rule gives each person the
option with the highest predicted effect minus a price times its cost, with the price set on the training
half so that predicted spend meets the budget.

**Value:** doubly robust estimate of mean weekly visits on the evaluation half, with realised within-cohort
shares and 2,000 bootstrap draws within arm-cohort cells. Policies stay fixed in the bootstrap, so
intervals do not cover the uncertainty in learning them.

**Main comparison:** personalised minus best single arm, no budget. We claim a gain only if the 95%
interval excludes zero. We also report visits gained per dollar.

### Costs and budget

- `configs/arm_costs.csv` has the payment per visit for each arm, from supplement Table S1.
- **Assumption: every reward earned is paid.** The paper's Table S6 is lower because it counts only
  rewards that people redeemed. We use its five arms as a sensitivity check.
- **Assumption: the high bound.** Some arms pay more for planned visits, and the data does not say which
  visits were planned. The main analysis assumes the higher rate and repeats with the lower one.
- Costs cover all visits by people in an arm, not only the extra ones.
- **Not included:** messages, staff, software, and the audiobook, whose price is not published. If an
  audiobook arm is chosen, we report the audiobook price at which it stops being the best option.
- **Main budget: $1.08 per person over four weeks,** what the paper expected people to earn in a typical
  arm. We also report $0.50, $2.00 and $5.00.

## Phase 6: do effects last?

- Effects of all 53 arms on weeks 5-8 (main) and 5-14, with the Phase 2 main estimator
- Rank correlation between effects during and after. Noise pulls this towards zero and shared people push it
  up, so we also estimate the correlation between *true* effects from a joint empirical-Bayes model
- Whether the weeks 1-4 winner is still the best arm, after shrinkage
- Phase 5 repeated with weeks 5-8 as the outcome. This is exploratory.

## How we will report

- Every planned result is reported, including nulls.
- Anything not in this plan is labelled exploratory.
- If sensitivity checks disagree with the main analysis, we say so next to the main result.

## Change log

| Date | Change | Reason |
|---|---|---|
| 2026-12-16 | Phase 2 intended-arm check drops 166 people whose intended arm (an Advice arm) was removed from their cohort by the authors | Those cells hold only people who were misassigned, so they are not a random group. Found while writing the code, before seeing results |
| 2026-12-16 | Added an exploratory check of why our ranking differs from the paper (`src/effects/ranking_check.py`) | Prompted by Phase 2 results. Does not change any planned analysis |
| 2026-12-16 | Phase 3 also reports how much shrinkage reduces the size of the winner's average error, instead of the share of overstatement removed | Changed after seeing results. Shrinkage slightly over-corrects, so the share came out at 127%, which is misleading. The planned raw and shrunken overstatements are reported unchanged |
| 2026-12-16 | Added an exploratory check that the Phase 3 model predicts the overstatement seen in half-samples | Added after seeing results, to test the model. Does not change any planned analysis |
| 2026-12-18 | Phase 4 details the plan left open, fixed before any Phase 4 result: (1) gradient boosting settings are picked from a small grid in `configs/config.yaml` by 5-fold cross-validation on the training half, with folds balanced within arm x cohort cells; (2) the calibration regression includes cohort indicators and predicted visits without treatment, weighted by 1 / (e (1 - e)), with robust errors, and "positive with p < 0.05" means a positive slope with two-sided p < 0.05; (3) Holm covers the four arms, and the pooled comparison is one test; (4) ranking curves use 1,000 bootstrap draws within arm x cohort cells | Implementation choices, not changes |
| 2026-12-18 | The causal forest estimates the chance of treatment (logistic regression with cohort indicators) instead of using realised shares | econml's forest has no option for known probabilities. It is a sensitivity check only |
| 2026-12-18 | The 50 repeated splits rerun the whole procedure (choose arms, tune, fit) with the DR-learner only, and report the calibration test only | Keeps run time reasonable. Decided before any Phase 4 result |
| 2026-12-18 | Added a description of the people with the highest and lowest predicted effects | Exploratory, to help interpret any heterogeneity. Does not change the planned tests |
| 2026-12-22 | Phase 5 details the plan left open, fixed before any Phase 5 result: (1) the personalised policies can also assign control, with a predicted effect of 0 and no cost; (2) predicted effects are the Phase 4 DR-learner's, refitted identically on the training half, and predicted cost is the payment per visit times visits predicted by that arm's outcome model; (3) the best single arm is the arm with the highest training posterior mean; (4) spend on the evaluation half is estimated with the same doubly robust method as visits; (5) visits gained per dollar = extra visits over the four weeks divided by spend; (6) IPW values are reported beside the doubly robust ones | Implementation choices, not changes |
| 2026-12-22 | Table S6 sensitivity uses $5.25 per person for Higher Incentives a, the only chosen arm in that table | The plan said "its five arms", but only one of them was chosen |
| 2026-12-22 | Added a non-personalised comparison for each budget: the one arm, given to a random share of people, that the training half predicts does best within the budget | Exploratory. The best single arm costs far more than the main budget, so without this there is no fair comparison for the budgeted policy |
| 2026-12-22 | Added each chosen arm given to everyone as a policy row | Exploratory, added after seeing Phase 5 results, to show which arm gives the most visits per dollar. Does not change any planned comparison |
| 2026-12-22 | Phase 6 details the plan left open, fixed before any Phase 6 result: (1) the covariance between an arm's effects in two periods comes from running the Phase 2 estimator on their sum, which is exact for this estimator; (2) the joint model is bivariate normal, fitted by restricted maximum likelihood, with a profile-likelihood 95% interval for rho; (3) raw rank correlations are reported without p-values, because shared people and the shared control group make arms dependent; (4) "the weeks 1-4 winner" is the arm with the largest raw weeks 1-4 estimate (Rigidity Rewarded a), and "still best" is judged by the joint posterior for weeks 5-8 and the chance it is truly best there; (5) significance counts after the programme are reported for comparison with the paper | Implementation choices, not changes |
| 2026-12-22 | Phase 5 repeated on weeks 5-8 uses the same four arms and no budgets. Models are refitted on weeks 5-8 with the training half, and the best single arm for weeks 5-8 is the one of the four with the highest training posterior mean. Spend is incentives paid in weeks 1-4, since nothing is paid afterwards | Exploratory, as the plan says. Budgets left out to keep the repeat small. Decided before any Phase 6 result |
| 2026-12-22 | Phase 6 adds three exploratory checks: the correlation between an arm's estimation errors in the two periods; the raw rank correlation expected from noise alone if arms had no true differences after the programme (4,000 draws from the fitted model); and each period shrunk on its own. The figure's right panel shows the separate shrinkage instead of the joint one | Added after seeing results. The joint model's rho sat at its boundary (1) with an interval covering almost the whole range, so the planned "is the winner still best after shrinkage" answer would only restate the model's assumption. The planned joint results are still reported |
| 2026-12-22 | Phase 5 adds a constant-fallback personalised policy: an effect model whose training cross-validated gain over a constant is not positive predicts its training average effect for everyone (`with_constant_fallback` in `src/hte/models.py`) | Added after seeing results, prompted by an external review: all effect models had negative CV gain, and the boosting grid cannot shrink to a constant. Reported as a sensitivity row; the planned personalised policy and its comparison are unchanged |
