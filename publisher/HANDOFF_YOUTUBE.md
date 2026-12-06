# Handoff: YouTube auto-publishing on the home server

> **Update (Dec 2026):** Since 2 Nov 2026 Google no longer forces API uploads from unverified projects to private, and no audit is needed for uploads within the default quota (https://developers.google.com/youtube/data/revision_history). The audit steps below are **no longer required**. Enable posting after one supervised test (read back `status.privacyStatus`/`publishAt` on the first upload).


**For:** the Codex overseer agent with shell access to the owner's Ubuntu + Docker home server.
**Goal:** `deepfield-publisher` running on the server, signed in to The Deep Field's YouTube channel, tested, and the YouTube API audit submitted. After approval, flip one switch and YouTube is fully automatic.

Legend: 🖥️ = agent does it on the server · 👤 = the owner does it in a browser (Google sign-in/console) · ✅ = check before moving on.

---

## Context (read first)
- Repo (public): `https://github.com/tommysanjose-web/thedeepfield-media`. Contains `schedule.json` (all posts, UK times), the videos/covers, and `publisher/` (this service).
- `publisher/publisher.py` uploads each upcoming Short **in advance** as a scheduled YouTube video (`privacyStatus=private` + `publishAt`), with title/description from `schedule.json`, category 28 (Science & Technology), `selfDeclaredMadeForKids=false`, `containsSyntheticMedia=true` (AI disclosure). Skips titles already on the channel. Starts at `START_FROM=2026-W53/01` (earlier weeks were scheduled by hand). Max 3 uploads per pass, 7-day lookahead, pass every 30 min.
- Until Google approves the **YouTube API audit**, API uploads are locked private. So keep `YT_ENABLED: "false"` until approval.
- Secrets live only in `publisher/data/` on the server (`client_secret.json`, `token.json`, chmod 600, git-ignored). **Never commit them, print them, or paste them anywhere.**
- Instagram is NOT handled here (it posts from the cloud already).

---

## Step 1 👤 Google Cloud OAuth client (≈10 min)
In the Google account that owns the existing **"Deep Field"** Cloud project (the one with the YouTube Data API v3 already enabled):
1. console.cloud.google.com → project **Deep Field**.
2. **Google Auth Platform / OAuth consent screen**:
   - Audience **External**; app name **Deep Field Publisher**; user support + developer contact = owner's email.
   - **Scopes / Data access:** add `https://www.googleapis.com/auth/youtube.upload`, `https://www.googleapis.com/auth/youtube.readonly` and `https://www.googleapis.com/auth/youtube.force-ssl` (playlists).
   - **Test users:** add the **brand Gmail** that owns the YouTube channel.
   - **Publishing status → Publish app → In production.** (In "Testing", refresh tokens expire after 7 days. "Unverified" is fine for a single-user tool.)
3. **Credentials → Create credentials → OAuth client ID → Desktop app** → name `deepfield-publisher` → **Download JSON**.
4. Give the JSON file to the agent by a private channel (scp/SFTP to the server). **Not via chat or git.**

## Step 2 🖥️ Install on the server
```bash
sudo mkdir -p /opt && cd /opt
sudo git clone https://github.com/tommysanjose-web/thedeepfield-media.git
sudo chown -R "$USER" /opt/thedeepfield-media
cd /opt/thedeepfield-media/publisher
mkdir -p data && chmod 700 data
mv /path/to/client_secret_*.json data/client_secret.json && chmod 600 data/client_secret.json
docker compose build
```
✅ `docker compose build` succeeds. `ls -l data/` shows `client_secret.json` with `-rw-------`.

## Step 3 🖥️+👤 Sign in to YouTube (once)
🖥️ Run interactively (needs a TTY; the agent relays the link and the pasted URL):
```bash
docker compose run --rm publisher auth-youtube
```
👤 Open the printed link **in a browser signed in to the brand Google account** → choose **The Deep Field** channel → "Google hasn't verified this app" → **Advanced → Go to Deep Field Publisher** → Allow.
👤 The browser lands on a `http://localhost:8765/?state=...&code=...` page that **won't load**. Copy the **full address** and give it to the agent. It's a one-time code, short-lived, useless without `client_secret.json`.
🖥️ Paste it at the prompt.
✅ Output ends with `Connected to YouTube channel: The Deep Field (N videos)`. `data/token.json` exists (600).

> If it says a different channel: the owner picked the wrong account/channel. Delete `data/token.json` and redo Step 3.

## Step 4 🖥️ Status + private test upload
```bash
docker compose run --rm publisher status          # lists W53+ posts as "pending"
docker compose run --rm publisher test-youtube    # uploads ONE private "[TEST] ..." Short
```
✅ Prints `Uploaded private test video: https://youtu.be/...`.
👤 Screen-record (phone or OBS): the terminal running `test-youtube` + the private `[TEST]` video appearing in YouTube Studio → Content. This is the audit demo. Then **delete the test video** in YouTube Studio.

## Step 5 👤 Submit the YouTube API audit (free)
Form: https://support.google.com/youtube/contact/yt_api_form. Pick the audit option for an API client restricted to private uploads.
Use `publisher/AUDIT_FORM_DRAFT.md` for answers. Needs the **Google Cloud project number** (Cloud console → Dashboard) and the demo recording.
✅ Confirmation email from Google. Typical wait: days to a few weeks.

## Step 6 🖥️ Run it in standby now (optional but recommended)
```bash
docker compose up -d && docker compose logs --tail=20
```
✅ Log shows `YouTube: disabled (set YT_ENABLED=true once the API audit is approved)` every 30 min. Proves the service + schedule fetch work.

## Step 7 🖥️ After Google approves
1. Edit `docker-compose.yml`: `YT_ENABLED: "true"`.
2. `docker compose up -d` then `docker compose logs -f` for one pass.
✅ Log lines like `YouTube: 2026-W53/01 scheduled for 2026-12-28T19:00 UK ... -> https://youtu.be/...`.
✅ `docker compose run --rm publisher status` shows video IDs for the next 7 days.
👤 Spot-check one in YouTube Studio: **Scheduled** at the right time, "Not made for kids", AI use = Yes (Studio: Details → Show more → "AI use").

## Maintenance
- Update: `cd /opt/thedeepfield-media && git pull && cd publisher && docker compose up -d --build`
- Logs: `docker compose logs --tail=100` or `data/publisher.log`
- Token revoked / password changed → redo Step 3.
- Quota: ~7 uploads/week is far under the default daily quota. Don't raise `YT_MAX_UPLOADS_PER_PASS` above 5.
- The cloud side (Claude) keeps `schedule.json` updated weekly; no server change needed for new weeks.

## Report back to the owner
1. Steps 2–4 done (✅ lines). 2. Test video URL + that it was deleted. 3. Audit submitted (date). 4. Service running in standby (Step 6).
