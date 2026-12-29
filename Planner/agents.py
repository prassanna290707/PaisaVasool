"""Asks the three agents about every creator who fits a brief, using only what was known on the plan date."""
import pickle
import sys
import warnings
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / x) for x in ("Influencer_Intel", "Trend_Scout", "Campaign_Auditor")]
from features import creator_clues  # noqa: E402
from audit_features import NAMES, check  # noqa: E402
from brand_fit import BRIEFS, MAX_AVOID, brand_fit  # noqa: E402
from topics import topics_of  # noqa: E402
from trend_scout import TrendScout  # noqa: E402

WINDOW = pd.Timedelta(days=28)
KINDS = ["spike"] * 3 + ["gap"] * 3 + ["swap"] * 4
PROBLEM = {"spike": "views jump for two weeks but likes do not", "gap": "a long stretch of posts is missing",
           "swap": "the latest posts do not look like this creator"}


def load_posts(before="2026-03-06"):
    d = pd.read_csv(ROOT / "Data" / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False)
    d["publishedAt"] = pd.to_datetime(d.publishedAt, format="ISO8601")
    d = d[~d.unseen_creator & (d.publishedAt < before)].sort_values(["channel_id", "publishedAt", "video_id"])
    d = d.reset_index(drop=True)
    d[["title", "description"]] = d[["title", "description"]].fillna("")
    d["day"] = (d.publishedAt.dt.normalize() - pd.Timestamp("2025-01-01")).dt.days
    d["indic"] = d.title.str.contains("[\u0900-\u0D7F]").astype(float)
    d["views"] = d.views.astype(float)
    d["row"] = range(len(d))
    return d


def alter(q, kind, rng, donor):
    """Plant one of the three problems from the rules in a creator's past posts."""
    q, day = q.copy(), q.day.values
    if kind == "spike":
        starts = [d for d in range(day[0], day[-1] - 12) if ((day >= d) & (day < d + 14)).sum() >= 2]
        d = rng.choice(starts) if starts else day[0]
        q.loc[(q.day >= d) & (q.day < d + 14), "views"] *= 5
    elif kind == "gap":
        third = (day[-1] - day[0]) / 3
        for _ in range(50):
            d = rng.uniform(day[0], day[-1] - third)
            keep = (day < d) | (day > d + third)
            if keep.sum() >= 17 and keep[0] and keep[-1]:
                break
        q = q[keep]
    else:
        cols = ["title", "description", "views", "likes", "comments", "duration", "indic", "row"]
        s = rng.integers(0, len(donor) - 4)
        q.loc[q.index[-5:], cols] = donor.iloc[s:s + 5][cols].values
    return q


def study(q, date, text, topic):
    """The clues and checks for one creator on the plan date."""
    warnings.filterwarnings("ignore", message="All-NaN slice")
    q = q.assign(views=q.views.astype(float))
    row = q.row.values.astype(int)
    history = dict(day=q.day.values, views=q.views.values, likes=q.likes.values.astype(float), indic=q.indic.values.astype(float),
                   seconds=q.duration.values.astype(float), text=text[row], topic=topic[row])
    new = q.iloc[[-1]].assign(publishedAt=date, views=0.0, likes=np.nan, comments=np.nan, title="")
    clues = creator_clues(pd.concat([q, new], ignore_index=True), first=len(q))
    if not clues:
        return None
    recent = [t for a, b in zip(q.title[-30:], q.description[-30:]) for t in topics_of(a, b)]
    return {**clues[0], "topics": q.topics.iloc[0], "checks": check(history), "talks_about": recent,
            "recent_posts": int((q.publishedAt >= date - WINDOW).sum())}


class Agents:
    def __init__(self, before="2026-03-06"):
        self.posts = load_posts(before)
        self.creators = pd.read_csv(ROOT / "Data" / "creators.csv", encoding="utf-8-sig").set_index("channel_id")
        self.intel = pickle.loads((ROOT / "Influencer_Intel" / "model.pkl").read_bytes())
        self.auditor = joblib.load(ROOT / "Campaign_Auditor" / "fold_models.pkl")
        self.auditor_all = pickle.loads((ROOT / "Campaign_Auditor" / "model.pkl").read_bytes())
        reader = pickle.loads((ROOT / "Campaign_Auditor" / "reader.pkl").read_bytes())
        self.text = reader._unit(reader.squeeze.transform(reader.words.transform(self.posts.title.str.lower()))).astype("f4")
        self.topic = reader.topic.predict_proba(self.text).astype("f4")
        self.trend, self.forecasts = TrendScout(self.posts), {}
        self.by_creator = dict(tuple(self.posts.groupby("channel_id")))
        train = pd.read_pickle(ROOT / "Influencer_Intel" / "features.pkl")
        train = train[(train.split == "train") & ~train.old_view_count & ~train.unseen_creator]
        self.simple_range = train.target.quantile([.1, .9]).tolist()

    def who_fits(self, brief, date, wider=False):
        """Creators who fit the brief. wider: also those in the right channel categories whose Shorts are mostly about other things."""
        g = brand_fit(self.posts, brief, date)
        return g[g.category.isin(brief["categories"]) & (g.avoid <= MAX_AVOID) if wider else g.fits].fit

    def report(self, date, fits, altered=None):
        """One row per eligible creator. altered: {channel_id: seed} plants a problem in that creator's history."""
        date, jobs, ids, kinds = pd.Timestamp(date), [], [], []
        for c in sorted(fits.index):
            q = self.by_creator[c]
            q = q[q.publishedAt < date]
            # rule: 3+ posts in 28 days. A usual result also needs 10 posts that are at least 7 days old.
            old_enough = (q.publishedAt.dt.normalize() <= date - pd.Timedelta(days=7)).sum()
            if (q.publishedAt >= date - WINDOW).sum() < 3 or old_enough < 10:
                continue
            kind = ""
            if altered and c in altered:
                rng = np.random.default_rng(altered[c])
                kind = KINDS[rng.integers(10)]
                others = [x for x, y in self.by_creator.items() if y.topics.iloc[0] != q.topics.iloc[0]]
                while True:
                    donor = self.by_creator[others[rng.integers(len(others))]]
                    donor = donor[donor.publishedAt < date]
                    if len(donor) >= 6:
                        break
                q = alter(q, kind, rng, donor)
            q, text, topic = self._part(q)
            jobs.append(joblib.delayed(study)(q, date, text, topic))
            ids.append(c)
            kinds.append(kind)
        out = joblib.Parallel(-1)(jobs)
        r = pd.DataFrame([x for x in out if x], index=[i for i, x in zip(ids, out) if x])
        if not len(r):
            return r
        r["altered"] = [k for k, x in zip(kinds, out) if x]

        # Influencer Intel
        m = self.intel["plan"]
        x = r[m["clues"]].copy()
        x["topics"] = pd.Categorical(x.topics, self.intel["topics"])
        pad = self.intel["pad_plan"]
        r["mid"] = m["middle"].predict(x)
        r["low"] = np.minimum(m["low"].predict(x) - pad, r.mid - .05)
        r["high"] = np.maximum(m["high"].predict(x) + pad, r.mid + .05)
        # Trend Scout
        if date not in self.forecasts:
            self.forecasts[date] = self.trend.forecast(date).score
        f = self.forecasts[date]
        r["trend"] = [np.mean([f.get(t, 0) for t in ts]) if ts else 0.0 for ts in r.talks_about]
        r["main_topic"] = [pd.Series(ts).mode().iloc[0] if ts else "" for ts in r.talks_about]
        r["topic_growth"] = r.main_topic.map(f).fillna(0)
        # Campaign Auditor
        c = pd.DataFrame(r.checks.tolist(), columns=NAMES, index=r.index).replace([np.inf, -np.inf], np.nan).fillna(0)
        p = pd.DataFrame(self.auditor_all.predict_proba(c), index=c.index, columns=self.auditor_all.classes_)
        for held_out, model in self.auditor:
            i = c.index[c.index.isin(held_out)]
            if len(i):
                p.loc[i, model.classes_] = model.predict_proba(c.loc[i])
        r["trust"], r["problem"] = p.clean, p[list(PROBLEM)].idxmax(axis=1).map(PROBLEM)
        r["fit"] = fits.reindex(r.index)
        return r.drop(columns=["checks", "talks_about"]).join(
            self.creators[["username", "subscribers", "price_per_post"]]).rename(columns={"price_per_post": "price"})

    def _part(self, q):
        """Send each worker only the text numbers it needs."""
        row = q.row.values.astype(int)
        return q.assign(row=range(len(q))), self.text[row], self.topic[row]

    def next_views(self, c, date):
        """What really happened: views of the posts from the next 28 days, in order."""
        q, date = self.by_creator[c], pd.Timestamp(date)
        return q.views[(q.publishedAt >= date) & (q.publishedAt < date + WINDOW)].tolist()
