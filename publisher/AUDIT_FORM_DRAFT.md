# YouTube API Services audit: draft answers

> **Update (Dec 2026):** Since 2 Nov 2026 Google no longer forces API uploads from unverified projects to private, and no audit is needed for uploads within the default quota (https://developers.google.com/youtube/data/revision_history). The audit steps below are **no longer required**. Enable posting after one supervised test (read back `status.privacyStatus`/`publishAt` on the first upload).


Form: https://support.google.com/youtube/contact/yt_api_form (choose the audit / "API client is restricted to private uploads" option).
Edit anything that doesn't match your details. Use the **Deep Field** Google Cloud project number (shown on the project dashboard).

**Organisation / developer:** Individual creator. Operator of the YouTube channel "The Deep Field" (@thedeepfield_hq).

**API client name:** Deep Field Publisher

**Google Cloud project number:** _(from console.cloud.google.com → Dashboard)_

**Website / documentation:** https://github.com/tommysanjose-web/thedeepfield-media/tree/main/publisher

**Describe your API client:**
> Deep Field Publisher is a private, single-user tool that uploads Shorts to my own YouTube channel, The Deep Field (@thedeepfield_hq), an educational deep-sea and space science channel. It runs on my home server. Each week it uploads that week's finished Shorts in advance as scheduled videos (privacyStatus private with publishAt), with the title, description, category (Science & Technology), "not made for kids" and the altered/synthetic content disclosure set. It is not offered to any other users and does not access any other channel's data.

**Which API features do you use?**
> videos.insert (upload with snippet and status: publishAt, selfDeclaredMadeForKids=false, containsSyntheticMedia=true); channels.list (mine=true) and playlistItems.list on my own uploads playlist, to avoid uploading duplicates. About 7 uploads per week.

**Who are your users? How many?**
> Only me, the channel owner. 1 user, 1 channel.

**Data storage / privacy:**
> OAuth tokens are stored only on my private home server. No YouTube data is shared with third parties or stored beyond a local log of uploaded video IDs.

**Quota needed:** Default quota is sufficient (about 7 uploads a week). Requesting the audit only to lift the private-upload restriction.

**Demo / screencast:** Screen recording of `docker compose run --rm publisher test-youtube` uploading a private test Short, and the result in YouTube Studio (README step 4).
