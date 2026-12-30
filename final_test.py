"""The final test. Practise it as often as you like. Run the real one once, after the code is frozen.

Practice:  python final_test.py --practice --model-at 192.168.1.25     tuning weeks, saves Final_Test/practice_*
Real:      python final_test.py --final --model-at 192.168.1.25        final test weeks and the 40 unseen creators, saves Final_Test/final_*

Both run the same code. Practice is the same test moved 8 weeks earlier, with 40 training creators playing the unseen ones.
The real run asks you to type a sentence first, needs every file committed, and writes down the commit ID. Each part is saved
when it is done. If something stops (Wi-Fi, for example), run the same command again: finished parts are never repeated.
"""
import argparse
import datetime as dt
import json
import pickle
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / x) for x in ("Influencer_Intel", "Trend_Scout", "Campaign_Auditor", "Planner")]
OUT, SEED = ROOT / "Final_Test", 2027
SENTENCE = "run the final test"
SET = {"practice": dict(learn="2025-11-14", adjust="2026-01-09", end="2026-03-06", part="tune", draw_seed=31,
                        dates=["2026-01-09", "2026-01-16", "2026-01-23", "2026-01-30", "2026-02-06"]),
       "final": dict(learn="2026-01-09", adjust="2026-03-06", end="2026-05-01", part="final_test", draw_seed=77,
                     dates=["2026-03-06", "2026-03-13", "2026-03-20", "2026-03-27", "2026-04-03"])}


def rows(mode):
    """The scored posts, and which creators count as unseen."""
    f = pd.read_pickle(ROOT / "Influencer_Intel" / "features.pkl")
    f["topics"] = f.topics.astype("category")
    if mode == "practice":
        f = f[(f.split != "final_test") & ~f.unseen_creator].copy()
        new = np.random.default_rng(SEED).choice(sorted(f.channel_id.unique()), 40, replace=False)      # the same 40 as llm_baseline.py
    else:
        new = f.channel_id[f.unseen_creator].unique()
    return f, f.channel_id.isin(new)


def influencer_intel(mode, s, lm):
    from influencer_intel import INFO, fit, score
    f, new = rows(mode)
    clues = [c for c in f.columns if c not in INFO]
    known = f[~new & ~f.old_view_count]
    learn = known[known.publishedAt < s["learn"]]
    adjust = known[(known.publishedAt >= s["learn"]) & (known.publishedAt < s["adjust"])]                # 8 weeks to set the width of the range
    t = f[f.split == s["part"]].copy()
    t["group"] = np.where(new[t.index], "unseen creators", "later posts")
    t["said"] = fit(learn, clues, copies=3).predict(t[clues])
    low, high = fit(learn, clues, .1), fit(learn, clues, .9)
    pad = np.quantile(np.maximum(low.predict(adjust[clues]) - adjust.target, adjust.target - high.predict(adjust[clues])), .8)
    t["low"], t["high"] = np.minimum(low.predict(t[clues]) - pad, t.said), np.maximum(high.predict(t[clues]) + pad, t.said)
    b = learn.target.quantile([.1, .9]).tolist()
    res = {g: score(x, x.said) for g, x in t.groupby("group")}
    around = lambda x: {"inside": round(100 * x.target.between(x.low, x.high).mean(), 1), "width": round((x.high - x.low).mean(), 3),
                        "baseline inside": round(100 * x.target.between(*b).mean(), 1), "baseline width": round(b[1] - b[0], 3)}
    res["80% range"] = {"all posts": around(t), **{g: around(x) for g, x in t.groupby("group")}}
    keep = t[["video_id", "group", "said", "low", "high"]].round(4)
    keep.to_csv(OUT / f"{mode}_predictions.csv", index=False)                                              # predicted log((views+1)/(usual+1))
    return res


def three_posts(mode, s, lm):
    """Unseen creators again, with only their latest three earlier posts. Reported, not scored."""
    from influencer_intel import INFO, fit, score
    from three_posts import load_posts, three_post_clues
    f, new = rows(mode)
    ids, d = set(f.channel_id[new]), load_posts()
    if mode == "practice":
        d = d[(d.split != "final_test") & ~d.unseen_creator]
    x = three_post_clues(d, f)
    x["topics"] = x.topics.astype("category")
    clues = [c for c in x.columns if c not in INFO + ["gap", "scored_target"]]
    is_new = x.channel_id.isin(ids)
    learn = x[~is_new & ~x.old_view_count & (x.publishedAt < s["learn"])]
    t = x[is_new & (x.split == s["part"])]
    return {"unseen creators, 3 posts": score(t.assign(target=t.scored_target), fit(learn, clues).predict(t[clues]) + t.gap)}


def language_model(mode, s, lm):
    """The same 200 posts for the language model, Influencer Intel and the usual result."""
    import llm_baseline as B
    f, new = rows(mode)
    said = pd.read_csv(OUT / f"{mode}_predictions.csv").set_index("video_id").said
    pick = B.choose(f[f.split == s["part"]], f.channel_id[new].unique())
    pick["ours_says"] = pick.video_id.map(said)
    posts = pd.read_csv(ROOT / "Data" / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False,
                        usecols=["video_id", "channel_id", "username", "title", "publishedAt", "views"])
    posts["publishedAt"], posts["title"] = pd.to_datetime(posts.publishedAt, format="ISO8601"), posts.title.fillna("")
    posts = posts[posts.publishedAt < s["end"]].sort_values(["channel_id", "publishedAt", "video_id"])
    best = json.loads((ROOT / "Influencer_Intel" / "llm_practice_results.json").read_text(encoding="utf-8"))["best prompt for the language model"]
    path = OUT / f"{mode}_llm_answers.json"
    old = ROOT / "Influencer_Intel" / f"llm_practice_answers_{best}.json"
    if mode == "practice" and old.exists() and not path.exists():
        path.write_text(old.read_text(encoding="utf-8"), encoding="utf-8")                                 # the same posts were asked before
    return {"prompt": best, **B.report(pick, B.ask_all(lm, pick, posts, path, best), f"{mode}, prompt '{best}'")}


def trend_scout(mode, s, lm):
    import trend_scout as T
    p = T.load()
    t = T.test(T.TrendScout(p[p.publishedAt < s["end"]]), s["dates"])
    return {"average": t[["trend_scout", "last_month_fastest", "random"]].mean().round(2).to_dict(), "by date": t.to_dict("records")}


def campaign_auditor(mode, s, lm):
    """20 new draws of 50 creators, each with its full history. A creator is never judged by a detector that learned from it."""
    import joblib
    import campaign_auditor as C
    d = pd.read_csv(C.DATA / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False)
    d["publishedAt"] = pd.to_datetime(d.publishedAt, format="ISO8601")
    d = d[(d.publishedAt < s["end"]) & (~d.unseen_creator | (mode == "final"))].sort_values(["channel_id", "publishedAt", "video_id"])
    d = d[d.groupby("channel_id").video_id.transform("size") >= C.MIN_POSTS].reset_index(drop=True)
    h = pickle.loads((C.HERE / "reader.pkl").read_bytes()).histories(d)
    topic, ids, rng, jobs = d.groupby("channel_id").topics.first(), sorted(h), np.random.default_rng(s["draw_seed"]), []
    for k, c in enumerate(ids):
        others = [x for x in ids if topic[x] != topic[c]]
        jobs.append((c, h[c], [h[x] for x in rng.choice(others, C.COPIES, replace=False)], 1000 * s["draw_seed"] + k))
    got = sum(joblib.Parallel(-1)(joblib.delayed(C.one_creator)(*j) for j in jobs), [])
    f = pd.DataFrame([r[3] for r in got], columns=C.NAMES).replace([np.inf, -np.inf], np.nan).fillna(0)
    f[["channel_id", "kind", "copy"]] = [r[:3] for r in got]
    whole = pickle.loads((C.HERE / "model.pkl").read_bytes())
    clean = pd.Series(whole.predict_proba(f[C.NAMES])[:, list(whole.classes_).index("clean")], f.index)
    for held_out, m in joblib.load(C.HERE / "fold_models.pkl"):
        i = f.index[f.channel_id.isin(held_out)]
        clean[i] = m.predict_proba(f.loc[i, C.NAMES])[:, list(m.classes_).index("clean")]
    return {"creators": len(ids), "campaign_auditor": C.run_draws(f, 1 - clean, 20, s["draw_seed"]),
            "biggest_jump_rule": C.run_draws(f, f.biggest_jump, 20, s["draw_seed"])}


def spending_plan(mode, s, lm):
    import backtest
    return backtest.main("headset", s["dates"], s["end"], OUT / f"{mode}_plans.json")


PARTS = {"Influencer Intel": influencer_intel, "Three earlier posts": three_posts, "Language model": language_model,
         "Trend Scout": trend_scout, "Campaign Auditor": campaign_auditor, "Spending plan": spending_plan}


def points(r):
    """Our own reading of the points table in the rules (page 15). The judges decide the real score."""
    i, l, t, a, p = (r[k] for k in ("Influencer Intel", "Language model", "Trend Scout", "Campaign Auditor", "Spending plan"))
    half = lambda full, wins: {2: full, 1: full / 2, 0: 0}[wins]
    beat = lambda g, part: int(i[g]["clear_win"]) + int(l[part]["ours against the language model"]["clear_win"])
    w, v, jump, total = i["80% range"]["all posts"], t["average"], a["biggest_jump_rule"]["caught_of_10"], p["total views"]
    caught = a["campaign_auditor"]["caught_of_10"]
    return {"Error on later posts (12)": half(12, beat("later posts", "known creators")), "Error on unseen creators (6)": half(6, beat("unseen creators", "new creators")),
            "Ranges (4)": 0 if not 75 <= w["inside"] <= 85 else 4 if w["width"] < w["baseline width"] else 2,
            "Trend Scout (4)": half(4, int(v["trend_scout"] > v["last_month_fastest"]) + int(v["trend_scout"] > v["random"])),
            "Campaign Auditor (4)": 0 if caught <= jump else 4 if caught >= 6 else 2,
            "Spending plan result (10)": half(10, int(total["our plan"] > total["most followed"]) + int(total["our plan"] > total["planner baseline"]))}


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def main():
    a = argparse.ArgumentParser()
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--practice", action="store_true")
    g.add_argument("--final", action="store_true")
    a.add_argument("--model-at")
    a = a.parse_args()
    import language as lang
    mode = "final" if a.final else "practice"
    OUT.mkdir(exist_ok=True)
    save = OUT / f"{mode}_results.json"
    done = json.loads(save.read_text(encoding="utf-8")) if save.exists() else {}
    if mode == "final":
        if all(k in done for k in PARTS):
            sys.exit(f"The final test has already been run (commit {done['commit']}). It can only be run once. See {save.name}.")
        mine = lambda line: "Final_Test/" not in line
        if [x for x in git("status", "--short").splitlines() if mine(x)]:
            sys.exit("Some files are not committed. Commit and push everything first, so the commit ID describes the code that was tested.")
        if done and done["code"] != git("rev-parse", "HEAD:./"):
            print("Note: something was committed after this test started. The first commit stays on record.")
        if not done and input(f"This uses the final test data for the first and only time. Type '{SENTENCE}' to go on: ").strip().lower() != SENTENCE:
            sys.exit("Stopped. Nothing was run.")
    if not done:
        done = {"mode": mode, "commit": git("rev-parse", "HEAD") or "not known", "code": git("rev-parse", "HEAD:./"), "started": dt.datetime.now().isoformat(timespec="seconds")}
    try:
        lm = lang.connect(a.model_at) if "Language model" not in done else None                            # check it before anything is run
    except lang.ModelAway as e:
        sys.exit(f"{e}\nNothing was run. Start the language model first.")
    for name, part in PARTS.items():
        if name in done:
            print(f"{name}: already done")
            continue
        print(f"\n===== {name} =====", flush=True)
        t = time.time()
        try:
            done[name] = part(mode, SET[mode], lm)
        except lang.ModelAway as e:
            sys.exit(f"{e}\nFinished parts are saved. Run the same command again to carry on.")
        save.write_text(json.dumps(done, indent=1, default=float), encoding="utf-8")
        print(f"----- saved, {time.time() - t:.0f} seconds", flush=True)
    p = points(done)
    done["our reading of the points"] = p
    save.write_text(json.dumps(done, indent=1, default=float), encoding="utf-8")
    i, l = done["Influencer Intel"], done["Language model"]
    print(f"\n{'PRACTICE' if mode == 'practice' else 'FINAL TEST'}, commit {done['commit'][:7]}")
    for g, k in (("later posts", "known creators"), ("unseen creators", "new creators")):
        x, y = i[g], l[k]["ours against the language model"]
        print(f"{g}: error {x['model']} against {x['baseline']} ({x['better_by_percent']}% better, clear win: {x['clear_win']}); clear win over the language model: {y['clear_win']}")
    print(f"80% range: {i['80% range']['all posts']}")
    print(f"Trend Scout: {done['Trend Scout']['average']}\nCampaign Auditor: {done['Campaign Auditor']['campaign_auditor']['caught_of_10']} of 10, jump rule {done['Campaign Auditor']['biggest_jump_rule']['caught_of_10']}")
    print(f"Spending plan: {done['Spending plan']['our plan against']}")
    print("\nOur own reading of the points:\n" + "\n".join(f"  {k}: {v:g}" for k, v in p.items()) + f"\n  Total: {sum(p.values()):g} of 40")


if __name__ == "__main__":
    main()
