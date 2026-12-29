# Results on the tuning weeks

Made by `run_all.py`. The final test has not been run, so these are not the final scores.

## Influencer Intel

Error against the usual-result baseline. Lower is better.

| Test | Posts | Baseline | Ours | Clear win |
| --- | --- | --- | --- | --- |
| Later posts | 13,736 | 0.9289 | 0.8681 | yes |
| New creators (simulated) | 13,736 | 0.9289 | 0.8771 | yes |
| Later posts, title not known (used by the planner) | 13,736 | 0.9289 | 0.8848 | yes |
| New creators, only 3 earlier posts | 13,736 | 0.9289 | 0.9699 | no |

80% range: 79.8% of results inside, average width 2.708. Baseline range: 77.5% inside, width 2.836.

## Trend Scout

Topics: 140. Hits among the top 10 picks, average of five dates.

| Ours | Last month's fastest | Random |
| --- | --- | --- |
| 3.4 | 2.8 | 2.0 |

## Campaign Auditor

Altered creators caught out of 10, average of 20 draws.

|  | Total | Spikes (of 3) | Gaps (of 3) | Swaps (of 4) |
| --- | --- | --- | --- | --- |
| Ours | 8.6 | 2.55 | 2.6 | 3.45 |
| Biggest-jump rule | 2.35 | 0.65 | 0.55 | 1.15 |

## Spending plan

Gaming headset brief, Rs 10,00,000. Real views of the bought posts.

| Date | most followed | our plan | without Influencer Intel | without Trend Scout | without Campaign Auditor | planner baseline |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-01-09 | 3.74 crore | 4.20 crore | 3.70 crore | 4.20 crore | 4.20 crore | 3.70 crore |
| 2026-01-16 | 2.89 crore | 4.44 crore | 4.46 crore | 4.44 crore | 4.44 crore | 4.46 crore |
| 2026-01-23 | 3.76 crore | 3.95 crore | 3.84 crore | 3.95 crore | 3.95 crore | 3.84 crore |
| 2026-01-30 | 0.63 crore | 1.59 crore | 1.07 crore | 1.59 crore | 1.59 crore | 1.07 crore |
| 2026-02-06 | 1.82 crore | 2.55 crore | 2.48 crore | 2.56 crore | 2.55 crore | 2.48 crore |
| **Total** | **12.85 crore** | **16.73 crore** | **15.56 crore** | **16.73 crore** | **16.73 crore** | **15.56 crore** |

Dates where the real total fell inside the plan's 80% range: 5 of 5.

**When 20% of eligible creators are altered** (money given to them earns zero):

| Plan | Total views | Budget wasted |
| --- | --- | --- |
| most followed | 10.65 crore | 19.4% |
| our plan | 15.13 crore | 1.5% |
| without Campaign Auditor | 13.68 crore | 20.9% |

## Range of the whole plan

24 past plans: 8 dates at least 28 days apart, 3 briefs. An 80% range should be right about 19 times.

| Range | Real total inside | Typical high divided by low |
| --- | --- | --- |
| Ours | 20 | 4.5 |
| Ours, width chosen without the tested date | 19 |  |
| Before the width was corrected | 23 | 6.5 |
| Adding up each creator's low and high | 24 | 16.9 |

The width was chosen after seeing these plans, so the second row is the fairer number.

## Safe, Balanced and Bold

Safe is the plan with the best bad case, Bold the one with the best great case. Checked on the same 24 past plans. If no clearly better plan is found, the choice stays the same as Balanced.

| Choice | Different from Balanced | Promised bad case | Promised great case | Different plans that earned more real views |
| --- | --- | --- | --- | --- |
| Safe | 2 of 24 | 1.06 times Balanced | 0.91 times Balanced | 1 of 2 |
| Bold | 7 of 24 | 0.97 times Balanced | 1.02 times Balanced | 4 of 7 |

So few plans differ that this shows how the choice behaves, not that one choice earns more.

## Labelled ads

Labelled ads got 0.65 times the views the planner expects for a normal Short (95% interval 0.53 to 0.82; 278 ads, 75 creators). On 67 later ads, using a drop learned earlier cut the error from 1.0007 to 0.9679. The app shows this as a warning; it does not change the plan or its score.

## Speed and cost of one plan

| Measure | Value |
| --- | --- |
| Start-up seconds | 17.2 |
| First plan seconds | 14.9 |
| Changed plan seconds | 0.7 |
| Language model cost per plan (rs) | 0 |
