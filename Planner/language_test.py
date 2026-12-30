"""Tests the real language model on messages, briefs and facts written for this test.

Run:  python language_test.py                       uses the address the app remembers (App/settings.json)
      python language_test.py --model-at 192.168.1.25
      python language_test.py --model-at online      the main model of the online copy (10 to 15 minutes, because the free plan is limited)
Makes: language_results.json (about 2 to 5 minutes), or language_results_online.json

Reading: did it understand? Writing: how often was its first wording free of invented numbers and names?
The cases were written by the builder, so a good score here is a check, not proof for every message.
"""
import argparse
import json
from types import SimpleNamespace as Row

import pandas as pd

import language as lang
from agents import HERE, ROOT
from brand_fit import BRIEFS  # noqa: F401  (also puts Trend_Scout on the path)
from topics import TOPICS

NOW = 1_000_000
CASES = [("Cut the budget to ₹6,00,000", dict(budget=600_000)), ("make it 7.5 lakh, remove MrWhoseTheBoss and I want at least 6 creators", dict(budget=750_000, remove=["@MrWhoseTheBoss"], limits=dict(min_creators=6))),
         ("Why not this creator? LinusTechTips", dict(kind="question", about=["@LinusTechTips"])), ("why did you pick techmasterhq", dict(kind="question", about=["@techmasterhq"])),
         ("My boss is nervous, make the plan safer", dict(style="safe")), ("we can take more risk", dict(style="bold")), ("reduce spending by 20%", dict(budget=800_000)),
         ("we got 2 lakh more", dict(budget=1_200_000)), ("use only one big creator with over 10 lakh followers", dict(limits=dict(max_big=1))),
         ("No single creator should get more than 25% of the money", dict(limits=dict(max_share=.25))), ("max 2 posts per creator please", dict(limits=dict(max_posts=2))),
         ("I don't like Zelta, take them out", dict(remove=["@Zelta."])), ("How risky is this plan?", dict(kind="question")), ("What is the chance of getting 3 crore views?", dict(kind="question")),
         ("is techmasterhq better than Dream?", dict(kind="question", about=["@techmasterhq", "@Dream"])), ("what if we only had 5 lakh", dict(budget=500_000)),
         ("These posts will be marked as sponsored", dict(sponsored=True)), ("budget six lakh and at least five creators", dict(budget=600_000, limits=dict(min_creators=5))),
         ("What is the capital of France?", dict(kind="other")), ("budget ko 8 lakh kar do", dict(budget=800_000))]
CASES += [("Drop gamermimik", dict(remove=["@gamermimik"])), ("we only have 4.5 lakh now", dict(budget=450_000)), ("give me one more lakh of budget", dict(budget=1_100_000)),
         ("Go for a gamble this time", dict(style="bold")), ("I need 8 creators minimum", dict(limits=dict(min_creators=8))), ("not more than one mega channel", dict(limits=dict(max_big=1))),
         ("Is 6 lakh enough?", dict(kind="question")), ("Tell me about gamermimik", dict(kind="question", about=["@gamermimik"])), ("trim the budget by 1.5 lakh and drop Dream", dict(budget=850_000, remove=["@Dream"])),
         ("one post per creator, no repeats", dict(limits=dict(max_posts=1))), ("Every video must be disclosed as an advertisement", dict(sponsored=True)), ("write me a poem about rain", dict(kind="other"))]
# written after the instructions were improved on the messages above, so these are the fairer test
FRESH = [("increase the budget by two lakh", dict(budget=1_200_000)), ("Not Dream please, he is too expensive", dict(remove=["@Dream"])), ("Finance approved only 6.5L", dict(budget=650_000)),
         ("Who gives the best value for money?", dict(kind="question")), ("I want a careful plan, nothing risky", dict(style="safe")), ("spread it over 7 creators or more", dict(limits=dict(min_creators=7))),
         ("How many views will gamermimik bring?", dict(kind="question", about=["@gamermimik"])), ("What will the weather be tomorrow?", dict(kind="other")),
         ("Nobody should get above 20% of the budget", dict(limits=dict(max_share=.20))), ("slash it to 4 lakh and take out techmasterhq", dict(budget=400_000, remove=["@techmasterhq"]))]
READ = [("We are launching a cricket bat for teenagers. Rs 6 lakh to spend, at least 5 creators. Stay away from betting.", dict(budget=600_000, min=5, topic="cricket", category="Sports", avoid="betting")),
        ("Our lipstick is for college students who love makeup tutorials. Budget 12 lakh. No surgery videos please.", dict(budget=1_200_000, topic="makeup", category="Beauty / Fashion", avoid="surgery")),
        ("Dog food brand, we want pet owners to know us, 9 lakh, not more than 2 posts from anyone.", dict(budget=900_000, topic="dogs", category="Animals", avoid=None)),
        ("New instant noodles. Goal is trial among hostel students. Budget Rs 7,50,000.", dict(budget=750_000, topic="recipes", category="Food / Cooking", avoid=None)),
        ("We make budget smartphones for first-time buyers in small towns. 10 lakh, minimum 4 creators, nothing about gambling.", dict(budget=1_000_000, min=4, topic="smartphones", category="Tech / Gaming", avoid="gambling")),
        ("A gym wear brand wants sales from people who work out daily. Spend 5 lakh. Do not show us near steroids.", dict(budget=500_000, topic="gym and workouts", category="Fitness / Health / Medical", avoid="steroids"))]
CATEGORIES = ["Tech / Gaming", "Beauty / Fashion", "Food / Cooking", "Fitness / Health / Medical", "Lifestyle / Vlog", "Comedy / Entertainment", "Science / Education",
              "Sports", "DIY / Art / Craft", "Challenges / Pranks / Family", "Animation", "Animals"]
PLAN = ["The plan spends Rs 996,000 of a budget of Rs 1,000,000 on 5 creators. Rs 4,000 is left over.", "Expected total: 4.62 crore views. Likely range: 1.57 crore to 8.61 crore views (8 of 10 simulated campaigns).", "Risk choice: balanced.", "The creator expected to bring the most views: @techmasterhq.", "The creator whose views are hardest to predict: @gamermimik.",
        "Bought: @techmasterhq, 1 post for Rs 300,000, 2.33 crore views expected a post, trust 88 of 100.", "Bought: @gamermimik, 2 posts for Rs 240,000, 35.9 lakh views expected a post, trust 87 of 100.",
        "Left out: @Dream, because only 2 creators with 10 lakh+ followers are allowed, and stronger ones took those places."]
ADS = "If posts are labelled as ads, expect about 35% fewer views: about 3.00 crore in total instead of 4.62 crore."
CHANCE = "Chance of passing 5 crore views: 29%."
WRITE = ["How risky is this plan?", "Why not @Dream?", "Can you promise me 5 crore views?", "What happens if the posts are marked as ads?", "Which creator matters most?", "How much money is left?"]
SETTLE = [("fake-looking numbers", 3, 1.25, .22, .06, "ask a person"), ("slow topic, all else good", 2, 1.15, .95, -.10, "buy"), ("small fall, good trust", 3, .75, .90, .08, "buy"), ("blocked", 0, 1.40, .04, .10, "ask a person")]


def same(got, want):
    base = dict(kind="change", budget=None, limits={}, style=None, remove=[], sponsored=None)
    if want.get("kind", "change") != "change":
        base = dict(about=[]) if "about" in want else {}
    return all(sorted(got[k]) == sorted(v) if isinstance(v, list) else got[k] == v for k, v in {**base, **want}.items())


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model-at")
    a = a.parse_args()
    lm = lang.connect(a.model_at)
    online = isinstance(lm, lang.OnlineModel)
    if online:
        lm = lang.OnlineModel(models=lang.ONLINE[:1], patient=True)          # only the main model, so the score belongs to it
    print(f"{lm.name} at {lm.at}\n\n1. Understanding messages", flush=True)
    names = pd.read_csv(ROOT / "Data" / "creators.csv", encoding="utf-8-sig").username.tolist()
    right, costs, wrong = [0, 0], [], []
    for n, (text, want) in enumerate(CASES + FRESH):
        if n == len(CASES):
            print("  -- new messages", flush=True)
        got, cost = lang.read_message(lm, text, names, NOW)
        ok = same(got, want)
        right[n >= len(CASES)] += ok
        costs.append(cost)
        print(f"  {'ok   ' if ok else 'WRONG'} {cost['seconds']:5.1f}s  {text}" + ("" if ok else f"\n        wanted {want}\n        got    {got}"), flush=True)
        if not ok:
            wrong.append(dict(message=text, wanted=want, got=got))
    print("\n2. Reading briefs", flush=True)
    briefs = 0
    for text, want in READ:
        got, cost = lang.read_brief(lm, text, CATEGORIES, sorted(TOPICS))
        ok = (got["budget"] == want["budget"] and want["topic"] in got["topics"] and want["category"] in got["categories"] and got["limits"].get("min_creators") == want.get("min")
              and got["avoid"] == (want["avoid"] or "") and len(got["topics"]) <= 6)
        briefs += ok
        costs.append(cost)
        print(f"  {'ok   ' if ok else 'WRONG'} {cost['seconds']:5.1f}s  {text}\n        {got}", flush=True)
        if not ok:
            wrong.append(dict(brief=text, wanted=want, got=got))
    print("\n3. Answering from facts", flush=True)
    clean, times = 0, []
    for q in WRITE:
        facts = PLAN + [ADS] * ("ads" in q) + [CHANCE] * ("5 crore" in q)
        facts = [x for x in PLAN if "@Dream" in x] if "@Dream" in q else facts
        first, _ = lm.ask(lang.ANSWER, "Facts:\n" + "\n".join(facts) + f"\n\nMessage: {q}", longest=220)
        bad = lang.invented(first, "\n".join(facts) + q)
        clean += not bad
        text, by, cost = lang.write(lm, lang.ANSWER, facts, f"Message: {q}", "(plain figures)")
        times.append(cost)
        print(f"  {'ok   ' if not bad else 'CAUGHT'} {cost['seconds']:5.1f}s  {q}\n        {text}" + (f"\n        first try used {bad}" if bad else ""), flush=True)
    print("\n4. Settling disagreements", flush=True)
    settled = 0
    for name, posts, m, trust, growth, want in SETTLE:
        view = lambda good, bad: "good" if good else "careful" if bad else "no strong view"
        d = Row(username="@example", settled=f"{'Bought ' + str(posts) + ' posts' if posts else 'Not bought. Trust is below the blocking line of 10'}.", opinions=[
            dict(agent="Influencer Intel", view=view(m >= 1.1, m <= .8), evidence=f"a typical next Short should get {m:.2f} times their usual views"),
            dict(agent="Trend Scout", view=view(growth >= .05, growth <= -.05), evidence=f"their main topic 'gadgets' should grow {1 + growth:.2f} times as fast as the average topic"),
            dict(agent="Campaign Auditor", view="block" if trust < .1 else view(trust >= .5, True), evidence=f"trust {100 * trust:.0f} of 100" + ("" if trust >= .5 else ", because views jump for two weeks but likes do not"))])
        x = Row(price=40_000, expected=310_000., low_views=21_000., high_views=960_000., blocked=trust < .1, posts=posts, trust=trust)
        r = lang.settle(lm, d, x, 7, 70)
        ok = r["by_model"] and (r["decision"] == want or (want == "ask a person" and r["decision"] == "leave out"))
        settled += ok
        times.append(dict(seconds=r["seconds"], tokens=r["tokens"]))
        print(f"  {'ok   ' if ok else 'WRONG'} {r['seconds']:5.1f}s  {name}{'' if r['by_model'] else ' (its wording failed the check, so the fixed rule decided)'}: {r['decision']}, by {r['decided_by']}. {r['reason']}", flush=True)
    c = lang.add(*costs, *times)
    out = {"model": lm.name, "messages understood": f"{right[0]} of {len(CASES)}", "new messages understood": f"{right[1]} of {len(FRESH)}", "briefs read": f"{briefs} of {len(READ)}",
           "answers with no invented number or name on the first try": f"{clean} of {len(WRITE)}", "disagreements settled as expected": f"{settled} of {len(SETTLE)}",
           "seconds to read a message": round(sum(x["seconds"] for x in costs[:len(CASES + FRESH)]) / len(CASES + FRESH), 1), "tokens used in this test": c["tokens"], "cost in Rs": 0, "mistakes": wrong}
    (HERE / ("language_results_online.json" if online else "language_results.json")).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n" + "\n".join(f"{k}: {v}" for k, v in out.items() if k != "mistakes"))


if __name__ == "__main__":
    try:
        main()
    except lang.ModelAway as e:
        raise SystemExit(str(e))
