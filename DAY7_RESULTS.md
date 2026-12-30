# Baselines and first model results: Spend It Right

**Project:** PaisaVasool | **Format:** YouTube Shorts, measured in views | **Random seed:** 2027 | **Prepared:** 30 December 2026

All scores are on the **tuning weeks (9 January to 5 March 2026)**. The final test weeks and the 40 unseen creators have not been scored. Data, splits and known gaps are in the data note.

## Influencer Intel: how will a creator's next Short do?

Error is the average distance between the predicted and real log((views + 1) / (usual views + 1)). Lower is better.

| Test | Posts | Usual-result baseline | First model | Current model |
|---|---|---|---|---|
| Later posts, known creators | 13,736 | 0.929 | 0.868 | **0.851** |
| New creators (simulated by leaving creators out) | 13,736 | 0.929 | 0.877 | **0.860** |
| New creators, only 3 earlier posts | 13,736 | 0.929 | 0.970 | 0.930 |
| 80% range: results inside | 6,719 | 77.5% | 79.8% | **79.4%** |
| 80% range: average width | 6,719 | 2.836 | 2.708 | **2.654** |

The first two gains are clear wins (95% interval above zero, resampling creators 1,000 times). With only 3 earlier posts, the model is no better than the baseline.

**Language model baseline:** on 200 tuning posts, Qwen3.5 4B scored 0.925, the usual result 0.881 and our model 0.813. The language model was given the best of three prompts.

## The other parts

| Part | Measure | Baselines | Ours |
|---|---|---|---|
| Trend Scout | Hits in its top 10, average of 5 dates | Random 2.0; last month's fastest 2.8 | **3.4** |
| Campaign Auditor | Altered creators caught out of 10, 20 draws | Biggest-jump rule 2.35 | **8.6** |
| Spending plan | Real views over 5 dates, headset brief, ₹10,00,000 each | Most followed 12.85 crore; planner baseline 15.56 crore | **16.73 crore** |

## How the models work

- **Influencer Intel:** gradient-boosted trees (LightGBM) on a creator's own history, plus how their similar earlier posts did.
- **Trend Scout:** ridge regression on 11 growth signals for 140 fixed topics.
- **Campaign Auditor:** a classifier trained on histories we altered ourselves, judged on creators it never learned from.
- **Planner:** an exact search for the best mix of creators within the limits.

## What we know is weak

- Viral posts (over 2.7 times usual) are 19% of posts but 42% of the error.
- Trend Scout does not change the plan's total yet.
- These weeks were also used to choose settings, so the final test may score lower.
