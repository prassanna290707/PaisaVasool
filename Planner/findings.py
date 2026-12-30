"""Saves what the three agents found on the plan date, so the app can make a plan in about a second.

Run:  python findings.py        makes findings.pkl (the app also makes it by itself when it is missing or old)

The agents study every creator once. A brief then only decides which creators fit. The numbers are the same as asking
the agents each time; `python findings.py --check` proves it on the three sample briefs.
No titles or descriptions are saved. The words needed to match a brief are kept as numbers that cannot be read.
"""
import argparse
import hashlib
import pickle
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "Campaign_Auditor"))
from brand_fit import BRIEFS, DAYS, MAX_AVOID, MIN_FIT, ROOT, topics_of  # noqa: E402
from topics import TOPICS  # noqa: E402

DATE = "2026-03-06"          # the last day before the final test weeks
FILE = ROOT / "Planner" / "findings.pkl"
MADE_FROM = [ROOT / "Influencer_Intel" / "model.pkl", ROOT / "Campaign_Auditor" / "model.pkl", ROOT / "Campaign_Auditor" / "fold_models.pkl",
             ROOT / "Campaign_Auditor" / "reader.pkl", ROOT / "Data" / "shorts_combined.csv", ROOT / "Data" / "creators.csv", ROOT / "Trend_Scout" / "topics.py"]
code = lambda word: int.from_bytes(hashlib.blake2b(word.encode(), digest_size=8).digest(), "big", signed=True)


def make(date=DATE):
    from agents import Agents
    from planner import publish_table
    from reasons import model_reasons
    start = time.time()
    ag, day = Agents(), pd.Timestamp(date)
    everyone = pd.Series(np.nan, sorted(ag.by_creator))
    r = ag.report(date, everyone)
    p = ag.posts[(ag.posts.publishedAt < day) & (ag.posts.publishedAt >= day - pd.Timedelta(days=DAYS))]
    number, words, about = {t: i for i, t in enumerate(TOPICS)}, [], []
    for i, (t, d) in enumerate(zip(p.title, p.description)):
        about += [(i, number[x]) for x in topics_of(t, d)]
        words += [(i, code(w)) for w in set(re.findall(r"\w+", t.lower())) | set(re.findall(r"#(\w+)", d.lower()))]
    names = ag.creators[["username"]]
    found = dict(date=date, report=r, push=model_reasons(r, ag.intel), publish=publish_table(ag.posts), simple_range=ag.simple_range, creators=names,
                 studied=sorted(ag.by_creator), topics=list(TOPICS), post_creator=p.channel_id.astype("category").reset_index(drop=True),
                 category=p.groupby("channel_id").topics.first(), about=np.array(about), words=np.array(words), seconds=round(time.time() - start, 1))
    FILE.write_bytes(pickle.dumps(found))
    return found


class Saved:
    """Answers like Agents does, for the one date that was saved."""
    def __init__(self, found):
        self.f, self.creators, self.by_creator = found, found["creators"], set(found["studied"])
        self.intel, self.publish, self.simple_range = found["push"], found["publish"], found["simple_range"]

    def who_fits(self, brief, date=DATE, wider=False):
        f = self.f
        assert date == f["date"] and set(brief["topics"]) <= set(f["topics"])
        n = len(f["post_creator"])
        has = lambda pairs, wanted: np.isin(np.arange(n), pairs[np.isin(pairs[:, 1], wanted), 0])
        said = lambda text: has(f["words"], [code(w) for w in text.split()])
        about = has(f["about"], [i for i, t in enumerate(f["topics"]) if t in brief["topics"]])
        g = pd.DataFrame(dict(c=f["post_creator"], fit=about | said(brief["extra"]), avoid=said(brief["avoid"]))).groupby("c", observed=True).mean()
        ok = f["category"].reindex(g.index).isin(brief["categories"]) & (g.avoid <= MAX_AVOID)
        return g.fit[ok if wider else ok & (g.fit >= MIN_FIT)]

    def report(self, date, fits):
        r = self.f["report"]
        r = r[r.index.isin(fits.index)].copy()
        r["fit"] = fits.reindex(r.index).astype(float)
        return r


def load():
    """The saved findings. Makes them again if the data or a model is newer."""
    can_make = all(p.exists() for p in MADE_FROM)          # the online copy has only the findings, not the data or the models
    if not FILE.exists() and not can_make:
        raise SystemExit("The dataset and the models are not here. Follow 'Setup' in README.md: get the data, then run python run_all.py.")
    old = can_make and (not FILE.exists() or any(p.stat().st_mtime > FILE.stat().st_mtime for p in MADE_FROM))
    if old:
        print("Asking the three agents about every creator. This is done once and takes about a minute.", flush=True)
    return Saved(make() if old else pickle.loads(FILE.read_bytes()))


def check():
    """The saved findings must give exactly what the agents give."""
    from agents import Agents
    live, saved = Agents(), load()
    for name, brief in BRIEFS.items():
        for wider in (False, True):
            a, b = live.who_fits(brief, DATE, wider), saved.who_fits(brief, DATE, wider)
            assert list(a.index) == list(b.index) and np.allclose(a, b), name
        a, b = (x.report(DATE, x.who_fits(brief, DATE)) for x in (live, saved))
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9, check_categorical=False)
        print(f"{name}: the same {len(b)} creators and the same numbers")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--check", action="store_true")
    if a.parse_args().check:
        check()
    else:
        found = make()
        print(f"Saved {len(found['report'])} creators in {FILE.name} ({FILE.stat().st_size / 1e6:.1f} MB, {found['seconds']:.0f} seconds)")
