"""Turn Data/shorts_combined.csv into clues (features) for Influencer Intel.

Run:  python features.py        Needs: pip install pandas numpy
Makes: features.pkl, one row per Short that has at least 10 allowed earlier posts.

Rule: views, likes and comments are used only from posts published at least 7 days before
the prediction day. Follower counts are never used, because they were counted later.
"""
import re
from collections import defaultdict
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "Data"
WAIT, USUAL = 7, 10
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
WORD = re.compile(r"[^\W\d_]{3,}")
STOP = {"shorts", "short", "viral", "trending", "youtubeshorts", "ytshorts", "shortsfeed", "shortvideo",
        "youtube", "video", "fyp", "viralshorts", "the", "and", "for", "you", "this", "with", "that"}


def title_clues(t):
    letters = [c for c in t if c.isalpha()]
    return dict(title_len=len(t), title_words=len(t.split()), hashtags=t.count("#"),
                emojis=len(EMOJI.findall(t)), question=int("?" in t), exclaim=t.count("!"),
                has_number=int(any(c.isdigit() for c in t)), mentions=t.count("@"),
                caps=sum(c.isupper() for c in letters) / max(len(letters), 1),
                indic=int(any("\u0900" <= c <= "\u0D7F" for c in t)))


def creator_clues(q, first=0, keep=None):
    """All clues for one creator's posts, oldest first. `first` skips the rows before it.
    keep=3 hides all but the latest three allowed posts, for the test on creators with little history."""
    day = q.publishedAt.values.astype("datetime64[D]").astype(int)
    hours = q.publishedAt.values.astype("datetime64[h]").astype(int)
    views = q.views.values
    v = np.log1p(views)
    like, com = np.log1p(q.likes.values) - v, np.log1p(q.comments.values) - v
    dur, old = q.duration.values.astype(float), q.old_view_count.values
    words = [set(WORD.findall(t.lower())) - STOP for t in q.title]
    out, seen, added = [], defaultdict(list), 0
    for i in range(first, len(q)):
        k = np.searchsorted(day, day[i] - WAIT, side="right")     # posts 0..k-1 are allowed
        while added < k:
            for w in words[added]:
                seen[w].append(added)
            added += 1
        if k < USUAL:
            continue
        s = 0 if keep is None else k - keep                        # first post the model may look at
        usual = np.log(np.median(views[max(s, k - USUAL):k]) + 1)
        h10, h30, h90 = v[max(s, k - 10):k] - usual, v[max(s, k - 30):k] - usual, v[max(s, k - 90):k] - usual
        d10 = dur[max(s, k - 10):k]
        similar = np.array(sorted({j for w in words[i] for j in seen.get(w, ()) if j >= s})[-20:], dtype=int)
        close = np.abs(np.log((dur[max(s, k - 60):k] + 5) / (dur[i] + 5))) < .25
        base60 = v[max(s, k - 60):k]
        r = dict(row=q.index[i], target=v[i] - usual, usual=usual,
                 last1=h10[-1], last3=np.median(h10[-3:]), last5=np.mean(h10[-5:]), mean10=h10.mean(),
                 mean30=h30.mean(), med30=np.median(h30), mean90=h90.mean(), med90=np.median(h90),
                 std10=h10.std(), std30=h30.std(), std90=h90.std(), max10=h10.max(), min10=h10.min(),
                 q20=np.quantile(h90, .2), q80=np.quantile(h90, .8),
                 slope=np.polyfit(np.arange(len(h30)), h30, 1)[0],
                 history=np.log(k - s), like_rate=np.nan, comment_rate=np.nan,
                 old_share=old[max(s, k - 10):k].mean(), days_since_allowed=day[i] - day[k - 1],
                 gap_days=(hours[i] - hours[i - 1]) / 24,
                 posts_28d=i - np.searchsorted(day, day[i] - 28), posts_7d=i - np.searchsorted(day, day[i] - 7),
                 duration=dur[i], duration_vs_usual=np.log((dur[i] + 5) / (np.median(d10) + 5)),
                 same_length=(base60[close].mean() - usual) if close.sum() >= 3 else np.nan,
                 similar_titles=(v[similar].mean() - usual) if len(similar) else np.nan,
                 similar_count=len(similar))
        for name, x in (("like_rate", like), ("comment_rate", com)):
            x = x[max(s, k - 30):k]
            if np.isfinite(x).any():
                r[name] = np.nanmean(x)
        if keep is not None:                                       # these would reveal the hidden posts
            r.update(gap_days=np.nan, posts_28d=np.nan, posts_7d=np.nan)
        out.append(r)
    return out


def main():
    d = pd.read_csv(DATA / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False)
    d["publishedAt"] = pd.to_datetime(d.publishedAt, format="ISO8601")
    d["title"] = d.title.fillna("")
    d = d.sort_values(["channel_id", "publishedAt", "video_id"]).reset_index(drop=True)
    rows = [r for _, q in d.groupby("channel_id", sort=False) for r in creator_clues(q)]
    f = pd.DataFrame(rows).set_index("row")
    f = f.join(pd.DataFrame([title_clues(t) for t in d.title.loc[f.index]], index=f.index))
    f["hour"], f["weekday"], f["month_day"] = (d.publishedAt.dt.hour, d.publishedAt.dt.dayofweek, d.publishedAt.dt.day)
    f = f.join(d[["video_id", "channel_id", "topics", "publishedAt", "split", "unseen_creator", "old_view_count", "views"]])
    f.to_pickle(HERE / "features.pkl")
    print("Rows:", len(f), f.split.value_counts().to_dict(), "| creators:", f.channel_id.nunique())


if __name__ == "__main__":
    main()
