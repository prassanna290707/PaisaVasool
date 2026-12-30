"""Test the planner on the 5 tuning dates, following the rules in the appendix.

Run:  python backtest.py [brief]        saves plan_results_<brief>.json

A plan uses only earlier information. It earns the real views of the bought posts published in the next 28 days.
"""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from agents import Agents
from planner import BRIEFS, Planner, most_followed

DATES = ["2026-01-09", "2026-01-16", "2026-01-23", "2026-01-30", "2026-02-06"]
MIXES, SEED = 40, 2027          # how many times 20% of the creators are altered at random


def main(brief, dates=DATES, before="2026-03-06", save=None):
    """before: posts from this day on are not loaded. The final test passes its own dates."""
    pl = Planner(Agents(before))
    ag = pl.agents
    fits = ag.who_fits(BRIEFS[brief], dates[0])          # one list, the same for every plan and baseline
    versions = {"our plan": (), "without Influencer Intel": ("intel",), "without Trend Scout": ("trend",),
                "without Campaign Auditor": ("auditor",), "planner baseline": ("intel", "trend", "auditor")}
    rows, inside, altered = [], [], []
    for date in dates:
        r = ag.report(date, fits)
        real = {c: ag.next_views(c, date) for c in r.index}
        earn = lambda q, bad=(): sum(sum(real[c][:k]) for c, k in q.items() if k and c not in bad)
        row = dict(date=date, creators=len(r), **{"most followed": earn(most_followed(r))})
        for name, off in versions.items():
            p = pl.plan(r, without=off, explain=False)
            row[name] = earn(p["table"].posts)
            if name == "our plan":
                inside.append(bool(p["low"] <= row[name] <= p["high"]))
        rows.append(row)
        # the Auditor test: 20% of the eligible creators are altered, and money given to them earns zero
        rng = np.random.default_rng(SEED + len(rows))
        copies = [ag.report(date, fits, {c: 1000 * n + i for i, c in enumerate(fits.index)}) for n in (1, 2)]
        for m in range(MIXES):
            fake = copies[m % 2]
            bad = [c for c in rng.choice(r.index, round(.2 * len(r)), replace=False) if c in fake.index]
            mix = pd.concat([r.drop(bad), fake.loc[bad]]).sort_index()
            for name in ("our plan", "without Campaign Auditor"):
                q = pl.plan(mix, without=versions[name], explain=False)["table"]
                altered.append((date, name, earn(q.posts, bad), q.spend[bad].sum()))
            q = most_followed(mix)
            altered.append((date, "most followed", earn(q, bad), (q * mix.price)[bad].sum()))
        print(date, "done")
    t = pd.DataFrame(rows).set_index("date")
    a = pd.DataFrame(altered, columns=["date", "plan", "views", "wasted"])
    total = t.drop(columns="creators").sum()
    a_views = a.groupby("plan").views.sum() / MIXES
    res = {"brief": brief, "views by date": t.astype(int).to_dict("index"), "total views": total.astype(int).to_dict(),
           "our plan against": {k: f"{100 * (total['our plan'] / v - 1):+.1f}%" for k, v in total.items() if k != "our plan"},
           "dates inside the 80% range": f"{sum(inside)} of {len(inside)}",
           "20% of creators altered": {"total views": a_views.astype(int).to_dict(),
                                       "budget wasted on altered creators": {k: f"{x / 1e4:.1f}%" for k, x in a.groupby("plan").wasted.mean().items()}}}
    (save or Path(__file__).resolve().parent / f"plan_results_{brief}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print((t / 1e6).round(1).assign(creators=t.creators).to_string())
    for k in list(res)[2:]:
        print(k, res[k])
    return res


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "headset")
