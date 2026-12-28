"""Finds where the agents really disagree about a creator, and records how the planner settled it.

Each agent gives one opinion, from fixed lines on its own numbers:
  Influencer Intel   good if a typical next Short should beat the usual by 10%, careful if it should fall 20% short
  Trend Scout        good if the creator's main topic should grow at least 5% faster than average, careful if 5% slower
  Campaign Auditor   good if trust is 50 or more, careful if below 50, blocks if below 10
A disagreement needs one "good" and one "careful" or "block" about the same creator.
"""
import numpy as np
import pandas as pd
from reasons import short

GOOD, CAREFUL, BLOCK, EVEN = "good", "careful", "block", "no strong view"


def opinions(x):
    m = np.exp(x.mid)
    intel = (GOOD if m >= 1.1 else CAREFUL if m <= .8 else EVEN, f"a typical next Short should get {m:.2f} times their usual views")
    g = np.exp(x.topic_growth)
    view = GOOD if x.topic_growth >= .05 else CAREFUL if x.topic_growth <= -.05 else EVEN
    trend = (view, f"their main topic '{x.main_topic}' should grow {g:.2f} times as fast as the average topic" if x.main_topic else "no clear topic")
    audit = (BLOCK if x.blocked else GOOD if x.trust >= .5 else CAREFUL,
             f"trust {100 * x.trust:.0f} of 100" + ("" if x.trust >= .5 else f", because {x.problem}"))
    return {"Influencer Intel": intel, "Trend Scout": trend, "Campaign Auditor": audit}


def find(p, others, left_out, more=4):
    """p: the plan table. others: {agent: posts per creator if that agent were ignored}. left_out: {channel_id: why}."""
    value = (p.expected / p.price).rank(ascending=False).astype(int)
    rows = []
    for c, x in p.iterrows():
        say = opinions(x)
        views = [v for v, _ in say.values()]
        if GOOD not in views or not {CAREFUL, BLOCK} & set(views):
            continue
        place = f"number {value[c]} of {len(p)} for views per rupee"
        if x.posts:
            text = f"Bought {x.posts} post{'s' if x.posts > 1 else ''}. The warnings are already counted in the expected {short(x.expected)} views a post, and they are still {place}."
        elif x.blocked:
            text = "Not bought. Trust is below the blocking line of 10, so a person must check the numbers first."
        elif c in left_out:
            text = f"Not bought: {left_out[c]}. They are {place}."
        else:
            text = f"Not bought. They are {place}, and others give more for the money."
        effect = []
        for agent, posts in others.items():
            if posts is not None and posts[c] != x.posts:
                n = posts[c]
                effect.append(f"without {agent} the plan would buy {n or 'no'} post{'' if n == 1 else 's'} from them")
        if effect:
            text += " This changed the plan: " + "; ".join(effect) + "."
        rows.append(dict(channel_id=c, username=x.username, posts=int(x.posts), value_rank=int(value[c]), changed_plan=bool(effect),
                         opinions=[dict(agent=a, view=v, evidence=e) for a, (v, e) in say.items()], settled=text))
    d = pd.DataFrame(rows, columns=["channel_id", "username", "posts", "value_rank", "changed_plan", "opinions", "settled"])
    bought = d[d.posts > 0]
    rest = d[d.posts == 0].sort_values(["changed_plan", "value_rank"], ascending=[False, True]).head(more)
    return pd.concat([bought, rest], ignore_index=True)
