"""Try the saved Influencer Intel model.

1. Compare predictions with real views, for 10 random Shorts the model never studied:
     python predict.py
     python predict.py --seed 5          (a different 10)
2. Predict a new Short for a creator in the dataset:
     python predict.py @techsatire "Best phone under 15000" 30        (30 = length in seconds)

New Shorts are predicted as if today is 5 March 2026, so the final test weeks stay untouched.
"""
import argparse
import pickle
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from features import DATA, creator_clues, title_clues

HERE = Path(__file__).resolve().parent
TODAY = pd.Timestamp("2026-03-05 18:00")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def predict(rows, model):
    x = rows[model["post"]["clues"]].copy()
    x["topics"] = pd.Categorical(x.topics, model["topics"])
    p, pad = model["post"], model["pad"]
    mid = p["middle"].predict(x)
    low = np.minimum(p["low"].predict(x) - pad, mid)
    high = np.maximum(p["high"].predict(x) + pad, mid)
    views = lambda r: np.exp(r + rows.usual.values) - 1
    return pd.DataFrame(dict(usual=np.exp(rows.usual.values) - 1, low=views(low), expected=views(mid),
                             high=views(high)), index=rows.index)


def compare(model, seed):
    f = pd.read_pickle(HERE / "features.pkl")
    f = f[(f.split == "tune") & (f.publishedAt >= "2026-02-06") & ~f.unseen_creator
          & (f.topics == "Tech / Gaming")].sample(10, random_state=seed)
    d = pd.read_csv(DATA / "shorts_combined.csv", encoding="utf-8-sig", usecols=["video_id", "username", "title"])
    f = f.reset_index(drop=True).merge(d, on="video_id")
    p = predict(f, model)
    inside = (f.views >= p.low) & (f.views <= p.high)
    closer = (np.log1p(f.views) - np.log1p(p.expected)).abs() < (np.log1p(f.views) - np.log1p(p.usual)).abs()
    for i in f.index:
        print(f"\n{f.username[i]}: {f.title[i][:60]}")
        print(f"   usual {p.usual[i]:>12,.0f} | predicted {p.expected[i]:>12,.0f} | REAL {f.views[i]:>12,}")
        print(f"   range {p.low[i]:,.0f} to {p.high[i]:,.0f}  ->  {'inside' if inside[i] else 'OUTSIDE'}")
    print(f"\nInside the range: {inside.sum()} of 10 | Closer than 'same as usual': {closer.sum()} of 10")


def new_short(model, handle, title, seconds):
    d = pd.read_csv(DATA / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False)
    d["publishedAt"] = pd.to_datetime(d.publishedAt, format="ISO8601")
    q = d[(d.username.str.lower() == "@" + handle.lstrip("@").lower()) & (d.publishedAt < TODAY)]
    if q.empty:
        sys.exit(f"{handle} is not in the dataset. See Data/creators.csv for the names.")
    if q.unseen_creator.iloc[0]:
        sys.exit(f"{handle} is one of the 40 unseen creators. Keep it for the final test.")
    q = q.sort_values(["publishedAt", "video_id"])
    new = q.iloc[[-1]].assign(title=title, tags="", description="", duration=seconds, publishedAt=TODAY, views=0, likes=np.nan, comments=np.nan)
    q = pd.concat([q, new], ignore_index=True)
    q["title"] = q.title.fillna("")
    old = pd.DataFrame(creator_clues(q)).set_index("row") if len(q) > 10 else pd.DataFrame()
    if len(q) - 1 not in old.index:
        sys.exit(f"{handle} has fewer than 10 earlier Shorts to learn from.")
    q["usual"], q["target"] = old.usual, old.target
    q.loc[len(q) - 1, "target"] = np.nan                       # not known yet
    like = pickle.loads((HERE / "similar.pkl").read_bytes()).clues(q).iloc[-1]
    r = pd.DataFrame([{**old.iloc[-1], **like, **title_clues(title), "hour": TODAY.hour, "weekday": TODAY.dayofweek,
                       "month_day": TODAY.day, "topics": q.topics.iloc[0]}])
    p = predict(r, model).iloc[0]
    print(f"\n{q.username.iloc[0]}: {title} ({seconds} seconds)")
    print(f"   Usual views:    {p.usual:,.0f}")
    print(f"   Expected views: {p.expected:,.0f}  ({p.expected / p.usual:.2f} times usual)")
    print(f"   Likely range:   {p.low:,.0f} to {p.high:,.0f}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("handle", nargs="?")
    a.add_argument("title", nargs="?", default="")
    a.add_argument("seconds", nargs="?", type=int, default=30)
    a.add_argument("--seed", type=int, default=1)
    a = a.parse_args()
    saved = pickle.loads((HERE / "model.pkl").read_bytes())
    new_short(saved, a.handle, a.title, a.seconds) if a.handle else compare(saved, a.seed)
