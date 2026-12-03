"""Dựng dữ liệu thô (cùng định dạng với fetch.py) từ các file trong data/connector/.

Các file này được lấy qua connector (Ahrefs + Google Sheets) — không cần API key:
  sheet_articles.json, sheet_cluster.json : giá trị tab 'Total bài viết' và 'Topic Cluster'
  leads.csv                               : tab Leads (url,KHTN,đơn TC,đơn HT; dòng đầu '#...' là bộ lọc ngày)
  gsc_series.csv                          : scope(site/blog/mine),kỳ(tuần=thứ Hai YYYY-MM-DD | tháng=YYYY-MM),clicks,impr,vị trí
  pages_YYYY-MM.txt                       : id bài,clicks,impr,vị trí — số GSC từng bài của sheet trong tháng
  ga4_pages_weekly.csv                    : GA4 (Windsor.ai) tuần ISO × landingPage chứa /tin-tuc/:
                                            isoYearIsoWeek,landingPage,sessions,totalUsers,screenPageViews,userEngagementDuration,keyEvents
  ga4_site_weekly.csv                     : GA4 (Windsor.ai) toàn site theo tuần ISO, cùng các chỉ số
  ga4_pages_monthly.csv, ga4_site_monthly.csv : như trên nhưng theo tháng (yearMonth, vd 202611)
  Dòng 'site' theo tuần từ 2026-11-09 trong gsc_series.csv lấy qua Windsor.ai (Google Search Console, https://fpt.vn/).
"""
import csv
import datetime as dt
import glob
import json
import os
import re

import config
from src.fetch import iso_week

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "connector")


def _p(name):
    return os.path.join(DIR, name)


def load_raw(today=None):
    today = today or dt.date.today()
    arts = json.load(open(_p("sheet_articles.json"), encoding="utf-8"))["values"]
    cluster = json.load(open(_p("sheet_cluster.json"), encoding="utf-8"))["values"] if os.path.exists(_p("sheet_cluster.json")) else []

    # Leads -> dạng bảng như tab gốc
    leads = []
    with open(_p("leads.csv"), encoding="utf-8") as f:
        lines = f.read().splitlines()
    note = lines[0].lstrip("#") if lines and lines[0].startswith("#") else ""
    leads.append([note]); leads.append([])
    leads.append(["Final Url", "Total KHTN", "Đơn Thành Công", "Đơn Hoàn Tất"])
    for r in csv.reader(lines[1:]):
        if r:
            leads.append([r[0], r[1], r[2], r[3]])

    gsc = {"site_weekly": [], "blog_weekly": [], "site_monthly": [], "blog_monthly": [],
           "mine_weekly": [], "mine_monthly": [], "page_weekly": [], "page_monthly": [], "kw_weekly": [], "queries": {}}
    last = None
    with open(_p("gsc_series.csv"), encoding="utf-8") as f:
        for r in csv.reader(l for l in f if not l.startswith("#")):
            sc, per, c, i, p = r[0], r[1], int(r[2]), int(r[3]), float(r[4])
            if len(per) == 7:
                gsc[sc + "_monthly"].append([per, c, i, p])
            else:
                d = dt.date.fromisoformat(per)
                gsc[sc + "_weekly"].append([iso_week(d), c, i, p])
                last = max(last or d, d + dt.timedelta(days=6))
    gsc["end"] = str(last) if last else None

    # Số từng bài theo tháng: ghép id -> URL trong sheet
    h = arts[0]
    iu, ik = h.index("URL xuất bản"), h.index("Keywords")
    by_id = {}
    for r in arts[1:]:
        u = r[iu].strip() if len(r) > iu else ""
        m = re.search(r"-(\d+)\.html", u)
        if m:
            by_id.setdefault(m.group(1), (u, r[ik].strip() if len(r) > ik else ""))
    for fp in sorted(glob.glob(_p("pages_*.txt"))):
        mk = os.path.basename(fp)[6:13]
        agg = {}
        for line in open(fp, encoding="utf-8"):
            pid, c, i, p = line.strip().split(",")
            if pid not in by_id:
                continue
            v = agg.setdefault(pid, [0, 0, 0.0])
            v[0] += int(c); v[1] += int(i); v[2] += float(p) * int(i)
        y, mo = int(mk[:4]), int(mk[5:])
        d = dt.date(y, mo, 1)
        mweeks = []
        while d.month == mo:
            mweeks.append(iso_week(d)); d += dt.timedelta(days=7)
        for pid, (c, i, pw) in agg.items():
            url, kw = by_id[pid]
            pos = pw / i if i else None
            gsc["page_monthly"].append([mk, url, c, i, pos])
            # Thứ hạng = vị trí TB của bài trên Google trong tháng, gán cho các tuần của tháng
            if kw and pos:
                for wk in sorted(set(mweeks)):
                    gsc["kw_weekly"].append([wk, kw, url, 0, i, round(pos, 1)])

    ga4 = {"columns": ["isoYearIsoWeek", "landingPage", "sessions", "totalUsers", "screenPageViews",
                       "userEngagementDuration", "keyEvents"], "rows": [], "month_rows": []}

    def _num_rows(name, ndim):
        if not os.path.exists(_p(name)):
            return []
        with open(_p(name), encoding="utf-8") as f:
            return [r[:ndim] + [float(x) for x in r[ndim:]]
                    for r in csv.reader(l for l in f if not l.startswith("#")) if r]
    ga4["rows"] = _num_rows("ga4_pages_weekly.csv", 2)
    site_rows = _num_rows("ga4_site_weekly.csv", 1)
    if site_rows:
        ga4["site_columns"] = ["isoYearIsoWeek"] + ga4["columns"][2:]
        ga4["site_rows"] = site_rows
    ga4["month_rows"] = _num_rows("ga4_pages_monthly.csv", 2)
    site_m = _num_rows("ga4_site_monthly.csv", 1)
    if site_rows or site_m:
        ga4["site_columns"] = ["isoYearIsoWeek"] + ga4["columns"][2:]
        ga4.setdefault("site_rows", [])
        ga4["site_month_rows"] = site_m
    ga4_weeks = sorted({r[0] for r in ga4["rows"]} | {r[0] for r in site_rows})

    notes = [
        "Số liệu lấy qua connector Ahrefs (dữ liệu Google Search Console) và Google Sheet.",
        "Toàn web: Ahrefs có số đến hết 30/10/2026; thêm 3 tuần 9/11–29/11/2026 lấy thẳng từ Google Search Console qua Windsor.ai.",
        "Blog và By Thanh (GSC) có đến 30/11/2026.",
        "Số từng bài và thứ hạng (vị trí trung bình trên Google) hiện có theo tháng: tháng 10 và 11/2026.",
    ]
    if ga4_weeks:
        notes.append("GA4 (phiên, người dùng, lượt xem, chuyển đổi) lấy qua Windsor.ai, hiện có các tuần "
                     + ", ".join(f"{w[:4]}-W{w[4:]}" for w in ga4_weeks)
                     + " (9/11–29/11/2026) và tháng 11/2026 tính từ 3/11 (thiếu ngày 1–2/11). Gói dùng thử Windsor chỉ cho lấy 30 ngày gần nhất, nên các kỳ trước chưa có số GA4.")
        notes.append("Toàn web tháng 11/2026 (GSC) cũng tính từ 3/11; tháng 10/2026 toàn web chưa có số.")
    else:
        notes.append("Chưa có số GA4 (phiên, chuyển đổi).")
    return {"today": str(today), "fetched_at": dt.datetime.now().isoformat(timespec="seconds"),
            "sheets": {config.SHEET_ARTICLES: arts, config.SHEET_LEADS: leads, config.SHEET_CLUSTER: cluster},
            "gsc": gsc, "rank_tracker": [],
            "ga4": ga4,
            "notes": notes, "art_monthly_only": True}
