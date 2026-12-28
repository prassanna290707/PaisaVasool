"""Combine the Kaggle Shorts data with the extra creators and fix the test splits.

Run:  python build_dataset.py  [path to YTShorts-92K_raw_data.json]
Needs: pip install pandas
Needs extra_shorts.csv (from collect_shorts.py) in this folder.
Makes, in the Data folder: shorts_combined.csv, creators.csv, splits.json
"""
import json, random, sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "Data"
KAGGLE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Downloads/archive/YTShorts-92K_raw_data.json"
SEED = 2027
MIN_POSTS = 40
# Checked by reading a sample of each channel's titles
EXCLUDE_GROUPS = {
    "shop or company, not a creator": "rjmobile01 kalpgamingcomputers kvrgamingsystem microcenterind nareshtelecomcenter webixinfoway thegadgets82 studyiqupsccse",
    "mostly reposts, clips, songs or edits of other people": "hirondeyvlogs editaces01 totaledit7707 bong_cut thegoat28 making_memories_click_17 vetrivelmurugaa manyajod gdfunfacts palakdesai6395 kklegends",
    "mass uploads or repeated titles": "amazing_videos634 spstopffm nockff-f9n",
    "news channel": "mastertechintelugu2",
}
EXCLUDE = {"@" + h: why for why, names in EXCLUDE_GROUPS.items() for h in names.split()}
# Topics first came from the search words; these were wrong and are corrected here
TOPIC_FIX_GROUPS = {
    "Food / Cooking": "chinus_kitchen dilliyatra",
    "Lifestyle / Vlog": "heyyitsaaru98 reenakhanna mathmysteries. saimon7708 vijithedancermom",
    "Science / Education": "dr.careerinpharma sriinfo1",
    "DIY / Art / Craft": "blessingboyvisual radonexperiment",
}
TOPIC_FIX = {"@" + h: t for t, names in TOPIC_FIX_GROUPS.items() for h in names.split()}
SPLITS = {
    "train": ["2025-01-01", "2026-01-08"],
    "tune": ["2026-01-09", "2026-03-05"],
    "final_test": ["2026-03-06", "2026-04-30"],
}
PLAN_DATES = ["2026-03-06", "2026-03-13", "2026-03-20", "2026-03-27", "2026-04-03"]
VIEW_COUNT_CHANGE = "2025-03-31"      # YouTube changed how it counts Shorts views
COLS = ["video_id", "title", "description", "tags", "publishedAt", "views", "likes", "comments", "duration",
        "channel_id", "username", "country", "subscribers", "topics", "source", "collected_at"]

k = pd.read_json(KAGGLE, convert_dates=False)
k["tags"] = k["tags"].map(lambda x: json.dumps(x, ensure_ascii=False))
k["source"], k["collected_at"] = "ytshorts_92k", "2026-06-01"
e = pd.read_csv(HERE / "extra_shorts.csv", encoding="utf-8-sig")
e = e[~e.username.isin(EXCLUDE) & ~e.channel_id.isin(k.channel_id)].copy()
e["topics"] = e.username.map(TOPIC_FIX).fillna(e.topics)

d = pd.concat([k[COLS], e[COLS]], ignore_index=True).drop_duplicates("video_id")
d["publishedAt"] = pd.to_datetime(d.publishedAt, utc=True, format="ISO8601").dt.tz_localize(None)
d = d[d.groupby("channel_id").video_id.transform("size") >= MIN_POSTS]
d = d.sort_values(["channel_id", "publishedAt", "video_id"]).reset_index(drop=True)
day = d.publishedAt.dt.strftime("%Y-%m-%d")
d["split"] = ""
for name, (a, b) in SPLITS.items():
    d.loc[day.between(a, b), "split"] = name
d["old_view_count"] = day < VIEW_COUNT_CHANGE
d["format"] = "short"
for col in ("title", "description"):      # line breaks make the file look broken in Excel
    d[col] = d[col].fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str.strip()

ids = sorted(d.channel_id.unique())
unseen = sorted(random.Random(SEED).sample(ids, round(len(ids) * 0.10)))
d["unseen_creator"] = d.channel_id.isin(unseen)

c = d.groupby("channel_id").agg(username=("username", "first"), topic=("topics", "first"),
    country=("country", "first"), subscribers=("subscribers", "first"), posts=("video_id", "size"),
    first_post=("publishedAt", "min"), last_post=("publishedAt", "max"),
    source=("source", "first"), unseen=("unseen_creator", "first")).reset_index()
c["price_per_post"] = pd.cut(c.subscribers, [-1, 9999, 49999, 249999, 999999, float("inf")],
                             labels=[5000, 12000, 40000, 120000, 300000])
c["covers_12_months"] = (c.last_post - c.first_post).dt.days >= 365

first = ["username", "topics", "title", "publishedAt", "views", "likes", "comments", "duration", "subscribers"]
d = d[first + [x for x in d.columns if x not in first + ["description", "tags"]] + ["tags", "description"]]
d.to_csv(DATA / "shorts_combined.csv", index=False, encoding="utf-8-sig")
c.to_csv(DATA / "creators.csv", index=False, encoding="utf-8-sig")
(DATA / "splits.json").write_text(json.dumps({"seed": SEED, "splits": SPLITS, "plan_dates": PLAN_DATES,
    "excluded": EXCLUDE, "unseen_creators": unseen}, indent=2), encoding="utf-8")

print("Creators with 40+ posts:", len(c), "| covering 12 months:", int(c.covers_12_months.sum()))
print("Posts:", len(d), d.split.value_counts().to_dict(), "| blank split:", int((d.split == "").sum()))
print("Unseen creators:", len(unseen))
print("Price bands:", c.price_per_post.value_counts().sort_index().to_dict())
