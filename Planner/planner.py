"""Planner: splits the budget using the three agents' findings.

Run:  python planner.py                                  plan for the gaming headset brief, 10 lakh, 6 March 2026
      python planner.py --budget 600000 --goal 3000000   other budget, and the chance of passing a goal
      python planner.py --brief protein --without-creator @name
      python planner.py --style safe                     safe: best bad case. bold: best great case
Briefs: headset, sunscreen, protein
"""
import argparse
import json
import sys
import time
import zlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Campaign_Auditor"))
import disagreements  # noqa: E402
from brand_fit import BRIEFS  # noqa: E402
from reasons import explain as explain_creators, short  # noqa: E402

LIMITS = dict(min_creators=4, max_big=2, max_posts=3, max_share=.35)
BIG = 1_000_000
RISK = .10          # how much a wide range counts against a creator
STYLES = {"safe": .10, "balanced": None, "bold": .90}      # safe makes the bad case (1 in 10) as good as it can, bold the great case
CASE = {"safe": "bad case", "bold": "great case"}
TREND = .30         # how much topic growth moves the expected views
MIN_TRUST = .10     # below this the Auditor blocks the creator
SAME_CREATOR = .25  # how strongly one creator's posts rise and fall together (0.23 in past data)
WIDTH = 0.80         # the raw simulated totals were too spread out on past plans, so they are pulled in (see range_test.py)
Z80 = 1.2816        # an 80% range covers this many standard deviations on each side
AGENTS = ("intel", "trend", "auditor")


def publish_table(posts):
    """Chance that a creator publishes at least 1, 2 or 3 posts in 28 days, by how many they published in the last 28."""
    rows, w = [], pd.Timedelta(days=28)
    for date in pd.date_range("2025-06-01", "2025-12-05", freq="28D"):
        past = posts[(posts.publishedAt < date) & (posts.publishedAt >= date - w)].groupby("channel_id").size()
        nxt = posts[(posts.publishedAt >= date) & (posts.publishedAt < date + w)].groupby("channel_id").size()
        past = past[past >= 3]
        rows.append(pd.DataFrame({"past": past, "next": nxt.reindex(past.index).fillna(0)}))
    t = pd.concat(rows)
    b = np.digitize(t.past, EDGES)
    return np.array([[(t.next[b == i] >= j).mean() for j in (1, 2, 3)] for i in range(len(EDGES) + 1)])


EDGES = [4, 6, 9, 14, 22]


class Planner:
    def __init__(self, agents=None):
        if agents is None:
            from agents import Agents
            agents = Agents()
        self.agents = agents                 # the live agents, or their saved findings (findings.py)
        self.publish = agents.publish if hasattr(agents, "publish") else publish_table(agents.posts)

    # ---- one creator -------------------------------------------------------------------------------------------
    def outlook(self, r, without=()):
        """Expected views and risk for one post, after hearing the agents."""
        if "intel" in without:            # the baseline: usual result and the simple range
            lo, hi = self.agents.simple_range
            mid, low, high = (np.full(len(r), x) for x in (0.0, lo, hi))
        else:
            mid, low, high = r.mid.values, r.low.values, r.high.values
        up, down = (high - mid)[:, None] / Z80, (mid - low)[:, None] / Z80
        z = np.linspace(-3, 2, 400)
        w = np.exp(-z * z / 2)
        w /= w.sum()
        x = np.exp(mid[:, None] + np.where(z > 0, z * up, z * down))
        mean = x @ w
        usual = np.exp(r.usual.values)
        lift = np.ones(len(r)) if "trend" in without else np.exp(TREND * r.trend.values)
        o = pd.DataFrame(dict(usual=usual, expected=mean * lift * usual, risk=np.sqrt((x * x) @ w - mean ** 2) * usual,
                              low=np.exp(low) * usual, high=np.exp(high) * usual, lift=lift), index=r.index)
        o["mid"], o["up"], o["down"] = mid, up[:, 0], down[:, 0]
        o["blocked"] = False if "auditor" in without else r.trust < MIN_TRUST
        for j in (1, 2, 3):
            o[f"p{j}"] = self.publish[np.digitize(r.recent_posts, EDGES), j - 1]
        return o

    def values(self, o):
        """Worth of buying 1, 2 or 3 posts: expected views, less a little for risk. A post never published earns zero."""
        k = np.arange(1, 4)
        v = o.expected.values[:, None] * o[["p1", "p2", "p3"]].values.cumsum(1)
        v = v - RISK * o.risk.values[:, None] * k * np.sqrt((1 + (k - 1) * SAME_CREATOR) / k)
        return np.where(o.blocked.values[:, None], -1.0, v)

    # ---- the whole plan ----------------------------------------------------------------------------------------
    def choose(self, r, value, budget, limits=LIMITS, must=None, banned=()):
        """Best legal mix of creators and posts. Returns posts per creator, or None if no legal plan exists."""
        n, size = len(r), 3 * len(r)
        k = np.tile([1, 2, 3], n)
        cost = np.repeat(r.price.values, 3) * k
        allowed = (cost <= limits["max_share"] * budget) & (k <= limits["max_posts"]) & (value.ravel() > -1)
        allowed &= ~np.repeat(r.index.isin(banned), 3)
        one = np.kron(np.eye(n), np.ones(3))
        rules = [LinearConstraint(one, 0, 1), LinearConstraint(cost[None], 0, budget),
                 LinearConstraint(np.ones((1, size)), limits["min_creators"], np.inf),
                 LinearConstraint(np.repeat(r.subscribers.values >= BIG, 3)[None].astype(float), 0, limits["max_big"])]
        if must is not None:
            rules.append(LinearConstraint(one[[r.index.get_loc(must)]], 1, 1))
        s = milp(-value.ravel() / np.abs(value).max(), constraints=rules, integrality=np.ones(size),
                 bounds=Bounds(0, allowed.astype(float)), options=dict(mip_rel_gap=1e-6, time_limit=20))
        return None if s.x is None else pd.Series((s.x.round().reshape(n, 3) @ [1, 2, 3]).astype(int), r.index)

    def luck(self, x, name, runs, seed):
        """Imagined views of a creator's next three posts. Each creator has the same luck in every plan, so plans compare fairly."""
        rng = np.random.default_rng([seed, zlib.crc32(str(name).encode())])
        shared = rng.standard_normal(runs)
        made = rng.random(runs)[:, None] < [x.p1, x.p2, x.p3]
        z = np.sqrt(SAME_CREATOR) * shared[:, None] + np.sqrt(1 - SAME_CREATOR) * rng.standard_normal((runs, 3))
        return np.exp(x["mid"] + np.where(z > 0, z * x.up, z * x.down)) * x.usual * x.lift * made

    def simulate(self, o, posts, runs=40000, seed=2027, width=WIDTH):
        """Total views of the plan, imagined 40,000 times. width below 1 pulls every total towards the middle one."""
        total = np.zeros(runs)
        for c, k in posts[posts > 0].items():
            total += self.luck(o.loc[c], c, runs, seed)[:, :k].sum(1)
        middle = max(np.median(total), 1)
        return middle * (np.maximum(total, 1) / middle) ** width

    def improve(self, r, o, posts, end, budget, limits, banned=(), must=None, runs=8000, seed=1):
        """Change one or two creators at a time while that raises one end of the plan's range (end .10 = bad case, .90 = great case).
        Steady creators alone do not make a safe plan: a steady small creator can be worse on a bad day than a jumpy big one."""
        price, big = r.price.to_numpy(), (r.subscribers >= BIG).to_numpy()
        most = np.where(o.blocked | r.index.isin(banned), 0, np.minimum(limits["max_posts"], limits["max_share"] * budget // price)).astype(int)
        S = np.zeros((len(r), 4, runs), np.float32)
        for i in np.flatnonzero(most):
            S[i, 1:] = self.luck(o.iloc[i], r.index[i], runs, seed).cumsum(1).T
        keep = -1 if must is None else r.index.get_loc(must)
        x = posts.to_numpy().astype(int).copy()

        def case(t):
            mid, tail = np.quantile(t, [.5, end])
            return max(mid, 1) * (max(tail, 1) / max(mid, 1)) ** WIDTH
        total = sum(S[i, k] for i, k in enumerate(x))
        best = case(total)
        for _ in range(12):
            used, bought = np.flatnonzero(x), np.arange(len(r))
            low = lambda i: 1 if i == keep else 0
            moves = [((i, a),) for i in bought for a in range(low(i), most[i] + 1) if a != x[i]]
            if len(used) <= 15:
                moves += [((i, a), (j, b)) for i in used for a in range(low(i), x[i]) for j in bought if j != i for b in range(x[j] + 1, most[j] + 1)]
            spent, count, giants, top = (x * price).sum(), len(used), big[used].sum(), None
            for m in moves:
                if spent + sum((n - x[i]) * price[i] for i, n in m) > budget:
                    continue
                if count + sum(int(n > 0) - int(x[i] > 0) for i, n in m) < limits["min_creators"]:
                    continue
                if giants + sum(big[i] * (int(n > 0) - int(x[i] > 0)) for i, n in m) > limits["max_big"]:
                    continue
                value = case(total + sum(S[i, n] - S[i, x[i]] for i, n in m))
                if top is None or value > top[0]:
                    top = value, m
            if top is None or top[0] <= best * 1.001:
                break
            for i, n in top[1]:
                total = total + S[i, n] - S[i, x[i]]
                x[i] = n
            best = top[0]
        return pd.Series(x, r.index)

    def plan(self, r, budget=1_000_000, limits=LIMITS, without=(), banned=(), goal=None, explain=True, width=WIDTH, style="balanced"):
        end = STYLES[style]
        o = self.outlook(r, without)
        v = self.values(o)
        posts = self.choose(r, v, budget, limits, banned=banned)
        if posts is None:
            return None
        total = self.simulate(o, posts, width=width)
        if end is not None:
            other = self.improve(r, o, posts, end, budget, limits, banned)
            new = self.simulate(o, other, width=width)          # checked again with different luck
            if np.quantile(new, end) > 1.005 * np.quantile(total, end):
                posts, total = other, new
            else:
                style, end = "balanced", None                   # not clearly better, so it is the balanced plan
        p = r.join(o[["expected", "low", "high", "risk", "blocked", "lift"]].rename(columns={"low": "low_views", "high": "high_views"}))
        p["usual_views"], p["posts"] = o.usual, posts
        p["spend"] = p.posts * p.price
        # the plan's expected views: each creator's average times the posts they will probably publish, added up. On 24 past plans this was
        # closer to the real totals than the average of the simulation, which a few enormous imagined hits pull up.
        published = np.column_stack([np.zeros(len(o)), o[["p1", "p2", "p3"]].values.cumsum(1)])[np.arange(len(o)), p.posts.values]
        p["brings"] = p.expected * published
        res = dict(state=(r, o, v, posts, budget, limits, banned, style), style=style, total=total, table=p, picks=p[p.posts > 0].sort_values("spend", ascending=False), spent=int(p.spend.sum()), budget=budget,
                   expected=p.brings.sum(), low=np.quantile(total, .1), high=np.quantile(total, .9),
                   goal=goal, goal_chance=None if goal is None else float((total >= goal).mean()))
        if explain:
            res["reasons"] = explain_creators(p, self.agents.intel)
            res["rejected"] = self.rejected(r, o, v, posts, budget, limits, banned, style)
            others = {}
            for name, off in (("Influencer Intel", "intel"), ("Trend Scout", "trend"), ("Campaign Auditor", "auditor")):
                if off not in without:
                    o2 = self.outlook(r, (*without, off))
                    q = self.choose(r, self.values(o2), budget, limits, banned=banned)
                    others[name] = q if q is None or end is None else self.improve(r, o2, q, end, budget, limits, banned)
            why = dict(zip(res["rejected"].channel_id, res["rejected"].why))
            res["disagreements"] = disagreements.find(p.drop(index=list(banned)), others, why)
        return res

    def styles(self, r, budget=1_000_000, limits=LIMITS, banned=()):
        """The safe, balanced and bold plans, without their explanations."""
        out = {k: self.plan(r, budget, limits, banned=banned, explain=False, style=k) for k in STYLES}
        return None if out["balanced"] is None else out

    # ---- explaining it -----------------------------------------------------------------------------------------
    def why_not(self, c, r, o, v, posts, budget, limits, banned, style="balanced"):
        """Why one creator was left out, and what would bring them in."""
        worth = lambda q: sum(v[i, k - 1] for i, k in enumerate(q.values) if k)
        best, i = worth(posts), r.index.get_loc(c)
        if c in banned:
            why, change = "you removed this creator", "you allow them again"
        elif o.blocked[c]:
            why, change = f"the Auditor blocked them: {r.problem[c]} (trust {100 * r.trust[c]:.0f})", "a person checks the numbers and clears them"
        else:
            q = self.choose(r, v, budget, limits, must=c, banned=banned)
            if q is None:
                one = r.price[c] > limits["max_share"] * budget
                why = "one post costs more than the share of the budget allowed for one creator" if one else "no legal plan includes them"
                change = "the budget or the share limit goes up" if one else "the limits or the budget change"
            elif style != "balanced":
                end = STYLES[style]
                q = self.improve(r, o, q, end, budget, limits, banned, must=c, runs=2000)
                now, then = (np.quantile(self.simulate(o, z), end) for z in (posts, q))
                loss = 100 * (now - then) / now
                why = f"adding them would lower the plan's {CASE[style]} by about {loss:.1f}%" if loss >= .1 else f"adding them would not improve the plan's {CASE[style]}"
                change = "their views became higher or steadier" if style == "safe" else "their views became higher, or their big hits bigger"
            else:
                more = (best - worth(q)) / max(v[i, q[c] - 1], 1)
                why = f"adding them would cost the plan about {100 * (best - worth(q)) / best:.1f}% of its value"
                change = f"their expected views were about {100 * more:.0f}% higher"
            if q is not None:
                if r.subscribers[c] >= BIG and (r.subscribers[posts > 0] >= BIG).sum() >= limits["max_big"]:
                    why = f"only {limits['max_big']} creators with 10 lakh+ followers are allowed, and stronger ones took those places"
        return dict(channel_id=c, username=r.username[c], expected=o.expected[c], price=int(r.price[c]), why=why, would_change_if=change)

    def rejected(self, r, o, v, posts, budget, limits, banned, style="balanced", top=5):
        """The strongest creators left out."""
        order = r.index[np.argsort(-np.where(o.blocked, o.expected, v[:, 0]))]
        out = [self.why_not(c, r, o, v, posts, budget, limits, banned, style) for c in [c for c in order if posts[c] == 0][:top]]
        return pd.DataFrame(out, columns=["channel_id", "username", "expected", "price", "why", "would_change_if"])


def most_followed(r, budget=1_000_000, limits=LIMITS):
    """The rules' baseline: go down the list from most to least followed, one post each, up to three rounds."""
    posts, left = pd.Series(0, r.index), budget
    for _ in range(limits["max_posts"]):
        for c in r.subscribers.sort_values(ascending=False, kind="stable").index:
            price, big = r.price[c], r.subscribers >= BIG
            if price > left or (posts[c] + 1) * price > limits["max_share"] * budget:
                continue
            if big[c] and posts[c] == 0 and (posts[big] > 0).sum() >= limits["max_big"]:
                continue
            posts[c] += 1
            left -= price
    return posts


def show(p, title):
    if p is None:
        print("No plan fits these limits.")
        return
    f = lambda x: f"{x:,.0f}"
    print(f"\n{title}\nSpend: Rs {f(p['spent'])} of {f(p['budget'])}\n")
    for x in p["picks"].itertuples():
        print(f"{x.username}: {x.posts} post(s), Rs {f(x.spend)}")
        for why in p["reasons"][x.Index]:
            print(f"    - {why}")
    print(f"\nWhole plan: about {short(p['expected'])} views, 80% range {short(p['low'])} to {short(p['high'])}")
    if p["goal"]:
        print(f"Chance of passing {short(p['goal'])} views: {100 * p['goal_chance']:.0f}%")
    print("\nStrongest creators left out")
    for x in p["rejected"].itertuples():
        print(f"  {x.username}: {x.why}. Would change if {x.would_change_if}.")
    print("\nWhere the agents disagreed")
    if not len(p["disagreements"]):
        print("  Nowhere: no creator got a 'good' from one agent and a warning from another.")
    for x in p["disagreements"].itertuples():
        print(f"  {x.username}")
        for q in x.opinions:
            print(f"      {q['agent']}: {q['view']} ({q['evidence']})")
        print(f"      Settled: {x.settled}")
    print("\nThis is a recommendation. A person must approve it before any money is spent.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("--brief", default="headset", choices=list(BRIEFS))
    a.add_argument("--budget", type=int, default=1_000_000)
    a.add_argument("--goal", type=int)
    a.add_argument("--date", default="2026-03-06")
    a.add_argument("--style", default="balanced", choices=list(STYLES))
    a.add_argument("--without-creator", nargs="*", default=[])
    a = a.parse_args()
    if pd.Timestamp(a.date) > pd.Timestamp("2026-03-06"):
        raise SystemExit("Dates after 6 March 2026 would use the final test weeks.")
    from findings import DATE, load
    pl = Planner(load() if a.date == DATE else None)         # for the plan date the agents' findings are already saved
    t1 = time.time()
    r = pl.agents.report(a.date, pl.agents.who_fits(BRIEFS[a.brief], a.date))
    banned = r.index[r.username.str.lower().isin(["@" + x.lower().lstrip("@") for x in a.without_creator])]
    result = pl.plan(r, a.budget, goal=a.goal, banned=banned, style=a.style)
    t2 = time.time()
    pl.plan(r, a.budget - 100_000, goal=a.goal, banned=banned, style=a.style)
    t3 = time.time()
    show(result, f"{BRIEFS[a.brief]['brand']}, plan date {a.date}, {len(r)} creators considered")
    if a.date == DATE:
        speed = {"seconds for the agents to study every creator, once for a plan date": pl.agents.f["seconds"], "seconds for the first plan of a brief": round(t2 - t1, 1),
                 "seconds for a changed plan": round(t3 - t2, 1), "language model cost per plan (Rs)": 0}
        (HERE / "speed.json").write_text(json.dumps(speed, indent=2), encoding="utf-8")
    print(f"\nSpeed: first plan {t2 - t1:.1f}s, changed plan {t3 - t2:.1f}s. Language model cost: Rs 0 (not used here).")
