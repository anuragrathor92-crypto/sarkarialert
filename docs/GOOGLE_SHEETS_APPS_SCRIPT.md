# Google Sheets & Google Apps Script Integration (Free Tier)

This guide explains how to connect **Sarkari Alert** (`https://anuragrathor92-crypto.github.io/sarkarialert/`) with **Google Sheets** and **Google Apps Script** using 100% free built-in tools (no GCP billing or paid API keys required).

## Option 1 — Instant Formula Sync (Zero Code)
Open a new Google Sheet and paste this formula into cell `A1`:
```excel
=IMPORTDATA("https://anuragrathor92-crypto.github.io/sarkarialert/data/sheets-feed.csv")
```
Google Sheets refreshes `IMPORTDATA` automatically from the live deployed CSV generated on every GitHub Pages deployment.

## Option 2 — Full Apps Script Sync & 15-Minute Triggers (`scripts/google_apps_script/Code.gs`)
1. Open your Google Sheet → **Extensions → Apps Script**.
2. Copy the contents of `scripts/google_apps_script/Code.gs` into `Code.gs` (and ensure timezone `Asia/Kolkata` matches `appsscript.json`).
3. Reload the Google Sheet and click **Sarkari Alert → Sync Live Verified Data Now**.
   - Creates tabs: `Active_Updates`, `Sarkari_Yojana`, `Verification_Pending`, and `Sync_Log`.
4. Click **Sarkari Alert → Install Auto-Sync Trigger (Every 15 Min)** to sync automatically inside Google Apps Script's free daily quota.

## Option 3 — Optional GitHub Actions Push Webhook (Owner-Authorized)
1. In Apps Script, deploy as **Web App** (`Execute as: Me`, `Who has access: Anyone`).
2. Set Script Property `WEBHOOK_SECRET` in Apps Script **Project Settings → Script Properties**.
3. Add GitHub Repository Secrets:
   - `GOOGLE_APPS_SCRIPT_WEBHOOK_URL` = your Web App `/exec` URL (`https://script.google.com/macros/...`)
   - `GOOGLE_APPS_SCRIPT_WEBHOOK_SECRET` = matching `WEBHOOK_SECRET`
4. Every GitHub Pages deploy will automatically run `python scripts/bulk_import/sheets_sync.py --push` and update your Google Sheet in real time.

## Safety & Data Integrity Notes
- Expired posts are excluded automatically before export.
- Formula prefixes (`=`, `+`, `-`, `@`) are escaped to prevent spreadsheet formula injection.
- Scheme records (`yojana`) and `VERIFICATION_PENDING` entries never export `applyUrl`.
