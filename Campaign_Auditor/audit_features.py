"""Checks run on one creator's history, and the three planted problems from the rules."""
import numpy as np
import pandas as pd

NAMES = ["biggest_jump", "burst_views", "burst_floor", "burst_vs_likes", "burst_likes_floor", "burst_posts",
         "gap_share", "gap_vs_typical", "gap_vs_second", "last5_text", "last5_text_rank", "last5_topic", "last5_views",
         "last5_likes", "last5_length", "last5_language", "posts", "view_noise", "like_noise", "text_spread"]


def _local(x, inside):
    """How far a group of posts sits above the posts around it."""
    i = np.flatnonzero(inside)
    a, b = i[0], i[-1] + 1
    near = np.concatenate([x[max(0, a - 15):a], x[b:b + 15]])
    near = near[np.isfinite(near)]
    y = x[i][np.isfinite(x[i])]
    if len(near) < 5 or not len(y):
        return 0.0, 0.0
    return np.median(y) - np.median(near), y.min() - np.median(near)


def check(h):
    """h: dict of arrays, oldest post first: day, views, likes, seconds, indic, text (vectors), topic (probabilities)"""
    n, day = len(h["day"]), h["day"]
    v = np.log1p(h["views"])
    like = np.log1p(h["likes"]) - v
    out = dict.fromkeys(NAMES, 0.0)

    # the rules' baseline: two posts in a row, each divided by its usual result, take the lower
    allowed = np.searchsorted(day, day - 7, side="right")           # the usual result needs 10 posts, 7+ days old
    ratio = np.array([v[i] - np.median(v[k - 10:k]) if k >= 10 else np.nan for i, k in enumerate(allowed)])
    pairs = np.minimum(ratio[1:], ratio[:-1])
    out["biggest_jump"] = np.nanmax(pairs) if np.isfinite(pairs).any() else 0.0

    # a two-week burst: views rise, but likes do not rise with them
    best = best_like = -9.0
    for s in range(n):
        inside = (day >= day[s]) & (day < day[s] + 14)
        k = inside.sum()
        if k < 2:
            continue
        up, floor = _local(v, inside)
        drop, drop_floor = _local(-like, inside)
        w = np.sqrt(min(k, 6))
        if up * w > best:
            best = up * w
            out["burst_views"], out["burst_floor"] = up, floor
        if min(up, drop) * w > best_like:
            best_like = min(up, drop) * w
            out["burst_vs_likes"], out["burst_likes_floor"], out["burst_posts"] = drop, min(floor, drop_floor), np.log(k)

    # missing stretch
    gaps = np.sort(np.diff(day))[::-1].astype(float)
    span = max(day[-1] - day[0], 1)
    out["gap_share"] = gaps[0] / span
    out["gap_vs_typical"] = np.log((gaps[0] + 1) / (np.quantile(gaps, .9) + 1))
    out["gap_vs_second"] = np.log((gaps[0] + 1) / (gaps[1] + 1))

    # do the last five posts look like the same creator?
    a, b = slice(max(0, n - 105), n - 5), slice(n - 5, n)
    t = h["text"]
    centre = t[a].mean(0)
    centre /= np.linalg.norm(centre) + 1e-9
    sim = t[max(0, n - 105):] @ centre
    out["last5_text"] = sim[-5:].mean()
    blocks = np.convolve(sim[:-5], np.ones(5) / 5, "valid")
    out["last5_text_rank"] = (sim[-5:].mean() - np.median(blocks)) / (blocks.std() + .03)
    p, q = h["topic"][a].mean(0), h["topic"][b].mean(0)
    out["last5_topic"] = np.sqrt(p * q).sum()
    out["last5_views"] = abs(np.median(v[b]) - np.median(v[a][-30:]))
    if np.isfinite(like[b]).any() and np.isfinite(like[a]).any():
        out["last5_likes"] = abs(np.nanmedian(like[b]) - np.nanmedian(like[a][-30:]))
    s = np.log(h["seconds"] + 5)
    out["last5_length"] = abs(np.median(s[b]) - np.median(s[a][-30:]))
    out["last5_language"] = abs(h["indic"][b].mean() - h["indic"][a].mean())

    out["posts"], out["view_noise"] = np.log(n), np.median(np.abs(np.diff(v)))
    d = np.abs(np.diff(like))
    out["like_noise"] = np.nanmedian(d) if np.isfinite(d).any() else 0
    out["text_spread"] = sim[:-5].std()
    return [out[k] for k in NAMES]


def plant(h, kind, rng, donor=None):
    """Alter a copy of a creator's history in one of the three ways in the rules."""
    h, day = dict(h), h["day"]
    if kind == "spike":                       # every result x5 in a random two-week period with 2+ posts
        starts = [d for d in range(day[0], day[-1] - 12) if ((day >= d) & (day < d + 14)).sum() >= 2]
        d = rng.choice(starts) if starts else day[0]
        h["views"] = np.where((day >= d) & (day < d + 14), h["views"] * 5, h["views"])
    elif kind == "gap":                       # delete one stretch covering a third of the history
        third = (day[-1] - day[0]) / 3
        for _ in range(50):
            d = rng.uniform(day[0], day[-1] - third)
            keep = (day < d) | (day > d + third)
            if keep.sum() >= 12 and keep[0] and keep[-1]:
                break
        h = {k: x[keep] for k, x in h.items()}
    else:                                     # last five posts come from a creator on another topic
        s = rng.integers(0, len(donor["day"]) - 4)
        for k in h:
            if k != "day":
                h[k] = np.concatenate([h[k][:-5], donor[k][s:s + 5]])
    return h
