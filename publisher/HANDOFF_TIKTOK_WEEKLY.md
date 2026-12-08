# Handoff: weekly TikTok scheduling (native TikTok Studio scheduler)

**For:** Damian (Codex Dot, the owner's always-on assistant), or the owner.
**Why manual:** TikTok's Content Posting API doesn't approve private tools that post only to the owner's own account, so TikTok is scheduled with TikTok's own scheduler. Instagram (cloud) and YouTube (home server) are automatic.
**When:** Mondays and Thursdays (a reminder fires 12:21 UK). TikTok Studio accepts posts up to ~10 days ahead.

## Inputs
- Schedule: https://raw.githubusercontent.com/tommysanjose-web/thedeepfield-media/main/schedule.json
  Each post: `key`, `when` (UK time, Europe/London), `video` (mp4 URL), `cover` (jpg URL), `tiktok_caption`, `yt_title` (handy short name).
- Human-readable pack per week: `weeks/<week>/SCHEDULE.md` in the private repo (same captions).
- Account: **@thedeepfieldhq** (brand account, never the owner's personal TikTok).

## Re-runs
Entries with `"platforms": ["tiktok"]` (e.g. key `2026-W49/05R`) are **TikTok-only re-runs**: schedule them like any other post at their own time.
Use their own `video`/`cover` URLs (re-run folder), not the original's. Instagram/YouTube skip them automatically.

## Not for TikTok
Skip any entry whose `platforms` list doesn't include `"tiktok"` (e.g. the monthly YouTube compilation, key ending `/C`). Entries with no `platforms` field go everywhere.

## Steps (each post due within the next 10 days that isn't already scheduled)
1. Download `video` (and `cover`) from the URLs.
2. Open **https://www.tiktok.com/tiktokstudio/upload** signed in as **@thedeepfieldhq**. Check the avatar/name before uploading.
3. Upload the mp4.
4. **Description:** paste `tiktok_caption` exactly (caption + hashtags).
5. **Cover:** Edit cover → upload `cover` (if offered); otherwise pick the frame with the headline.
6. **Settings:** Who can watch: **Everyone**; comments on; **Show more → AI-generated content: ON** (required, the visuals are AI-generated).
7. **When to post → Schedule** → the post's date and **time in UK time** (19:00 weekdays, 15:00 weekends) → **Schedule**.
8. Skip anything already in TikTok Studio → Posts → Scheduled (check by title/first line of caption).

## Done check
TikTok Studio → **Posts → Scheduled** lists every post in the next 10 days at the right UK time, each with the AI-generated label. Report to the owner: which keys were scheduled, any failures.

## Rules
- Brand account only. Never post to the owner's personal account.
- Never change captions beyond trimming if TikTok rejects the length (report it if so).
- Don't post immediately. Always use **Schedule**.
- If TikTok shows a policy warning or "under review", stop and tell the owner.
- Automation: if you drive TikTok Studio with a browser agent, go at human pace (one post at a time, no rapid repeats), since bursty automated uploads can get an account flagged.
