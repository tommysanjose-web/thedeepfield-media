# deepfield-publisher (home server)

> **Update (Dec 2026):** Since 2 Nov 2026 Google no longer forces API uploads from unverified projects to private, and no audit is needed for uploads within the default quota (https://developers.google.com/youtube/data/revision_history). The audit steps below are **no longer required**. Enable posting after one supervised test (read back `status.privacyStatus`/`publishAt` on the first upload).


Posts The Deep Field's Shorts to **YouTube** (now) and **TikTok** (after approval) from your own server.
It reads `schedule.json` from this repo, uploads each upcoming Short to YouTube **ahead of time as a scheduled
video** (release time = the post's UK time), and never duplicates videos you scheduled by hand.
Instagram keeps posting from the cloud as before.

**Your secrets stay on the server** in `publisher/data/` (git-ignored): `client_secret.json`, `token.json`.

---

## 1. Google Cloud: OAuth client (≈10 min, in the "Deep Field" project you made for the API key)
1. console.cloud.google.com → select project **Deep Field**.
2. **APIs & Services → OAuth consent screen** (may be called **Google Auth Platform → Branding/Audience**):
   - User type **External** → app name **Deep Field Publisher**, support email = yours, developer email = yours.
   - **Data access / Scopes:** add `.../auth/youtube.upload` and `.../auth/youtube.readonly`.
   - **Audience → Test users:** add the **brand Gmail** (the one that owns the YouTube channel).
   - **Publish app → In production.** Otherwise Google expires the login every 7 days. It will say "unverified". That's fine for a private tool used only by you.
3. **APIs & Services → Credentials → Create credentials → OAuth client ID → Application type: Desktop app**, name "deepfield-publisher" → Create → **Download JSON**.
4. Copy that file to the server as `publisher/data/client_secret.json`.

## 2. Install on the server
```bash
git clone https://github.com/tommysanjose-web/thedeepfield-media.git
cd thedeepfield-media/publisher
mkdir -p data && cp ~/Downloads/client_secret_*.json data/client_secret.json   # adjust path
docker compose build
```

## 3. Sign in to YouTube (once)
```bash
docker compose run --rm publisher auth-youtube
```
Open the printed link **in a browser signed in to the brand Google account**, choose **The Deep Field** channel,
click through the "unverified app" warning (Advanced → Go to Deep Field Publisher), allow.
The browser ends on a `localhost` page that won't load. That's expected. **Copy the whole address bar** and paste it into the terminal.
It should print `Connected to YouTube channel: The Deep Field`.

## 4. Test upload (private) and record the demo for the audit
```bash
docker compose run --rm publisher test-youtube
```
Uploads one **private** `[TEST]` Short. Screen-record this step (terminal + the private video in YouTube Studio) for the audit form,
then delete the test video in YouTube Studio.

## 5. Apply for the YouTube API audit (free)
Until approved, API uploads are **locked private**, so leave `YT_ENABLED: "false"`.
Form: https://support.google.com/youtube/contact/yt_api_form → draft answers in `AUDIT_FORM_DRAFT.md`.

## 6. Switch on (after approval)
Edit `docker-compose.yml` → `YT_ENABLED: "true"`, then:
```bash
docker compose up -d
docker compose logs -f        # watch the first pass
docker compose run --rm publisher status
```
It runs every 30 min, uploads up to 3 Shorts per pass up to 7 days ahead, and skips anything already on the channel.

## Updating
```bash
cd thedeepfield-media && git pull && cd publisher && docker compose up -d --build
```
