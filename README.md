# TrueLift: what really works in a 61,000-person incentive experiment

[![Tests](https://github.com/sahiti3636/TrueLift/actions/workflows/tests.yml/badge.svg)](https://github.com/sahiti3636/TrueLift/actions/workflows/tests.yml)
[![Dashboard](https://img.shields.io/badge/dashboard-live-338ced)](https://sahiti3636.github.io/TrueLift/)

**The programme that looked best in a 53-arm randomised experiment overstates its effect: correcting for the
winner's curse cuts its expected lift from 21% to 15%. There is no evidence that personalising who gets which
programme beats giving everyone the best one, and once incentives stop, at most about 30% of the average effect
lasts (the point estimate is 4%).**

This repository reanalyses the public data from a gym-attendance megastudy (Milkman et al., *Nature*, 2021). In it,
61,293 members of a US gym chain were randomly assigned to one of 53 four-week digital programmes or a placebo
control. It asks the questions a product team would ask before launching one:

1. Which programmes really increased gym visits?
2. Is the winning programme as good as it looks?
3. Should different people get different programmes, within a budget?
4. Does the effect last after the incentives stop?

Every number below is produced by code in this repository (`make all`).

### Interactive dashboard

**[Open the dashboard →](https://sahiti3636.github.io/TrueLift/)** Explore all 53 effects under five estimators,
replay the shrinkage, draw any of the 1,000 held-out splits, compare policies under three cost assumptions, and
spotlight a single programme across every analysis.

[![TrueLift dashboard](dashboard/preview.png)](https://sahiti3636.github.io/TrueLift/)

## Key results

| Question | Answer |
|---|---|
| Which programmes work? | 32 of 53 increase weekly visits after Benjamini-Hochberg correction, and 12 after Holm. Adjusting for past attendance cuts variance by 57%. |
| Is the winner as good as it looks? | No. Rigidity Rewarded a appears to add 0.31 visits per week (+21%). After empirical-Bayes shrinkage we expect 0.22 (+15%), with only a 31% chance that it is truly the best arm. |
| Does the correction hold on new data? | Yes. Over 1,000 half-splits, the winner picked on one half scored 0.35 there and 0.23 on the other half. Shrinkage cut that bias by 73% and slightly over-corrects: on average it understates the winner by 0.03 visits. |
| Should people get different programmes? | No evidence they should. No test detects differences in who benefits, and a personalised policy adds -0.06 visits per week against the best single arm (95% CI -0.22 to +0.11). The effect models never beat a constant in cross-validation, so this test could not have found a gain; a post hoc check that falls back to a constant gives the same answer. |
| What gives the most visits per dollar? | A $0.22-per-visit arm (Loss-Framed Micro-Incentives): 0.53 extra visits per dollar, against 0.08 for the best arm, which costs about $12.50 per person. |
| Does it last? | Barely. The average effect falls from 0.13 visits per week during the programme to 0.005 (95% CI -0.028 to 0.038) in the four weeks after. The upper limit, 0.038, is 29% of the effect during the programme, so more than about 30% lasting is ruled out. No arm's lasting effect survives correction. |

### The winner, before and after correction

| Arm | Raw estimate | After shrinkage (95% interval) | Chance truly best |
|---|---|---|---|
| Rigidity Rewarded a | 0.315 | 0.221 (0.146 to 0.297) | 31% |
| Higher Incentives a | 0.296 | 0.214 (0.140 to 0.289) | 23% |
| Exercise Encouraged with Typed Pledge | 0.272 | 0.196 (0.119 to 0.274) | 11% |
| Loss-Framed Micro-Incentives | 0.266 | 0.191 (0.112 to 0.270) | 9% |
| Higher Incentives b | 0.233 | 0.184 (0.110 to 0.258) | 5% |

Extra weekly gym visits against placebo control (1.48 visits per week), weeks 1-4. With the paper's own estimates,
shrinkage changes which programme comes out on top. The paper's winner drops from +27% to +15%.

**Why this ranking differs from the paper's.** The replication is exact: rerunning the authors' regression
reproduces all 53 published estimates (correlation above 0.9999). The difference is weighting. The paper weights
cohorts by recruitment length; this analysis weights them by number of people, a choice fixed in the analysis plan
before any new result. The two sets of estimates correlate at only 0.51 and the top arm moves (the paper's winner
ranks 16th here), which is itself a reason not to trust any single winner.

### Policies, valued on held-out people

| Policy | Extra visits per week (95% CI) | Incentive spend per person | Extra visits per $ |
|---|---|---|---|
| Best single arm for everyone (Higher Incentives a) | 0.26 (0.14 to 0.40) | $12.47 | 0.08 |
| Personalised by predicted effect | 0.21 (0.07 to 0.35) | $7.20 | 0.11 |
| Random choice among the four top arms | 0.22 (0.15 to 0.30) | $7.06 | 0.13 |
| Loss-Framed Micro-Incentives for everyone* | 0.20 (0.06 to 0.33) | $1.47 | 0.53 |
| Personalised within a $1.08 budget | 0.02 (-0.11 to 0.14) | $0.83 | 0.07 |

Doubly robust estimates on the evaluation half (30,630 people), with 2,000 bootstrap draws within arm x cohort
cells. Costs assume every reward earned is paid at the higher rate. *Exploratory row, added after the planned
comparisons.

## Figures

![The winner's estimate falls when re-measured](results/figures/winners_splits.png)

![Policy values](results/figures/policy_values.png)

![Effects during and after the programme](results/figures/longterm_scatter.png)

More figures are in [`results/figures/`](results/figures/), including all 53 effects
([`effects_forest.png`](results/figures/effects_forest.png)) and shrinkage for every arm
([`winners_shrinkage.png`](results/figures/winners_shrinkage.png)).

## How it was done

| Phase | What | Notes |
|---|---|---|
| 0. Audit | Checked the data, assignment odds and balance. The published odds are wrong for at least one arm, so we use realised shares within each cohort. | [`docs/data_dictionary.md`](docs/data_dictionary.md) |
| 1. Replication | Reran the authors' regression. All 53 published estimates reproduce (correlation above 0.9999). | [`docs/replication_notes.md`](docs/replication_notes.md) |
| Plan | Fixed the methods and a 50/50 train/evaluation split before any new result. Every later change is logged with a reason. | [`docs/analysis_plan.md`](docs/analysis_plan.md) |
| 2. Effects | Difference in means, CUPED and regression adjustment (Lin 2013) within cohort, with BH and Holm corrections. | [`docs/effects_notes.md`](docs/effects_notes.md) |
| 3. Winner's curse | Empirical-Bayes shrinkage with the full 53 x 53 covariance (all arms share one control group), 1,000 half-splits, and simulation. | [`docs/winners_notes.md`](docs/winners_notes.md) |
| 4. Who benefits | DR-learner, T-learner and causal forest. Calibration (best linear predictor), GATES and RATE tests on held-out people. | [`docs/hte_notes.md`](docs/hte_notes.md) |
| 5. Policy | Personalised and budget-constrained policies, valued with doubly robust and IPW estimates. | [`docs/policy_notes.md`](docs/policy_notes.md) |
| 6. Lasting effects | Effects in weeks 5-8 and 5-14, and a joint empirical-Bayes model of both periods. | [`docs/longterm_notes.md`](docs/longterm_notes.md) |

The full write-up is [`docs/report.md`](docs/report.md). Each phase has a thin notebook in
[`notebooks/`](notebooks/) that shows its saved results.

## How to reproduce

You need Python 3.12 and about 3.5 GB of disk space (2.3 GB of raw data, 0.8 GB of packages). The raw data is not in this repository. `make data` downloads it
from the authors' OSF project (the view-only link in the paper) and checks every file's SHA-256 checksum.

```bash
git clone https://github.com/sahiti3636/TrueLift.git
cd TrueLift
make setup    # virtual environment and pinned packages
make all      # download data, run every phase, rebuild notebooks and dashboard (about 9 minutes on a laptop once the data is downloaded)
make test     # 58 tests: estimators on simulated data, plus a check that the dashboard matches results/
make serve    # dashboard at http://localhost:8000 (or open dashboard/index.html directly)
```

Without `make`, run `python -m src.pipeline` after installing `requirements.txt`. Single phases have their own
targets, such as `make winners`. All seeds are fixed. Rerunning on the same machine gives the same results; on
another operating system, causal-forest results may differ in the second or third decimal place.

```
configs/     settings, published odds, arm costs, published estimates
docs/        data dictionary, analysis plan, notes for each phase, report
src/         all code (data, effects, winners, hte, policy, longterm, viz)
notebooks/   one thin notebook per phase
dashboard/   static interactive dashboard (plain JS + SVG); data.js is generated from results/
results/     every headline number (csv/json) and figure
tests/       estimator tests on simulated data
```

## Limitations

- **Small arms.** A typical arm has 836 people. That is enough to measure average effects, but not to detect
  differences between people smaller than about 0.38 visits per week, nor lasting effects smaller than about 0.14.
- **Not a blind analysis.** The published full-sample results were known before this work. The plan was fixed
  before any new result, and arms and models were chosen on the training half only.
- **Costs are bounds.** The data does not say which visits were planned, redemption rates are unknown for most
  arms, and delivery costs are not included.
- **The answer depends on how cohorts are weighted.** Our main analysis weights cohorts by people, as fixed in the
  plan. The authors' weighting ranks the programmes differently. This is one more reason not to trust a single
  "winner".
- **One gym chain, four-week programmes, and about ten weeks of follow-up.**

## Source

Milkman, K. L. et al. Megastudies improve the impact of applied behavioural science. *Nature* 600, 478-483 (2021).
https://doi.org/10.1038/s41586-021-04128-4. Data and code: https://osf.io/9av87/ (view-only link in the paper).
The OSF project lists no licence, so this repository contains only code, derived aggregate results and figures.
