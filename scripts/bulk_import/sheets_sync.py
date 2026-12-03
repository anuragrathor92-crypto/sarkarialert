"""Google Sheets CSV feed, summary export & optional Google Apps Script webhook sync."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import datetime as dt
import io
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from discover import get_ist

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://anuragrathor92-crypto.github.io/sarkarialert/"
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")

CSV_HEADERS = [
    "ID",
    "Category",
    "Title",
    "Title_Hindi",
    "Department",
    "Qualification",
    "Vacancies",
    "Notice_Date",
    "Start_Date",
    "Last_Date",
    "Deadline_IST",
    "Application_Status",
    "Apply_Link_Type",
    "Verification_Pending",
    "Official_URL",
    "Apply_URL",
    "Notification_URL",
    "Page_URL",
    "Verified_On",
]


def safe_csv_cell(val) -> str:
    """Escape leading spreadsheet formula triggers so Google Sheets never executes injected formulas."""
    if val is None:
        return ""
    s = str(val).replace("\r", " ").replace("\n", " ").strip()
    if s and s[0] in FORMULA_PREFIXES:
        return "'" + s
    return s


def _is_pending(post: dict) -> bool:
    return (
        any("PENDING" in str(post.get(k, "")).upper() for k in ("applyStatus", "linkStatus", "applicationStatus", "applyLinkType"))
        or "pending" in str(post.get("applyLabel", "")).lower()
    )


def build_sheets_csv(active_posts: list[dict], schemes: list[dict], base_url: str = BASE, now=None) -> str:
    """Build RFC 4180 UTF-8 CSV ready for Google Sheets =IMPORTDATA() and Apps Script sync."""
    now = now or dt.datetime.now(get_ist())
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_HEADERS)

    for rec in [*active_posts, *schemes]:
        pid = str(rec.get("id", "")).strip()
        if not pid or rec.get("verified") is not True:
            continue
        if rec.get("applicationStatus") == "EXPIRED":
            continue
        dl_raw = str(rec.get("deadline") or "").strip()
        if dl_raw:
            try:
                dl_dt = dt.datetime.fromisoformat(dl_raw)
                if dl_dt.tzinfo is not None and dl_dt <= now:
                    continue
            except ValueError:
                pass

        cat = str(rec.get("category") or "yojana").strip()
        pending = _is_pending(rec)
        apply_url = ""
        if cat != "yojana" and not pending and str(rec.get("applyUrl") or "").startswith("https://"):
            apply_url = rec["applyUrl"]

        row = [
            pid,
            cat,
            rec.get("title") or "",
            rec.get("titleHi") or "",
            rec.get("department") or "",
            rec.get("qualification") or rec.get("eligibility") or "",
            rec.get("vacancies") if rec.get("vacancies") is not None else "",
            rec.get("noticeDate") or "",
            rec.get("startDate") or "",
            rec.get("lastDate") or "",
            dl_raw,
            rec.get("applicationStatus") or ("OPEN" if apply_url else ("VERIFICATION_PENDING" if pending else "INFO")),
            rec.get("applyLinkType") or ("VERIFICATION_PENDING" if pending else ""),
            "TRUE" if pending else "FALSE",
            rec.get("officialUrl") or "",
            apply_url,
            rec.get("notificationUrl") or "",
            f"{base_url}posts/{pid}/",
            rec.get("verifiedOn") or rec.get("publishedDate") or "",
        ]
        writer.writerow([safe_csv_cell(c) for c in row])
    return buf.getvalue()


def build_sheets_summary(active_posts: list[dict], schemes: list[dict], monitors: list[dict], now=None) -> str:
    """Build compact JSON status summary consumed by Google Apps Script dashboards."""
    now = now or dt.datetime.now(get_ist())
    cat_counts = Counter(str(p.get("category") or "other") for p in active_posts)
    cat_counts["yojana"] = len(schemes)
    link_counts = Counter(
        "VERIFICATION_PENDING"
        if _is_pending(p)
        else str(p.get("applyLinkType") or "PORTAL_OR_INFO")
        for p in active_posts
    )
    watch_path = ROOT / "import-output/priority-watch.json"
    watch_summary = {}
    if watch_path.exists():
        try:
            w = json.loads(watch_path.read_text(encoding="utf-8"))
            watch_summary = {
                "checkedAt": w.get("checkedAt"),
                "registeredSources": w.get("registeredSources"),
                "checked": w.get("checked"),
                "counts": w.get("counts"),
            }
        except Exception:
            watch_summary = {}

    rte = monitors[0] if monitors else {}
    payload = {
        "schemaVersion": 1,
        "generatedAt": now.isoformat(timespec="seconds"),
        "activePostsCount": len(active_posts),
        "schemesCount": len(schemes),
        "totalPublishedRecords": len(active_posts) + len(schemes),
        "categoryCounts": dict(sorted(cat_counts.items())),
        "applyLinkTypeCounts": dict(sorted(link_counts.items())),
        "upRteMonitor": {
            "status": rte.get("status"),
            "httpStatus": rte.get("httpStatus"),
            "checkedAt": rte.get("checkedAt"),
        },
        "priorityWatch": watch_summary,
        "csvFeedUrl": f"{BASE}data/sheets-feed.csv",
        "jsonFeedUrl": f"{BASE}data/public-search.json",
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def push_to_apps_script(summary_path: Path | None = None, feed_path: Path | None = None, timeout: int = 20) -> dict:
    """Optionally push updated summary + latest records to an owner-deployed Google Apps Script Web App."""
    webhook = os.environ.get("GOOGLE_APPS_SCRIPT_WEBHOOK_URL", "").strip()
    if not webhook:
        return {"status": "AWAITING_AUTHORIZATION", "pushed": 0}
    if not webhook.startswith("https://script.google.com/"):
        return {"status": "INVALID_WEBHOOK_HOST", "pushed": 0}

    s_path = summary_path or (ROOT / "data/sheets-summary.json")
    f_path = feed_path or (ROOT / "data/public-search.json")
    summary = json.loads(s_path.read_text(encoding="utf-8")) if s_path.exists() else {}
    records = json.loads(f_path.read_text(encoding="utf-8")).get("records", []) if f_path.exists() else []
    secret = os.environ.get("GOOGLE_APPS_SCRIPT_WEBHOOK_SECRET", "").strip()

    body = json.dumps(
        {
            "source": "sarkarialert-github-actions",
            "secret": secret,
            "summary": summary,
            "records": records[:250],
        },
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        webhook,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"status": "SUBMITTED", "httpStatus": resp.status, "pushed": len(records[:250])}
    except urllib.error.HTTPError as ex:
        return {"status": "FAILED", "httpStatus": ex.code, "error": str(ex)[:180], "pushed": 0}
    except Exception as ex:
        return {"status": "FAILED", "httpStatus": 0, "error": str(ex)[:180], "pushed": 0}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--push", action="store_true", help="Push synced snapshot if GOOGLE_APPS_SCRIPT_WEBHOOK_URL is set")
    ap.add_argument("--output", default=str(ROOT / "import-output/sheets-sync.json"))
    args = ap.parse_args()

    res = push_to_apps_script() if args.push else {"status": "DRY_RUN", "pushed": 0}
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Google Sheets Sync: status={res.get('status')} pushed={res.get('pushed', 0)}")
