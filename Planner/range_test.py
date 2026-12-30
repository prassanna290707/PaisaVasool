"""Is the plan's 80% range really right about 8 times in 10?

Run:  python range_test.py        Makes: range_results.json (takes several minutes)

Eight dates, 28 days or more apart so no post counts twice, and three briefs: up to 24 plans. For 2025 dates, Influencer
Intel is trained again on earlier posts only. The raw simulation was too wide, so its width is corrected with the other
dates' results and checked on the date left out. Also shown: the shortcut of adding up each creator's low and high.
"""
import json
import sys
import numpy as np
import pandas as pd
from agents import BRIEFS, HERE, ROOT, Agents
from planner import WIDTH, Planner
from influencer_intel import INFO, POST_ONLY, fit

DATES = ["2025-07-18", "2025-08-15", "2025-09-12", "2025-10-10", "2025-11-07", "2025-12-05", "2026-01-09", "2026-02-06"]


def model_before(f, date, clues):
    """The planner's version of Influencer Intel, as it could have been trained on this date."""
    past = f[f.publishedAt < pd.Timestamp(date) - pd.Timedelta(days=7)]
    split = pd.Timestamp(date) - pd.Timedelta(days=35)
    train, cal = past[past.publishedAt < split], past[past.publishedAt >= split]
    low, high = fit(train, clues, .1), fit(train, clues, .9)
    pad = np.quantile(np.maximum(low.predict(cal[clues]) - cal.target, cal.target - high.predict(cal[clues])), .8)
    return dict(plan=dict(clues=clues, middle=fit(train, clues), low=low, high=high), pad_plan=pad, topics=list(f.topics.cat.categories))


def main():
    ag = Agents()
    pl, final = Planner(ag), ag.intel
    f = pd.read_pickle(ROOT / "Influencer_Intel" / "features.pkl")
    f = f[(f.split != "final_test") & ~f.unseen_creator & ~f.old_view_count].copy()
    f["topics"] = f.topics.astype("category")
    clues = [c for c in f.columns if c not in INFO and c not in POST_ONLY]
    rows = []
    for date in DATES:
        ag.intel = final if date >= "2026-01-09" else model_before(f, date, clues)
        for name, brief in BRIEFS.items():
            r = ag.report(date, ag.who_fits(brief, date))
            p = pl.plan(r, explain=False, width=1) if len(r) >= 4 else None
            if p is None:
                continue
            real = sum(sum(ag.next_views(c, date)[:k]) for c, k in p["picks"].posts.items())
            q = p["picks"]
            rows.append(dict(date=date, brief=name, real=int(real), expected=int(p["expected"]), raw_low=int(p["low"]), raw_high=int(p["high"]), middle=int(np.median(p["total"])),
                             added_low=int((q.low_views * q.posts).sum()), added_high=int((q.high_views * q.posts).sum())))
            print(date, name, f"{len(r)} creators, earned {real / 1e6:.1f} million", flush=True)
    d = pd.DataFrame(rows)
    ends = lambda x, w: (x.middle * (x.raw_low / x.middle) ** w, x.middle * (x.raw_high / x.middle) ** w)

    def inside(x, w):
        lo, hi = ends(x, w)
        return (x.real >= lo) & (x.real <= hi)

    def best(x):
        """The width whose 80% range holds closest to 80% of these plans; the widest one if several tie."""
        grid = np.arange(1, .39, -.05)
        return grid[int(np.argmin([abs(inside(x, w).mean() - .8) for w in grid]))]

    left_out = [inside(d[d.date == t], best(d[d.date != t])) for t in d.date.unique()]
    ratio = lambda a, b: round(float(np.exp(np.log(b / a.clip(lower=1)).median())), 1)
    lo, hi = ends(d, WIDTH)
    added = (d.real >= d.added_low) & (d.real <= d.added_high)
    d["low"], d["high"], d["inside"] = lo.astype(int), hi.astype(int), inside(d, WIDTH)
    res = {"plans": len(d), "raw simulation, inside": int(inside(d, 1).sum()), "width used in the planner": WIDTH,
           "planner's 80% range, inside": int(d.inside.sum()), "below": int((d.real < lo).sum()), "above": int((d.real > hi).sum()),
           "best width on all plans": round(float(best(d)), 2),
           "width chosen without the tested date, inside": int(sum(x.sum() for x in left_out)),
           "adding up creator ranges, inside": int(added.sum()),
           "expected views of all plans divided by the real views": round(float(d.expected.sum() / d.real.sum()), 2),
           "typical high divided by low": {"planner": ratio(lo, hi), "raw simulation": ratio(d.raw_low, d.raw_high), "added up": ratio(d.added_low, d.added_high)},
           "by plan": json.loads(d.to_json(orient="records"))}
    (HERE / "range_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print({k: v for k, v in res.items() if k != "by plan"})


if __name__ == "__main__":
    main()
