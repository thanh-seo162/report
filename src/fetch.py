"""Lấy dữ liệu thô.

- Google Sheets + GA4: qua service account (file JSON).
- Search Console + ranking: qua Ahrefs API (project đã nối GSC) — mặc định;
  hoặc gọi thẳng Google Search Console bằng service account (GSC_SOURCE=google).

Mọi nguồn GSC trả về cùng một dạng dữ liệu để phần tính toán không phụ thuộc nguồn:
  site_weekly / blog_weekly : [[tuần, click, hiển thị, vị trí]]
  page_weekly               : [[tuần, url, click, hiển thị, vị trí]]        (trang /tin-tuc/)
  kw_weekly                 : [[tuần, từ khóa, url top, click, hiển thị, vị trí]]  (từ khóa trong sheet)
  queries.recent/previous   : [[truy vấn, url top, click, hiển thị, vị trí]]
Tuần ghi dạng "2026-W48" (tuần ISO, thứ Hai–Chủ nhật).
"""
import datetime as dt
import json
import os
import time
import urllib.parse
import urllib.request

import config


def _retry(fn, tries=5):
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # lỗi mạng / quota tạm thời
            if i == tries - 1:
                raise
            wait = 2 ** i * 3
            print(f"  ! lỗi tạm thời ({e.__class__.__name__}: {str(e)[:120]}), thử lại sau {wait}s")
            time.sleep(wait)


def iso_week(d):
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_ranges(start, end):
    """Các tuần ISO từ tuần chứa `start` tới tuần chứa `end` -> (nhãn, thứ Hai, Chủ nhật)."""
    d = start - dt.timedelta(days=start.weekday())
    while d <= end:
        yield iso_week(d), d, d + dt.timedelta(days=6)
        d += dt.timedelta(days=7)


def month_ranges(start, end):
    """Các tháng dương lịch từ tháng chứa `start` tới tháng chứa `end` -> (nhãn, ngày đầu, ngày cuối)."""
    d = start.replace(day=1)
    while d <= end:
        nxt = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        yield f"{d.year}-{d.month:02d}", d, nxt - dt.timedelta(days=1)
        d = nxt


def sheet_keywords(rows):
    """Danh sách (từ khóa, url) của bài đã xuất bản trong sheet Total bài viết."""
    head = [h.strip() for h in rows[0]]
    ik, iu = head.index("Keywords"), head.index("URL xuất bản")
    out = []
    for r in rows[1:]:
        kw = r[ik].strip() if ik < len(r) else ""
        url = r[iu].strip() if iu < len(r) else ""
        if kw and url:
            out.append((kw, url))
    return out


# ================================================================ Google (service account)
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
    "https://www.googleapis.com/auth/analytics.readonly",
]


def _google_creds():
    from google.oauth2 import service_account
    return service_account.Credentials.from_service_account_file(config.CREDENTIALS_FILE, scopes=SCOPES)


def _build(api, ver, creds):
    from googleapiclient.discovery import build
    return build(api, ver, credentials=creds, cache_discovery=False)


def fetch_sheets(creds):
    svc = _build("sheets", "v4", creds)
    names = [config.SHEET_ARTICLES, config.SHEET_LEADS, config.SHEET_CLUSTER]
    res = _retry(lambda: svc.spreadsheets().values().batchGet(
        spreadsheetId=config.SPREADSHEET_ID, ranges=[f"'{n}'" for n in names],
        valueRenderOption="FORMATTED_VALUE").execute())
    out = {}
    for name, vr in zip(names, res.get("valueRanges", [])):
        out[name] = vr.get("values", [])
        print(f"  Sheet '{name}': {len(out[name])} dòng")
    return out


def fetch_ga4(creds):
    if not config.GA4_PROPERTY_ID:
        raise SystemExit("Thiếu GA4_PROPERTY_ID")
    svc = _build("analyticsdata", "v1beta", creds)
    prop = f"properties/{config.GA4_PROPERTY_ID}"
    metrics = ["sessions", "totalUsers", "screenPageViews", "userEngagementDuration", "keyEvents"]
    rng = [{"startDate": f"{config.YEAR}-01-01", "endDate": "yesterday"}]
    rows, offset = [], 0
    while True:
        body = {"dateRanges": rng, "dimensions": [{"name": "isoYearIsoWeek"}, {"name": "landingPage"}],
                "metrics": [{"name": m} for m in metrics], "limit": 100000, "offset": offset,
                "dimensionFilter": {"filter": {"fieldName": "landingPage",
                                               "stringFilter": {"matchType": "CONTAINS", "value": config.PATH_FILTER}}}}
        resp = _retry(lambda: svc.properties().runReport(property=prop, body=body).execute())
        batch = resp.get("rows", [])
        for r in batch:
            rows.append([x["value"] for x in r["dimensionValues"]] + [float(x["value"]) for x in r["metricValues"]])
        offset += len(batch)
        if not batch or offset >= int(resp.get("rowCount", 0)):
            break
    def site_by(dim):
        body = {"dateRanges": rng, "dimensions": [{"name": dim}], "metrics": [{"name": m} for m in metrics], "limit": 1000}
        resp = _retry(lambda: svc.properties().runReport(property=prop, body=body).execute())
        return [[r["dimensionValues"][0]["value"]] + [float(x["value"]) for x in r["metricValues"]] for r in resp.get("rows", [])]

    # theo tháng dương lịch × trang (để so sánh tháng/năm chính xác)
    mrows, offset = [], 0
    while True:
        body = {"dateRanges": rng, "dimensions": [{"name": "yearMonth"}, {"name": "landingPage"}],
                "metrics": [{"name": m} for m in metrics], "limit": 100000, "offset": offset,
                "dimensionFilter": {"filter": {"fieldName": "landingPage",
                                               "stringFilter": {"matchType": "CONTAINS", "value": config.PATH_FILTER}}}}
        resp = _retry(lambda: svc.properties().runReport(property=prop, body=body).execute())
        batch = resp.get("rows", [])
        for r in batch:
            mrows.append([x["value"] for x in r["dimensionValues"]] + [float(x["value"]) for x in r["metricValues"]])
        offset += len(batch)
        if not batch or offset >= int(resp.get("rowCount", 0)):
            break
    site, site_m = site_by("isoYearIsoWeek"), site_by("yearMonth")
    print(f"  GA4: {len(rows)} dòng tuần × trang, {len(mrows)} dòng tháng × trang")
    return {"columns": ["isoYearIsoWeek", "landingPage"] + metrics, "rows": rows, "month_rows": mrows,
            "site_columns": ["isoYearIsoWeek"] + metrics, "site_rows": site, "site_month_rows": site_m}


def _queries(get, end):
    recent_start = end - dt.timedelta(days=config.QUERY_RECENT_DAYS - 1)
    total_start = end - dt.timedelta(days=config.QUERY_TOTAL_DAYS - 1)
    res = {"recent": get(recent_start, end), "previous": get(total_start, recent_start - dt.timedelta(days=1)),
           "recent_range": [str(recent_start), str(end)]}
    print(f"  Truy vấn: {len(res['recent'])} gần đây, {len(res['previous'])} trước đó")
    return res


def fetch_gsc_google(creds, kws, today):
    svc = _build("searchconsole", "v1", creds)
    end = today - dt.timedelta(days=1)
    start = dt.date(config.YEAR, 1, 1)
    blog = [{"dimension": "page", "operator": "contains", "expression": config.PATH_FILTER}]

    def q(body, filters=None):
        rows, startrow = [], 0
        while True:
            b = dict(body, rowLimit=25000, startRow=startrow, dataState="all")
            if filters:
                b["dimensionFilterGroups"] = [{"filters": filters}]
            batch = _retry(lambda: svc.searchanalytics().query(siteUrl=config.GSC_SITE, body=b).execute()).get("rows", [])
            rows += batch
            if len(batch) < 25000:
                return rows
            startrow += 25000

    out = {"site_weekly": [], "blog_weekly": [], "page_weekly": [], "kw_weekly": []}
    kwset = {k.lower() for k, _ in kws}
    rank_from = dt.date.fromisoformat(config.RANK_FROM)
    for wk, s, e in week_ranges(start, end):
        e = min(e, end)
        rng = {"startDate": str(s), "endDate": str(e)}
        for key, flt in (("site_weekly", None), ("blog_weekly", blog)):
            r = q(dict(rng, dimensions=[]), flt)
            if r:
                out[key].append([wk, r[0]["clicks"], r[0]["impressions"], r[0]["position"]])
        for r in q(dict(rng, dimensions=["page"]), blog):
            out["page_weekly"].append([wk, r["keys"][0], r["clicks"], r["impressions"], r["position"]])
        if s >= rank_from - dt.timedelta(days=6):
            best = {}
            for r in q(dict(rng, dimensions=["query", "page"]), blog):
                k = r["keys"][0].lower()
                if k in kwset and (k not in best or r["impressions"] > best[k][4]):
                    best[k] = [wk, r["keys"][0], r["keys"][1], r["clicks"], r["impressions"], r["position"]]
            out["kw_weekly"] += list(best.values())
        print(f"  GSC {wk}: xong")
    for key in ("site_monthly", "blog_monthly", "page_monthly"):
        out[key] = []
    for mk, s, e in month_ranges(start, end):
        e = min(e, end)
        rng = {"startDate": str(s), "endDate": str(e)}
        for key, flt in (("site_monthly", None), ("blog_monthly", blog)):
            r = q(dict(rng, dimensions=[]), flt)
            if r:
                out[key].append([mk, r[0]["clicks"], r[0]["impressions"], r[0]["position"]])
        for r in q(dict(rng, dimensions=["page"]), blog):
            out["page_monthly"].append([mk, r["keys"][0], r["clicks"], r["impressions"], r["position"]])
    out["queries"] = _queries(lambda s, e: [[r["keys"][0], r["keys"][1], r["clicks"], r["impressions"], r["position"]]
                                            for r in q({"startDate": str(s), "endDate": str(e), "dimensions": ["query", "page"]}, blog)], end)
    out["end"] = str(end)
    return out


# ================================================================ Ahrefs API
class Ahrefs:
    BASE = "https://api.ahrefs.com/v3/"

    def __init__(self, key):
        if not key:
            raise SystemExit("Thiếu AHREFS_API_KEY")
        self.key = key

    def get(self, path, **params):
        enc = {}
        for k, v in params.items():
            if v is None:
                continue
            if k == "where":
                enc[k] = json.dumps(v, ensure_ascii=False)
            elif isinstance(v, list):
                enc[k] = ",".join(v)
            else:
                enc[k] = v
        url = self.BASE + path + "?" + urllib.parse.urlencode(enc)

        def call():
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.key}", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode("utf-8"))
        res = _retry(call)
        time.sleep(0.4)  # nhẹ nhàng với giới hạn tốc độ
        return res


def fetch_gsc_ahrefs(kws, today):
    api = Ahrefs(config.AHREFS_API_KEY)
    pid = config.AHREFS_PROJECT_ID
    end = today - dt.timedelta(days=1)
    start = dt.date(config.YEAR, 1, 1)
    blog = {"field": "url", "is": ["substring", config.PATH_FILTER]}

    def history(where, grouping):
        res = api.get("gsc/performance-history", project_id=pid, date_from=str(start), date_to=str(end),
                      history_grouping=grouping, where=where)
        lab = (lambda d: iso_week(d)) if grouping == "weekly" else (lambda d: f"{d.year}-{d.month:02d}")
        return [[lab(dt.date.fromisoformat(m["date"][:10])), m["clicks"], m["impressions"], m["position"]]
                for m in res.get("metrics", [])]

    out = {"site_weekly": history(None, "weekly"), "blog_weekly": history(blog, "weekly"),
           "site_monthly": history(None, "monthly"), "blog_monthly": history(blog, "monthly"),
           "page_weekly": [], "page_monthly": [], "kw_weekly": []}
    for mk, s, e in month_ranges(start, end):
        res = api.get("gsc/pages", project_id=pid, date_from=str(s), date_to=str(min(e, end)), limit=config.AHREFS_PAGE_LIMIT, where=blog)
        for p in res.get("pages", []):
            out["page_monthly"].append([mk, p["page"], p.get("clicks") or 0, p.get("impressions") or 0, p.get("position")])
    print(f"  Ahrefs GSC: {len(out['site_weekly'])} tuần toàn site, {len(out['blog_weekly'])} tuần blog")

    rank_from = dt.date.fromisoformat(config.RANK_FROM)
    uniq_kws = sorted({k for k, _ in kws}, key=str.lower)
    for wk, s, e in week_ranges(start, end):
        e = min(e, end)
        res = api.get("gsc/pages", project_id=pid, date_from=str(s), date_to=str(e), limit=config.AHREFS_PAGE_LIMIT, where=blog)
        for p in res.get("pages", []):
            out["page_weekly"].append([wk, p["page"], p.get("clicks") or 0, p.get("impressions") or 0, p.get("position")])
        if s >= rank_from - dt.timedelta(days=6):
            for i in range(0, len(uniq_kws), config.AHREFS_KW_BATCH):
                batch = uniq_kws[i:i + config.AHREFS_KW_BATCH]
                where = {"and": [blog, {"or": [{"field": "keyword", "is": ["eq", k]} for k in batch]}]}
                res = api.get("gsc/keywords", project_id=pid, date_from=str(s), date_to=str(e), limit=1000, where=where)
                for k in res.get("keywords", []):
                    out["kw_weekly"].append([wk, k["keyword"], k.get("top_url"), k.get("clicks") or 0,
                                             k.get("impressions") or 0, k.get("position")])
        print(f"  Ahrefs GSC {wk}: xong")

    def get_q(s, e):
        res = api.get("gsc/keywords", project_id=pid, date_from=str(s), date_to=str(e),
                      limit=config.AHREFS_QUERY_LIMIT, where=blog)
        return [[k["keyword"], k.get("top_url"), k.get("clicks") or 0, k.get("impressions") or 0, k.get("position")]
                for k in res.get("keywords", [])]
    out["queries"] = _queries(get_q, end)
    out["end"] = str(end)
    return out


def fetch_rank_tracker(kws, today):
    """Hạng thật trên Google từ Ahrefs Rank Tracker, mỗi thứ Hai kể từ RANK_FROM (phần bổ sung)."""
    if not (config.AHREFS_API_KEY and config.AHREFS_RT_PROJECT_ID):
        return []
    api = Ahrefs(config.AHREFS_API_KEY)
    kwset = {k.lower() for k, _ in kws}
    out = []
    d = dt.date.fromisoformat(config.RANK_FROM)
    d -= dt.timedelta(days=d.weekday())
    while d < today:
        try:
            res = api.get("rank-tracker/overview", project_id=config.AHREFS_RT_PROJECT_ID, device=config.AHREFS_RT_DEVICE,
                          date=str(d), select=["keyword", "position", "url"], limit=10000)
        except Exception as e:  # Rank Tracker chỉ là phần phụ, lỗi thì bỏ qua
            print(f"  ! Rank Tracker {d}: {e}")
            break
        for r in res.get("overviews", []):
            if r["keyword"].lower() in kwset:
                out.append([iso_week(d), r["keyword"], r.get("position"), r.get("url")])
        d += dt.timedelta(days=7)
    print(f"  Rank Tracker: {len(out)} dòng")
    return out


# ================================================================ tổng hợp
def fetch_all(today=None):
    today = today or dt.date.today()
    creds = _google_creds()
    print("Đang lấy Google Sheets…")
    sheets = fetch_sheets(creds)
    kws = sheet_keywords(sheets[config.SHEET_ARTICLES])
    print(f"Đang lấy Search Console qua {config.GSC_SOURCE}…")
    gsc = fetch_gsc_ahrefs(kws, today) if config.GSC_SOURCE == "ahrefs" else fetch_gsc_google(creds, kws, today)
    print("Đang lấy Rank Tracker…")
    rt = fetch_rank_tracker(kws, today)
    print("Đang lấy GA4…")
    ga4 = fetch_ga4(creds)
    raw = {"sheets": sheets, "gsc": gsc, "rank_tracker": rt, "ga4": ga4,
           "fetched_at": dt.datetime.utcnow().isoformat() + "Z", "today": str(today)}
    os.makedirs(config.RAW_DIR, exist_ok=True)
    with open(os.path.join(config.RAW_DIR, "raw.json"), "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False)
    return raw
