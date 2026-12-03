/**
 * Sarkari Alert — Free Google Sheets & Google Apps Script Integration
 *
 * Syncs verified posts, Sarkari Yojana entries, pending apply links, and
 * deadline alerts from the public static feeds without any paid APIs or billing.
 *
 * Live JSON feed: https://anuragrathor92-crypto.github.io/sarkarialert/data/public-search.json
 * Live Summary : https://anuragrathor92-crypto.github.io/sarkarialert/data/sheets-summary.json
 * Live CSV feed: https://anuragrathor92-crypto.github.io/sarkarialert/data/sheets-feed.csv
 */

const SARKARI_ALERT_PUBLIC_JSON =
  'https://anuragrathor92-crypto.github.io/sarkarialert/data/public-search.json';
const SARKARI_ALERT_SUMMARY_JSON =
  'https://anuragrathor92-crypto.github.io/sarkarialert/data/sheets-summary.json';

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Sarkari Alert')
    .addItem('Sync Live Verified Data Now', 'syncFromLiveFeed')
    .addItem('Install Auto-Sync Trigger (Every 15 Min)', 'installTriggers')
    .addItem('Send Closing-Soon Email Digest (<= 3 Days)', 'sendClosingSoonDigest')
    .addToUi();
}

function safeCell_(val) {
  if (val === null || val === undefined) return '';
  const s = String(val).replace(/[\r\n]+/g, ' ').trim();
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}

function getOrCreateSheet_(ss, name) {
  let sheet = ss.getSheetByName(name);
  if (!sheet) {
    sheet = ss.insertSheet(name);
  }
  return sheet;
}

function writeTable_(sheet, headers, rows) {
  sheet.clearContents();
  const data = [headers].concat(rows);
  if (data.length === 0) return;
  sheet.getRange(1, 1, data.length, headers.length).setValues(data);
  sheet.setFrozenRows(1);
  sheet.getRange(1, 1, 1, headers.length).setFontWeight('bold');
}

function syncRecordsToSheets_(records, summaryObj) {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const nowMs = Date.now();
  const activeRows = [];
  const schemeRows = [];
  const pendingRows = [];

  for (let i = 0; i < records.length; i++) {
    const r = records[i];
    if (!r || r.verified !== true) continue;
    if (r.applicationStatus === 'EXPIRED') continue;
    if (r.deadline && /^\d{4}-\d{2}-\d{2}T/.test(r.deadline)) {
      const endMs = Date.parse(r.deadline);
      if (Number.isFinite(endMs) && endMs < nowMs) continue;
    }

    const pageUrl = safeCell_(r.url || '');
    if (r.category === 'yojana') {
      schemeRows.push([
        safeCell_(r.id),
        safeCell_(r.titleHi || r.title),
        safeCell_(r.stateOrUt || r.scope || 'Central'),
        safeCell_(r.theme || ''),
        safeCell_(r.officialUrl || ''),
        pageUrl,
        safeCell_(r.verifiedOn || ''),
      ]);
      continue;
    }

    const row = [
      safeCell_(r.id),
      safeCell_(r.category),
      safeCell_(r.title),
      safeCell_(r.department),
      safeCell_(r.qualification || ''),
      safeCell_(r.vacancies != null ? r.vacancies : ''),
      safeCell_(r.lastDate || ''),
      safeCell_(r.applyLinkType || ''),
      r.verificationPending ? 'YES' : 'NO',
      safeCell_(r.applyUrl || ''),
      safeCell_(r.notificationUrl || r.officialUrl || ''),
      pageUrl,
      safeCell_(r.verifiedOn || ''),
    ];
    activeRows.push(row);
    if (r.verificationPending) {
      pendingRows.push(row);
    }
  }

  writeTable_(
    getOrCreateSheet_(ss, 'Active_Updates'),
    ['ID', 'Category', 'Title', 'Department', 'Qualification', 'Vacancies', 'Last Date', 'Route Type', 'Pending', 'Apply URL', 'Official Notice URL', 'Page URL', 'Verified On'],
    activeRows
  );
  writeTable_(
    getOrCreateSheet_(ss, 'Sarkari_Yojana'),
    ['ID', 'Scheme Name', 'State / UT', 'Theme', 'Official Website', 'Page URL', 'Verified On'],
    schemeRows
  );
  writeTable_(
    getOrCreateSheet_(ss, 'Verification_Pending'),
    ['ID', 'Category', 'Title', 'Department', 'Qualification', 'Vacancies', 'Last Date', 'Route Type', 'Pending', 'Apply URL', 'Official Notice URL', 'Page URL', 'Verified On'],
    pendingRows
  );

  const logSheet = getOrCreateSheet_(ss, 'Sync_Log');
  if (logSheet.getLastRow() === 0) {
    logSheet.appendRow(['Timestamp_IST', 'Active_Count', 'Schemes_Count', 'Pending_Count', 'UP_RTE_Status', 'Source']);
    logSheet.setFrozenRows(1);
  }
  const rteStatus = summaryObj && summaryObj.upRteMonitor ? summaryObj.upRteMonitor.status : 'UNKNOWN';
  const istNow = Utilities.formatDate(new Date(), 'Asia/Kolkata', 'yyyy-MM-dd HH:mm:ss');
  logSheet.appendRow([istNow, activeRows.length, schemeRows.length, pendingRows.length, safeCell_(rteStatus), 'apps-script-sync']);
}

function syncFromLiveFeed() {
  const feedResp = UrlFetchApp.fetch(SARKARI_ALERT_PUBLIC_JSON, { muteHttpExceptions: true });
  if (feedResp.getResponseCode() !== 200) {
    throw new Error('Failed to fetch public-search.json: HTTP ' + feedResp.getResponseCode());
  }
  const feed = JSON.parse(feedResp.getContentText());
  if (!feed || feed.schemaVersion !== 1 || !Array.isArray(feed.records)) {
    throw new Error('Invalid public-search.json schema');
  }

  let summaryObj = {};
  const sumResp = UrlFetchApp.fetch(SARKARI_ALERT_SUMMARY_JSON, { muteHttpExceptions: true });
  if (sumResp.getResponseCode() === 200) {
    summaryObj = JSON.parse(sumResp.getContentText());
  }
  syncRecordsToSheets_(feed.records, summaryObj);
}

/**
 * Optional GitHub Actions webhook endpoint.
 * Deploy as Web App -> store URL in GitHub Secret GOOGLE_APPS_SCRIPT_WEBHOOK_URL
 * and matching secret in Script Property WEBHOOK_SECRET & Secret GOOGLE_APPS_SCRIPT_WEBHOOK_SECRET.
 */
function doPost(e) {
  try {
    const props = PropertiesService.getScriptProperties();
    const expectedSecret = props.getProperty('WEBHOOK_SECRET') || '';
    const payload = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (expectedSecret && payload.secret !== expectedSecret) {
      return ContentService.createTextOutput(JSON.stringify({ ok: false, error: 'unauthorized' }))
        .setMimeType(ContentService.MimeType.JSON);
    }
    if (Array.isArray(payload.records)) {
      syncRecordsToSheets_(payload.records, payload.summary || {});
    } else {
      syncFromLiveFeed();
    }
    return ContentService.createTextOutput(JSON.stringify({ ok: true }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ ok: false, error: String(err) }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

function installTriggers() {
  const existing = ScriptApp.getProjectTriggers();
  for (let i = 0; i < existing.length; i++) {
    if (existing[i].getHandlerFunction() === 'syncFromLiveFeed') {
      ScriptApp.deleteTrigger(existing[i]);
    }
  }
  ScriptApp.newTrigger('syncFromLiveFeed').timeBased().everyMinutes(15).create();
}

function sendClosingSoonDigest() {
  const email = PropertiesService.getScriptProperties().getProperty('OWNER_ALERT_EMAIL');
  if (!email) return;
  const resp = UrlFetchApp.fetch(SARKARI_ALERT_PUBLIC_JSON, { muteHttpExceptions: true });
  if (resp.getResponseCode() !== 200) return;
  const feed = JSON.parse(resp.getContentText());
  const now = Date.now();
  const limitMs = now + 72 * 3600 * 1000;
  const closing = (feed.records || []).filter(function (r) {
    if (!r.deadline || r.category === 'yojana') return false;
    const ms = Date.parse(r.deadline);
    return Number.isFinite(ms) && ms > now && ms <= limitMs;
  });
  if (closing.length === 0) return;
  const lines = closing.slice(0, 25).map(function (r) {
    return '- ' + r.title + ' | Last Date: ' + (r.lastDate || r.deadline) + ' | ' + r.url;
  });
  MailApp.sendEmail(
    email,
    'Sarkari Alert: ' + closing.length + ' updates closing within 72 hours',
    'Verified upcoming deadlines:\n\n' + lines.join('\n')
  );
}
