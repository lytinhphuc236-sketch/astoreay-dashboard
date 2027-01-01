# Astoreay Dashboard

Responsive dark neon workspace dashboard with a protected Facebook Page integration.

## Features

- Dark interface with purple / pink neon accents
- Responsive workspace dashboard
- Facebook Page section: recent Page posts, reaction/comment/share totals, post comments, Page Insights and Messenger conversation previews
- Server-side Meta Graph API requests; the Page access token is never placed in browser JavaScript
- Password-protected dashboard and API endpoints
- Flask + Gunicorn backend for Render

## Deploy on Render

This project now needs a **Render Web Service**, not a Render Static Site or GitHub Pages, because the Facebook access token and Meta API calls must stay on a server.

1. Open Render and choose **New + → Web Service**.
2. Connect `lytinhphuc236-sketch/astoreay-dashboard`, branch `main`.
3. Render can read the included `render.yaml`. If entering settings manually:
   - Runtime: Python
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
4. In Render → Environment, set:
   - `DASHBOARD_PASSWORD`: a strong, unique dashboard password
   - `FB_PAGE_ID`: the ID of the Page you administer
   - `FB_PAGE_ACCESS_TOKEN`: Page access token for that Page
   - `FB_VERIFY_TOKEN`: a random phrase used only if you configure Meta Webhooks
   - `FB_APP_SECRET`: Meta app secret used to verify incoming webhook signatures
   - `SECRET_KEY`: a long random secret (Render Blueprint can generate this)
   - `COOKIE_SECURE`: `true`
5. Deploy. Open the Render URL, sign in with `DASHBOARD_PASSWORD`, then choose **Facebook** in the sidebar.

Never put access tokens, app secrets, or dashboard passwords in GitHub files, screenshots, browser code, or public messages. If a token is exposed, revoke it and generate a new one.

## Configure Meta access

1. Create an app in Meta for Developers and add the Facebook Page use case / required products.
2. Use a Facebook account that has the appropriate Page tasks (for example, ANALYZE for Insights and MESSAGING for Messenger).
3. In Graph API Explorer, select your app and request only the permissions needed by the features you use:
   - `pages_show_list`
   - `pages_read_engagement`
   - `pages_read_user_content` (for user-generated Page content such as comments, where applicable)
   - `read_insights`
   - `pages_manage_metadata` and `pages_messaging` for Messenger-related access
4. Query `me/accounts?fields=id,name,access_token,tasks`. Select your Page and copy its Page ID and Page access token into the Render Environment variables above.
5. For an app used by people who are not app-role testers, request Meta App Review / the relevant access level. Development mode is limited to app-role users and test data.
6. Re-deploy or restart the service after changing environment variables.

Meta permissions and review requirements can change. The API only returns data that the Page and app are authorized to access.

## Current integration scope

- Posts: reads recent posts from the connected Page.
- Comments: loads comments for a selected post.
- Engagement: displays reaction, comment and share totals returned with posts.
- Insights: requests Page Insights metrics supported by the current Meta API version. Some metrics may be deprecated or unavailable for a Page.
- Messenger: shows recent conversation metadata and a latest-message preview when Meta returns it and the app has the required permissions.
- Followers: displays the Page follower/like counts only when those fields are available to the app. It does not retrieve a list of individual followers.

The dashboard loads data when the Facebook section is opened and when **Đồng bộ dữ liệu** is clicked. The webhook endpoint is included for Meta verification, but automatic webhook event storage/notifications still needs a later implementation. This initial version does not send replies or publish posts.

Page Insights have eligibility and retention limits set by Meta; for example, Meta documents a 100-Page-like threshold for Page Insights and limits on historical data. Check Meta's current documentation if a metric returns an error.

## Local development

```bash
pip install -r requirements.txt
set DASHBOARD_PASSWORD=change-me
set FB_PAGE_ID=your-page-id
set FB_PAGE_ACCESS_TOKEN=your-page-token
set SECRET_KEY=replace-with-a-long-random-secret
python app.py
```

On Windows PowerShell, use `$env:NAME="value"` instead of `set NAME=value`.
