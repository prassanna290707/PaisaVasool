"""Where is Influencer Intel right, and where does it fail? Uses the saved model on the tuning weeks.

Run:  python error_analysis.py      (under a minute, after influencer_intel.py)
Makes: error_results.json

Error is the average distance between the predicted and real log result, as in the test rules. The usual-result baseline
always predicts "same as usual". The final test weeks and the 40 unseen creators are not used.
"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def main():
    f, m = pd.read_pickle(HERE / "features.pkl"), pickle.loads((HERE / "model.pkl").read_bytes())
    d = f[(f.split == "tune") & ~f.unseen_creator].copy()
    p, x = m["post"], d[m["post"]["clues"]].copy()
    x["topics"] = pd.Categorical(x.topics, m["topics"])
    d["said"] = p["middle"].predict(x)
    d["low"], d["high"] = np.minimum(p["low"].predict(x) - m["pad"], d.said), np.maximum(p["high"].predict(x) + m["pad"], d.said)
    d["base"], d["ours"], d["inside"] = d.target.abs(), (d.target - d.said).abs(), d.target.between(d.low, d.high)
    price = pd.read_csv(HERE.parent / "Data" / "creators.csv", encoding="utf-8-sig").set_index("channel_id").price_per_post
    times = np.exp(d.target)
    cuts = {
        "How the post really did": pd.cut(times, [0, .37, .75, 1.33, 2.7, np.inf], labels=["flop (under 0.37 times usual)", "below usual", "about usual", "above usual", "viral (over 2.7 times usual)"]),
        "Creator size (price of a post)": d.channel_id.map(price).map(lambda v: f"Rs {int(v):,}").astype(pd.CategoricalDtype([f"Rs {v:,}" for v in (5000, 12000, 40000, 120000, 300000)], ordered=True)),
        "Channel category": d.topics.astype(str),
        "Posts in the last 28 days": pd.cut(d.posts_28d, [-1, 4, 12, 30, np.inf], labels=["0 to 4", "5 to 12", "13 to 30", "over 30"]),
        "How jumpy the last 30 results were": pd.qcut(d.std30, 4, labels=["steadiest quarter", "second", "third", "jumpiest quarter"]),
        "Closest earlier title": pd.cut(d.title_closest, [-.01, .15, .35, .7, 1.01], labels=["nothing alike", "a little alike", "alike", "nearly the same"])}
    out, whole = {}, d.ours.sum()
    row = lambda g: {"posts": len(g), "creators": int(g.channel_id.nunique()), "usual result": round(g.base.mean(), 3), "ours": round(g.ours.mean(), 3),
                     "better by percent": round(100 * (1 - g.ours.mean() / g.base.mean()), 1), "share of posts": round(100 * len(g) / len(d), 1),
                     "share of all error": round(100 * g.ours.sum() / whole, 1), "inside the 80% range": round(100 * g.inside.mean(), 1)}
    for name, k in cuts.items():
        out[name] = {str(a): row(g) for a, g in d.groupby(k, observed=True)}
        print("\n" + name + "\n" + pd.DataFrame(out[name]).T.to_string())
    by = d.groupby("channel_id").agg(n=("ours", "size"), base=("base", "mean"), ours=("ours", "mean"))
    by = by[by.n >= 10]
    said_up, went_up = d.said > np.log(1.5), d.target > np.log(1.5)
    out["short answers"] = {
        "creators with 10 or more posts": len(by), "of these, better than the usual result": int((by.ours < by.base).sum()),
        "posts it called a hit (over 1.5 times usual)": int(said_up.sum()), "of these, really were": round(100 * went_up[said_up].mean(), 1),
        "hits among all posts": round(100 * went_up.mean(), 1), "hits it called": round(100 * said_up[went_up].mean(), 1),
        "viral posts whose real result was above the range": round(100 * (d.target > d.high)[times > 2.7].mean(), 1)}
    print("\n" + json.dumps(out["short answers"], indent=1))
    (HERE / "error_results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
