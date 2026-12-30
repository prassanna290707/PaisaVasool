"""Influencer Intel: baseline scores and the trained model, checked on the tuning weeks.

Run:  python influencer_intel.py      Needs: pip install pandas numpy lightgbm scikit-learn
Makes: tuning_results.json and model.pkl (the saved model)

The final test weeks and the 40 unseen creators are not used here.
New creators are simulated: the model is tested on creators it was not trained on.
"""
import json
import pickle
from pathlib import Path
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from average import Average
from similar import SIMILAR

HERE, SEED = Path(__file__).resolve().parent, 2027
INFO = ["target", "video_id", "channel_id", "publishedAt", "split", "unseen_creator", "old_view_count", "views", "usual"]
# clues known only once a post is out; the planner cannot use them for future posts
POST_ONLY = ["title_len", "title_words", "hashtags", "emojis", "question", "exclaim", "has_number", "mentions", "caps",
             "indic", "gap_days", "posts_7d", "duration", "duration_vs_usual", "same_length", "hour", "weekday",
             "month_day", *SIMILAR]
PARAMS = dict(n_estimators=500, learning_rate=.03, num_leaves=31, min_child_samples=150, subsample=.7, subsample_freq=1,
              colsample_bytree=.5, reg_lambda=5, verbose=-1, random_state=SEED)


def fit(d, clues, alpha=None, copies=1):
    """copies=3 trains three models with different luck and averages them."""
    extra = dict(objective="l1") if alpha is None else dict(objective="quantile", alpha=alpha)
    models = [lgb.LGBMRegressor(**{**PARAMS, "random_state": SEED + i}, **extra).fit(d[clues], d.target) for i in range(copies)]
    return models[0] if copies == 1 else Average(models)


def score(d, pred):
    """Average error against the usual-result baseline (which always predicts 0)."""
    base, model = d.target.abs(), (d.target - pred).abs()
    g = pd.DataFrame({"c": d.channel_id.values, "gain": (base - model).values}).groupby("c").gain.agg(["sum", "size"]).values
    rng = np.random.default_rng(SEED)
    pick = rng.integers(0, len(g), (1000, len(g)))
    boot = g[pick, 0].sum(1) / g[pick, 1].sum(1)
    lo, hi = np.quantile(boot, [.025, .975])
    return dict(posts=len(d), creators=len(g), baseline=round(base.mean(), 4), model=round(model.mean(), 4),
                better_by_percent=round(100 * (1 - model.mean() / base.mean()), 2),
                gain_low=round(lo, 4), gain_high=round(hi, 4), clear_win=bool(lo > 0))


def main():
    f = pd.read_pickle(HERE / "features.pkl")
    f["topics"] = f.topics.astype("category")
    f = f[(f.split != "final_test") & ~f.unseen_creator]
    train, tune = f[(f.split == "train") & ~f.old_view_count], f[f.split == "tune"]
    clues = [c for c in f.columns if c not in INFO]
    before = [c for c in clues if c not in POST_ONLY]
    result = {}

    for name, use, copies in (("all clues", clues, 3), ("planner version", before, 1)):
        result[f"later posts, {name}"] = score(tune, fit(train, use, copies=copies).predict(tune[use]))
        pred = pd.Series(0.0, index=tune.index)
        for a, b in GroupKFold(5).split(f, groups=f.channel_id):
            inside, outside = set(f.channel_id.iloc[a]), set(f.channel_id.iloc[b])
            t, u = train[train.channel_id.isin(inside)], tune[tune.channel_id.isin(outside)]
            pred[u.index] = fit(t, use, copies=copies).predict(u[use])
        result[f"new creators, {name}"] = score(tune, pred)

    # 80% range: learn low and high, adjust on the first 4 tuning weeks, check on the last 4
    half = tune.publishedAt < "2026-02-06"
    cal, check = tune[half], tune[~half]
    low, high = fit(train, clues, .1), fit(train, clues, .9)
    miss = np.maximum(low.predict(cal[clues]) - cal.target, cal.target - high.predict(cal[clues]))
    pad = np.quantile(miss, .8)
    lo, hi = low.predict(check[clues]) - pad, high.predict(check[clues]) + pad
    blo, bhi = np.quantile(train.target, [.1, .9])
    result["80% range"] = dict(posts=len(check), inside_percent=round(100 * check.target.between(lo, hi).mean(), 1),
        width=round((hi - lo).mean(), 3), adjustment=round(pad, 3),
        baseline_inside_percent=round(100 * check.target.between(blo, bhi).mean(), 1), baseline_width=round(bhi - blo, 3))

    m = fit(train, clues, copies=3)
    # saved model: "post" knows the title and length, "plan" does not (for the planner)
    saved = {"pad": pad, "topics": list(f.topics.cat.categories)}
    for name, use in (("post", clues), ("plan", before)):
        saved[name] = dict(clues=use, middle=m if name == "post" else fit(train, use),
                           low=low if name == "post" else fit(train, use, .1),
                           high=high if name == "post" else fit(train, use, .9))
    p = saved["plan"]
    saved["pad_plan"] = np.quantile(np.maximum(p["low"].predict(cal[before]) - cal.target,
                                               cal.target - p["high"].predict(cal[before])), .8)
    (HERE / "model.pkl").write_bytes(pickle.dumps(saved))
    top = pd.Series(m.models[0].booster_.feature_importance("gain"), clues).sort_values(ascending=False)
    result["most useful clues"] = {k: round(100 * x / top.sum(), 1) for k, x in top.head(8).items()}
    (HERE / "tuning_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    for k, x in result.items():
        print(k, x)


if __name__ == "__main__":
    main()
