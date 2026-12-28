"""Campaign Auditor, part 1: can we trust this creator's numbers?

Run:  python campaign_auditor.py prepare     check every creator, real and altered (takes a few minutes)
      python campaign_auditor.py test        train, run the official test, save the model and trust scores

The detector learns from altered copies of real histories. Each creator is scored by a detector that never saw that
creator. The final test weeks and the 40 unseen creators are not used.
"""
import json
import pickle
import sys
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from joblib import Parallel, delayed, dump
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.model_selection import GroupKFold
from audit_features import NAMES, check, plant
from reader import Reader

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "Data"
COPIES, MIN_POSTS, SEED = 4, 20, 2027
KINDS = {"spike": "views jump for two weeks but likes do not", "gap": "a long stretch of posts is missing",
         "swap": "the latest posts do not look like this creator"}
WEIGHT = {"clean": 4.0, "spike": .3, "gap": .3, "swap": .4}
warnings.filterwarnings("ignore", message="All-NaN slice")


def load():
    d = pd.read_csv(DATA / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False)
    d["publishedAt"] = pd.to_datetime(d.publishedAt, format="ISO8601")
    d = d[~d.unseen_creator & (d.publishedAt < "2026-03-06")].sort_values(["channel_id", "publishedAt", "video_id"])
    return d[d.groupby("channel_id").video_id.transform("size") >= MIN_POSTS].reset_index(drop=True)


def one_creator(c, h, donors, seed):
    warnings.filterwarnings("ignore", message="All-NaN slice")
    rng, rows = np.random.default_rng(seed), [(c, "clean", 0, check(h))]
    for r in range(COPIES):
        for kind in KINDS:
            rows.append((c, kind, r, check(plant(h, kind, rng, donors[r]))))
    return rows


def prepare():
    d = load()
    reader = Reader().fit(d)
    h, topic, ids = reader.histories(d), d.groupby("channel_id").topics.first(), sorted(d.channel_id.unique())
    rng, jobs = np.random.default_rng(SEED), []
    for k, c in enumerate(ids):
        others = [x for x in ids if topic[x] != topic[c]]
        jobs.append((c, h[c], [h[x] for x in rng.choice(others, COPIES, replace=False)], SEED + k))
    rows = sum(Parallel(-1)(delayed(one_creator)(*j) for j in jobs), [])
    f = pd.DataFrame([r[3] for r in rows], columns=NAMES).replace([np.inf, -np.inf], np.nan).fillna(0)
    f[["channel_id", "kind", "copy"]] = [r[:3] for r in rows]
    f.to_pickle(HERE / "checks.pkl")
    (HERE / "reader.pkl").write_bytes(pickle.dumps(reader))
    print("Creators checked:", len(ids), "| histories, real and altered:", len(f))


def fit(f):
    return ExtraTreesClassifier(400, min_samples_leaf=3, max_features=.5, n_jobs=-1, random_state=SEED).fit(
        f[NAMES], f.kind, sample_weight=f.kind.map(WEIGHT))


def run_draws(f, score, draws, seed):
    """50 creators, 10 altered (3 spikes, 3 gaps, 4 swaps); count the altered ones among the 10 flagged."""
    g = f.assign(s=np.asarray(score))
    clean = g[g.kind == "clean"].set_index("channel_id").s
    bad = {k: x.set_index(["channel_id", "copy"]).s for k, x in g.groupby("kind")}
    rng, out = np.random.default_rng(seed), []
    for _ in range(draws):
        c = rng.choice(clean.index.values, 50, replace=False)
        kinds = ["spike"] * 3 + ["gap"] * 3 + ["swap"] * 4
        s = np.array([bad[k][(x, rng.integers(COPIES))] for x, k in zip(c, kinds)] + list(clean[c[10:]]))
        top = set(np.argsort(-s, kind="stable")[:10])
        out.append([len(top & set(r)) for r in (range(3), range(3, 6), range(6, 10))])
    out = np.array(out)
    return dict(caught_of_10=round(float(out.sum(1).mean()), 2), spikes_of_3=round(float(out[:, 0].mean()), 2),
                gaps_of_3=round(float(out[:, 1].mean()), 2), swaps_of_4=round(float(out[:, 2].mean()), 2),
                worst_draw=int(out.sum(1).min()))


def test():
    f = pd.read_pickle(HERE / "checks.pkl")
    p = pd.DataFrame(0.0, index=f.index, columns=["clean", *KINDS])
    folds = []                              # for the planner: a detector that never saw the creator
    for a, b in GroupKFold(5).split(f, groups=f.channel_id):
        m = fit(f.iloc[a])
        folds.append((set(f.channel_id.iloc[b]), m))
        p.loc[f.index[b], m.classes_] = m.predict_proba(f[NAMES].iloc[b])
    res = {"20 draws": {"campaign_auditor": run_draws(f, 1 - p.clean, 20, 11), "biggest_jump_rule": run_draws(f, f.biggest_jump, 20, 11)},
           "500 draws": {"campaign_auditor": run_draws(f, 1 - p.clean, 500, 12), "biggest_jump_rule": run_draws(f, f.biggest_jump, 500, 12)}}
    (HERE / "audit_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    (HERE / "model.pkl").write_bytes(pickle.dumps(fit(f)))
    dump(folds, HERE / "fold_models.pkl", compress=3)
    names = pd.read_csv(DATA / "creators.csv", encoding="utf-8-sig").set_index("channel_id")
    r = p[f.kind == "clean"].assign(channel_id=f.channel_id[f.kind == "clean"]).set_index("channel_id")
    t = pd.DataFrame(dict(username=names.username, topic=names.topic)).loc[r.index]
    t["trust"] = (100 * r.clean).round().astype(int)
    worst = r[list(KINDS)].idxmax(axis=1)
    t["reason"] = np.where(t.trust < 50, worst.map(KINDS), "")
    t.sort_values("trust").to_csv(HERE / "trust_scores.csv", encoding="utf-8-sig")
    for k, x in res.items():
        print(k, *(f"\n   {n}: {v}" for n, v in x.items()))
    print("\nReal creators with trust under 50:", int((t.trust < 50).sum()), "of", len(t))
    print(t[t.trust < 50].sort_values("trust").head(12).to_string(index=False))


if __name__ == "__main__":
    {"prepare": prepare, "test": test}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
