"""Trend Scout: forecast which topics will grow over the next 4 weeks.

Run:  python trend_scout.py                      scores on past dates, saved in trend_results.json
      python trend_scout.py --date 2026-02-06    the 10 topics it picks on that date

Growth = (posts in the next 4 weeks + 5) / (posts in the last 4 weeks + 5).
A forecast uses only posts published before its date. The final test weeks and unseen creators are not scored here.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from topics import TOPICS, topics_of

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "Data" / "shorts_combined.csv"
START, FINAL_TEST = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-03-06")
TUNE_DATES = ["2026-01-09", "2026-01-16", "2026-01-23", "2026-01-30", "2026-02-06"]
CLUES = {"vs_last_month": "last 4 weeks against the 4 weeks before", "month_before": "the 4 weeks before against 8-12 weeks ago",
         "last_week": "last week's pace", "last_2_weeks": "pace of the last 2 weeks", "level": "how common the topic is",
         "vs_3_months": "3-month average against now", "vs_2_months": "2-month average against now",
         "vs_peak": "best earlier month against now", "creators": "how many creators use it",
         "one_creator": "share from its biggest creator", "vs_long_run": "long-run average against now"}


class TrendScout:
    def __init__(self, posts):
        """posts: publishedAt, title, description, channel_id"""
        day = (posts.publishedAt.dt.normalize() - START).dt.days.values
        rows = [(d, c, t) for d, c, a, b in zip(day, posts.channel_id, posts.title, posts.description)
                for t in topics_of(a, b)]
        self.m = pd.DataFrame(rows, columns=["day", "channel_id", "topic"])
        self.names = sorted(TOPICS)
        self.by_topic = {t: g for t, g in self.m.groupby("topic")}
        n = int(day.max()) + 1
        a = self.m.groupby(["topic", "day"]).size().unstack(fill_value=0)
        a = a.reindex(index=self.names, columns=range(n), fill_value=0).values
        self.total = np.concatenate([np.zeros((len(a), 1)), a.cumsum(1)], 1)

    def count(self, a, b):
        a, b = (min(max(x, 0), self.total.shape[1] - 1) for x in (a, b))
        return self.total[:, b] - self.total[:, a]

    def clues(self, x):
        """Everything known about each topic just before day x."""
        w1, w2, now = self.count(x - 7, x), self.count(x - 14, x), self.count(x - 28, x)
        before, older = self.count(x - 56, x - 28), self.count(x - 84, x - 56)
        r = lambda a, b: np.log((a + 5) / (b + 5))
        users, share = [], []
        for t in self.names:
            g = self.by_topic.get(t)
            v = g[(g.day >= x - 28) & (g.day < x)].channel_id.value_counts() if g is not None else []
            users.append(len(v))
            share.append(v.iloc[0] / v.sum() if len(v) else 0)
        return pd.DataFrame(dict(vs_last_month=r(now, before), month_before=r(before, older), last_week=r(w1 * 4, now),
            last_2_weeks=r(w2 * 2, now), level=np.log(now + 5), vs_3_months=r((now + before + older) / 3, now),
            vs_2_months=r((now + before) / 2, now), vs_peak=r(np.maximum(before, older), now), creators=np.log1p(users),
            one_creator=share, vs_long_run=r(self.count(0, x) / x * 28, now),
            posts_last_4_weeks=now, enough=(now + before) >= 10), index=self.names)

    def growth(self, x):
        return pd.Series(np.log((self.count(x, x + 28) + 5) / (self.count(x - 28, x) + 5)), self.names)

    def fit(self, x):
        """Learn from earlier 4-week windows that had fully ended by day x, and never from the final test."""
        end = min(x, (FINAL_TEST - START).days)
        parts = []
        for z in range(end - 28, 89, -7):
            f = self.clues(z).assign(y=self.growth(z))
            f = f[f.enough]
            parts.append(f.assign(y=f.y - f.y.mean()))        # growth compared with other topics
        t = pd.concat(parts)
        return Ridge(10).fit(t[list(CLUES)], t.y)

    def forecast(self, date):
        """Topics ranked by expected growth. Topics with under 10 posts in 8 weeks are left out."""
        x = (pd.Timestamp(date) - START).days
        f = self.clues(x)
        f = f[f.enough]
        f["score"] = self.fit(x).predict(f[list(CLUES)])
        return f.sort_values("score", ascending=False)

    def winners(self, date, names):
        """The topics that really were in the fastest-growing 20%."""
        g = self.growth((pd.Timestamp(date) - START).days)[names]
        return set(g.sort_values(ascending=False, kind="stable").index[:round(len(g) * .2)])


def load():
    d = pd.read_csv(DATA, encoding="utf-8-sig", usecols=["publishedAt", "title", "description", "channel_id", "unseen_creator"],
                    low_memory=False)
    d["publishedAt"] = pd.to_datetime(d.publishedAt, format="ISO8601")
    return d[~d.unseen_creator]


def test(scout, dates):
    out = []
    for date in dates:
        f = scout.forecast(date)
        win = scout.winners(date, f.index)
        out.append(dict(date=str(date)[:10], topics=len(f), trend_scout=len(win & set(f.index[:10])),
                        last_month_fastest=len(win & set(f.vs_last_month.nlargest(10).index)), random=2))
    return pd.DataFrame(out)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--date")
    a = a.parse_args()
    posts = load()
    if a.date:
        date = pd.Timestamp(a.date)
        if not pd.Timestamp("2025-06-01") <= date <= pd.Timestamp("2026-02-06"):
            raise SystemExit("Choose a date from 2025-06-01 to 2026-02-06. Later dates touch the final test.")
        scout = TrendScout(posts[posts.publishedAt < FINAL_TEST])
        f = scout.forecast(date)
        win, g = scout.winners(date, f.index), np.exp(scout.growth((date - START).days))
        print(f"\nTop 10 topics picked on {date:%d %b %Y}, and what really happened next\n")
        for i, t in enumerate(f.index[:10], 1):
            print(f"{i:>2}. {t:28s} real growth {g[t]:.2f}x  {'HIT' if t in win else ''}")
        print(f"\n{len(win & set(f.index[:10]))} of 10 were in the fastest-growing 20% (random choice gets 2)")
    else:
        scout = TrendScout(posts[posts.publishedAt < FINAL_TEST])
        old = test(scout, pd.date_range("2025-07-20", "2025-12-07", freq="7D"))
        tune = test(scout, TUNE_DATES)
        print("Tuning dates\n", tune.to_string(index=False))
        cols = ["trend_scout", "last_month_fastest", "random"]
        res = {"topics": len(TOPICS), "tuning average": tune[cols].mean().round(2).to_dict(),
               f"{len(old)} dates in 2025, average": old[cols].mean().round(2).to_dict(), "tuning by date": tune.to_dict("records")}
        (HERE / "trend_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        for k in list(res)[:3]:
            print(k, res[k])
