"""How well does Influencer Intel do when it may see only a creator's latest three earlier posts?

Run:  python three_posts.py        Makes: three_post_results.json and three_post_model.pkl

Creators are always ones the model was not trained on. The score still uses the creator's usual result (10 posts), as
the rules ask; the model itself never sees more than three. The final test and the 40 unseen creators are not used.
"""
import json
import pickle
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from features import DATA, creator_clues, title_clues
from influencer_intel import INFO, fit, score

HERE = Path(__file__).resolve().parent


def three_post_clues(d, full):
    """Clues from three posts, for the same rows as features.pkl. `gap` turns a prediction into the scored target."""
    d = d.copy()
    rows = [r for _, q in d.groupby("channel_id", sort=False) for r in creator_clues(q, keep=3)]
    f = pd.DataFrame(rows).set_index("row").join(pd.DataFrame([title_clues(t) for t in d.title], index=d.index))
    d["usual"], d["target"] = f.usual, f.target
    f = f.join(pickle.loads((HERE / "similar.pkl").read_bytes()).clues(d, keep=3))
    f["hour"], f["weekday"], f["month_day"] = d.publishedAt.dt.hour, d.publishedAt.dt.dayofweek, d.publishedAt.dt.day
    f = f.join(d[["video_id", "channel_id", "topics", "publishedAt", "split", "unseen_creator", "old_view_count", "views"]])
    real = full.set_index("video_id")
    f["gap"] = f.usual - f.video_id.map(real.usual)
    f["scored_target"] = f.video_id.map(real.target)
    return f


def load_posts():
    d = pd.read_csv(DATA / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False)
    d["publishedAt"], d["title"] = pd.to_datetime(d.publishedAt, format="ISO8601"), d.title.fillna("")
    return d.sort_values(["channel_id", "publishedAt", "video_id"]).reset_index(drop=True)


def main():
    full = pd.read_pickle(HERE / "features.pkl")
    d = load_posts()
    f = three_post_clues(d[(d.split != "final_test") & ~d.unseen_creator], full)
    f["topics"] = f.topics.astype("category")
    clues = [c for c in f.columns if c not in INFO + ["gap", "scored_target"]]
    train, tune = f[(f.split == "train") & ~f.old_view_count], f[f.split == "tune"]
    pred = pd.Series(0.0, tune.index)
    for a, b in GroupKFold(5).split(f, groups=f.channel_id):
        inside, outside = set(f.channel_id.iloc[a]), set(f.channel_id.iloc[b])
        u = tune[tune.channel_id.isin(outside)]
        pred[u.index] = fit(train[train.channel_id.isin(inside)], clues).predict(u[clues]) + u.gap
    t = tune.assign(target=tune.scored_target)
    res = {"new creators, only 3 earlier posts": score(t, pred),
           "for comparison: guess the middle of those 3 posts": score(t, tune.gap)}
    (HERE / "three_post_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    (HERE / "three_post_model.pkl").write_bytes(pickle.dumps(dict(model=fit(train, clues), clues=clues, topics=list(f.topics.cat.categories))))
    for k, x in res.items():
        print(k, {a: float(b) if isinstance(b, float) else b for a, b in x.items()})


if __name__ == "__main__":
    main()
