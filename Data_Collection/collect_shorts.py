"""Collect Shorts data for extra creators, using YouTube's official Data API v3.

1. Put creators in channels.csv, next to this file:   handle,topic
2. Run:  python collect_shorts.py
3. Paste your API key when asked. It is not shown or saved.

Output: extra_shorts.csv. Safe to re-run: finished channels are skipped.
"""
import csv, getpass, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

START, END = "2025-01-01T00:00:00Z", "2026-04-30T23:59:59Z"   # same dates as YTShorts-92K
MAX_SECONDS = 180
HERE = os.path.dirname(os.path.abspath(__file__))
IN, OUT, DONE = (os.path.join(HERE, f) for f in ("channels.csv", "extra_shorts.csv", "done.txt"))
COLS = ["video_id", "title", "publishedAt", "description", "tags", "views", "likes", "comments",
        "duration", "channel_id", "username", "country", "subscribers", "topics",
        "shorts_list", "collected_at", "source"]
KEY = ""


class NotFound(Exception):
    pass


def api(endpoint, **params):
    url = f"https://www.googleapis.com/youtube/v3/{endpoint}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"X-Goog-Api-Key": KEY})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 404:
                raise NotFound
            if "quotaExceeded" in body:
                sys.exit("Daily limit reached. Run again tomorrow; finished channels are kept.")
            if e.code in (400, 401, 403):
                try:
                    body = json.loads(body)["error"]["message"]
                except Exception:
                    pass
                sys.exit(f"YouTube refused the request: {body}")
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(2 ** attempt)
    sys.exit("Could not reach YouTube. Check your internet and run again.")


def seconds(iso):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def video_ids(playlist):
    """IDs of videos published inside the date window."""
    ids, token = [], None
    while True:
        p = dict(part="contentDetails", playlistId=playlist, maxResults=50)
        if token:
            p["pageToken"] = token
        page = api("playlistItems", **p)
        dates = []
        for it in page.get("items", []):
            c = it["contentDetails"]
            when = c.get("videoPublishedAt")
            if when:
                dates.append(when)
                if START <= when <= END:
                    ids.append(c["videoId"])
        token = page.get("nextPageToken")
        if not token or (dates and max(dates) < START):
            return list(dict.fromkeys(ids))


def collect(handle, topic):
    found = api("channels", part="snippet,statistics,contentDetails", forHandle=handle).get("items")
    if not found:
        return None
    ch = found[0]
    if ch["statistics"].get("hiddenSubscriberCount"):
        return []
    # "UUSH..." is the channel's Shorts-only list. It is undocumented, so fall back to all uploads.
    try:
        ids, shorts_list = video_ids("UUSH" + ch["id"][2:]), True
    except NotFound:
        try:
            ids, shorts_list = video_ids(ch["contentDetails"]["relatedPlaylists"]["uploads"]), False
        except NotFound:
            return []
    now, rows = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), []
    for i in range(0, len(ids), 50):
        got = api("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))
        for v in got.get("items", []):
            s, st = v["snippet"], v["statistics"]
            dur = seconds(v["contentDetails"].get("duration"))
            if not 0 < dur <= MAX_SECONDS or "viewCount" not in st:
                continue
            rows.append([v["id"], s["title"], s["publishedAt"], s.get("description", ""),
                         json.dumps(s.get("tags", []), ensure_ascii=False), st["viewCount"],
                         st.get("likeCount", ""), st.get("commentCount", ""), dur, ch["id"], handle,
                         ch["snippet"].get("country", ""), ch["statistics"]["subscriberCount"],
                         topic, shorts_list, now, "youtube_api"])
    return rows


def summary():
    ch = {}
    with open(OUT, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            ch.setdefault(r["channel_id"], []).append(r["publishedAt"][:10])
    day = datetime.fromisoformat
    good = [d for d in ch.values() if len(d) >= 40]
    long = [d for d in good if (day(max(d)) - day(min(d))).days >= 365]
    print(f"\nCreators: {len(ch)} | with 40+ Shorts: {len(good)} | and covering 12 months: {len(long)}")
    print("Target: about 80 or more in the last number.")


def main():
    global KEY
    if not os.path.exists(IN):
        sys.exit("channels.csv not found. Put it in the same folder as this script.")
    KEY = os.environ.get("YT_API_KEY") or getpass.getpass("Paste your YouTube API key (it stays hidden): ").strip()
    done = set(open(DONE, encoding="utf-8").read().split()) if os.path.exists(DONE) else set()
    if not os.path.exists(OUT):
        with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerow(COLS)
    with open(IN, encoding="utf-8-sig", newline="") as f:
        todo = [(r["handle"].strip(), (r.get("topic") or "").strip()) for r in csv.DictReader(f) if r.get("handle")]
    for n, (handle, topic) in enumerate(todo, 1):
        handle = "@" + handle.lstrip("@")
        if handle.lower() in done:
            continue
        rows = collect(handle, topic)
        if rows:
            with open(OUT, "a", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows(rows)
        with open(DONE, "a", encoding="utf-8") as f:
            f.write(handle.lower() + "\n")
        done.add(handle.lower())
        print(f"[{n}/{len(todo)}] {handle}: " + ("NOT FOUND" if rows is None else f"{len(rows)} Shorts"))
    summary()


if __name__ == "__main__":
    main()
