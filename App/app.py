"""PaisaVasool app.

Run:  python app.py                              then open http://127.0.0.1:8000 (it opens by itself)
      python app.py --model-at 192.168.1.25      the language model runs in Ollama on another laptop (remembered next time)
      python app.py --model-at 127.0.0.1         the language model runs on this laptop
      python app.py --model-at online            open models on Groq's free plan (needs GROQ_API_KEY in the .env file)
Without a language model the plan still works. Only the typed questions and briefs stop.

The page is in web/dist, already built. Its source is in web/src.
"""
import argparse
import datetime as dt
import json
import re
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Planner"))
from planner import BIG, LIMITS, STYLES, Planner  # noqa: E402
from brand_fit import BRIEFS  # noqa: E402
from findings import DATE, load  # noqa: E402
import language as lang  # noqa: E402
from reasons import short  # noqa: E402
from topics import TOPICS  # noqa: E402

ENOUGH = 8                    # with fewer creators than this, a brief of your own is widened
SAMPLES = {
    "headset": dict(goal="Launch awareness", audience="Students", avoid_note="Violent or adult content"),
    "sunscreen": dict(goal="Reach first-time buyers", audience="Ages 18 to 30", avoid_note="Medical claims"),
    "protein": dict(goal="Repeat purchase", audience="Working adults", avoid_note="Extreme dieting"),
}


class Brief(BaseModel):
    sample: Literal["headset", "sunscreen", "protein"] | None = None
    brand: str = Field("", max_length=80)
    goal: str = Field("", max_length=120)
    audience: str = Field("", max_length=120)
    categories: list[str] = []
    topics: list[str] = []
    avoid: str = Field("", max_length=300)


class Limits(BaseModel):
    min_creators: int = Field(LIMITS["min_creators"], ge=1, le=12)
    max_big: int = Field(LIMITS["max_big"], ge=0, le=6)
    max_posts: int = Field(LIMITS["max_posts"], ge=1, le=3)
    max_share: float = Field(LIMITS["max_share"], ge=.05, le=1)


class Ask(BaseModel):
    brief: Brief
    budget: int = Field(1_000_000, ge=5_000, le=100_000_000)
    limits: Limits = Limits()
    banned: list[str] = []
    style: Literal["safe", "balanced", "bold"] = "balanced"
    sponsored: bool = False          # the posts will be labelled ads: a warning only, it never changes the picks


class AskWhy(Ask):
    creator: str = Field(max_length=100)


class Last(BaseModel):
    question: str = Field("", max_length=600)
    answer: str = Field("", max_length=2000)


class Message(Ask):
    message: str = Field(min_length=2, max_length=600)
    last: Last | None = None


class BriefText(BaseModel):
    text: str = Field(min_length=10, max_length=2000)


class Approval(Ask):
    decisions: list[dict] = Field([], max_length=20)          # what the language model decided, and what the manager did
    approved_by: str = Field(min_length=1, max_length=80)
    note: str = Field("", max_length=500)


MEMORY = HERE / "settings.json"          # where the language model is
settings = json.loads(MEMORY.read_text(encoding="utf-8")) if MEMORY.exists() else {}


class Desk:
    """Keeps the planner in memory, and remembers what the agents said about each brief."""
    def __init__(self):
        self.lock, self.planner, self.reports = threading.Lock(), None, {}
        self.compared, self.plans, self.rulings = {}, {}, {}
        self.lm = lang.model_at(settings.get("model_at", "127.0.0.1"), settings.get("model", lang.MODEL))

    def warm_up(self):
        with self.lock:
            if self.planner is None:
                self.planner = Planner(load())
        self.report(Brief(sample="headset"))

    def report(self, b):
        if b.sample:
            brief = BRIEFS[b.sample]
        else:
            if not b.categories or not b.topics:
                raise HTTPException(422, "Choose at least one channel category and one topic.")
            bad = [t for t in b.topics if t not in TOPICS]
            if bad:
                raise HTTPException(422, "Unknown topics: " + ", ".join(bad))
            brief = dict(brand=b.brand or "Your brand", categories=b.categories, topics=b.topics, extra="",
                         avoid=" ".join(b.avoid.lower().replace(",", " ").split()))
        key = json.dumps(brief, sort_keys=True)
        with self.lock:
            if self.planner is None:
                self.planner = Planner(load())
            if key not in self.reports:
                fits = self.planner.agents.who_fits(brief, DATE)
                r, close = self.planner.agents.report(DATE, fits), None
                if not b.sample and len(r) < ENOUGH:           # a narrow brief: look at the whole channel category, and say so
                    close, fits = len(r), self.planner.agents.who_fits(brief, DATE, wider=True)
                    r = self.planner.agents.report(DATE, fits)
                if not len(r):
                    raise HTTPException(422, "No creator in the data fits this brief. Add more channel categories or topics.")
                self.reports[key] = (dict(brief, close=close), fits, r)
        return self.reports[key]

    def plan(self, a):
        """The plan for these settings. The last few are kept, so a question about a plan does not make it again."""
        key = json.dumps([a.brief.model_dump(), a.budget, a.limits.model_dump(), sorted(a.banned), a.style], sort_keys=True)
        if key not in self.plans:
            if len(self.plans) >= 12:
                self.plans.pop(next(iter(self.plans)), None)
            t = time.time()
            made = self.make(a)
            made[2]["seconds"] = time.time() - t
            self.plans[key] = made
        return self.plans[key]

    def make(self, a):
        brief, fits, r = self.report(a.brief)
        banned = r.index[r.username.isin(a.banned)]
        limits = a.limits.model_dump()
        left = len(r) - len(banned)
        if left < limits["min_creators"]:
            raise HTTPException(422, f"Only {left} creators fit this brief and posted 3 or more Shorts in the last 28 days, but the plan "
                                     f"needs {limits['min_creators']}. Add topics or lower the minimum.")
        p = self.planner.plan(r, a.budget, limits=limits, banned=banned, style=a.style)
        if p is None:
            raise HTTPException(422, f"{left} creators fit this brief, but no plan fits the limits. One post costs up to Rs 3,00,000 for the biggest creators. Raise the budget, lower the minimum number of creators, or allow a bigger share for one creator.")
        p["styles"] = self.compare(r, a, limits, banned)
        return brief, fits, p

    def compare(self, r, a, limits, banned):
        """The three risk choices in short, for the cards that sit side by side."""
        key = json.dumps([a.brief.model_dump(), a.budget, limits, sorted(banned)], sort_keys=True)
        if key not in self.compared:
            if len(self.compared) > 200:
                self.compared.clear()
            s = self.planner.styles(r, a.budget, limits, banned)
            self.compared[key] = [dict(id=k, low=num(q["low"]), middle=num(np.median(q["total"])), high=num(q["high"]), spent=q["spent"],
                                       same=k != "balanced" and q["style"] == "balanced") for k, q in ((k, s[k]) for k in STYLES)]
        return self.compared[key]


desk, app = Desk(), FastAPI(title="PaisaVasool")
num = lambda x: None if x is None or not np.isfinite(x) else round(float(x))


def creator(x, rank):
    return dict(username=x.username, url=f"https://www.youtube.com/{x.username}", category=x.topics, subscribers=int(x.subscribers),
                price=int(x.price), posts=int(x.posts), spend=int(x.spend), usual=num(x.usual_views), expected=num(x.expected),
                typical=num(np.exp(x.mid + x.usual) * x.lift), low=num(x.low_views), high=num(x.high_views), trust=round(100 * x.trust),
                problem=x.problem if x.trust < .5 else "", main_topic=x.main_topic, fit=round(100 * x.fit), value_rank=int(rank))


def to_json(brief, fits, p):
    t = p["table"]
    rank = (t.expected / t.price).rank(ascending=False).astype(int)
    q = np.quantile(p["total"], np.linspace(0, 1, 201))
    return dict(
        brand=brief["brand"], date=DATE, budget=p["budget"], spent=p["spent"], expected=num(p["expected"]), low=num(p["low"]),
        high=num(p["high"]), middle=num(np.median(p["total"])), quantiles=[num(x) for x in q],
        close_matches=brief.get("close"), style=p["style"], styles=p["styles"], fits=len(fits), considered=len(t), seconds=round(p["seconds"], 1), language_model_cost=0,
        picks=[dict(creator(x, rank[c]), reasons=p["reasons"][c]) for c, x in p["picks"].iterrows()],
        left_out=[dict(username=x.username, expected=num(x.expected), price=int(x.price), why=x.why, would_change_if=x.would_change_if)
                  for x in p["rejected"].itertuples()],
        disagreements=[dict(username=x.username, posts=int(x.posts), changed_plan=bool(x.changed_plan), opinions=x.opinions, settled=x.settled)
                       for x in p["disagreements"].itertuples()],
        creators=sorted(t.username))


def saved(name):
    p = HERE.parent / "Planner" / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


CATEGORIES = ["Tech / Gaming", "Beauty / Fashion", "Food / Cooking", "Fitness / Health / Medical", "Lifestyle / Vlog", "Comedy / Entertainment",
              "Science / Education", "Sports", "DIY / Art / Craft", "Challenges / Pranks / Family", "Animation", "Animals"]


@app.get("/api/options")
def options():
    samples = [dict(id=k, brand=v["brand"], topics=v["topics"], categories=v["categories"], **SAMPLES[k]) for k, v in BRIEFS.items()]
    past, wide, track, proof = saved("plan_results_headset.json"), saved("range_results.json"), None, None
    if wide:
        proof = dict(plans=wide["plans"], inside=wide["planner's 80% range, inside"], left_out=wide["width chosen without the tested date, inside"])
    if past:
        t = past["total views"]
        track = dict(ours=t["our plan"], most_followed=t["most followed"], plain=t["planner baseline"], dates=len(past["views by date"]))
    return dict(samples=samples, track=track, topics=sorted(TOPICS), categories=CATEGORIES, limits=LIMITS, date=DATE, big=BIG, ready=bool(desk.reports), sponsored=saved("sponsored_effect.json"), range=proof)


@app.post("/api/plan")
def make_plan(a: Ask):
    return to_json(*desk.plan(a))


@app.post("/api/why")
def why(a: AskWhy):
    """Why is this creator in or out of the plan?"""
    name = "@" + a.creator.strip().lstrip("@").lower()
    brief, fits, p = desk.plan(a)
    t = p["table"]
    hit = t.index[t.username.str.lower() == name]
    if len(hit):
        c, x = hit[0], t.loc[hit[0]]
        info = creator(x, (t.expected / t.price).rank(ascending=False)[c])
        if x.posts:
            return dict(status="in", **info, reasons=p["reasons"][c])
        n = desk.planner.why_not(c, *p["state"])
        return dict(status="out", **info, reasons=p["reasons"][c], why=n["why"], would_change_if=n["would_change_if"])
    ag = desk.planner.agents
    known = ag.creators.index[ag.creators.username.str.lower() == name]
    if not len(known):
        return dict(status="unknown", username=a.creator, why="this creator is not in the data")
    c = known[0]
    if c not in ag.by_creator:
        return dict(status="unknown", username=ag.creators.username[c], why="this creator is kept aside for the final test")
    if c not in fits.index:
        return dict(status="unfit", username=ag.creators.username[c], why="their recent Shorts do not match this brief closely enough")
    return dict(status="unfit", username=ag.creators.username[c], why="they posted fewer than 3 Shorts in the 28 days before the plan date")


@app.exception_handler(lang.ModelAway)
def model_away(_, e):
    return JSONResponse({"detail": str(e)}, 503)


@app.get("/api/language")
def language():
    """Is the language model there?"""
    try:
        desk.lm.ready()
        return dict(ready=True, name=desk.lm.name, problem="", online=isinstance(desk.lm, lang.OnlineModel))
    except lang.ModelAway as e:
        return dict(ready=False, name=desk.lm.name, problem=str(e), online=isinstance(desk.lm, lang.OnlineModel))


@app.post("/api/brief")
def read_brief(a: BriefText):
    """Fill in the brief form from plain language. The manager checks it before a plan is made."""
    found, cost = lang.read_brief(desk.lm, a.text, CATEGORIES, sorted(TOPICS))
    if found["budget"] is not None and not 5_000 <= found["budget"] <= 100_000_000:
        found["budget"] = None
    return dict(found, **cost)


@app.post("/api/ask")
def ask(a: Message):
    """Answer the manager, and change the plan when asked."""
    brief, fits, p = desk.plan(a)
    names = list(desk.planner.agents.creators.username)
    want, cost = lang.read_message(desk.lm, a.message, names, a.budget, a.last.model_dump() if a.last else None)
    reply = lambda text, by=False, facts=(), change=None, c=cost: dict(answer=text, by_model=by, facts=list(facts), change=change, **c)
    if want["kind"] == "other":
        return reply("I can only help with this campaign. Ask why a creator is in or out, or tell me a new budget, limit, risk level or creator to remove.")
    if want["lost"] and not (want["about"] or want["remove"] or want["bring_back"]):
        return reply(f"I could not find {', '.join(want['lost'])} in the data. Check the spelling, or copy the @name from the plan.")

    if want["kind"] == "change":
        new, did = a.model_copy(deep=True), []
        if want["budget"] is not None and want["budget"] != a.budget:
            if not 5_000 <= want["budget"] <= 100_000_000:
                return reply("The budget must be between Rs 5,000 and Rs 10,00,00,000. I did not change the plan.")
            new.budget = want["budget"]
            did.append(f"budget from Rs {a.budget:,} to Rs {new.budget:,}")
        words = dict(min_creators="at least {} creators", max_big="at most {} creators with 10 lakh+ followers", max_posts="at most {} posts from one creator",
                     max_share="at most {}% of the budget for one creator")
        for k, v in want["limits"].items():
            if v != getattr(a.limits, k):
                setattr(new.limits, k, v)
                did.append(words[k].format(round(100 * v) if k == "max_share" else v))
        if want["style"] and want["style"] != a.style:
            new.style = want["style"]
            did.append(f"risk choice from {a.style} to {new.style}")
        for u in want["remove"]:
            if u not in new.banned and u in set(p["table"].username):
                new.banned.append(u)
                did.append(f"{u} removed")
        for u in want["bring_back"]:
            if u in new.banned:
                new.banned.remove(u)
                did.append(f"{u} allowed again")
        if want["sponsored"] is not None and want["sponsored"] != a.sponsored:
            new.sponsored = want["sponsored"]
            did.append("figures shown for posts labelled as ads" if new.sponsored else "figures shown for normal posts")
        if did:
            try:
                q = desk.plan(new)[2]
            except HTTPException as e:
                return reply(f"I did not change the plan. {e.detail}")
            facts = lang.compare_facts(p, q, did)
            ad = saved("sponsored_effect.json")
            if new.sponsored and ad:
                facts.append(f"These totals are for normal posts. Labelled ads got about {round(100 * (1 - ad['times_normal']))}% fewer views in our data, and the page now shows the lower figures.")
            text, by, more = lang.write(desk.lm, lang.ANSWER + " Say what changed, what it did to the expected views, and who left or joined.", facts, f"Message: {a.message}", " ".join(facts))
            change = dict(budget=new.budget, limits=new.limits.model_dump(), banned=new.banned, sponsored=new.sponsored, style=new.style)
            return reply(text, by, facts, change, lang.add(cost, more))
        if not (want["about"] or want["remove"]):
            return reply("The plan already matches that, or I did not understand the change. Try: cut the budget to 6 lakh, remove a creator, or make it safer.")

    named = want["about"] + want["remove"]
    facts = [] if named else lang.plan_facts(p)          # about one creator, only the facts about that creator
    for u in dict.fromkeys(named):
        w = why(AskWhy(**a.model_dump(exclude={"message", "last"}), creator=u))
        if w["status"] == "in":
            facts.append(f"{u} is in the plan because: " + ". ".join(w["reasons"]) + ".")
        elif w["status"] == "out":
            facts.append(f"{u} is not in the plan because {w['why']}. They would join if {w['would_change_if']}. About {u}: " + ". ".join(w["reasons"]) + ".")
        else:
            facts.append(f"{u} is not in the plan because {w['why']}.")
    if not named:
        facts += [f"Left out: {x.username}, because {x.why}." for x in p["rejected"].itertuples()]
        names3 = dict(safe="Safe", balanced="Balanced", bold="Bold")
        facts += [f"{names3[s['id']]} plan: bad case {short(s['low'])}, middle {short(s['middle'])}, great case {short(s['high'])} views." for s in p["styles"]]
        ad = saved("sponsored_effect.json")
        if ad and re.search(r"\bads?\b|sponsor|label|promot|advert", a.message.lower()):
            facts.append(f"If posts are labelled as ads, expect about {round(100 * (1 - ad['times_normal']))}% fewer views: about {short(p['expected'] * ad['times_normal'])} in total "
                         f"instead of {short(p['expected'])}.")
    facts += lang.chance_facts(p, a.message)
    extra = f"I could not find {', '.join(want['lost'])} in the data. " if want["lost"] else ""
    plain = extra + " ".join(facts if named else facts[:3])
    text, by, more = lang.write(desk.lm, lang.ANSWER, facts, f"Message: {a.message}", plain)
    return reply(extra + text if by else text, by, facts, None, lang.add(cost, more))


@app.post("/api/settle")
def settle(a: AskWhy):
    """The language model weighs one disagreement, decides and records why."""
    brief, fits, p = desk.plan(a)
    d = p["disagreements"]
    d = d[d.username == a.creator]
    if not len(d):
        raise HTTPException(404, "The agents do not disagree about this creator.")
    d, t = d.iloc[0], p["table"]
    key = json.dumps([brief["brand"], d.username, d.settled, int(d.posts), d.opinions], default=str)
    if key not in desk.rulings:
        rank = (t.expected / t.price).rank(ascending=False).astype(int)
        desk.rulings[key] = lang.settle(desk.lm, d, t.loc[d.channel_id], rank[d.channel_id], len(t))
    return desk.rulings[key]


@app.post("/api/approve")
def approve(a: Approval):
    """Record that a person approved the plan. No money is moved."""
    brief, fits, p = desk.plan(a)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5.5)))          # Indian time
    path = HERE / "approvals" / f"plan_{now:%Y%m%d_%H%M%S}.json"
    record = dict(approved_by=a.approved_by, approved_at=now.isoformat(timespec="seconds"), note=a.note, limits=a.limits.model_dump(),
                  removed_creators=a.banned, risk_choice=a.style, posts_are_labelled_ads=a.sponsored,
                  labelled_ad_effect=saved("sponsored_effect.json") if a.sponsored else None, language_model=dict(name=desk.lm.name, decisions=a.decisions), plan=to_json(brief, fits, p))
    try:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:                          # the online copy cannot keep files, so the manager gets the record as a download
        return dict(saved=path.name, approved_at=record["approved_at"], record=record)
    return dict(saved=path.name, approved_at=record["approved_at"], record=None)


app.mount("/", StaticFiles(directory=HERE / "web" / "dist", html=True, check_dir=False))

if __name__ == "__main__":
    import uvicorn
    c = argparse.ArgumentParser()
    c.add_argument("--model-at", help="address of the computer that runs Ollama, or: online")
    c.add_argument("--model", help="name of the model in Ollama")
    c = c.parse_args()
    settings.update({k: v for k, v in dict(model_at=c.model_at, model=c.model).items() if v})
    if settings:
        MEMORY.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    desk.lm = lang.model_at(settings.get("model_at", "127.0.0.1"), settings.get("model", lang.MODEL))
    print(f"Language model: {desk.lm.name} at {desk.lm.at}")
    print("The app: http://127.0.0.1:8000   (Ctrl+C stops it)")
    threading.Thread(target=desk.warm_up, daemon=True).start()
    threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:8000")).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
