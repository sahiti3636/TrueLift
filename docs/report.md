# What really works in a 61,000-person incentive experiment

*Reanalysis of the 24 Hour Fitness megastudy (Milkman et al., Nature 2021). Every number comes from code in this
repository; the phase notes in `docs/` give the details and the analysis plan logs every change.*

## 1. The question

A gym chain wants more members to keep exercising, and has tested 53 four-week digital programmes against a
placebo control. Before launching anything, a product team would ask four questions:

1. Which programmes really increased gym visits?
2. Is the best-looking programme as good as it looks, or did it get lucky?
3. Should different members get different programmes, given a budget?
4. Does the effect last once the incentives stop?

The second question gets the most attention. Picking the best of 53 noisy estimates guarantees that the pick
looks better than it is. This *winner's curse* matters whenever an A/B test platform ranks many variants.

## 2. Data

- **Participants:** 61,293 members, each randomly assigned to one of 54 arms: 53 programmes plus placebo
  control.
- **Programmes:** reminders, plans, pledges and small cash rewards per visit, run over four weeks.
- **Outcome:** gym visits per week, from 52 weeks before the programme to 14 weeks after.
- **Assignment odds varied across 27 recruitment cohorts,** so every comparison is made within cohort.

Three findings from the audit shaped the analysis:

- **The published odds are wrong for at least one arm.** They are rejected against the assignments, so all
  weights use the realised share of each arm within each cohort.
- **About 6% of people (3,808) received a different arm than intended,** because of a website bug. As in the
  paper, the main analysis uses the arm received; the intended arm is a sensitivity check.
- **Arms are small.** The median arm has 836 people. With the authors' weights its effective size is about 266.

**Replication first.** Rerunning the authors' regression reproduces all 53 published estimates (correlation above
0.9999; largest gap 0.0014 visits), including their 24 significant arms (45%) and effect range (+9% to +27%).
One supplementary table (S13, which keeps excluded participants) does not reproduce and is not used as a benchmark.

**A plan, fixed in advance.** Before any new result, we wrote `docs/analysis_plan.md`: estimators, weights, tests,
budgets and a locked 50/50 train/evaluation split, stratified by arm and cohort. Arms and models for Phases 4-5 are
chosen by code that reads only the training half. The published results were already known, so this is not a
blind analysis. Every later change is logged with a reason, and exploratory additions are labelled.

## 3. Methods

**Effects (Phase 2).** Three estimators, each comparing an arm with control within cohort and then averaging over
cohorts in proportion to their number of people:

- difference in means
- CUPED with recent visits
- regression adjustment with all seven pre-treatment covariates and separate slopes per arm (Lin 2013; the main
  estimator)

All 53 arms share one control group, so the estimator returns the full 53 x 53 covariance matrix. Multiple
testing uses Benjamini-Hochberg (false discovery rate) and Holm (family-wise error).

**Winner's curse (Phase 3).**

- **Shrinkage:** a normal-normal empirical-Bayes model. True effects are N(mu, tau^2), and estimates add errors with
  the full covariance. mu and tau are fitted by restricted maximum likelihood, and each estimate is pulled towards mu,
  noisier ones further.
- **Held-out check:** 1,000 random half-splits within arm and cohort. Each split picks the winner on one half and
  re-measures it on the other.
- **Full-sample size of the bias:** simulated from the fitted model, because half-samples are noisier than the full
  sample.

**Who benefits (Phase 4).**

- **Comparisons:** "any programme" against control (main), and each of the four arms with the highest training-half
  posterior means.
- **Model:** a DR-learner (Kennedy 2023) with gradient boosting and 5-fold cross-fitting, using known assignment
  odds. A T-learner and a causal forest are sensitivity checks.
- **Tests,** all on the evaluation half: a calibration test (best linear predictor, Chernozhukov et al. 2018), group
  effects by predicted fifth (GATES), and ranking curves (RATE).

**Policy (Phase 5).**

- **Policies,** built on the training half: control, a random arm, the best single arm, a personalised argmax, and
  personalised within a budget. The budget rule maximises predicted effect minus a price times predicted cost.
- **Valuation:** on the evaluation half, with doubly robust and IPW estimates and realised within-cohort odds;
  2,000 bootstrap draws within arm x cohort cells.
- **Costs:** the paper's payment per visit, assuming every reward earned is paid at the higher (planned-visit) rate.
  Lower bounds and the paper's redeemed cost are sensitivity checks.

**Lasting effects (Phase 6).**

- **Effects:** all 53 arms in weeks 5-8 and 5-14.
- **Joint model:** a bivariate empirical-Bayes model of both periods. The two periods share people, so it uses the
  exact covariance between an arm's estimates in the two periods.

**Tests.** 51 unit tests check that each estimator recovers known effects on simulated data, gives correct standard
errors and has its stated false-positive rate.

## 4. Results

### 4.1 Many programmes work, modestly

| Estimator | Median SE | p < 0.05 | Pass BH | Pass Holm |
|---|---|---|---|---|
| Difference in means | 0.078 | 26 | 18 | 8 |
| CUPED | 0.057 | 28 | 26 | 11 |
| Regression adjustment (main) | 0.052 | 34 | 32 | 12 |

Adjusting for past attendance cuts variance by a median of 48% (CUPED) and 57% (regression), the same as having 1.9
and 2.3 times as many participants. Every significant effect is positive. The top arm is Rigidity Rewarded a, at +0.31 visits per week
(95% CI 0.21 to 0.42) against the control group's 1.48.

**The ranking depends on how cohorts are weighted.** The paper weights cohorts by recruitment time and, implicitly,
gives people with short gym histories up to 3.8 times the weight of those with a full year. Our people-weighted
estimates correlate only 0.51 with the paper's. The paper's winner, Bonus for Returning after Missed Workouts b,
ranks 16th here. Neither weighting is wrong: they average over different people. A top rank that moves with such
choices is weak evidence on its own.

### 4.2 The winner is overstated

![Raw and shrunken effects](../results/figures/winners_shrinkage.png)

- **Shrinkage.** The model estimates the average programme at 0.131 with a true spread of 0.050 (95% CI 0.032 to
  0.071). Rigidity Rewarded a shrinks from 0.315 to 0.221 (95% interval 0.146 to 0.297): from +21% to +15% lift.
  The top five keep their order, but the leader has only a 31% chance of truly being best.
- **Held-out check.** Across 1,000 half-splits, the winner averaged 0.349 on the half that picked it and 0.228 on
  the other half. It overstated by +0.121, and the overstatement was positive in 92% of splits. After shrinkage the
  error is -0.032, slightly too cautious: absolute bias falls 73%, and mean squared error over all arms falls 56%.
  Ordinary 95% intervals covered the winner's held-out result 84% of the time; shrunken ones covered it 94% of the
  time.
- **Unstable rankings.** Both halves chose the same winner in only 3% of splits.
- **Full-sample bias.** Half-samples exaggerate the problem. Simulating the full experiment from the fitted model
  gives an expected overstatement of 0.08 visits for the winner.
- **The paper's own estimates.** The paper's winner drops from +27% to +15%, and shrinkage hands first place to
  another arm (Choice of Gain- or Loss-Framed Micro-Incentives), although the two are nearly tied.

### 4.3 No detectable differences in who benefits

| Comparison (evaluation half) | Calibration slope (SE) | p | Detected |
|---|---|---|---|
| Any programme (main) | 0.56 (0.31) | 0.07 | No |
| Higher Incentives a | -0.02 (0.25) | 0.95 | No |
| Rigidity Rewarded a | 0.14 (0.22) | 0.53 | No |
| Asked Questions about Workouts | 0.12 (0.22) | 0.60 | No |
| Loss-Framed Micro-Incentives | 0.15 (0.27) | 0.59 | No |

A slope of 1 means the predicted effects are right; 0 means they carry no information. The pooled result is
borderline: the T-learner detects heterogeneity (p = 0.015) but the causal forest does not. Across 50 fresh splits
the pooled slope was positive 44 times but significant only 3 times, and the four single arms were significant 0
times out of 200 after Holm correction.

**This was expected.** The plan calculated in advance that a single arm could detect only a difference of about
0.38 visits between two halves of its participants, larger than most arms' entire average effect. The effect
models also failed to beat a constant prediction in training cross-validation. One arm chosen on the training half
(Asked Questions about Workouts, posterior 0.185) added only 0.06 on the evaluation half: the winner's curse again.

### 4.4 Personalising does not beat the best single arm

![Policy values](../results/figures/policy_values.png)

**The planned comparison:** personalised minus the best single arm (Higher Incentives a) is -0.06 visits per week
(95% CI -0.22 to +0.11). IPW gives -0.02 (-0.30 to +0.26). There is no evidence of a gain, and this test could
not have found one: the effect models never beat a constant in cross-validation. A post hoc check in which they
fall back to a constant makes the rule give everyone Loss-Framed Micro-Incentives, with the same answer: -0.07
(-0.24 to +0.11).

**Within a budget,** personalisation was never distinguishable from simply giving one cheap arm to a random share
of people. At the main budget of $1.08 per person over four weeks, the budgeted personalised policy gained 0.02
(-0.11 to 0.14). Its values across budgets jump around in a way that is consistent with noise.

**Cost dominates targeting** (exploratory). The two cash-heavy arms each cost about $12.50-$12.90 per person and buy
0.08-0.10 extra visits per dollar. Loss-Framed Micro-Incentives, which pays $0.22 per visit, gains 0.20 visits per
week (0.06 to 0.33) for $1.47: 0.53 extra visits per dollar (0.17 to 0.84). That interval does not overlap the
cash-heavy arms'. With the paper's redeemed cost for Higher Incentives a ($5.25 instead of $12.47), that arm reaches
0.20 visits per dollar, still well behind.

### 4.5 Almost nothing lasts

![Effects during and after](../results/figures/longterm_scatter.png)

| | Weeks 1-4 | Weeks 5-8 | Weeks 5-14 |
|---|---|---|---|
| Average effect | 0.129 | 0.005 (-0.028 to 0.038) | 0.019 (-0.010 to 0.048) |
| Arms with p < 0.05 | 34 | 2 | 1 |
| Arms passing BH / Holm | 32 / 12 | 0 / 0 | 0 / 0 |

Precision is the same in both periods (median SE 0.052), so the drop is real, not a loss of power. The upper 95%
limit for weeks 5-8 (0.038) is 29% of the effect during the programme, so more than about 30% lasting is ruled out. The winner falls
from 0.315 to 0.013.

**Can we tell whether the winner stays best? No.**

- **The raw correlation is not evidence.** The rank correlation between periods (0.50) looks like persistence, but
  the same people supply both periods, so an arm's two errors correlate at 0.56. Simulations with no true
  after-period differences give 0.37 on average and reach 0.50 in 15% of cases.
- **The joint model cannot decide.** Its correlation between true effects ran to its boundary, with an interval
  covering almost the whole range, because true after-period differences between arms are tiny (SD 0.009, 95% CI 0
  to 0.034).
- **One lead.** Free Audiobook Provided looks lasting (p = 0.005 in weeks 5-8) but does not survive correction for 53
  tests.

## 5. Limitations

- **Power.** Arms of about 836 people measure average effects well, but differences between people (about 0.38) and
  lasting effects (about 0.14) only if they are large. The nulls in Phases 4 and 6 mean "could not tell", not "no
  difference".
- **Weighting is a choice.** Rankings change with cohort weights. We fixed people weights in advance and report the
  alternatives.
- **Not blind.** The published results were known in advance. The locked plan and training-only selection limit,
  but cannot remove, that risk.
- **Policy intervals** cover estimation noise but not the uncertainty in learning the policy. Only four arms, chosen
  by effect rather than cost, were policy options.
- **Costs are bounds.** Planned visits are not recorded, redemption is unknown for most arms, and delivery costs are
  left out.
- **Scope.** One gym chain, four-week programmes, and ten weeks of follow-up.

## 6. Recommendation

1. **Discount the winner.** Plan for about a 15% lift from the top programme, not the 21% its raw estimate
   suggests. Use shrinkage, or a fresh holdout, whenever a launch decision picks the best of many variants.
2. **Choose on cost among the near-ties.** The top programmes are statistically tied. A $0.22-per-visit programme
   gives about three quarters of the best gain at about an eighth of the cost.
3. **Do not personalise yet.** There is no detectable heterogeneity, and personalised policies do not beat a single
   arm. Collect much larger samples per arm before trying again.
4. **Treat the lift as temporary.** Effects end with the incentives. Budget for ongoing incentives, or test
   programmes designed to build habits; Free Audiobook Provided is the one lead worth retesting.

## References

- Milkman, K. L. et al. Megastudies improve the impact of applied behavioural science. *Nature* 600, 478-483 (2021).
- Lin, W. Agnostic notes on regression adjustments to experimental data. *Annals of Applied Statistics* 7 (2013).
- Deng, A., Xu, Y., Kohavi, R. and Walker, T. Improving the sensitivity of online controlled experiments by utilizing
  pre-experiment data (CUPED). *WSDM* (2013).
- Kennedy, E. H. Towards optimal doubly robust estimation of heterogeneous causal effects. *Electronic Journal of
  Statistics* 17 (2023).
- Chernozhukov, V., Demirer, M., Duflo, E. and Fernandez-Val, I. Generic machine learning inference on heterogeneous
  treatment effects in randomized experiments. NBER Working Paper 24678 (2018).
- Yadlowsky, S., Fleming, S., Shah, N., Brunskill, E. and Wager, S. Evaluating treatment prioritization rules via
  rank-weighted average treatment effects. arXiv:2111.07966 (2021).
