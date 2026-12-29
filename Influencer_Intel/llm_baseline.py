"""Can a prompted language model predict views as well as Influencer Intel? A practice run on the tuning weeks.

Run:  python llm_baseline.py                          uses the address the app remembers
      python llm_baseline.py --model-at 192.168.1.25
Makes: llm_practice_answers.json (model name, prompt, every answer) and llm_practice_results.json
If it stops, run it again: it carries on where it was. It asks about 200 posts, so expect 5 to 15 minutes.

The set-up copies the final test: 100 later posts from creators used in training, and 100 posts from creators left out of
training. Here the left-out creators are 40 picked from the training creators. The final test weeks and the real 40
unseen creators are not touched.

The language model gets what the rules say: the caption, the date and the same 10 earlier results used for the usual result,
but not the creator's name. It is also told their middle value and how it is scored, so that the comparison is fair.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE, SEED = Path(__file__).resolve().parent, 2027
sys.path.insert(0, str(HERE.parent / "Planner"))
import language as lang  # noqa: E402
from features import DATA, USUAL, WAIT  # noqa: E402
from influencer_intel import INFO, fit  # noqa: E402

SYSTEM = """You predict how many views a new YouTube Short will get in the end.
You see its caption, its publishing date and the final views of 10 earlier Shorts by the same creator, oldest first.
Your score is the average distance between the logarithm of your number and the logarithm of the real views, so being 2 times too high is as bad as being 2 times too low. Always answering the middle value of the 10 is a reasonable start. Move away from it only if the caption, the date or the pattern of the 10 gives a reason.
Reply only as JSON with one key, views: a whole number."""
SHAPE = {"type": "object", "properties": {"views": {"type": "integer", "minimum": 0}}, "required": ["views"]}


def question(caption, date, earlier):
    middle = int(np.median(earlier))
    return (f"Caption: {caption}\nPublished: {pd.Timestamp(date):%A %d %B %Y}\n10 earlier results, oldest first: {', '.join(f'{int(v)}' for v in earlier)}\n"
            f"Middle value: {middle}")


def without_name(title, username):
    """The caption without the creator's own name."""
    name = re.sub(r"\W|_", "", username.lower())
    keep = [w for w in title.split() if len(name) < 4 or name not in re.sub(r"\W|_", "", w.lower())]
    return " ".join(keep) or "(no caption)"


def earlier_results(posts, wanted):
    """For each wanted video: its caption and the 10 results that make up the usual result."""
    out = {}
    for _, q in posts[posts.channel_id.isin(posts.channel_id[posts.video_id.isin(wanted)])].groupby("channel_id"):
        day = q.publishedAt.values.astype("datetime64[D]").astype(int)
        for i in np.flatnonzero(q.video_id.isin(wanted)):
            k = np.searchsorted(day, day[i] - WAIT, side="right")
            x = q.iloc[i]
            out[x.video_id] = (without_name(x.title, x.username), x.publishedAt, q.views.values[k - USUAL:k])
    return out


def choose(f, new_creators, seed=SEED):
    """100 random posts from creators used in training and 100 from the others."""
    new = f.channel_id.isin(new_creators)
    pick = pd.concat([f[~new].sample(100, random_state=seed).assign(group="known creators"), f[new].sample(100, random_state=seed).assign(group="new creators")])
    return pick


def gain(d, worse, better):
    """How much lower the error `better` is than the error `worse`, with a 95% interval over creators (1,000 draws)."""
    g = pd.DataFrame({"c": d.channel_id.values, "x": d[worse].values - d[better].values}).groupby("c").x.agg(["sum", "size"]).values
    pick = np.random.default_rng(SEED).integers(0, len(g), (1000, len(g)))
    lo, hi = np.quantile(g[pick, 0].sum(1) / g[pick, 1].sum(1), [.025, .975])
    return dict(better_by=round(float((d[worse] - d[better]).mean()), 4), low=round(float(lo), 4), high=round(float(hi), 4), clear_win=bool(lo > 0))


def ask_all(lm, pick, posts, path):
    """Ask about every post, saving as it goes."""
    done = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if done.get("model") != lm.name or done.get("prompt") != SYSTEM:
        done = {"model": lm.name, "settings": "Ollama, thinking off, temperature 0", "prompt": SYSTEM, "answers": {}}
    facts, ans, t = earlier_results(posts, set(pick.video_id)), done["answers"], time.time()
    done["example of a question"] = question("(caption)", "2026-01-09", [1000, 1200, 900, 1500, 800, 1100, 2000, 950, 1300, 1050])
    todo = [v for v in pick.video_id if v not in ans]
    print(f"{lm.name} at {lm.at}: {len(todo)} posts to ask about, {len(pick) - len(todo)} already answered", flush=True)
    for n, v in enumerate(todo, 1):
        caption, date, earlier = facts[v]
        for _ in range(2):
            r, cost = lm.ask(SYSTEM, question(caption, date, earlier), SHAPE, 40)
            views = r.get("views")
            if isinstance(views, (int, float)) and not isinstance(views, bool) and 0 <= views < 1e11:
                break
            views = None
        ans[v] = {"views": views, "seconds": cost["seconds"], "tokens": cost["tokens"]}
        if n % 10 == 0 or n == len(todo):
            path.write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
            left = (time.time() - t) / n * (len(todo) - n)
            print(f"  {n} of {len(todo)}, about {left / 60:.0f} minutes left", flush=True)
    return done


def report(pick, done, title):
    """Compare the language model, Influencer Intel and the usual-result baseline on the same 200 posts."""
    a = done["answers"]
    said = pick.video_id.map(lambda v: a[v]["views"])
    llm = np.log1p(said.astype(float)) - pick.usual
    d = pick.assign(baseline=pick.target.abs(), ours=(pick.target - pick.ours_says).abs(), llm=(pick.target - llm.fillna(0)).abs())
    res = {"posts": len(d), "creators": int(d.channel_id.nunique()), "language model": done["model"], "answers it could not give (counted as the usual result)": int(said.isna().sum()),
           "answers within 1% of the middle value": int((llm.abs() < .01).sum()), "seconds a post": round(float(np.mean([x["seconds"] for x in a.values()])), 1), "cost in Rs": 0}
    print(f"\n{title}\nAverage error, lower is better\n{'':18}{'usual result':>14}{'language model':>16}{'ours':>8}")
    for name, x in [("all 200", d), *d.groupby("group")]:
        res[name] = {"usual result": round(x.baseline.mean(), 4), "language model": round(x.llm.mean(), 4), "influencer intel": round(x.ours.mean(), 4),
                     "ours against the language model": gain(x, "llm", "ours"), "ours against the usual result": gain(x, "baseline", "ours"),
                     "language model against the usual result": gain(x, "baseline", "llm")}
        print(f"{name:18}{x.baseline.mean():14.3f}{x.llm.mean():16.3f}{x.ours.mean():8.3f}")
    for k in ("ours against the language model", "ours against the usual result", "language model against the usual result"):
        g = res["all 200"][k]
        print(f"{k}: better by {g['better_by']:.3f} (95% interval {g['low']:.3f} to {g['high']:.3f}), clear win: {'yes' if g['clear_win'] else 'no'}")
    return res


def main():
    c = argparse.ArgumentParser()
    c.add_argument("--model-at")
    c = c.parse_args()
    lm = lang.connect(c.model_at)
    f = pd.read_pickle(HERE / "features.pkl")
    f["topics"] = f.topics.astype("category")
    f = f[(f.split != "final_test") & ~f.unseen_creator]
    left_out = np.random.default_rng(SEED).choice(sorted(f.channel_id.unique()), 40, replace=False)
    train = f[(f.split == "train") & ~f.old_view_count & ~f.channel_id.isin(left_out)]
    pick = choose(f[f.split == "tune"], left_out)
    clues = [x for x in f.columns if x not in INFO]
    print("Training Influencer Intel without the 40 left-out creators", flush=True)
    pick["ours_says"] = fit(train, clues).predict(pick[clues])
    posts = pd.read_csv(DATA / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False, usecols=["video_id", "channel_id", "username", "title", "publishedAt", "views", "split", "unseen_creator"])
    posts = posts[(posts.split != "final_test") & ~posts.unseen_creator]
    posts["publishedAt"], posts["title"] = pd.to_datetime(posts.publishedAt, format="ISO8601"), posts.title.fillna("")
    posts = posts.sort_values(["channel_id", "publishedAt", "video_id"])
    done = ask_all(lm, pick, posts, HERE / "llm_practice_answers.json")
    res = report(pick, done, "Practice on the tuning weeks")
    (HERE / "llm_practice_results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except lang.ModelAway as e:
        raise SystemExit(f"{e}\nRun this again to carry on.")
