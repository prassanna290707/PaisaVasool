"""Plain-language reasons for each creator. Every number comes from the data, a trained model or the planner."""
import numpy as np
import pandas as pd

# which clues belong together, so a reason can be given in everyday words
GROUPS = {
    "recent form": ["last1", "last3", "last5", "mean10", "max10", "min10", "slope", "med30", "mean30"],
    "longer record": ["med90", "mean90", "q20", "q80", "history"],
    "steadiness": ["std10", "std30", "std90"],
    "audience reaction": ["like_rate", "comment_rate"],
    "posting habit": ["posts_28d", "days_since_allowed"],
    "type of channel": ["topics", "usual"],
}


def short(n):
    """2.33 crore, 35.9 lakh or 43,200"""
    if n >= 9_950_000:
        return f"{n / 1e7:.2f} crore"
    return f"{n / 1e5:.1f} lakh" if n >= 99_500 else f"{round(n, -2 if n >= 1000 else 0):,.0f}"


def _evidence(group, x):
    times = lambda v: f"{np.exp(v):.1f} times their usual"
    if group == "recent form":
        return f"their last 5 Shorts got about {times(x.last5)}, and the typical one of their last 30 got {times(x.med30)}"
    if group == "longer record":
        return f"the typical one of their last 90 Shorts got {times(x.med90)}, and 1 in 5 got more than {times(x.q80)}"
    if group == "steadiness":
        swing = np.exp(x.std30)
        return f"their Shorts usually land within {swing:.1f} times above or below their average"
    if group == "audience reaction":
        if np.isnan(x.like_rate):
            return "how often viewers like and comment"
        return f"about {100 * np.exp(x.like_rate):.1f} likes for every 100 views"
    if group == "posting habit":
        return f"they posted {int(x.recent_posts)} Shorts in the last 28 days"
    return f"what is normal for {x.topics} channels of this size"


def model_reasons(r, intel):
    """What pushed Influencer Intel's prediction up or down, from LightGBM's own contribution scores."""
    m = intel["plan"]
    x = r[m["clues"]].copy()
    x["topics"] = pd.Categorical(x.topics, intel["topics"])
    c = pd.DataFrame(m["middle"].predict(x, pred_contrib=True)[:, :-1], index=r.index, columns=m["clues"])
    known = set(sum(GROUPS.values(), []))
    out = pd.DataFrame({g: c[[k for k in names if k in c]].sum(axis=1) for g, names in GROUPS.items()})
    out["other"] = c[[k for k in c if k not in known]].sum(axis=1)
    return out


def explain(p, intel):
    """p: the plan table. intel: the model, or its saved pushes. Returns {channel_id: [reasons]} for every creator in it."""
    push = intel.loc[p.index] if isinstance(intel, pd.DataFrame) else model_reasons(p, intel)
    value = p.expected / p.price
    rank = value.rank(ascending=False).astype(int)
    width = np.log(p.high_views / p.low_views)
    out = {}
    for c, x in p.iterrows():
        why = [f"Value: {short(x.expected)} views a post on average for Rs {x.price:,.0f}, which is {value[c]:,.1f} views per rupee "
               f"(number {rank[c]} of {len(p)}). A typical post gets less, about {short(np.exp(x.mid + x.usual) * x.lift)}, because a few big hits lift the average"]
        g = push.loc[c].drop("other")
        for name in g.abs().nlargest(2).index:
            if abs(g[name]) >= .02:
                way = "raises" if g[name] > 0 else "lowers"
                why.append(f"Influencer Intel: {name} {way} the prediction by {100 * abs(np.exp(g[name]) - 1):.0f}% ({_evidence(name, x)})")
        level = "steadier than most" if width[c] < width.quantile(1 / 3) else "jumpier than most" if width[c] > width.quantile(2 / 3) else "about average"
        why.append(f"Risk: {level}; 8 in 10 Shorts should land between {short(x.low_views)} and {short(x.high_views)} views")
        if x.main_topic:
            word = "faster" if x.topic_growth > .05 else "slower" if x.topic_growth < -.05 else "about as fast"
            tail = "as" if word.startswith("about") else "than"
            why.append(f"Trend Scout: '{x.main_topic}' should grow {word} {tail} the average topic; trends change their expected views by {100 * (x.lift - 1):+.0f}%")
        note = "no strong warning signs" if x.trust >= .5 else f"check this first: {x.problem}"
        why.append(f"Campaign Auditor: trust {100 * x.trust:.0f} of 100, {note}; {100 * x.fit:.0f}% of recent Shorts match the brief")
        out[c] = why
    return out
