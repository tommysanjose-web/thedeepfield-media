"""deepfield-publisher: posts The Deep Field's Shorts to YouTube (and later TikTok) from a home server.

Reads the public schedule (schedule.json in this repo), uploads upcoming Shorts to YouTube ahead of time as
*scheduled* videos (private + publishAt), so YouTube releases them at the right time even if this server is off.
Secrets (client_secret.json, token.json) live only in the mounted /data folder on the server.

Commands (docker compose run --rm publisher <cmd>):
  auth-youtube   one-time Google sign-in for the brand channel (prints a link; paste back the URL you land on)
  status         show what is scheduled / uploaded / pending
  sync-playlists [--thumbnails]  put every scheduled post already on the channel into Deep Ocean ↓ / Deep Space ↑
  fix-ai-label   [VIDEO_ID ...] set + confirm the altered/synthetic content disclosure (default: all uploaded)
  test-youtube   upload ONE short as a private test video (for checking setup and for the API audit demo)
  once           run one publishing pass and exit
  run            (default) loop forever: a pass every INTERVAL_MIN minutes
"""
import datetime as dt
import json
import logging
import os
import re
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(os.environ.get("DATA_DIR", "/data"))
SCHEDULE_URL = os.environ.get("SCHEDULE_URL",
                              "https://raw.githubusercontent.com/tommysanjose-web/thedeepfield-media/main/schedule.json")
YT_ENABLED = os.environ.get("YT_ENABLED", "false").lower() == "true"
TIKTOK_ENABLED = os.environ.get("TIKTOK_ENABLED", "false").lower() == "true"
START_FROM = os.environ.get("START_FROM", "2026-W53/01")  # earlier weeks were scheduled by hand
LOOKAHEAD_DAYS = int(os.environ.get("YT_LOOKAHEAD_DAYS", "7"))
MAX_UPLOADS_PER_PASS = int(os.environ.get("YT_MAX_UPLOADS_PER_PASS", "3"))  # stays well inside the daily API quota
INTERVAL_MIN = int(os.environ.get("INTERVAL_MIN", "30"))
UK = ZoneInfo("Europe/London")
PLAYLIST_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"  # needed to add videos to playlists
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly", PLAYLIST_SCOPE]
YT_PLAYLISTS = os.environ.get("YT_PLAYLISTS", "true").lower() == "true"
PLAYLISTS = {"down": ("Deep Ocean ↓", "Dives into the deep sea: places, creatures and mysteries no human can survive. New Shorts every week."),
             "up": ("Deep Space ↑", "Launches into deep space: planets, stars and the edge of what we know. New Shorts every week.")}
REDIRECT = "http://localhost:8765/"

DATA.mkdir(parents=True, exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(DATA / "publisher.log")])
log = logging.getLogger("publisher")


# ---------- state & schedule ----------
def load_state():
    f = DATA / "state.json"
    return json.loads(f.read_text()) if f.exists() else {"youtube": {}, "tiktok": {}}


def save_state(s):
    (DATA / "state.json").write_text(json.dumps(s, indent=2))


def load_schedule():
    with urllib.request.urlopen(SCHEDULE_URL, timeout=60) as r:
        posts = json.load(r)["posts"]
    for p in posts:
        p["when_dt"] = dt.datetime.fromisoformat(p["when"]).replace(tzinfo=UK)
    return [p for p in posts if p["key"] >= START_FROM and ("platforms" not in p or "youtube" in p["platforms"])]


def download(url, suffix):
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    urllib.request.urlretrieve(url, path)
    return path


# ---------- YouTube ----------
def yt_credentials(interactive=False):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    tok = DATA / "token.json"
    if tok.exists():
        creds = Credentials.from_authorized_user_file(str(tok))  # keep the scopes actually granted
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            tok.write_text(creds.to_json())
        if creds.valid:
            return creds
    if not interactive:
        raise SystemExit("No valid YouTube login. Run: docker compose run --rm publisher auth-youtube")
    from google_auth_oauthlib.flow import Flow
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"  # only for parsing the localhost redirect you paste back
    secret = DATA / "client_secret.json"
    if not secret.exists():
        raise SystemExit(f"Put the Google OAuth client file at {secret} first (see README).")
    flow = Flow.from_client_secrets_file(str(secret), scopes=SCOPES, redirect_uri=REDIRECT)
    url, _ = flow.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true")
    print("\n1) Open this link in a browser where you're signed in to the BRAND Google account:\n\n" + url)
    print("\n2) Pick the 'The Deep Field' channel and allow access.")
    print("3) The browser then goes to a 'localhost' page that won't load. That's expected.")
    print("   Copy the FULL address from the address bar and paste it here.\n")
    flow.fetch_token(authorization_response=input("Pasted address: ").strip())
    (DATA / "token.json").write_text(flow.credentials.to_json())
    os.chmod(DATA / "token.json", 0o600)
    print("Saved login to data/token.json")
    return flow.credentials


def yt_client():
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=yt_credentials(), cache_discovery=False)


def yt_existing_titles(yt):
    """Titles already on the channel (incl. private/scheduled), so hand-scheduled videos are never duplicated."""
    ch = yt.channels().list(part="contentDetails,snippet", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    titles, token = set(), None
    while True:
        r = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50, pageToken=token).execute()
        titles |= {i["snippet"]["title"] for i in r.get("items", [])}
        token = r.get("nextPageToken")
        if not token:
            return ch["snippet"]["title"], titles


def yt_upload(yt, p, schedule=True):
    from googleapiclient.http import MediaFileUpload
    path = download(p["video"], ".mp4")
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if schedule:
        status["publishAt"] = p["when_dt"].astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tags = [t.lstrip("#") for t in re.findall(r"#\w+", p.get("yt_description", "")) if t.lower() != "#shorts"]
    tags += ["the deep field", "deep sea" if p.get("direction") == "down" else "space", "science"]
    body = {"snippet": {"title": p["yt_title"], "description": p["yt_description"], "categoryId": "28",
                        "tags": list(dict.fromkeys(tags))[:15],
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": status}
    try:
        req = yt.videos().insert(part="snippet,status", body=body,
                                 media_body=MediaFileUpload(path, mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024))
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        vid = resp["id"]
    finally:
        os.remove(path)
    yt_ensure_ai_label(yt, vid)
    yt_set_thumbnail(yt, vid, p)
    yt_add_to_playlist(yt, vid, p)
    return vid


def yt_set_thumbnail(yt, vid, p):
    """Upload the designed cover as the thumbnail. Needs a phone-verified channel; otherwise skipped with a note."""
    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError
    if not p.get("cover"):
        return False
    path = download(p["cover"], ".jpg")
    try:
        yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(path, mimetype="image/jpeg")).execute()
        log.info("YouTube: thumbnail set for %s", vid)
        return True
    except HttpError as e:
        log.warning("YouTube: thumbnail not set for %s (%s). Verify the channel at youtube.com/verify to allow custom thumbnails",
                    vid, getattr(e, "reason", e))
        return False
    finally:
        os.remove(path)


def yt_can_manage_playlists(yt):
    creds = yt._http.credentials
    granted = set(getattr(creds, "granted_scopes", None) or creds.scopes or [])
    if PLAYLIST_SCOPE not in granted:
        log.warning("YouTube: playlists skipped. Re-run `auth-youtube` to grant playlist access.")
        return False
    return True


def yt_playlist_id(yt, direction, _cache={}):
    if direction in _cache:
        return _cache[direction]
    title, desc = PLAYLISTS[direction]
    token = None
    while True:
        r = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=token).execute()
        for pl in r.get("items", []):
            if pl["snippet"]["title"].casefold() == title.casefold():
                _cache[direction] = pl["id"]
                return pl["id"]
        token = r.get("nextPageToken")
        if not token:
            break
    pl = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": title, "description": desc, "defaultLanguage": "en"},
        "status": {"privacyStatus": "public"}}).execute()
    log.info("YouTube: created playlist '%s' (%s)", title, pl["id"])
    _cache[direction] = pl["id"]
    return pl["id"]


def yt_playlist_video_ids(yt, playlist_id):
    ids, token = set(), None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=playlist_id, maxResults=50, pageToken=token).execute()
        ids |= {i["contentDetails"]["videoId"] for i in r.get("items", [])}
        token = r.get("nextPageToken")
        if not token:
            return ids


def yt_add_to_playlist(yt, vid, p):
    if not YT_PLAYLISTS or "direction" not in p or not yt_can_manage_playlists(yt):
        return False
    pid = yt_playlist_id(yt, p["direction"])
    if vid in yt_playlist_video_ids(yt, pid):
        return True
    from googleapiclient.errors import HttpError
    for attempt in range(6):  # a just-created playlist can briefly return playlistNotFound
        try:
            yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
            break
        except HttpError as e:
            if "playlistNotFound" in str(e) and attempt < 5:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    log.info("YouTube: added %s (%s) to '%s'", p.get("key"), vid, PLAYLISTS[p["direction"]][0])
    return True


def yt_channel_videos(yt):
    """{casefolded title: video id} for every upload on the channel (incl. private/scheduled)."""
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    out, token = {}, None
    while True:
        r = yt.playlistItems().list(part="snippet,contentDetails", playlistId=uploads, maxResults=50, pageToken=token).execute()
        for i in r.get("items", []):
            out[i["snippet"]["title"].casefold()] = i["contentDetails"]["videoId"]
        token = r.get("nextPageToken")
        if not token:
            return out


def yt_ensure_ai_label(yt, vid):
    """Set the 'altered or synthetic content' disclosure and confirm it on readback.

    videos.insert doesn't always keep containsSyntheticMedia, so re-apply it with videos.update. The update
    replaces the whole status part, so the current privacy/publishAt/kids values are copied over unchanged.
    """
    cur = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
    if cur.get("containsSyntheticMedia") is True:
        return True
    keep = {k: cur[k] for k in ("privacyStatus", "publishAt", "embeddable", "license",
                                "publicStatsViewable", "selfDeclaredMadeForKids") if k in cur}
    keep.setdefault("selfDeclaredMadeForKids", False)
    keep["containsSyntheticMedia"] = True
    yt.videos().update(part="status", body={"id": vid, "status": keep}).execute()
    after = yt.videos().list(part="status", id=vid).execute()["items"][0]["status"]
    ok = after.get("containsSyntheticMedia") is True and after.get("publishAt") == cur.get("publishAt")
    (log.info if ok else log.warning)("YouTube: %s AI disclosure %s (privacy=%s publishAt=%s)", vid,
                                      "confirmed" if ok else "sent (YouTube often doesn't report it back; it shows in Studio as 'AI use: Yes')",
                                      after.get("privacyStatus"), after.get("publishAt"))
    return ok


def youtube_pass(state):
    if not YT_ENABLED:
        log.info("YouTube: disabled (set YT_ENABLED=true once the API audit is approved)")
        return
    yt = yt_client()
    channel, titles = yt_existing_titles(yt)
    now = dt.datetime.now(UK)
    uploaded = 0
    for p in load_schedule():
        if p["key"] in state["youtube"]:
            continue
        if p["yt_title"] in titles:
            state["youtube"][p["key"]] = {"id": None, "note": "already on channel (scheduled by hand)"}
            continue
        if p["when_dt"] < now + dt.timedelta(minutes=20):
            log.warning("YouTube: %s missed (due %s), skipping", p["key"], p["when"])
            state["youtube"][p["key"]] = {"id": None, "note": "missed"}
            continue
        if p["when_dt"] > now + dt.timedelta(days=LOOKAHEAD_DAYS) or uploaded >= MAX_UPLOADS_PER_PASS:
            continue
        vid = yt_upload(yt, p)
        uploaded += 1
        state["youtube"][p["key"]] = {"id": vid, "publishAt": p["when"], "uploaded": now.isoformat(timespec="minutes")}
        save_state(state)
        log.info("YouTube: %s scheduled for %s UK on '%s' -> https://youtu.be/%s", p["key"], p["when"], channel, vid)


# ---------- TikTok (enabled after TikTok approves the app) ----------
def tiktok_pass(state):
    if not TIKTOK_ENABLED:
        log.info("TikTok: disabled (waiting for TikTok app approval)")
        return
    raise SystemExit("TikTok posting isn't implemented yet. It gets added once the TikTok app is approved.")


# ---------- commands ----------
def one_pass():
    state = load_state()
    for fn in (youtube_pass, tiktok_pass):
        try:
            fn(state)
        except SystemExit:
            raise
        except Exception:
            log.exception("%s failed", fn.__name__)
        save_state(state)


def status():
    state = load_state()
    for p in load_schedule():
        y = state["youtube"].get(p["key"], {})
        print(f"{p['key']:12} {p['when']}  YouTube: {('https://youtu.be/' + y['id']) if y.get('id') else y.get('note', 'pending')}")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "auth-youtube":
        yt_credentials(interactive=True)
        from googleapiclient.discovery import build
        yt = build("youtube", "v3", credentials=yt_credentials(), cache_discovery=False)
        name, titles = yt_existing_titles(yt)
        print(f"Connected to YouTube channel: {name} ({len(titles)} videos)")
    elif cmd == "test-youtube":
        p = load_schedule()[0] if load_schedule() else None
        if not p:
            raise SystemExit("Nothing in the schedule to test with.")
        p = dict(p, yt_title="[TEST] " + p["yt_title"])
        vid = yt_upload(yt_client(), p, schedule=False)
        print(f"Uploaded private test video: https://youtu.be/{vid} (delete it in YouTube Studio afterwards)")
    elif cmd == "fix-ai-label":
        yt = yt_client()
        ids = sys.argv[2:] or [v["id"] for v in load_state()["youtube"].values() if v.get("id")]
        for vid in ids:
            print(vid, "confirmed" if yt_ensure_ai_label(yt, vid) else "sent (check Studio: Details → Show more → 'AI use' = Yes)")
    elif cmd == "sync-playlists":
        # Put every scheduled post that's already on the channel (incl. hand-uploaded ones) into its playlist.
        yt = yt_client()
        if not yt_can_manage_playlists(yt):
            raise SystemExit("Run `auth-youtube` again first to grant playlist access.")
        vids = yt_channel_videos(yt)
        with urllib.request.urlopen(SCHEDULE_URL, timeout=60) as r:
            everything = json.load(r)["posts"]
        for p in everything:
            vid = vids.get(p.get("yt_title", "").casefold())
            if vid:
                yt_add_to_playlist(yt, vid, p)
                if "--thumbnails" in sys.argv:
                    yt_set_thumbnail(yt, vid, p)
                print(f"{p['key']:12} {PLAYLISTS[p['direction']][0]:14} {vid}")
    elif cmd == "status":
        status()
    elif cmd == "once":
        one_pass()
    elif cmd == "run":
        log.info("deepfield-publisher started (YouTube %s, TikTok %s, every %d min)",
                 "on" if YT_ENABLED else "off", "on" if TIKTOK_ENABLED else "off", INTERVAL_MIN)
        while True:
            try:
                one_pass()
            except SystemExit as e:
                log.error("%s", e)
            except Exception:
                log.exception("pass failed")
            time.sleep(INTERVAL_MIN * 60)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
