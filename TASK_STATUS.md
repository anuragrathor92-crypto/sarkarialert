# Sarkari Alert — Final Task Status & Verification Tracker

Last Updated: `2026-12-03 23:52 IST`
Active Feature Branch: `feat/google-sheets-apps-script` (branched from `origin/main` `4f1205f`)

## Verified Current Metrics (`2026-12-03`, after expiry prune & IBPS 404 repair)
- **Active Verified Posts (`data/posts.json`):** `137` (`0` expired active posts; `32` posts expired between `2026-11-27` and `2026-12-03` cleanly pruned & archived)
- **Government Schemes (`data/schemes_directory.json`):** `67` verified schemes (Central + all **28 States** + all **8 Union Territories**; zero separate Apply buttons)
- **Total Published Feed Records:** `204` (`137` active posts + `67` schemes in `data/public-search.json` and `data/sheets-feed.csv`)
- **Unit & Security Integrity Tests:** `39` tests across `test_import.py`, `test_public_search.py`, `test_ai_notice_drafts.py`, `test_bilingual_core.py`, `test_priority_watch.py`, `test_ads_readiness.py`, and `test_sheets_sync.py` (`Ran 39 tests — OK`, `1` Node test skipped locally & passing on Ubuntu CI)
- **Technical SEO Audit (`seo_audit.py --strict`):** `262` HTML pages (`224` indexable), `69` valid eligible `JobPosting` pages (`0` expired/ineligible `JobPosting`s), `0` duplicate titles/descriptions, `sitemap.xml` = `224` URLs (`6` distinct `<lastmod>` dates), `feed.xml` = `40` items, `0` errors
- **Link Verification (`verify_links.py --check-internal`):**
  - Internal HTML: `261` pages, `8,874` links, **`broken = 0`**
  - External URLs: `269` URLs audited, `217` HTTP 2xx/3xx, **`external404 = 0`** (repaired `ibps-po-mt-xvi-main-result-2026` 404 -> verified `https://www.ibps.in/index.php/crp-updates/`), `badPDF = 0`, `3` restricted portals (`assam-rifles`, `rrc-nr`, `mp-esb`) kept on 2-hourly recheck
- **Priority 15-Minute Official Watch (`priority_watch.py` + `.github/workflows/priority-watch.yml`):** Cron `3,18,33,48 * * * *`; live run checked `80` of `181` registered official endpoints (`BASELINE: 49`, `publishedPosts: 0` read-only change signal mode)

## Google Sheets & Google Apps Script Integration (Free Tier)
- **`scripts/bulk_import/sheets_sync.py`:** Automatically generates `data/sheets-feed.csv` (formula-injection-escaped UTF-8 CSV for Google Sheets `=IMPORTDATA(...)`) and `data/sheets-summary.json` on every `build_site.py` run; supports optional webhook push via `GOOGLE_APPS_SCRIPT_WEBHOOK_URL` (`AWAITING_AUTHORIZATION` safely when unset)
- **`scripts/google_apps_script/Code.gs` + `appsscript.json` + `docs/GOOGLE_SHEETS_APPS_SCRIPT.md`:** Free Apps Script sync creating `Active_Updates`, `Sarkari_Yojana`, `Verification_Pending`, and `Sync_Log` tabs, custom Sheet menu, 15-minute free time-driven triggers, `doPost(e)` webhook handler, and optional 72-hour closing-soon digest

## Pending PR Status (`2026-12-03`)
- **PR #18 (`fix/manual-approved-posting`):** Merges cleanly with `origin/main`, CI passing (`Browser smoke tests` & `bulk-import` green); ready for owner merge
- **PR #19 (`dev/english-clean-redesign-20261129`):** Removes simultaneous Hindi labels in `bilingual()` & nav, which conflicts with `AGENTS.md` Defect #3 (*Website must show Hindi AND English simultaneously*); recommend closing or revising without removing Hindi
- **PR #20 (`fix/free-tools-verification-20261202`):** Synced with `origin/main` and `test_import.py` fixed (`35c2cf2`); `bulk-import` unit tests, internal links, and `seo_audit` now passing on CI (`Browser smoke tests` awaits PR #18 cache fix)
- **Live Website Check (`https://anuragrathor92-crypto.github.io/sarkarialert/`):** Live `sitemap.xml` (`224` URLs HTTP `200`, `0` non-200), `robots.txt` (`200`), `feed.xml` (`200`), `assets/smart-search.html` (`200`), `assets/smart-search.js` (`200`), `data/public-search.json` (`200`, `204` records as of `2026-12-03T13:23:07+05:30`); awaiting merge of `feat/google-sheets-apps-script` to deploy `sheets-feed.csv`, `sheets-summary.json`, `ibps` 404 repair, and Dec-03 evening expiry cleanup live
