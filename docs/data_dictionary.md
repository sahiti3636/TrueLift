# Data dictionary and assignment mechanism

Phase 0 output. Counts come from `make data audit`; the outputs are in `results/audit_*`.
Sources, all in `data/raw/` after `make data`:

- **Code**: the authors' R scripts (`Code_April21/`, `Supplement_Code_April21/`)
- **Supplement**: `Paper_Supplement.pdf`, the Supplementary Information of Milkman et al. (2021)
- **Paper**: `Paper.pdf`, the author manuscript (PMC8822539), downloaded by hand

The OSF archive has no codebook, so meanings below come from the code and supplement. Where they
are inferred from the data, this is stated. The OSF project lists no licence, so raw data is not
redistributed here.

## Main file

`Data_April21/Data/StepUp Data/pptdata.csv`: 3,010,659 participant-weeks, 61,293 participants,
54 arms, 27 cohorts. There are no duplicate participant-weeks.

Every participant has weeks 1 to 14. Pre-period rows run back from week -1 without gaps, to at
most week -52. **There is no week 0.** 5,001 participants have no pre-period rows at all.

### `data/processed/panel.parquet` (participant-week)

| Column | Type | Meaning | Missing |
|---|---|---|---|
| `participant_id` | string | De-identified ID | 0 |
| `week` | int | Week relative to the start of the programme: -52 to -1 before, 1-4 intervention, 5-14 after | 0 |
| `visits` | int | Gym visits that week (0-8) | 0 |
| `any_visit` | int | 1 if `visits` > 0 (verified for every row) | 0 |

### `data/processed/participants.parquet` (one row per participant)

| Column | Raw name | Type | Meaning | Missing |
|---|---|---|---|---|
| `arm` | `exp_condition` | string | Arm received, 54 levels; the authors' main treatment variable | 0 |
| `arm_code` | `treatment` | string | Arm code before similar versions were merged (59 codes) | 0 |
| `intended_arm`, `intended_arm_code` | `intended_exp_condition`, `intended_treatment` | string | Arm the algorithm meant to assign | 0 |
| `cohort` | `cohort` | string | Stratification cohort, as a code name | 0 |
| `cohort_number` | derived | int | Cohort 1-27 as numbered in the supplement | 0 |
| `cohort_length` | `Lc` | float | Length of the cohort's recruitment period (`main_analysis.R:17`); appears to be in hours | 0 |
| `signup_date` | `signup_date_local` | date | 2018-03-21 to 2019-02-01 | 0 |
| `age` | `age` | int | 18 to 93 | 0 |
| `gender` | `gender` | string | F, M or Other | 0 |
| `state` | `customer_state` | string | US state | 32 people |
| `new_member` | `new_member` | int | 1 for 29,397 people. Everyone with 0 has all 52 pre-period weeks; 88 people with 1 do too. Exact definition not documented | 0 |
| `n_pre_weeks` | derived | int | Number of pre-period weeks (0-52) | 0 |
| `p_published` | derived | float | Published assignment probability for the arm received, rescaled over the arms in the cohort. **Wrong for at least one arm, see below** | 0 |
| `p_realised` | derived | float | Share of the cohort that received this arm | 0 |
| `n_arm_cohort` | `Ngc` | int | People in the same arm and cohort (recomputed; matches `Ngc`) | 0 |

`T_i` in the raw file is not used. It never equals the number of rows, and the authors overwrite it
(`main_analysis.R:18`).

**Allowed as covariates:** `age`, `gender`, `state`, `new_member`, `n_pre_weeks`, `signup_date`,
`cohort`, and visits from weeks -52 to -1.

### Where the programme starts

Participants "were informed that their four-week programme started the next day" after registering
(paper, Methods). The paper does not say which week the sign-up day itself is counted in.

Weeks -1 and 1 are the only weeks with 8-visit counts, so each covers more than seven days. They do
not share a day: 3 of the 296 people with 8 visits in week -1 had none in week 1, and 16 of the 315
with 8 in week 1 had none in week -1.

We treat week -1 as pre-treatment, as the authors do. They describe 1.27 visits (s.d. 1.48) as the mean
"in the four weeks before joining our megastudy", and our data gives exactly that for weeks -4 to -1.
Week -1 visits are also balanced across arms. The sign-up day could still fall in week -1, so Phase 2
reports results with and without that week.

## How people were assigned

Assignment was random **within cohort**, with unequal odds that changed between cohorts:

> Participants were randomly assigned to study conditions using a weighted, time-varying algorithm.
> The probabilities of assignment to different conditions shifted after a pre-defined number of
> participants enrolled. [...] The probabilities shifted 26 times, creating 27 stratification cohorts.
> (Supplement, section 7)

For example, "Free Audiobook Provided" was published at 30% in cohort 6 but 0.65% in cohort 4.
The published probabilities (Tables S21a-b) are in `configs/assignment_probabilities.csv`.

**Consequence:** arms recruited at different times of year, so a pooled difference in means is
confounded. Every estimate must compare people within cohorts.

### Cohort numbers

The data uses code names and the supplement uses numbers. Dates match them up except where cohorts
share days. The mapping in `configs/config.yaml` is also the best one-to-one match between intended
arm counts and published probabilities, and the placebo means by cohort agree with Table S22.

Arm numbers are not safe to join on: the paper and `main_coef.csv` swap arms 16 and 17, whose
estimates tie at 0.207. This project joins on arm names.

### People who did not get their intended arm

3,830 people (6.2%) received a different code from the one intended, and 3,808 a different arm. The
supplement reports "approximately 6.6%" and blames a bug under heavy web traffic that skipped or
repeated conditions (section 5a). Rates are highest in short cohorts: 40% in cohort 4 and 35% in
cohort 5.

The authors analyse the arm received and use the intended arm as a robustness check. We do the same.

### Allocation check (sample-ratio mismatch)

| Assignment | Compared with | Chi-square (1,413 df) | p |
|---|---|---|---|
| Intended | Published probabilities | 2,123.0 | 1.6e-31 |
| Intended | Published, Choice arm doubled | 1,493.0 | 0.068 |
| Received | Published probabilities | 2,394.9 | 1.0e-53 |
| Received | Published, Choice arm doubled | 1,746.7 | 2.4e-09 |

Allocation fails against the published table, and one arm explains most of it: "Choice of Gain- or
Loss-Framed Micro-Incentives" was assigned about twice its published share in nearly every cohort.
Doubling it (30/15/15 instead of 20/20/20 in cohort 20) removes the evidence of mismatch for intended
assignment. This correction was suggested by the same data it is tested on, and the supplement does
not mention it, so treat it as a likely explanation and not a confirmed one.

After the correction, the arm received still departs from the expected shares (p < 0.01) in cohorts
4, 5, 6, 7 and 21. Each recruited over one or two days, which fits the traffic bug.

**Consequence:** weight by `p_realised`, not `p_published`.

### Arms missing from some cohorts

The two "Exercise Advice Solicited" arms have nobody in cohorts 1-9. A registration bug affected
them, and the authors removed the 908 people involved (supplement, section 10). The comparison group
for these two arms must also be limited to cohorts 10-27.

## Balance

Joint F-tests that all 54 arms have equal means, with cohort fixed effects, unweighted. The weighted
version that matches the paper is in `docs/replication_notes.md`.

| Covariate | F | p |
|---|---|---|
| Age | 1.04 | 0.39 |
| Female | 0.84 | 0.79 |
| New member | 1.19 | 0.17 |
| Pre-period length | 1.23 | 0.13 |
| Visits, week -1 | 0.92 | 0.65 |
| Visits, week -2 | 0.77 | 0.88 |
| Mean visits, weeks -4 to -1 | 0.94 | 0.60 |

## How much information each arm carries

The authors weight cohorts by how long recruitment lasted, not by how many people joined. Cohort 1
has 0.5% of participants but 7.5% of the weight. Some arm-cohort cells contain one person.

These weights cost a lot of precision. Using Kish's approximation, the median treated arm has 836
people but an effective sample of about 266. The authors' top arm, "Bonus for Returning after Missed
Workouts b", has 1,633 people and an effective sample of about 230.

The median standard error in the authors' `main_coef.csv` is 0.083 visits per week. At that precision,
an arm needs a true effect of about 0.23 to be detected with 80% power (5% level, no correction for
multiple tests). This is why the winner's curse matters here.

## Exclusions

`excluded_ppts.csv` and `balance_excluded.csv` list people removed before the main analysis.

| Reason | In the files | In the supplement |
|---|---|---|
| Bugs specific to a condition | 927 | 927 |
| Signed up more than once | 354 | 355 |
| Not assigned a condition | 62 | 48 |
| Asked to withdraw | 123 | 123 |

The supplement says duplicate sign-ups were not balanced across arms. They are few, and
keeping them barely changes the results (`docs/replication_notes.md`). Do not use `pptdata_w_dropped.csv`: it contains 2,397,729
duplicate participant-weeks.

## Costs for Phase 5

- Table S1 gives each arm's payment per visit, in points and dollars.
- Table S6 gives incentive cost for five arms, for example $0.18 for "Bonus for Returning after
  Missed Workouts b" and $5.25 for "Higher Incentives a".
- Many arms pay more for visits at a *planned* time. The data does not record which visits were
  planned, so costs for those arms can only be bounded.

## A leak in the authors' subgroup code

`subgroup_analyses.R:91-93` is meant to split people by visits in the four weeks before the programme.
Line 92 recalculates from the unfiltered table, so the split also uses weeks 1-4, which are outcomes.
Do not reuse that variable or treat those subgroup results as a benchmark.

## Open questions

1. **Which week holds the sign-up day?** Not documented. Handled by a sensitivity check (see "Where the
   programme starts").
2. **Was the Choice arm really assigned at twice its published rate?** Only the authors can confirm.
