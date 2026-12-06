# Handoff: TikTok auto-publishing on the home server

**For:** the Codex overseer agent with shell access to the owner's Ubuntu + Docker home server, plus the owner for browser steps.
**Goal:** a TikTok developer app ("Deep Field Publisher") approved for **Direct Post** via the Content Posting API, then TikTok posting added to `deepfield-publisher`.
**Do YouTube first** (`HANDOFF_YOUTUBE.md`). This builds on the same service.

Legend: 🖥️ agent on server/repo · 👤 owner in a browser · ✅ check · ⚠️ verify against TikTok's current docs (they change; details below are a starting point, not gospel).

---

## Context
- TikTok account: **@thedeepfieldhq** (brand Gmail sign-up).
- Until TikTok **audits** the app, API posts are forced to **private (SELF_ONLY)**. Approval can take weeks and personal-use apps are sometimes rejected. Expect a back-and-forth.
- Posting by URL (`PULL_FROM_URL`) needs a **verified domain** for the media URLs. Our media is on `raw.githubusercontent.com` (can't be verified), so **use `FILE_UPLOAD`** (the server downloads the mp4 and uploads it in chunks).
- TikTok's API has **no scheduling**, so the server posts at the scheduled time (the publisher already runs every 30 min; TikTok needs a tighter "due now" check, see Step 7).
- Secrets: `client_key`, `client_secret`, `tiktok_token.json` live only in `publisher/data/` (600). Never commit or paste them.

---

## Step 1 🖥️ Host the required pages (GitHub Pages, free)
TikTok requires public **Terms of Service** and **Privacy Policy** URLs and an HTTPS **redirect URI**. They're ready in this repo's `docs/` folder:
- `docs/index.html` (landing), `docs/terms.html`, `docs/privacy.html`, `docs/tiktok-callback.html` (shows the login code to copy).

Enable Pages: repo **Settings → Pages → Source: Deploy from a branch → Branch `main` / folder `/docs` → Save**
(or `gh api -X POST repos/tommysanjose-web/thedeepfield-media/pages -f "source[branch]=main" -f "source[path]=/docs"`).
✅ These load (allow ~2 min):
- https://tommysanjose-web.github.io/thedeepfield-media/
- https://tommysanjose-web.github.io/thedeepfield-media/terms.html
- https://tommysanjose-web.github.io/thedeepfield-media/privacy.html
- https://tommysanjose-web.github.io/thedeepfield-media/tiktok-callback.html
👤 Fill the contact email placeholder in `docs/privacy.html` and `docs/terms.html` (brand contact address) and push.

## Step 2 👤 Create the TikTok developer app
1. https://developers.tiktok.com → log in with the **brand TikTok account** (or a developer account that will own the app) → **Manage apps → Connect an app / Create app**.
2. **Basic info:**
   - App name: **Deep Field Publisher**
   - Icon: `brand/assets/logo.png` from the private repo (1080×1080, square)
   - Category: **Entertainment / Education** (whichever is closest)
   - Description: see "App description" below
   - Terms of Service URL / Privacy Policy URL: the two Pages URLs above
   - Platform: **Web** (website URL = the Pages index URL)
3. **Products:** add **Login Kit** and **Content Posting API**. In Content Posting API, enable **Direct Post**.
4. **Scopes:** `user.info.basic`, `video.publish` (⚠️ plus `video.upload` if the console requires it for Direct Post).
5. **Login Kit → Redirect URI:** `https://tommysanjose-web.github.io/thedeepfield-media/tiktok-callback.html`
6. ⚠️ If asked for **URL / domain verification**, verify the Pages domain prefix (only needed for PULL_FROM_URL; we use FILE_UPLOAD).
7. Copy **Client key** and **Client secret** → give to the agent privately (scp/SFTP to `publisher/data/tiktok_app.json` as `{"client_key": "...", "client_secret": "..."}`, chmod 600).

### App description (paste)
> Deep Field Publisher is a private publishing tool used only by the creator of the TikTok account @thedeepfieldhq, an educational channel about the deep ocean and outer space. Each day it uploads that day's finished short video (made by the creator) to the creator's own TikTok account at the scheduled time, with its caption and hashtags, using the Content Posting API (Direct Post). The creator signs in once with Login Kit. It posts only to that one account, does not read or store other users' data, and keeps tokens on the creator's private server.

## Step 3 🖥️ Implement TikTok in the publisher (sandbox/unaudited first)
Add a `tiktok` module to `publisher/publisher.py` (keep the existing YouTube code untouched). ⚠️ Confirm every endpoint/field against https://developers.tiktok.com/doc/content-posting-api-get-started before coding.

**OAuth (one-time, command `auth-tiktok`):**
- Authorize URL: `https://www.tiktok.com/v2/auth/authorize/?client_key=...&scope=user.info.basic,video.publish&response_type=code&redirect_uri=<callback URL>&state=<random>` (+ PKCE `code_challenge`/`code_challenge_method=S256` if required for web apps).
- 👤 Owner opens it signed in as **@thedeepfieldhq**, approves; the callback page shows the `code` → owner gives it to the agent.
- Exchange: `POST https://open.tiktokapis.com/v2/oauth/token/` (form: `client_key, client_secret, code, grant_type=authorization_code, redirect_uri` [+ `code_verifier`]). Save to `data/tiktok_token.json` (600).
- Refresh: access token lasts ~24 h, refresh token ~365 days → refresh with `grant_type=refresh_token` before each post; save the new tokens.

**Posting (per due post):**
1. `POST /v2/post/publish/creator_info/query/` → read allowed `privacy_level_options`, max duration, and whether comments/duet/stitch are allowed.
2. Download `video` from schedule.json to a temp file.
3. `POST /v2/post/publish/video/init/` with
   - `post_info`: `title` = `tiktok_caption` (⚠️ check max length; trim if needed), `privacy_level` = `PUBLIC_TO_EVERYONE` after audit (forced `SELF_ONLY` before), `disable_comment=false`, `disable_duet=false`, `disable_stitch=false`, ⚠️ `is_aigc=true` (AI-generated disclosure) if supported, `brand_content_toggle=false`, `brand_organic_toggle=false`.
   - `source_info`: `source=FILE_UPLOAD`, `video_size`, `chunk_size`, `total_chunk_count` (⚠️ chunk rules: 5–64 MB chunks; our files are ~10–20 MB so one chunk).
4. `PUT upload_url` with `Content-Type: video/mp4` and `Content-Range: bytes 0-{size-1}/{size}`.
5. Poll `POST /v2/post/publish/status/fetch/` with `publish_id` until `PUBLISH_COMPLETE` (or report `FAILED` + `fail_reason`).
6. Record in `state.json["tiktok"][key] = {publish_id, status, posted_at}`.

**When to post:** in each pass, post TikTok items whose time is within the **next 10 minutes or the last 20 minutes** and not yet in state; sleep until the exact time if early. Change `INTERVAL_MIN` to `10` once TikTok is enabled so posts land within minutes of 19:00 / 15:00. Respect `START_FROM` (no duplicates of hand-scheduled weeks; check the account's recent posts via `video.list` only if that scope is granted).

✅ With `TIKTOK_ENABLED=true` but the app unaudited: one test post appears on @thedeepfieldhq as **private** ("Only me"). Record this as the audit demo.

## Step 4 👤 Demo video for TikTok's review
Screen recording (1–2 min), narrated or captioned:
1. Show the Pages site (terms + privacy).
2. Run `docker compose run --rm publisher auth-tiktok` → browser TikTok login as @thedeepfieldhq → consent screen listing scopes → callback page showing the code → pasted back → "Connected as @thedeepfieldhq".
3. Run a test post command → the private video appears in the TikTok app/profile with the caption + AI label.
4. Say: single-user tool, posts only the creator's own videos to their own account.

## Step 5 👤 Submit for review
Developer portal → the app → **Submit for review**, attach the demo video, explain the single-creator use case (reuse the App description).
✅ Approval email. If rejected, the agent reads the reason and adjusts (common: missing UI elements TikTok requires for Direct Post, e.g. showing the creator's nickname/avatar and privacy choice before posting. Add a tiny confirmation web page or CLI prompt that shows these if required).

## Step 6 🖥️ After approval
- Set `TIKTOK_ENABLED: "true"`, `INTERVAL_MIN: "10"` in `docker-compose.yml`; `docker compose up -d --build`.
✅ Next due post appears publicly on @thedeepfieldhq at its time with the AI label. `status` shows TikTok publish IDs.

## Report back to the owner
Pages live (Step 1) · app created + scopes (Step 2) · `auth-tiktok` connected (Step 3) · private test post URL · review submitted (date) · any rejection reasons.
