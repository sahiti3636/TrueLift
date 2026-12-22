# Phase 5: should different people get different programmes, within a budget?

Follows `docs/analysis_plan.md`. Run `make policy`. Every number is in `results/policy_values.csv`,
`results/policy_assignments.csv` or `results/policy_summary.json`.

## Findings

1. **Personalising does not beat the best single arm.** Giving each person the arm with the highest predicted
   effect adds 0.06 *fewer* weekly visits than giving everyone Higher Incentives a (95% CI -0.22 to +0.11). The
   interval includes zero, so we claim no gain, as the plan requires. IPW gives the same answer (-0.02, CI -0.30 to
   +0.26).
2. **Within a budget, personalising is not distinguishable from a simple rule.** At every budget, the gap
   between the personalised policy and giving one arm to a random share of people has an interval that includes
   zero.
3. **Cost matters more than targeting.** Every arm adds visits, but the cash-heavy arms cost about $12-13 per person
   over four weeks. Loss-Framed Micro-Incentives buys 0.53 extra visits per dollar, against 0.08 for Higher
   Incentives a. *(Exploratory: these single-arm rows were added after seeing the planned results.)*

This matches Phase 4: the models' predicted differences between people are mostly noise, so there is nothing
reliable to target.

## Setup

- **Options:** placebo control plus the four arms chosen on the training half in Phase 4.
- **Models:** policies use the Phase 4 DR-learner, refitted identically on the training half (30,663 people).
- **Valuation:** on the evaluation half (30,630 people), with doubly robust estimates using realised assignment
  shares within cohort.
- **Uncertainty:** 2,000 bootstrap draws within arm x cohort cells. Policies are held fixed, so the intervals leave
  out the uncertainty in learning them.
- **Costs (main):** every reward earned is paid, at the higher planned-visit rate, for all visits in weeks 1-4.
  Messages, staff and software are not included.

| Arm | Pays per visit (high / low) | Training posterior mean |
|---|---|---|
| Higher Incentives a (best single arm) | $1.79 / $1.75 | 0.197 |
| Rigidity Rewarded a | $1.79 / $0.90 | 0.195 |
| Asked Questions about Workouts | $0.22 | 0.185 |
| Loss-Framed Micro-Incentives | $0.22 | 0.178 |

## Policy values

The control group makes 1.48 visits per week. Gains are extra weekly visits per person; spend is dollars per person
over four weeks; visits per dollar = extra visits over the four weeks / spend.

| Policy | Gain vs control (95% CI) | Gain vs best single arm (95% CI) | Spend | Extra visits per $ (95% CI) |
|---|---|---|---|---|
| Control for everyone | 0 | -0.26 (-0.40 to -0.14) | $0 | - |
| Random arm | 0.22 (0.15 to 0.30) | -0.04 (-0.15 to 0.07) | $7.06 | 0.13 (0.09 to 0.16) |
| **Best single arm (Higher Incentives a)** | **0.26 (0.14 to 0.40)** | 0 | **$12.47** | **0.08 (0.05 to 0.12)** |
| **Personalised** | **0.21 (0.07 to 0.35)** | **-0.06 (-0.22 to 0.11)** | **$7.20** | **0.11 (0.04 to 0.19)** |
| Personalised within $0.50 | 0.12 (0.02 to 0.21) | -0.14 (-0.30 to 0.01) | $0.44 | 1.08 (0.27 to 1.65) |
| Personalised within $1.08 (main budget) | 0.02 (-0.11 to 0.14) | -0.25 (-0.42 to -0.08) | $0.83 | 0.07 (-0.59 to 0.61) |
| Personalised within $2.00 | 0.12 (-0.02 to 0.26) | -0.15 (-0.33 to 0.04) | $1.69 | 0.27 (-0.06 to 0.57) |
| Personalised within $5.00 | 0.12 (-0.02 to 0.27) | -0.14 (-0.32 to 0.04) | $4.60 | 0.11 (-0.02 to 0.22) |

The personalised policy spreads people across all four arms (19% Higher Incentives a, 32% Rigidity Rewarded a,
23% Asked Questions, 26% Loss-Framed). It costs less than the best single arm because about half the people get a
$0.22 arm.

![Policy values](../results/figures/policy_values.png)

### Within a budget

The budget rule gives each person the option with the highest predicted effect minus a price times its cost. The
price is set on the training half so that predicted spend equals the budget. On the evaluation half, estimated spend
came in under budget every time ($0.44, $0.83, $1.69 and $4.60).

**Comparison (exploratory):** give one arm to a random share of people. The training half picks the arm and
share with the best predicted value per dollar. It picked Asked Questions about Workouts at every budget, for 34%
of people at $0.50, 73% at $1.08, and everyone at $2 or more.

| Budget | Personalised gain | One-arm gain | Personalised minus one-arm (95% CI) |
|---|---|---|---|
| $0.50 | 0.12 | 0.035 | +0.08 (-0.004 to 0.17) |
| $1.08 | 0.02 | 0.08 | -0.06 (-0.17 to 0.06) |
| $2.00 | 0.12 | 0.10 | +0.01 (-0.12 to 0.15) |
| $5.00 | 0.12 | 0.10 | +0.02 (-0.13 to 0.17) |

**The budgeted results are noisy, not a pattern.** The $0.50 policy looks better than the $1.08 one (0.12 against
0.02), but their intervals overlap almost entirely, and IPW ranks them the other way round (0.09 against 0.12). Each
budgeted policy treats people chosen by noisy predictions, so its value moves a lot with small changes.

Both budget rules lean on Asked Questions about Workouts, which looked strong on the training half but added only
0.06 on the evaluation half in Phase 4. Choosing on one half and checking on the other caught this pick.

## Which single arm is the best value? (exploratory)

| Everyone gets | Gain vs control (95% CI) | Spend (high cost) | Extra visits per $ (95% CI) |
|---|---|---|---|
| Higher Incentives a | 0.26 (0.14 to 0.40) | $12.47 | 0.08 (0.05 to 0.12) |
| Rigidity Rewarded a | 0.32 (0.19 to 0.46) | $12.90 | 0.10 (0.06 to 0.13) |
| Asked Questions about Workouts | 0.10 (-0.03 to 0.23) | $1.39 | 0.30 (-0.08 to 0.62) |
| **Loss-Framed Micro-Incentives** | **0.20 (0.06 to 0.33)** | **$1.47** | **0.53 (0.17 to 0.84)** |

- **Loss-Framed Micro-Incentives gives about three quarters of the best arm's gain at about an eighth of the
  cost.** Its visits-per-dollar interval does not overlap those of the two cash-heavy arms.
- **On the evaluation half, Rigidity Rewarded a gains more than the arm the training half picked.** The training
  half put them almost level (0.195 and 0.197), so this is the Phase 2 and 3 tie showing up again, not a mistake.
  The difference was not tested.

## Sensitivity checks

**Lower cost bound.** Rigidity Rewarded a falls to $6.49 per person (0.20 visits per $), and the personalised policy
to $5.08 (0.16 per $). At $1.08 the budgeted policy gains 0.01. The conclusions do not change.

**Table S6.** The paper reports $5.25 per person for Higher Incentives a, counting only redeemed rewards. That is
42% of our $12.47. With that cost:

- The best single arm buys 0.20 visits per $ (0.11 to 0.30).
- The one-arm rule at $5 switches to Higher Incentives a for 95% of people and gains 0.25.

Loss-Framed Micro-Incentives is still the best value. Redemption rates for the other arms are not published, so
their costs may be overstated too.

**Constant fallback (post hoc, added after seeing results).** None of the four effect models beats predicting a
constant in training cross-validation (gain over a constant from -0.002 to -0.007), yet their predictions still
spread across people. The smallest boosting setting in the grid (100 trees at learning rate 0.03) cannot get close
to a constant, so the spread is mostly noise. In this check, a model whose cross-validated gain is not positive
predicts its training average effect for everyone instead.

- All four models fall back, so the "personalised" rule gives everyone the same arm: Loss-Framed
  Micro-Incentives, whose raw training average (0.354) is the highest of the four (0.326 to 0.354).
- Against the best single arm it scores -0.066 visits per week (95% CI -0.238 to +0.106); IPW +0.010
  (-0.243 to +0.256). Its value is identical to the "Everyone: Loss-Framed Micro-Incentives" row.
- The planned result (-0.057, CI -0.222 to +0.109) is unchanged and remains the main comparison.

So the noisy models do not explain the null. Without them, the rule picks among four arms whose effects are nearly
tied, and choosing on raw training averages repeats the winner's curse (the planned best single arm was chosen on
shrunken ones). The test could not have shown a gain from targeting, because there is no detectable heterogeneity
to target (Phase 4). The right reading is "no evidence that personalising helps", not "personalising is worse".

## What a company should do

- **Do not personalise with this data.** The gain is not distinguishable from zero, and it adds model risk.
- **If cost matters, start with a $0.22-per-visit arm such as Loss-Framed Micro-Incentives.** It is the
  best-value arm we tested.
- **If only the gain matters, use a cash-heavy arm**, Higher Incentives a or Rigidity Rewarded a, and expect about
  $12 per person.
- **Collect more data per arm before trying again.** Phase 4 showed that a typical arm can only detect differences
  of about 0.38 visits between people.

## Limits

- **Intervals cover estimation noise only, not model learning.** True uncertainty is larger.
- **Costs are bounds.** Planned and unplanned visits are not recorded, redemption is unknown for most arms, and
  delivery costs are left out.
- **Four arms only.** Cheaper arms outside the top four were never options, because the plan fixed the options on
  the training half by effect, not by cost.
- **Four weeks only.** Phase 6 checks what lasts after incentives stop.
