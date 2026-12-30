# Results on the tuning weeks

Made by `run_all.py`. These are not the final scores. The final test has been run since: see `README.md` and `Final_Test`.

## Influencer Intel

Error against the usual-result baseline. Lower is better.

| Test | Posts | Baseline | Ours | Clear win |
| --- | --- | --- | --- | --- |
| Later posts | 13,736 | 0.9289 | 0.8511 | yes |
| New creators (simulated) | 13,736 | 0.9289 | 0.8596 | yes |
| Later posts, title not known (used by the planner) | 13,736 | 0.9289 | 0.8848 | yes |
| New creators, only 3 earlier posts | 13,736 | 0.9289 | 0.9299 | no |

80% range: 79.4% of results inside, average width 2.654. Baseline range: 77.5% inside, width 2.836.

## Where Influencer Intel fails

Later posts on the tuning weeks. Lower error is better.

| How the post really did | Posts | Usual result | Ours | Share of all error | Inside the 80% range |
| --- | --- | --- | --- | --- | --- |
| flop (under 0.37 times usual) | 2,045 | 1.673 | 1.275 | 22.3% | 48.9% |
| below usual | 3,074 | 0.593 | 0.583 | 15.3% | 87.4% |
| about usual | 3,485 | 0.142 | 0.283 | 8.4% | 99.6% |
| above usual | 2,523 | 0.598 | 0.549 | 11.9% | 96.5% |
| viral (over 2.7 times usual) | 2,609 | 2.113 | 1.886 | 42.1% | 51.9% |

| Posts in the last 28 days | Posts | Usual result | Ours | Share of all error | Inside the 80% range |
| --- | --- | --- | --- | --- | --- |
| 0 to 4 | 472 | 1.047 | 0.999 | 4.0% | 72.7% |
| 5 to 12 | 1,573 | 0.857 | 0.81 | 10.9% | 79.7% |
| 13 to 30 | 4,148 | 0.895 | 0.835 | 29.6% | 80.7% |
| over 30 | 7,543 | 0.955 | 0.859 | 55.5% | 79.6% |

| How jumpy the last 30 results were | Posts | Usual result | Ours | Share of all error | Inside the 80% range |
| --- | --- | --- | --- | --- | --- |
| steadiest quarter | 3,438 | 0.596 | 0.563 | 16.6% | 83.3% |
| second | 3,430 | 0.874 | 0.81 | 23.8% | 79.9% |
| third | 3,435 | 1.029 | 0.945 | 27.8% | 77.5% |
| jumpiest quarter | 3,433 | 1.217 | 1.087 | 31.9% | 78.2% |

| Creator size (price of a post) | Posts | Usual result | Ours | Share of all error | Inside the 80% range |
| --- | --- | --- | --- | --- | --- |
| Rs 5,000 | 431 | 0.995 | 0.901 | 3.3% | 76.3% |
| Rs 12,000 | 758 | 1.003 | 0.937 | 6.1% | 77.8% |
| Rs 40,000 | 3,976 | 1.014 | 0.946 | 32.2% | 79.8% |
| Rs 120,000 | 2,447 | 0.953 | 0.871 | 18.2% | 79.9% |
| Rs 300,000 | 6,124 | 0.85 | 0.768 | 40.2% | 80.0% |

- Viral posts are 19.0% of posts and 42.1% of the error. For 48.1% of them the real result was above our range.
- When it says a post will do over 1.5 times the usual, it is right 60.2% of the time, against 33.2% for posts in general. It finds 26.5% of such posts.
- It beats the usual result for 188 of 252 creators with 10 or more posts.
- For posts that did about as usual it is worse than the baseline, which is close to right for them by definition.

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

Added over the 24 plans, the expected views were 1.17 times the real ones.

## Safe, Balanced and Bold

Safe is the plan with the best bad case, Bold the one with the best great case. Checked on the same 24 past plans. If no clearly better plan is found, the choice stays the same as Balanced.

| Choice | Different from Balanced | Promised bad case | Promised great case | Different plans that earned more real views |
| --- | --- | --- | --- | --- |
| Safe | 2 of 24 | 1.06 times Balanced | 0.91 times Balanced | 1 of 2 |
| Bold | 7 of 24 | 0.97 times Balanced | 1.02 times Balanced | 4 of 7 |

So few plans differ that this shows how the choice behaves, not that one choice earns more.

## Labelled ads

Labelled ads got 0.65 times the views the planner expects for a normal Short (95% interval 0.53 to 0.82; 278 ads, 75 creators). On 67 later ads, using a drop learned earlier cut the error from 1.0007 to 0.9652. The app shows this as a warning; it does not change the plan or its score.

## Speed and cost of one plan

| Measure | Value |
| --- | --- |
| Seconds for the agents to study every creator, once for a plan date | 58.5 |
| Seconds for the first plan of a brief | 0.4 |
| Seconds for a changed plan | 0.5 |
| Language model cost per plan (rs) | 0 |
