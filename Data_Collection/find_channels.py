"""Find Indian Shorts creators under 1,000,000 subscribers with YouTube's official API.

Run:  python find_channels.py      then:  python collect_shorts.py
Adds up to 130 new creators to channels.csv, spread across the four smaller price bands.
Creators are found from Shorts posted in Jan-Mar 2025, so later success does not affect the choice.
"""
import csv, getpass, os, random, re
import collect_shorts as cs

SEED, WANT = 2027, 130
MIN_SUBS, MIN_VIDEOS = 1000, 80
QUERIES = {
    "Tech / Gaming": ["tech shorts hindi", "smartphone tips hindi", "mobile review shorts", "gadgets hindi shorts",
        "tech tamil shorts", "tech telugu shorts", "tech malayalam shorts", "tech kannada shorts", "tech bangla shorts",
        "tech marathi shorts", "gaming headset hindi", "earbuds review hindi", "pc build india", "laptop tips hindi",
        "free fire shorts", "bgmi shorts", "minecraft hindi shorts", "gta 5 hindi shorts", "gaming tamil shorts",
        "gaming telugu shorts", "ai tools hindi", "android tricks hindi"],
    "Science / Education": ["science experiment hindi shorts", "facts hindi shorts", "science tamil shorts",
        "maths tricks hindi shorts", "english speaking hindi shorts", "electronics project hindi"],
    "Comedy / Entertainment": ["comedy shorts hindi", "comedy tamil shorts", "comedy telugu shorts",
        "funny shorts marathi", "comedy malayalam shorts", "relatable comedy india shorts"],
}
WINDOWS = [("2025-01-01T00:00:00Z", "2025-02-01T00:00:00Z"), ("2025-02-01T00:00:00Z", "2025-03-15T00:00:00Z")]
SKIP = re.compile(r"\b(shop|store|mart|wholesale|accessories|covers?|news|music|records|films?|tv|kids|cartoon|"
                  r"nursery|status|lyrics|clips?|fan ?page)\b", re.I)
BANDS = [(MIN_SUBS, 10_000), (10_000, 50_000), (50_000, 250_000), (250_000, 1_000_000)]


def main():
    cs.KEY = os.environ.get("YT_API_KEY") or getpass.getpass("Paste your YouTube API key (it stays hidden): ").strip()
    have = set()
    if os.path.exists(cs.IN):
        with open(cs.IN, encoding="utf-8-sig", newline="") as f:
            have = {"@" + r["handle"].strip().lstrip("@").lower() for r in csv.DictReader(f) if r.get("handle")}

    topic_of = {}
    for topic, queries in QUERIES.items():
        for q in queries:
            for a, b in WINDOWS:
                got = cs.api("search", part="snippet", type="video", videoDuration="short", regionCode="IN",
                             q=q, publishedAfter=a, publishedBefore=b, maxResults=50)
                for it in got.get("items", []):
                    topic_of.setdefault(it["snippet"]["channelId"], topic)
            print(f"  searched: {q}  ({len(topic_of)} channels so far)")

    ids, bands = sorted(topic_of), {b: [] for b in BANDS}
    for i in range(0, len(ids), 50):
        got = cs.api("channels", part="snippet,statistics,status", id=",".join(ids[i:i + 50]), maxResults=50)
        for c in got.get("items", []):
            s, st = c["snippet"], c["statistics"]
            handle = s.get("customUrl", "").lower()
            if (not handle.startswith("@") or handle in have or s.get("country") != "IN"
                    or st.get("hiddenSubscriberCount") or c.get("status", {}).get("madeForKids")
                    or int(st.get("videoCount", 0)) < MIN_VIDEOS or SKIP.search(s["title"])):
                continue
            for lo, hi in BANDS:
                if lo <= int(st.get("subscriberCount", 0)) < hi:
                    bands[(lo, hi)].append((handle, topic_of[c["id"]]))

    rng, picked = random.Random(SEED), []
    for b in BANDS:
        bands[b].sort()
        rng.shuffle(bands[b])
        print(f"  {b[0]:,} to {b[1]:,} subscribers: {len(bands[b])} found")
    while len(picked) < WANT and any(bands.values()):      # take turns, so every band is covered
        for b in BANDS:
            if bands[b] and len(picked) < WANT:
                picked.append(bands[b].pop())

    fresh = not os.path.exists(cs.IN)
    with open(cs.IN, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if fresh:
            w.writerow(["handle", "topic"])
        w.writerows(picked)
    print(f"\nAdded {len(picked)} creators to channels.csv. Now run: python collect_shorts.py")


if __name__ == "__main__":
    main()
