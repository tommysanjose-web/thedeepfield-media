"""Publish due Instagram Reels for @thedeepfieldhq. Standalone: needs only this public repo.

Usage:  python3 ig_publish.py [--window 30] [--dry-run] [--only 2026-W49/02]

- Reads schedule.json (exported from the private repo by tools/ig_schedule_export.py).
- A post is due if its UK time is between now-15 min and now+window.
- Skips anything already on the account (matches the caption's first line against recent posts),
  so it never double-posts and needs no write access anywhere.
- Creates the Reel from this repo's raw URLs, waits for processing, waits until the exact time, publishes.
- The Meta token is injected by the session's network proxy for graph.facebook.com; never handled here.
"""
import argparse
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

API = "https://graph.facebook.com/v21.0"
UK = ZoneInfo("Europe/London")
HERE = Path(__file__).resolve().parent


def api(method, path, **params):
    url = f"{API}/{path}"
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method), timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"API error {e.code} on {path}: {e.read().decode()[:400]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", type=int, default=30)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    sched = json.loads((HERE / "schedule.json").read_text())
    ig = sched["ig_user"]
    now = dt.datetime.now(UK)
    due = []
    for p in sched["posts"]:
        if "platforms" in p and "instagram" not in p["platforms"]:
            continue  # e.g. TikTok-only re-runs
        when = dt.datetime.fromisoformat(p["when"]).replace(tzinfo=UK)
        if (a.only and p["key"] == a.only) or (not a.only and now - dt.timedelta(minutes=15) <= when <= now + dt.timedelta(minutes=a.window)):
            due.append((when, p))
    if not due:
        print(f"{now:%a %d %b %H:%M} UK: nothing due")
        return 0
    existing = api("GET", f"{ig}/media", fields="caption", limit=100).get("data", [])
    posted_first_lines = {(m.get("caption") or "").split("\n")[0].strip() for m in existing}
    for when, p in sorted(due, key=lambda x: x[0]):
        first = p["caption"].split("\n")[0].strip()
        if first in posted_first_lines:
            print(f"{p['key']}: already on Instagram, skipping")
            continue
        print(f"{p['key']} due {when:%a %d %b %H:%M}")
        c = api("POST", f"{ig}/media", media_type="REELS", video_url=p["video"], cover_url=p["cover"],
                caption=p["caption"], share_to_feed="true")
        cid = c["id"]
        for _ in range(60):
            st = api("GET", cid, fields="status_code,status")
            if st.get("status_code") == "FINISHED":
                break
            if st.get("status_code") in ("ERROR", "EXPIRED"):
                raise SystemExit(f"container failed: {st}")
            time.sleep(10)
        else:
            raise SystemExit("container still processing after 10 min")
        if a.dry_run:
            print("  processed OK (dry run, not published)")
            continue
        wait = (when - dt.datetime.now(UK)).total_seconds()
        if wait > 0:
            print(f"  waiting {wait / 60:.1f} min until post time")
            time.sleep(wait)
        pub = api("POST", f"{ig}/media_publish", creation_id=cid)
        link = api("GET", pub["id"], fields="permalink").get("permalink", "")
        print(f"  PUBLISHED {p['key']} {link}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
