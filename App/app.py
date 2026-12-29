"""PaisaVasool app.

Run:  python app.py          then open http://127.0.0.1:8000 (it opens by itself)

The page is in web/dist, already built. Its source is in web/src.
"""
import datetime as dt
import json
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Literal

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Planner"))
from planner import BIG, LIMITS, STYLES, Planner  # noqa: E402
from agents import BRIEFS  # noqa: E402
from topics import TOPICS  # noqa: E402

DATE = "2026-03-06"          # the last day before the final test weeks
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


class Approval(Ask):
    approved_by: str = Field(min_length=1, max_length=80)
    note: str = Field("", max_length=500)


class Desk:
    """Keeps the planner in memory, and remembers what the agents said about each brief."""
    def __init__(self):
        self.lock, self.planner, self.reports = threading.Lock(), None, {}
        self.compared = {}

    def warm_up(self):
        with self.lock:
            if self.planner is None:
                self.planner = Planner()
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
                self.planner = Planner()
            if key not in self.reports:
                fits = self.planner.agents.who_fits(brief, DATE)
                if len(fits) < 1:
                    raise HTTPException(422, "No creator in the data fits this brief. Add more topics or categories.")
                self.reports[key] = (brief, fits, self.planner.agents.report(DATE, fits))
        return self.reports[key]

    def plan(self, a):
        brief, fits, r = self.report(a.brief)
        banned = r.index[r.username.isin(a.banned)]
        limits = a.limits.model_dump()
        left = len(r) - len(banned)
        if left < limits["min_creators"]:
            raise HTTPException(422, f"Only {left} creators fit this brief and posted 3 or more Shorts in the last 28 days, but the plan "
                                     f"needs {limits['min_creators']}. Add topics or lower the minimum.")
        p = self.planner.plan(r, a.budget, limits=limits, banned=banned, style=a.style)
        if p is None:
            raise HTTPException(422, "No plan fits these limits. Raise the budget, lower the minimum number of creators, or allow a bigger share for one creator.")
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


def to_json(brief, fits, p, seconds):
    t = p["table"]
    rank = (t.expected / t.price).rank(ascending=False).astype(int)
    q = np.quantile(p["total"], np.linspace(0, 1, 201))
    return dict(
        brand=brief["brand"], date=DATE, budget=p["budget"], spent=p["spent"], expected=num(p["expected"]), low=num(p["low"]),
        high=num(p["high"]), middle=num(np.median(p["total"])), quantiles=[num(x) for x in q],
        style=p["style"], styles=p["styles"], fits=len(fits), considered=len(t), seconds=round(seconds, 1), language_model_cost=0,
        picks=[dict(creator(x, rank[c]), reasons=p["reasons"][c]) for c, x in p["picks"].iterrows()],
        left_out=[dict(username=x.username, expected=num(x.expected), price=int(x.price), why=x.why, would_change_if=x.would_change_if)
                  for x in p["rejected"].itertuples()],
        disagreements=[dict(username=x.username, posts=int(x.posts), changed_plan=bool(x.changed_plan), opinions=x.opinions, settled=x.settled)
                       for x in p["disagreements"].itertuples()],
        creators=sorted(t.username))


def saved(name):
    p = HERE.parent / "Planner" / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


@app.get("/api/options")
def options():
    c = ["Tech / Gaming", "Beauty / Fashion", "Food / Cooking", "Fitness / Health / Medical", "Lifestyle / Vlog", "Comedy / Entertainment",
         "Science / Education", "Sports", "DIY / Art / Craft", "Challenges / Pranks / Family", "Animation", "Animals"]
    samples = [dict(id=k, brand=v["brand"], topics=v["topics"], categories=v["categories"], **SAMPLES[k]) for k, v in BRIEFS.items()]
    past, wide, track, proof = saved("plan_results_headset.json"), saved("range_results.json"), None, None
    if wide:
        proof = dict(plans=wide["plans"], inside=wide["planner's 80% range, inside"], left_out=wide["width chosen without the tested date, inside"])
    if past:
        t = past["total views"]
        track = dict(ours=t["our plan"], most_followed=t["most followed"], plain=t["planner baseline"], dates=len(past["views by date"]))
    return dict(samples=samples, track=track, topics=sorted(TOPICS), categories=c, limits=LIMITS, date=DATE, big=BIG, ready=bool(desk.reports), sponsored=saved("sponsored_effect.json"), range=proof)


@app.post("/api/plan")
def make_plan(a: Ask):
    t = time.time()
    return to_json(*desk.plan(a), time.time() - t)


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


@app.post("/api/approve")
def approve(a: Approval):
    """Record that a person approved the plan. No money is moved."""
    brief, fits, p = desk.plan(a)
    folder = HERE / "approvals"
    folder.mkdir(exist_ok=True)
    now = dt.datetime.now()
    path = folder / f"plan_{now:%Y%m%d_%H%M%S}.json"
    record = dict(approved_by=a.approved_by, approved_at=now.isoformat(timespec="seconds"), note=a.note, limits=a.limits.model_dump(),
                  removed_creators=a.banned, risk_choice=a.style, posts_are_labelled_ads=a.sponsored,
                  labelled_ad_effect=saved("sponsored_effect.json") if a.sponsored else None, plan=to_json(brief, fits, p, 0))
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return dict(saved=path.name, approved_at=record["approved_at"])


app.mount("/", StaticFiles(directory=HERE / "web" / "dist", html=True, check_dir=False))

if __name__ == "__main__":
    threading.Thread(target=desk.warm_up, daemon=True).start()
    threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:8000")).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
