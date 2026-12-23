# Khabar Dono Taraf: setup

Never paste a key or token into a chat. Put them only in GitHub secrets.

## 1. Instagram
Instagram app: switch @khabardonotaraf to a **Professional** account, then link it to the Khabar Dono Taraf Facebook page (Page settings > Linked accounts).

## 2. Facebook keys
1. developers.facebook.com/tools/explorer > choose your Meta app.
2. Get a **User Access Token** with: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `business_management`, `instagram_basic`, `instagram_content_publish`. When it asks, allow the Khabar Dono Taraf page and Instagram **and keep your other pages ticked**, so their posting is not affected.
3. Tap the (i) next to the token > Open in Access Token Tool > **Extend Access Token**. Copy the long token.
4. Back in the Explorer, paste it and run: `me/accounts?fields=id,name,access_token,instagram_business_account`
5. In the **Khabar Dono Taraf** result: `id` = FB_PAGE_ID, `access_token` = FB_PAGE_TOKEN, `instagram_business_account.id` = IG_USER_ID.

The Meta app must be **Live**, or the public cannot see the posts.

## 3. AI key
aistudio.google.com/apikey > Create API key = GEMINI_API_KEY. (Optional backup: CF_ACCOUNT_ID and CF_API_TOKEN from Cloudflare.)

## 4. Add them to GitHub
Politicalnews > Settings > Secrets and variables > Actions > New repository secret: `FB_PAGE_ID`, `FB_PAGE_TOKEN`, `IG_USER_ID`, `GEMINI_API_KEY`.

## 5. Test, then start
Actions > **News poster** > Run workflow:
1. `check`: must end with **ALL GOOD**.
2. `preview`: makes posters without posting. Download "posters" at the bottom of the run.
3. `run`: really posts one story.
4. Happy? Settings > Secrets and variables > Actions > **Variables** > add `LIVE` = `1`. It now runs every hour, 7 AM to 10 PM. Set it to `0` to stop.

## Approving political news
Politics, elections, crime, religion and deaths are never posted by themselves. The bot opens a GitHub **issue** with the text. Open the source link, then comment `ok` to post or `no` to drop. Install the GitHub app and turn on notifications.

## Elections
Before each voting phase, add the 48-hour silence period to `silence_windows` in `config.json`, for example:
`{"from": "2027-02-08T18:00:00+05:30", "to": "2027-02-10T18:00:00+05:30"}` (example only: use the Election Commission's times).
Political posts stop in that time. Exit poll and opinion poll stories are always skipped.
