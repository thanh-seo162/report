"""Lấy dữ liệu thô từ Google Sheets, Search Console và GA4 bằng service account.

Mỗi hàm trả về dữ liệu ở dạng đơn giản (list/dict) và được lưu vào data/raw/*.json
để có thể chạy lại phần tính toán mà không cần gọi API.
"""
import datetime as dt
import json
import os
import time

from google.oauth2 import service_account
from googleapiclient.discovery import build

import config

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
]


def _creds():
    return service_account.Credentials.from_service_account_file(config.CREDENTIALS_FILE, scopes=SCOPES)


def _retry(fn, tries=5):
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # lỗi mạng / quota tạm thời
            if i == tries - 1:
                raise
            wait = 2 ** i * 3
            print(f"  ! lỗi tạm thời ({e.__class__.__name__}), thử lại sau {wait}s")
            time.sleep(wait)


# ---------------------------------------------------------------- Sheets
def fetch_sheets(creds):
    svc = build("sheets", "v4", credentials=creds, cache_discovery=False)
    names = [config.SHEET_ARTICLES, config.SHEET_LEADS, config.SHEET_RANKING, config.SHEET_CLUSTER]
    res = _retry(lambda: svc.spreadsheets().values().batchGet(
        spreadsheetId=config.SPREADSHEET_ID,
        ranges=[f"'{n}'" for n in names],
        valueRenderOption="FORMATTED_VALUE",
    ).execute())
    out = {}
    for name, vr in zip(names, res.get("valueRanges", [])):
        out[name] = vr.get("values", [])
        print(f"  Sheet '{name}': {len(out[name])} dòng")
    return out


# ---------------------------------------------------------------- Search Console
def _gsc_query(svc, body, blog_only=True):
    rows, start = [], 0
    while True:
        b = dict(body, rowLimit=25000, startRow=start, dataState="final")
        if blog_only:
            b["dimensionFilterGroups"] = [{"filters": [
                {"dimension": "page", "operator": "contains", "expression": config.PATH_FILTER}]}]
        resp = _retry(lambda: svc.searchanalytics().query(siteUrl=config.GSC_SITE, body=b).execute())
        batch = resp.get("rows", [])
        rows.extend(batch)
        if len(batch) < 25000:
            return rows
        start += 25000


def _week_ranges(year, end):
    """Các tuần ISO (thứ Hai–Chủ nhật) giao với năm `year`, tới ngày `end`."""
    d = dt.date(year, 1, 1)
    d -= dt.timedelta(days=d.weekday())
    while d <= end:
        s, e = max(d, dt.date(year, 1, 1)), min(d + dt.timedelta(days=6), end)
        iy, iw, _ = d.isocalendar()
        yield f"{iy}-W{iw:02d}", s, e
        d += dt.timedelta(days=7)


def fetch_gsc(creds, today=None):
    svc = build("searchconsole", "v1", credentials=creds, cache_discovery=False)
    today = today or dt.date.today()
    end = today - dt.timedelta(days=1)
    start = dt.date(config.YEAR, 1, 1)

    # 1) Tổng theo ngày (để biết tuần nào đã đủ dữ liệu)
    daily = _gsc_query(svc, {"startDate": str(start), "endDate": str(end), "dimensions": ["date"]})
    daily = [[r["keys"][0], r["clicks"], r["impressions"], r["position"]] for r in daily]
    print(f"  GSC theo ngày (blog): {len(daily)} ngày")
    # 1b) Tổng theo ngày của TOÀN fpt.vn (không lọc /tin-tuc/)
    daily_site = _gsc_query(svc, {"startDate": str(start), "endDate": str(end), "dimensions": ["date"]}, blog_only=False)
    daily_site = [[r["keys"][0], r["clicks"], r["impressions"], r["position"]] for r in daily_site]

    # 2) Date + Page, gộp theo tuần (mỗi tuần một lần gọi để tránh quá nhiều dòng)
    weekly_page = []
    for wk, s, e in _week_ranges(config.YEAR, end):
        rows = _gsc_query(svc, {"startDate": str(s), "endDate": str(e), "dimensions": ["page"]})
        for r in rows:
            weekly_page.append([wk, r["keys"][0], r["clicks"], r["impressions"], r["position"]])
    print(f"  GSC tuần × trang: {len(weekly_page)} dòng")

    # 3) Page + Query, 90 ngày gần nhất, tách 2 giai đoạn để tìm truy vấn mới
    recent_start = end - dt.timedelta(days=config.QUERY_RECENT_DAYS - 1)
    total_start = end - dt.timedelta(days=config.QUERY_TOTAL_DAYS - 1)
    pq = {}
    for label, s, e in (("recent", recent_start, end),
                        ("previous", total_start, recent_start - dt.timedelta(days=1))):
        rows = _gsc_query(svc, {"startDate": str(s), "endDate": str(e), "dimensions": ["page", "query"]})
        pq[label] = [[r["keys"][0], r["keys"][1], r["clicks"], r["impressions"], r["position"]] for r in rows]
        print(f"  GSC trang × truy vấn ({label}): {len(rows)} dòng")
    return {"daily": daily, "daily_site": daily_site, "weekly_page": weekly_page, "page_query": pq,
            "range": [str(start), str(end)], "recent_range": [str(recent_start), str(end)]}


# ---------------------------------------------------------------- GA4
def fetch_ga4(creds, today=None):
    if not config.GA4_PROPERTY_ID:
        raise SystemExit("Thiếu GA4_PROPERTY_ID")
    svc = build("analyticsdata", "v1beta", credentials=creds, cache_discovery=False)
    today = today or dt.date.today()
    metrics = ["sessions", "totalUsers", "screenPageViews", "userEngagementDuration", "keyEvents"]
    rows, offset = [], 0
    while True:
        body = {
            "dateRanges": [{"startDate": f"{config.YEAR}-01-01", "endDate": "yesterday"}],
            "dimensions": [{"name": "isoYearIsoWeek"}, {"name": "landingPage"}],
            "metrics": [{"name": m} for m in metrics],
            "dimensionFilter": {"filter": {"fieldName": "landingPage",
                                           "stringFilter": {"matchType": "CONTAINS", "value": config.PATH_FILTER}}},
            "limit": 100000, "offset": offset,
        }
        resp = _retry(lambda: svc.properties().runReport(
            property=f"properties/{config.GA4_PROPERTY_ID}", body=body).execute())
        batch = resp.get("rows", [])
        for r in batch:
            d = [x["value"] for x in r["dimensionValues"]]
            m = [float(x["value"]) for x in r["metricValues"]]
            rows.append(d + m)
        offset += len(batch)
        if not batch or offset >= int(resp.get("rowCount", 0)):
            break
    print(f"  GA4 tuần × landing page: {len(rows)} dòng")
    # Toàn fpt.vn theo tuần (không lọc)
    body = {"dateRanges": [{"startDate": f"{config.YEAR}-01-01", "endDate": "yesterday"}],
            "dimensions": [{"name": "isoYearIsoWeek"}], "metrics": [{"name": m} for m in metrics], "limit": 1000}
    resp = _retry(lambda: svc.properties().runReport(property=f"properties/{config.GA4_PROPERTY_ID}", body=body).execute())
    site = [[r["dimensionValues"][0]["value"]] + [float(x["value"]) for x in r["metricValues"]] for r in resp.get("rows", [])]
    return {"columns": ["isoYearIsoWeek", "landingPage"] + metrics, "rows": rows,
            "site_columns": ["isoYearIsoWeek"] + metrics, "site_rows": site}


def fetch_all():
    creds = _creds()
    print("Đang lấy Google Sheets…")
    sheets = fetch_sheets(creds)
    print("Đang lấy Search Console…")
    gsc = fetch_gsc(creds)
    print("Đang lấy GA4…")
    ga4 = fetch_ga4(creds)
    raw = {"sheets": sheets, "gsc": gsc, "ga4": ga4, "fetched_at": dt.datetime.utcnow().isoformat() + "Z"}
    os.makedirs(config.RAW_DIR, exist_ok=True)
    with open(os.path.join(config.RAW_DIR, "raw.json"), "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False)
    return raw
