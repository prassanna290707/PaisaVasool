"""Campaign Auditor, part 2: does this creator fit the brief?

Run:  python brand_fit.py headset      (or: sunscreen, protein)

One fixed rule, using a creator's Shorts from the 90 days before the date:
  fits if the channel's category matches the brief, at least 25% of the Shorts are about its topics,
  and at most 5% use a word the brand wants to avoid.
This reads titles and hashtags only. It cannot see what is inside a video.
"""
import re
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Trend_Scout"))
from topics import TOPICS, topics_of  # noqa: E402

MIN_FIT, MAX_AVOID, DAYS = .25, .05, 90
BRIEFS = {
    "headset": dict(brand="Budget gaming headset", categories=["Tech / Gaming"], topics=[
        "fortnite", "minecraft", "roblox", "gta", "free fire", "bgmi and pubg", "playstation", "nintendo", "xbox", "call of duty",
        "valorant and cs", "horror games", "gaming setup", "esports", "retro games", "pc building", "keyboards and mice",
        "headphones and earbuds", "gadgets", "unboxing", "smartphones", "macbook and laptops", "iphone", "apple", "samsung",
        "galaxy phones", "foldable phones", "oneplus", "xiaomi and redmi", "poco", "vivo and iqoo", "oppo", "realme", "motorola",
        "google pixel", "nothing phone", "smartwatch", "phone cameras", "phone battery and charging", "android tips",
        "ipad and tablets", "windows and pc tips"],
        extra="gaming gamer gameplay game games tech technology", avoid="gore murder rape suicide porn nsfw onlyfans sexy nude drugs"),
    "sunscreen": dict(brand="Sunscreen for daily use", categories=["Beauty / Fashion", "Lifestyle / Vlog"], topics=[
        "skincare", "makeup", "hair", "get ready with me", "fashion", "travel", "summer", "perfume", "nails"],
        extra="beauty outdoor hiking glow", avoid="cure cures treatment eczema psoriasis cancer botox surgery"),
    "protein": dict(brand="High-protein snack", categories=["Fitness / Health / Medical", "Food / Cooking", "Lifestyle / Vlog"], topics=[
        "gym and workouts", "healthy food", "recipes", "chicken and meat", "vlogs", "health tips"],
        extra="routine food cooking muscle", avoid="starvation starving detox laxative fasting anorexia crash"),
}


def brand_fit(posts, brief, date):
    """posts: channel_id, publishedAt, title, description, topics. Returns one row per creator who posted in the last 90 days."""
    date = pd.Timestamp(date)
    p = posts[(posts.publishedAt < date) & (posts.publishedAt >= date - pd.Timedelta(days=DAYS))]
    want, extra, avoid = set(brief["topics"]), set(brief["extra"].split()), set(brief["avoid"].split())
    assert want <= set(TOPICS), want - set(TOPICS)
    fit, bad = [], []
    for t, d in zip(p.title.fillna(""), p.description.fillna("")):
        words = set(re.findall(r"\w+", str(t).lower())) | set(re.findall(r"#(\w+)", str(d).lower()))
        fit.append(bool(topics_of(t, d) & want or words & extra))
        bad.append(bool(words & avoid))
    g = p.assign(fit=fit, avoid=bad).groupby("channel_id").agg(posts=("fit", "size"), fit=("fit", "mean"), avoid=("avoid", "mean"),
                                                              category=("topics", "first"))
    g["fits"] = g.category.isin(brief["categories"]) & (g.fit >= MIN_FIT) & (g.avoid <= MAX_AVOID)
    return g


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "headset"
    if name not in BRIEFS:
        sys.exit("Choose one of: " + ", ".join(BRIEFS))
    d = pd.read_csv(ROOT / "Data" / "shorts_combined.csv", encoding="utf-8-sig", low_memory=False,
                    usecols=["channel_id", "publishedAt", "title", "description", "topics", "unseen_creator"])
    d["publishedAt"] = pd.to_datetime(d.publishedAt, format="ISO8601")
    c = pd.read_csv(ROOT / "Data" / "creators.csv", encoding="utf-8-sig").set_index("channel_id")
    g = brand_fit(d[~d.unseen_creator], BRIEFS[name], "2026-03-06").join(c[["username", "topic", "price_per_post"]])
    ok = g[g.fits].sort_values(["fit", "posts"], ascending=False)
    print(f"\n{BRIEFS[name]['brand']}: {len(ok)} of {len(g)} creators fit")
    print("By topic:", ok.topic.value_counts().to_dict(), "\nBy price:", ok.price_per_post.value_counts().sort_index().to_dict())
    print("Fit the topics but use words to avoid:", g[(g.fit >= MIN_FIT) & (g.avoid > MAX_AVOID)].username.tolist())
    print(ok[["username", "topic", "posts", "fit"]].assign(fit=(100 * ok.fit).round().astype(int).astype(str) + "%").head(8).to_string(index=False))
