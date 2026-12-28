"""How many fewer views does a labelled ad get than the planner expects for a normal Short?

Run:  python sponsored.py        Makes: sponsored_effect.json (used by the app)

Ads are Shorts whose title or description says so (#ad, "sponsored by", "paid partnership" and similar). Most creators have
too few ads for a number of their own, so one number is estimated for everyone. Each creator's ads and normal Shorts are
both compared with the planner's forecast, made by a model that never saw that creator. The number is shown as a warning and
never changes which creators are picked. The final test weeks and the unseen creators are not used.
"""
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from agents import HERE, ROOT
from influencer_intel import INFO, POST_ONLY, fit

WORDS = r"#ad\b|#sponsored|#paidpartnership|#collab\b|#partner\b|paid partnership|sponsored by|in collaboration with"


def drop(f):
    """Ads against normal Shorts for each creator. Creators with more ads count more, but no one dominates."""
    a = f[f.ad].groupby("channel_id").miss.agg(["mean", "size"])
    d = (a["mean"] - f[~f.ad].groupby("channel_id").miss.mean().reindex(a.index)).dropna()
    n = a["size"][d.index]
    w, d = (n / (n + 5)).values, d.values
    rng = np.random.default_rng(2027)
    i = rng.integers(0, len(d), (5000, len(d)))
    lo, hi = np.quantile((d[i] * w[i]).sum(1) / w[i].sum(1), [.025, .975])
    r = lambda x: round(float(np.exp(x)), 2)
    return dict(times_normal=r((d * w).sum() / w.sum()), low=r(lo), high=r(hi), creators=len(d), ads=int(n.sum()))


def main():
    d = pd.read_csv(ROOT / "Data" / "shorts_combined.csv", encoding="utf-8-sig", usecols=["video_id", "title", "description"], low_memory=False)
    text = (d.title.fillna("") + " " + d.description.fillna("")).str.lower()
    f = pd.read_pickle(ROOT / "Influencer_Intel" / "features.pkl")
    f = f[~f.unseen_creator & (f.split != "final_test") & ~f.old_view_count].copy()
    f["topics"] = f.topics.astype("category")
    clues = [c for c in f.columns if c not in INFO and c not in POST_ONLY]
    f["ad"] = f.video_id.map(dict(zip(d.video_id, text.str.contains(WORDS)))).astype(bool)
    train, tune = f[f.split == "train"], f[f.split == "tune"]
    pred = pd.Series(0.0, f.index)
    for a, b in GroupKFold(5).split(train, groups=train.channel_id):
        pred[train.index[b]] = fit(train.iloc[a], clues).predict(train.iloc[b][clues])
    pred[tune.index] = fit(train, clues).predict(tune[clues])
    f["miss"] = f.target - pred
    res = drop(f)
    learned = drop(f[f.split == "train"])["times_normal"]        # check: learn from earlier ads, test on later ones
    later = f[(f.split == "tune") & f.ad].miss
    res["check on later ads"] = dict(ads=len(later), learned_times_normal=learned, error_without_the_drop=round(float(later.abs().mean()), 4),
                                     error_with_the_drop=round(float((later - np.log(learned)).abs().mean()), 4))
    (HERE / "sponsored_effect.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
