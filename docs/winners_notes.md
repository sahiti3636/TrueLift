# Phase 3: is the winning programme as good as it looks?

Follows `docs/analysis_plan.md`. Run `make winners`. Every number is in `results/winners_summary.json`,
`results/winners_shrinkage.csv` or `results/winners_splits.csv`.

## Findings

1. **The winner's raw result is too good.** Rigidity Rewarded a appears to add 0.31 visits per week, a 21% lift.
   After correction we expect 0.22 (95% interval 0.15 to 0.30), a 15% lift. The correction removes 30% of the
   raw effect.
2. **Held-out data shows the same problem.** We picked the best of 53 arms on one half of the participants and
   re-measured it on the other half, 1,000 times. The winner scored 0.35 in the first half and 0.23 in the second.
3. **Shrinkage fixes most of it.** The average error of the winner's estimate falls from +0.12 to -0.03, so
   shrinkage is slightly too cautious. Mean squared error over all 53 arms falls by 56%.
4. **The recommended arm does not change, but the expected lift does.** The top five keep the same order. There
   is only a 31% chance that the top arm is truly the best.

## Full sample

Empirical Bayes assumes that the 53 true effects follow a normal distribution. It estimates their average and
spread from the data, then pulls each estimate towards the average, the noisier ones further.

| | Main analysis | Independent errors | Paper's estimates |
|---|---|---|---|
| Average programme effect | 0.131 | 0.130 | 0.163 |
| Spread of true effects (SD) | 0.050 | 0.048 | 0.050 |
| 95% interval for the spread | 0.032 to 0.071 | 0.028 to 0.069 | 0 to 0.083 |
| Raw winner | Rigidity Rewarded a | Rigidity Rewarded a | Bonus for Returning after Missed Workouts b |
| Its raw effect | 0.315 | 0.315 | 0.403 |
| **Its shrunken effect** | **0.221** | 0.214 | 0.215 |
| Lift, raw to shrunken | 21% to 15% | 21% to 14% | 27% to 15% |
| Chance it is truly the best | 31% | 28% | 11% |
| Best arm after shrinkage | Rigidity Rewarded a | Rigidity Rewarded a | Choice of Gain- or Loss-Framed Micro-Incentives |

Lift is relative to the control group's 1.48 visits per week. Allowing for the shared control group changes
the winner's estimate very little.

**In the paper's estimates, shrinkage does change the winner.** The paper's top arm is measured imprecisely, so it
is pulled in further than the runner-up that replaces it. The two are nearly tied (0.225 and 0.215), and the
interval for the spread includes zero. Those estimates cannot rule out that all programmes work equally well.

![Raw and shrunken effects](../results/figures/winners_shrinkage.png)

| Arm (main analysis) | Raw | Shrunken | 95% interval | Chance it is best | Pays per visit |
|---|---|---|---|---|---|
| Rigidity Rewarded a | 0.315 | 0.221 | 0.146 to 0.297 | 31% | $0.90-1.79 |
| Higher Incentives a | 0.296 | 0.214 | 0.140 to 0.289 | 23% | $1.75-1.79 |
| Exercise Encouraged with Typed Pledge | 0.272 | 0.196 | 0.119 to 0.274 | 11% | $0.22 |
| Loss-Framed Micro-Incentives | 0.266 | 0.191 | 0.112 to 0.270 | 9% | $0.22 |
| Higher Incentives b | 0.233 | 0.184 | 0.110 to 0.258 | 5% | $1.04-1.08 |

**Overstatement expected from the model.** In 100,000 simulated experiments like this one, the winning arm
overstates its true effect by 0.08 visits per week on average, and is truly the best arm 27% of the time. With the
paper's precision the overstatement is 0.17.

## Split-sample check

| 1,000 half-splits | Raw | Shrunken |
|---|---|---|
| Winner's estimate, first half | 0.349 | 0.196 |
| Same arm, second half | 0.228 | 0.228 |
| **Average overstatement** | **+0.121** | **-0.032** |
| Middle 80% of splits | 0.010 to 0.242 | -0.135 to 0.081 |
| Mean squared error, all arms | 0.0053 | 0.0023 |
| 95% interval covers the winner's second-half result | 84% | 94% |
| 95% interval covers the second-half result, all arms | 95% | 94% |

Ordinary intervals work for a typical arm but not for the winner, because the winner was chosen for its high
estimate.

![Overstatement across splits](../results/figures/winners_splits.png)

**The ranking is unstable.**

- Both halves pick the same winner in 3% of splits.
- The first-half winner typically ranks 6th in the second half.
- Twenty different arms win at least once. Rigidity Rewarded a wins 42% of the time.
- Shrinkage changes the pick in 22% of splits, for an average gain of only 0.006 visits. **Its value is in
  setting expectations, not in finding a better arm.**

## What should a company do?

- **Plan for a 15% lift, not 21%.** With the paper's numbers, plan for 15%, not 27%.
- **Treat the top arms as a shortlist.** Two arms that pay $0.22 per visit have shrunken effects within 0.03 of
  the winner, which pays $0.90 to $1.79. The data cannot separate them, so cost should matter. Phase 5 covers cost.
- **Most of the gain comes from running any programme.** The average one adds 0.13 visits, and picking the winner
  adds about 0.09 more.

## Limits

- **Half-samples exaggerate the problem.** They are noisier, so the 0.12 overstatement does not apply to the full
  experiment. The model's figure for the full sample is 0.08.
- **The splits are not independent experiments.** They reuse the same people, so the spread across splits is not a
  standard error. Any luck in the full sample is also present in both halves.
- **The model assumes normally distributed true effects** and treats the estimated spread as known. The winner's
  interval is therefore a little too narrow. An outstanding arm would be shrunk too much.
- **These are effects during the four weeks.** Phase 6 looks at what happens afterwards.

**Exploratory check, not in the plan:** for half-samples, the full-sample model predicts an overstatement of 0.133.
We observed 0.121, so the model is consistent with the splits.
