"""Similar posts: how did this creator's earlier posts that look like the new one do?

Two posts are alike when their titles share word parts, or they share tags or words in the description. A small set of
weights, learned from the training posts, then decides how much each earlier post counts: likeness, length, hour of the day
and how recent it is. Only posts published at least 7 days before the prediction day are looked at.

features.py uses this file. It learns only from training posts of creators that are not in the unseen group.
"""
import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import HashingVectorizer, TfidfTransformer

WAIT, USUAL, SEED = 7, 10, 2027
KINDS = {"title": dict(analyzer="char_wb", ngram_range=(3, 5)), "tags": dict(token_pattern=r"\S+"), "about": dict(token_pattern=r"\S+")}
SIMILAR = ["similar_mean", "similar_result", "similar_middle", "similar_posts"] + [
    f"{k}_{x}" for k in KINDS for x in ("views", "result", "matches", "closest")]
WEIGHTS = ["title", "title squared", "tags", "tags squared", "about", "about squared", "same length", "same hour", "log age in posts",
           "age in posts", "old view count"]
DULL = {"shorts", "short", "viral", "trending", "youtubeshorts", "ytshorts", "shortsfeed", "shortvideo", "youtube", "video", "fyp",
        "viralshorts", "shortsvideo", "viralvideo", "ytshort", "shortvideos", "trendingshorts", "viralshort"}
SIZE = 2 ** 18
LATEST = 400          # look at no more than this many earlier posts


def words(t):
    return " ".join(w for w in re.findall(r"[^\W_]+", re.sub(r"http\S+", " ", str(t).lower())) if w not in DULL)


class Similar:
    """learn() once on training posts, then clues() for any posts."""

    def table(self, d, learn=None):
        """One sparse table of weighted word parts for each kind of text."""
        text = {"title": d.title.fillna(""), "tags": d.tags.fillna(""), "about": d.description.fillna("").str[:600]}
        out = {}
        for k, how in KINDS.items():
            x = HashingVectorizer(n_features=SIZE, alternate_sign=False, norm=None, **how).transform(text[k].map(words))
            if learn is not None:
                self.rare = {**getattr(self, "rare", {}), k: TfidfTransformer(sublinear_tf=True).fit(x[learn])}
            out[k] = self.rare[k].transform(x).tocsr().astype(np.float32)
        return out

    def pairs(self, q, tables, at, keep):
        """For one creator: which earlier posts are allowed for each post, and how alike each pair is."""
        day = q.publishedAt.values.astype("datetime64[D]").astype(int)
        length, hour, old = np.log(q.duration.values + 5.0), q.publishedAt.dt.hour.values, q.old_view_count.values.astype(np.float32)
        k, j = np.searchsorted(day, day - WAIT, side="right"), np.arange(len(q))
        age = (k[:, None] - 1 - j[None, :]).astype(np.float32)
        allowed = (age >= 0) & (age < (keep or LATEST))
        alike = {n: (t[at] @ t[at].T).toarray() for n, t in tables.items()}
        gap = np.abs(hour[:, None] - hour[None, :])
        age = np.maximum(age, 0)
        parts = [y for x in alike.values() for y in (x, x * x)] + [
            np.exp(-((length[:, None] - length[None, :]) / .2) ** 2).astype(np.float32), np.exp(-(np.minimum(gap, 24 - gap) / 2) ** 2).astype(np.float32),
            np.log1p(age), age / 100, np.broadcast_to(old[None, :], age.shape)]
        return k, allowed, age, alike, parts

    @staticmethod
    def share(allowed, parts, w):
        z = np.where(allowed, sum(a * p for a, p in zip(w, parts)), -1e9)
        s = np.exp(np.maximum(z - z.max(1, keepdims=True), -60)) * allowed
        return s / np.maximum(s.sum(1, keepdims=True), 1e-9)

    def learn(self, d, train):
        """d: posts sorted by creator and date, with `usual` and `target`. train: True for the posts to learn from."""
        rng, tables, train = np.random.default_rng(SEED), self.table(d, train.values), train.values
        views, usual, target = np.log1p(d.views.values), d.usual.values, d.target.values
        X, M, V, Y = [], [], [], []
        for at in d.groupby("channel_id", sort=False).indices.values():
            ok = np.flatnonzero(train[at] & np.isfinite(target[at]))
            if not len(ok):
                continue
            _, allowed, _, _, parts = self.pairs(d.iloc[at], tables, at, None)
            for i in rng.choice(ok, min(len(ok), 90), replace=False):
                e = np.flatnonzero(allowed[i])[-200:]
                x, m, v = np.zeros((200, len(parts)), np.float32), np.zeros(200, bool), np.zeros(200, np.float32)
                x[:len(e)], m[:len(e)], v[:len(e)] = np.stack([p[i][e] for p in parts], 1), True, views[at][e] - usual[at][i]
                X.append(x), M.append(m), V.append(v), Y.append(target[at][i])
        X, M, V, Y = np.stack(X), np.stack(M), np.stack(V), np.array(Y)
        w, size = np.array([2, 0, 1, 0, 1, 0, .5, .2, -.3, -.2, 0]), .6
        g1, g2, n = np.zeros(len(w) + 1), np.zeros(len(w) + 1), 0
        for lap in range(16):                                      # Adam steps that lower the average error
            for b in np.array_split(rng.permutation(len(Y)), len(Y) // 256):
                n += 1
                s = self.share(M[b], np.moveaxis(X[b], 2, 0), w)
                p = (s * V[b]).sum(1)
                e = -np.tanh((Y[b] - size * p) / .1) / len(b)
                g = np.r_[np.einsum("i,ij,ijk->k", e * size, s * (V[b] - p[:, None]), X[b]), e @ p]
                g1, g2 = .9 * g1 + .1 * g, .999 * g2 + .001 * g ** 2
                step = (.05 if lap < 9 else .015) * (g1 / (1 - .9 ** n)) / (np.sqrt(g2 / (1 - .999 ** n)) + 1e-8)
                w, size = w - step[:-1], size - .2 * step[-1]
        self.weights = dict(zip(WEIGHTS, w))
        return self

    def clues(self, d, keep=None):
        """The clues for every post with at least 10 allowed earlier posts. keep=3 looks at the latest three only."""
        tables, w, out = self.table(d), list(self.weights.values()), []
        views, usual, target = np.log1p(d.views.values), d.usual.values, d.target.values
        for at in d.groupby("channel_id", sort=False).indices.values():
            k, allowed, age, alike, parts = self.pairs(d.iloc[at], tables, at, keep)
            ok = k >= USUAL
            if not ok.any():
                continue
            v, u = views[at], usual[at]
            known = np.isfinite(target[at])                        # result against the usual at that time
            t = np.where(known, target[at], 0)

            def level(s):
                n, nk = s.sum(1), (s * known).sum(1)
                return (np.where(n > 1e-6, s @ v / np.maximum(n, 1e-6) - u, np.nan),
                        np.where(nk > 1e-6, (s * known) @ t / np.maximum(nk, 1e-6), np.nan), n)
            s = self.share(allowed, parts, w)
            order = np.argsort(v)
            r = dict(zip(SIMILAR[:2], level(s)))
            r["similar_middle"] = v[order][np.minimum((np.cumsum(s[:, order], 1) >= .5).argmax(1), len(v) - 1)] - u
            r["similar_posts"] = 1 / np.maximum((s ** 2).sum(1), 1e-9)
            for name, a in alike.items():
                r[f"{name}_views"], r[f"{name}_result"], r[f"{name}_matches"] = level(a ** 3 * np.exp2(-age / 150) * allowed)
                r[f"{name}_closest"] = np.where(allowed, a, 0).max(1)
            out.append(pd.DataFrame({c: np.asarray(x)[ok] for c, x in r.items()}, index=d.index[at][ok]))
        return pd.concat(out)[SIMILAR].astype(np.float32)
