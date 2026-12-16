# Phase 1: replicating the paper

**The main results reproduce.** For weekly visits during the programme, our 53 effects and standard
errors match the authors' own output file to its three-decimal rounding, and the same 24 arms are
significant.

Run `make replicate`. Outputs: `results/replication.csv`, `results/replication_summary.json`,
`results/balance_*.csv` and the figure below. Published values are in `configs/published_estimates.csv`.

![Our estimates against the published ones](../results/figures/replication.png)

## Method

We ported the authors' regression (`main_analysis.R:63-192`) to `src/effects/fixed_effects.py`:

- **Outcome:** gym visits per week, weeks -52 to 4
- **Effect:** one arm x programme-period term for each of the 53 arms, against placebo control
- **Fixed effects:** participant, and cohort x week
- **Weights:** `L_c / (T_i * N_gc)`, which makes arms equal within a cohort and cohorts proportional to
  their recruitment length
- **Standard errors:** clustered by participant

The tests check the estimator against a brute-force dummy-variable regression and against simulated
data with known effects.

Two conventions had to match the authors' software. Participant effects do not count towards the
clustered standard-error correction, and the R-squared they report is the adjusted one.

## Headline results

| Result | Paper | Ours |
|---|---|---|
| Participants / rows | 61,293 / 2,397,729 | 61,293 / 2,397,729 |
| Arms that significantly raised visits | 45% of 53 | 24 of 53 (45.3%) |
| Size of those effects, visits per week | 0.14 to 0.40 | 0.137 to 0.403 |
| Size relative to control | 9% to 27% | 9.2% to 27.2% |
| Control group mean, visits per week | 1.48 | 1.478 |
| Top arm | Bonus for Returning after Missed Workouts b | Same |
| Arms with a significant effect in weeks 5-8 | 8% | 4 of 53 (7.5%) |
| Test that no arm has an effect in weeks 5-8 | F = 1.418, p = 0.024 | F = 1.417, p = 0.025 |
| Test that all 53 effects are equal, weeks 1-4 | F = 1.392, p = 0.032 | F = 1.436, p = 0.021 |
| Adjusted R-squared | 0.574 | 0.574 |

These p-values are not corrected for 53 comparisons, following the paper. Phase 2 corrects them.

## Agreement by table

| Published table | Largest gap, effect | Largest gap, SE | Arms where significance differs |
|---|---|---|---|
| Extended Data 6: visits, weeks 1-4 | 0.001 | 0.000 | 0 |
| Extended Data 7: any visit, weeks 1-4 | 0.000 | 0.000 | 0 |
| Extended Data 9: visits, weeks 5-8 | 0.001 | 0.001 | 0 |
| Supplement S7: intended arm | 0.000 | 0.010 | 0 |
| Supplement S13: excluded people kept | **0.178** | **0.040** | **7** |

## Differences

1. **Supplement S13 does not reproduce, and we do not know why.** It keeps duplicate sign-ups and people
   affected by bugs, 1,281 more in total. Our rows and participants match the published counts exactly, but the
   effects do not. We followed `robustness.R:172-184` and also tried other weightings; none matched. In
   our version, adding these people moves no effect by more than 0.02. The published table moves one arm
   from -0.03 to -0.22, which is a lot for 2% more people. We do not use S13 as a benchmark.
2. **The test that all effects are equal** gives a slightly larger F than the paper. The authors' code for
   this test is not in the archive. Both versions reject equality at the 5% level.
3. **One standard error in S7** is printed as 0.094 ("Rewarded for Responding to Questions about
   Workouts"); ours is 0.084. The printed p-value (0.764) agrees with ours, so 0.094 looks like a typo.
4. **Two effects in Extended Data 6** differ by about 0.001. They match the authors' output file
   (`main_coef.csv`), so the paper and that file differ slightly from each other.

## Balance

Joint F-tests with the authors' weights, cohort effects and robust standard errors:

| Covariate | Paper p | Our p |
|---|---|---|
| Age | 0.21 | 0.206 |
| Membership tenure (weeks of history) | 0.85 | 0.854 |
| Mean visits, weeks -4 to -1 | 0.98 | 0.984 |
| Female | 0.74 | 0.742 |

Comparing each arm with control on these four covariates gives 212 standardised differences. 9.9% exceed
0.1, and the largest is 0.21. That is not evidence of failed randomisation: with effective samples this
small, about 13% would exceed 0.1 by chance.

Chance imbalance still matters for single arms. "Exercise Social Norms Shared (High and Increasing)",
third in the ranking, started with 0.25 more weekly visits than control. The participant effects in this
regression remove that gap, but a simple difference in means would not.

The sample-ratio check is in `docs/data_dictionary.md`.

## Received or intended arm

Using the intended arm, effects correlate at 0.98 with the main results and move by at most 0.05. The top
arm stays the same. 21 arms are significant instead of 24.

## All 53 arms: visits per week, weeks 1-4

| Arm | Ours | Paper | Our SE | Paper SE |
|---|---|---|---|---|
| Bonus for Returning after Missed Workouts b | 0.403 | 0.403 | 0.098 | 0.098 |
| Higher Incentives a | 0.365 | 0.365 | 0.092 | 0.092 |
| Exercise Social Norms Shared (High and Increasing) | 0.345 | 0.345 | 0.083 | 0.083 |
| Free Audiobook Provided | 0.343 | 0.343 | 0.123 | 0.123 |
| Bonus for Returning after Missed Workouts a | 0.336 | 0.336 | 0.081 | 0.081 |
| Planning Fallacy Described and Planning Revision Encouraged | 0.325 | 0.325 | 0.122 | 0.122 |
| Choice of Gain- or Loss-Framed Micro-Incentives | 0.284 | 0.284 | 0.055 | 0.055 |
| Exercise Commitment Contract Explained | 0.279 | 0.279 | 0.095 | 0.095 |
| Free Audiobook Provided, Temptation Bundling Explained | 0.278 | 0.278 | 0.077 | 0.077 |
| Following Workout Plan Encouraged | 0.268 | 0.268 | 0.083 | 0.083 |
| Fitness Questionnaire with Decision Support & Cognitive Reappraisal Prompt | 0.255 | 0.255 | 0.081 | 0.081 |
| Values Affirmation | 0.243 | 0.243 | 0.095 | 0.095 |
| Asked Questions about Workouts | 0.236 | 0.236 | 0.112 | 0.112 |
| Rigidity Rewarded a | 0.230 | 0.230 | 0.080 | 0.080 |
| Defaulted into 3 Weekly Workouts | 0.213 | 0.213 | 0.085 | 0.085 |
| Exercise Fun Facts Shared | 0.207 | 0.207 | 0.084 | 0.084 |
| Exercise Advice Solicited | 0.207 | 0.207 | 0.084 | 0.084 |
| Fitness Questionnaire | 0.206 | 0.206 | 0.080 | 0.080 |
| Planning Revision Encouraged | 0.196 | 0.196 | 0.087 | 0.087 |
| Exercise Social Norms Shared (Low) | 0.193 | 0.193 | 0.077 | 0.077 |
| Exercise Encouraged with Typed Pledge | 0.191 | 0.191 | 0.108 | 0.108 |
| Gain-Framed Micro-Incentives | 0.180 | 0.180 | 0.090 | 0.090 |
| Higher Incentives b | 0.175 | 0.175 | 0.078 | 0.078 |
| Rigidity Rewarded e | 0.167 | 0.167 | 0.083 | 0.083 |
| Exercise Encouraged with Signed Pledge | 0.156 | 0.156 | 0.099 | 0.099 |
| Values Affirmation Followed by Diagnosis as Gritty | 0.155 | 0.155 | 0.082 | 0.082 |
| Bonus for Consistent Exercise Schedule | 0.151 | 0.151 | 0.088 | 0.088 |
| Rigidity Rewarded c | 0.142 | 0.142 | 0.076 | 0.076 |
| Loss-Framed Micro-Incentives | 0.139 | 0.139 | 0.077 | 0.077 |
| Planning, Reminders & Micro-Incentives to Exercise | 0.137 | 0.136 | 0.049 | 0.049 |
| Fitness Questionnaire with Cognitive Reappraisal Prompt | 0.134 | 0.134 | 0.079 | 0.079 |
| Exercise Encouraged | 0.132 | 0.132 | 0.088 | 0.088 |
| Planning Workouts Encouraged | 0.131 | 0.131 | 0.071 | 0.071 |
| Gym Routine Encouraged | 0.129 | 0.129 | 0.086 | 0.086 |
| Reflecting on Workouts Encouraged | 0.122 | 0.122 | 0.084 | 0.084 |
| Planning Workouts Rewarded | 0.118 | 0.118 | 0.078 | 0.078 |
| Effective Workouts Encouraged | 0.112 | 0.112 | 0.069 | 0.069 |
| Planning Benefits Explained | 0.111 | 0.111 | 0.096 | 0.096 |
| Reflecting on Workouts Rewarded | 0.109 | 0.109 | 0.083 | 0.083 |
| Fun Workouts Encouraged | 0.100 | 0.100 | 0.072 | 0.072 |
| Mon-Fri Consistency Rewarded, Sat-Sun Consistency Rewarded | 0.095 | 0.095 | 0.075 | 0.075 |
| Exercise Encouraged with E-Signed Pledge | 0.088 | 0.088 | 0.089 | 0.089 |
| Bonus for Variable Exercise Schedule | 0.083 | 0.083 | 0.093 | 0.093 |
| Exercise Commitment Contract Explained Post-Intervention | 0.076 | 0.076 | 0.081 | 0.081 |
| Rewarded for Responding to Questions about Workouts | 0.065 | 0.066 | 0.084 | 0.084 |
| Defaulted into 1 Weekly Workout | 0.062 | 0.062 | 0.094 | 0.094 |
| Exercise Social Norms Shared (Low but Increasing) | 0.052 | 0.052 | 0.078 | 0.078 |
| Rigidity Rewarded d | 0.045 | 0.045 | 0.079 | 0.079 |
| Exercise Commitment Contract Encouraged | 0.035 | 0.035 | 0.083 | 0.083 |
| Fitness Questionnaire with Decision Support | 0.025 | 0.025 | 0.080 | 0.080 |
| Rigidity Rewarded b | 0.004 | 0.003 | 0.083 | 0.083 |
| Exercise Advice Solicited, Shared with Others | 0.001 | 0.001 | 0.089 | 0.089 |
| Exercise Social Norms Shared (High) | -0.030 | -0.030 | 0.137 | 0.137 |
