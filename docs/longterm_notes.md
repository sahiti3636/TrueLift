# Phase 6: do effects last after incentives stop?

Follows `docs/analysis_plan.md`. Run `make longterm`. Every number is in `results/longterm_summary.json`,
`results/longterm_effects.csv` or `results/longterm_policies.csv`.

## Findings

1. **Effects mostly vanish once incentives stop.** During the programme, the average arm adds 0.13 weekly
   visits. In weeks 5-8 it adds 0.005 (95% CI -0.028 to 0.038), and over weeks 5-14 it adds 0.019 (95% CI
   -0.010 to 0.048).
2. **No arm has a lasting effect that survives multiple-testing correction.** In weeks 5-8, 2 of 53 arms have
   p < 0.05 and none passes BH or Holm. 22 of the 53 estimates are below zero.
3. **We cannot tell whether the weeks 1-4 winner stays best.** After the programme, true differences between arms
   are too small to measure (spread 0.009, 95% CI 0 to 0.034). The raw correlation between periods (0.50) is within
   what shared noise alone produces.
4. **The recommended policy does not change, because nothing measurable lasts.** Repeating Phase 5 on weeks
   5-8 picks the same best arm, and every policy's gain has an interval that includes zero.

The paper reports that about 8% of programmes had significant effects after the intervention ended. Phase 1
reproduced its 4 of 53 for weeks 5-8 with the authors' weights. Our main estimator finds 2 of 53. Neither count
survives correction for 53 tests.

## Effects in each period

Main estimator from Phase 2 (regression adjustment, people weights), all 53 arms against placebo control.

| | Weeks 1-4 | Weeks 5-8 (main) | Weeks 5-14 |
|---|---|---|---|
| Average arm effect (joint model) | 0.129 | 0.005 (-0.028 to 0.038) | 0.019 (-0.010 to 0.048) |
| Share of the weeks 1-4 average that lasts | - | 4% | 15% |
| Arms with p < 0.05 | 34 | 2 | 1 |
| Arms passing BH / Holm | 32 / 12 | 0 / 0 | 0 / 0 |
| Arms with a negative estimate | 0 | 22 | 12 |
| Effect a typical arm can detect (80% power) | 0.15 | 0.14 | 0.13 |

The weeks 5-14 average is a little larger than the weeks 5-8 average, but both intervals include zero and overlap
almost entirely.

**Precision is not the reason the effects vanish.** Each arm is about as precise after the programme as during it
(median SE 0.052 in weeks 1-4, 0.052 in weeks 5-8). During the programme, 34 arms clear that bar; afterwards, 2 do.

### Arms worth naming

| Arm | Weeks 1-4 | Weeks 5-8 (SE) | Weeks 5-14 (SE) |
|---|---|---|---|
| Rigidity Rewarded a (our weeks 1-4 winner) | 0.315 | 0.013 (0.049) | 0.038 (0.045) |
| Higher Incentives a | 0.296 | 0.078 (0.048) | 0.047 (0.044) |
| Loss-Framed Micro-Incentives | 0.266 | 0.001 (0.052) | -0.030 (0.045) |
| Bonus for Returning after Missed Workouts b (paper's winner) | 0.162 | 0.047 (0.049) | 0.068 (0.043) |
| Free Audiobook Provided | 0.228 | **0.145 (0.052)** | **0.144 (0.046)** |

**Free Audiobook Provided** is the one arm that looks lasting: p = 0.005 in weeks 5-8 and p = 0.002 in weeks 5-14.
Neither survives correction (BH p = 0.27 and 0.11), so treat it as a lead to test again, not a finding.

## Does the weeks 1-4 winner stay best?

![During against after](../results/figures/longterm_scatter.png)

**Raw estimates.** The rank correlation between weeks 1-4 and weeks 5-8 effects is 0.50. That looks like
persistence, but it is not good evidence:

- **The same people give both periods.** An arm that drew more active people by chance looks good in both. Its
  two estimation errors correlate at 0.56 (median; range 0.51 to 0.62).
- **Noise alone gives a similar correlation.** We simulated 4,000 experiments where arms differ during the
  programme but not afterwards. The rank correlation averaged 0.37, and 15% of simulations reached 0.50 or more.
  For weeks 5-14 the figures are 0.34 and 9%.

**Planned joint model.** It estimates the correlation between true effects in the two periods. The estimate went to
its boundary (1.00) with a 95% interval of -0.99 to 0.99: the data cannot pin it down. The model's fit barely changes
across the whole range, because true after-period differences between arms are tiny. At that boundary the model
ranks Rigidity Rewarded a first in weeks 5-8 (0.025, 95% CI -0.010 to 0.060, 43% chance of being best). That ranking
comes from the assumption that rho is 1, not from weeks 5-8 data, so we do not rely on it.

**Shrinking each period separately** (exploratory, added after seeing the joint result). All 53 arms land between
0.001 and 0.010 after the programme, and Rigidity Rewarded a ranks 23rd. The ranking means little when arms differ
by less than 0.01.

**Answer:** the winner's raw effect falls from 0.315 to 0.013. After the programme, no arm can be shown to beat
another.

## Phase 5 repeated on weeks 5-8 (exploratory)

The options are the same four arms plus control. Policies are built on the training half and valued on the
evaluation half's weeks 5-8 visits. Spend is incentives paid in weeks 1-4, since nothing is paid afterwards.

| Policy | Gain in weeks 5-8 (95% CI) | vs best single arm (95% CI) | Spend (weeks 1-4) |
|---|---|---|---|
| Random arm | -0.021 (-0.089 to 0.053) | -0.087 (-0.187 to 0.010) | $7.06 |
| Best single arm (Higher Incentives a, for either period) | 0.066 (-0.046 to 0.188) | 0 | $12.47 |
| Personalised for weeks 1-4 | -0.059 (-0.194 to 0.089) | -0.126 (-0.280 to 0.027) | $7.20 |
| Personalised for weeks 5-8 | -0.032 (-0.163 to 0.100) | -0.099 (-0.254 to 0.049) | $8.11 |
| Everyone: Rigidity Rewarded a | -0.008 (-0.127 to 0.115) | -0.074 (-0.235 to 0.074) | $12.90 |
| Everyone: Asked Questions about Workouts | -0.046 (-0.174 to 0.088) | -0.112 (-0.285 to 0.052) | $1.39 |
| Everyone: Loss-Framed Micro-Incentives | -0.097 (-0.230 to 0.041) | -0.163 (-0.329 to 0.017) | $1.47 |

- **The best single arm is the same** whether it is chosen on weeks 1-4 or weeks 5-8: Higher Incentives a.
- **The two personalised policies agree for only 40% of people**, another sign that the predicted differences are
  noise.
- **No policy shows a lasting gain** distinguishable from zero.

## What this means for a company

- **Incentives buy visits while they are paid.** Plan for ongoing incentives, or accept that most of the gain ends
  with the programme. The four-week lift from Phase 3 (about 15%) should not be counted as a lasting change.
- **Do not choose a programme for its lasting effect on this evidence.** Lasting differences between arms are too
  small to measure.
- **Test the Free Audiobook result again** if lasting habits matter. It is the only lead, and it does not survive
  multiple-testing correction.

## Limits

- **Low power.** A typical arm can detect a lasting effect of about 0.14 visits per week. Effects smaller than that,
  which would still matter at scale, could exist.
- **Short follow-up.** It covers ten weeks after the programme ends.
- **Same people in both periods.** The joint model allows for the correlated errors, but it cannot separate the two
  periods' true effects.
