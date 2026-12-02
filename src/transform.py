"""Biến dữ liệu thô thành các bảng/chỉ số mà trang report cần."""
import datetime as dt
import re
import statistics
from collections import defaultdict
from urllib.parse import urlparse

import config

VN_TZ = dt.timezone(dt.timedelta(hours=7))
STATUSES = ["Đã duyệt", "Đã sửa", "Đợi duyệt", "Cần sửa", "Đã order"]
BACKLOG = ["Cần sửa", "Đợi duyệt", "Đã order"]
RANK_BUCKETS = [("Top 1–3", 1, 3), ("Top 4–10", 4, 10), ("Top 11–20", 11, 20), ("Top 21–50", 21, 50),
                ("Ngoài 50", 51, 10 ** 6)]
NO_RANK = "Chưa có hạng"


# ---------------------------------------------------------------- tiện ích
def norm_path(u):
    if not u:
        return ""
    u = u.strip()
    if not re.match(r"^https?://", u):
        u = "https://" + u.lstrip("/") if not u.startswith("/") else "https://x" + u
    p = urlparse(u).path.lower().rstrip("/")
    return p


def num_vn(s):
    """'5.400' -> 5400 ; '12,5' -> 12.5"""
    if s is None:
        return None
    s = str(s).strip().replace(" ", "")
    if not s or s.lower() in ("n/a", "-", "#n/a"):
        return None
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def num_us(s):
    """'7,915' -> 7915 ; '19%' -> 0.19 ; '161.5' -> 161.5"""
    if s is None:
        return None
    s = str(s).strip()
    if not s:
        return None
    pct = s.endswith("%")
    s = s.rstrip("%").replace(",", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return v / 100 if pct else v


def parse_rank(s):
    v = num_vn(s)
    return int(v) if v and v > 0 else None


def parse_date(s):
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(str(s).strip(), fmt).date()
        except ValueError:
            pass
    return None


def iso_week(d):
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_start(wk):
    y, w = wk.split("-W")
    return dt.date.fromisocalendar(int(y), int(w), 1)


def week_label(wk):
    s = week_start(wk)
    e = s + dt.timedelta(days=6)
    return f"T{int(wk.split('-W')[1])} ({s.day}/{s.month}–{e.day}/{e.month})"


def bucket(rank):
    if rank is None:
        return NO_RANK
    for name, lo, hi in RANK_BUCKETS:
        if lo <= rank <= hi:
            return name
    return NO_RANK


def rdiv(a, b, nd=4):
    return round(a / b, nd) if b else None


# ---------------------------------------------------------------- đọc sheet
def parse_articles(rows, today):
    header = [h.strip() for h in rows[0]]
    idx = {h: i for i, h in enumerate(header)}
    # Cột ngày check: các cột dạng d/m nằm sau cột "Tháng"
    start = idx.get("Tháng", 15) + 1
    fixes = getattr(config, "CHECK_DATE_FIX", {})
    checks = []
    for i in range(start, len(header)):
        h = fixes.get(header[i], header[i])
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", h)
        if not m:
            continue
        d, mth = int(m.group(1)), int(m.group(2))
        y = int(m.group(3)) if m.group(3) else (today.year if mth <= today.month else today.year - 1)
        if y < 100:
            y += 2000
        checks.append((dt.date(y, mth, d), i))
    checks.sort(reverse=True)

    def g(r, col):
        i = idx.get(col)
        return r[i].strip() if i is not None and i < len(r) and r[i] else ""

    arts = []
    for r in rows[1:]:
        kw = g(r, "Keywords")
        if not kw and not g(r, "Nhóm"):
            continue
        url = g(r, "URL xuất bản")
        pub = parse_date(g(r, "Ngày xuất bản"))
        ranks = {}
        for cd, ci in checks:
            v = r[ci].strip() if ci < len(r) and r[ci] else ""
            if v:
                ranks[str(cd)] = parse_rank(v)
        arts.append({
            "nhom": g(r, "Nhóm") or "(Trống)", "nguoi_giao": g(r, "Người giao"), "kw": kw,
            "type": g(r, "Type"), "pic": g(r, "PIC") or "(Trống)", "deadline": parse_date(g(r, "Deadline")),
            "status": g(r, "Trạng thái") or "(Trống)", "url": url, "path": norm_path(url or g(r, "Link GA4")),
            "pub": pub, "sv": num_vn(g(r, "SV")), "traffic_thang": num_vn(g(r, "Traffic tháng")),
            "docs": g(r, "Link docs"), "ranks": ranks,
        })
    # chỉ giữ các mốc check có dữ liệu
    used = [cd for cd, _ in checks if any(str(cd) in a["ranks"] for a in arts)]
    return arts, used


def parse_leads(rows):
    hi = next((i for i, r in enumerate(rows) if r and r[0].strip().lower() == "final url"), None)
    if hi is None:
        return [], ""
    note = rows[0][0] if rows and rows[0] else ""
    period = ""
    m = re.search(r"on or after (\S+) and is before (\S+)", note)
    if m:
        f = lambda s: dt.datetime.strptime(s, "%m/%d/%Y").strftime("%d/%m/%Y")
        try:
            period = f"{f(m.group(1))} – trước {f(m.group(2))}"
        except ValueError:
            period = f"{m.group(1)} – {m.group(2)}"
    head = [h.strip() for h in rows[hi]]
    out = []
    for r in rows[hi + 1:]:
        if not r or not r[0].strip():
            continue
        d = dict(zip(head, r))
        out.append({"url": r[0].strip(), "path": norm_path(r[0]), "khtn": num_us(d.get("Total KHTN")) or 0,
                    "don_tc": num_us(d.get("Đơn Thành Công")) or 0, "don_ht": num_us(d.get("Đơn Hoàn Tất")) or 0})
    return out, period


# ---------------------------------------------------------------- tính toán chính
def build_report(raw, now=None):
    now = now or dt.datetime.now(VN_TZ)
    today = now.date()
    sheets = raw["sheets"]
    arts, checks = parse_articles(sheets[config.SHEET_ARTICLES], today)
    leads, leads_period = parse_leads(sheets.get(config.SHEET_LEADS, []))
    gsc, ga4 = raw["gsc"], raw["ga4"]

    this_week = iso_week(today)
    last_week = iso_week(today - dt.timedelta(days=7))
    prev_week = iso_week(today - dt.timedelta(days=14))

    my_paths = {a["path"] for a in arts if a["path"] and a["url"]}

    # ---- GSC theo tuần: 3 phạm vi (toàn site / blog /tin-tuc/ / phần của tôi)
    def daily_to_weeks(daily):
        acc = defaultdict(lambda: {"clicks": 0, "impr": 0, "posw": 0, "days": 0})
        for d, c, i, p in daily:
            w = acc[iso_week(dt.date.fromisoformat(d))]
            w["clicks"] += c; w["impr"] += i; w["posw"] += p * i; w["days"] += 1
        return acc

    def gsc_series(acc, days_src):
        out = []
        for wk in sorted(days_src):
            v = acc.get(wk, {"clicks": 0, "impr": 0, "posw": 0})
            nd = days_src[wk]["days"]
            out.append({"week": wk, "label": week_label(wk), "clicks": round(v["clicks"]), "impr": round(v["impr"]),
                        "ctr": rdiv(v["clicks"], v["impr"]), "pos": round(v["posw"] / v["impr"], 2) if v["impr"] else None,
                        "complete": nd >= 7 or (wk.endswith("W01") and nd >= 3)})
        return out

    blog_acc = daily_to_weeks(gsc["daily"])
    site_acc = daily_to_weeks(gsc.get("daily_site") or [])
    mine_acc = defaultdict(lambda: {"clicks": 0, "impr": 0, "posw": 0})
    for wk, page, c, i, p in gsc["weekly_page"]:
        if norm_path(page) in my_paths:
            v = mine_acc[wk]
            v["clicks"] += c; v["impr"] += i; v["posw"] += p * i
    gsc_weeks = gsc_series(blog_acc, blog_acc)
    gsc_scoped = {"site": gsc_series(site_acc, site_acc) if site_acc else [], "blog": gsc_weeks,
                  "mine": gsc_series(mine_acc, blog_acc)}
    complete = [w for w in gsc_weeks if w["complete"]]
    gsc_ref, gsc_prev = (complete[-1] if complete else None), (complete[-2] if len(complete) > 1 else None)
    ref_weeks4 = [w["week"] for w in complete[-4:]]

    # ---- GSC theo trang
    gp = defaultdict(lambda: {"c28": 0, "i28": 0, "p28": 0, "cy": 0, "iy": 0, "clw": 0, "cpw": 0})
    for wk, page, c, i, p in gsc["weekly_page"]:
        v = gp[norm_path(page)]
        v["cy"] += c; v["iy"] += i
        if wk in ref_weeks4:
            v["c28"] += c; v["i28"] += i; v["p28"] += p * i
        if gsc_ref and wk == gsc_ref["week"]:
            v["clw"] += c
        if gsc_prev and wk == gsc_prev["week"]:
            v["cpw"] += c

    # ---- GA4: 3 phạm vi
    cols = ga4["columns"]
    ci = {c: i for i, c in enumerate(cols)}
    metrics = cols[2:]
    aw = {"blog": defaultdict(lambda: defaultdict(float)), "mine": defaultdict(lambda: defaultdict(float)),
          "site": defaultdict(lambda: defaultdict(float))}
    ap = defaultdict(lambda: defaultdict(float))
    to_wk = lambda y: f"{str(y)[:4]}-W{str(y)[4:]}"
    for r in ga4["rows"]:
        wk = to_wk(r[ci["isoYearIsoWeek"]])
        path = norm_path(r[ci["landingPage"]])
        mine = path in my_paths
        for m in metrics:
            val = float(r[ci[m]])
            aw["blog"][wk][m] += val
            if mine:
                aw["mine"][wk][m] += val
            ap[path][m] += val
            if wk == last_week:
                ap[path]["lw_" + m] += val
            if wk == prev_week:
                ap[path]["pw_" + m] += val
    if ga4.get("site_rows"):
        sc = ga4["site_columns"]
        for r in ga4["site_rows"]:
            wk = to_wk(r[0])
            for j, m in enumerate(sc[1:], start=1):
                aw["site"][wk][m] += float(r[j])

    def ga_series(acc):
        out = []
        for wk in sorted(set(aw["blog"]) | set(acc)):
            if week_start(wk) > today:
                continue
            v = acc.get(wk, {})
            ss = v.get("sessions", 0)
            out.append({"week": wk, "label": week_label(wk), "sessions": round(ss),
                        "users": round(v.get("totalUsers", 0)), "views": round(v.get("screenPageViews", 0)),
                        "eng": round(v.get("userEngagementDuration", 0) / ss, 1) if ss else None,
                        "conv": round(v.get("keyEvents", 0)), "conv_rate": rdiv(v.get("keyEvents", 0), ss),
                        "complete": wk != this_week})
        return out
    ga_scoped = {k: ga_series(aw[k]) if aw[k] else [] for k in ("site", "blog", "mine")}
    ga_weeks = ga_scoped["blog"]

    # ---- Leads
    lp = {}
    for l in leads:
        if config.PATH_FILTER in l["path"] + "/":
            lp[l["path"]] = l

    # ---- Ghép bài viết
    latest_chk = str(checks[0]) if checks else None
    prev_chk = str(checks[1]) if len(checks) > 1 else None
    rows = []
    for a in arts:
        g = gp.get(a["path"], {}) if a["path"] else {}
        ga = ap.get(a["path"], {}) if a["path"] else {}
        ld = lp.get(a["path"]) if a["path"] else None
        rl = a["ranks"].get(latest_chk) if latest_chk else None
        rp = a["ranks"].get(prev_chk) if prev_chk else None
        i28 = g.get("i28", 0)
        rows.append({
            "kw": a["kw"], "nhom": a["nhom"], "pic": a["pic"], "type": a["type"], "status": a["status"],
            "nguoi_giao": a["nguoi_giao"], "url": a["url"], "docs": a["docs"],
            "deadline": a["deadline"].strftime("%d/%m/%Y") if a["deadline"] else "",
            "deadline_iso": str(a["deadline"]) if a["deadline"] else "",
            "pub": a["pub"].strftime("%d/%m/%Y") if a["pub"] else "", "pub_iso": str(a["pub"]) if a["pub"] else "",
            "sv": a["sv"], "rank": rl, "rank_prev": rp,
            "rank_delta": (rp - rl) if (rl and rp) else None,
            "rank_hist": [a["ranks"].get(str(c)) for c in reversed(checks)],
            "clicks28": round(g.get("c28", 0)), "impr28": round(i28),
            "ctr28": rdiv(g.get("c28", 0), i28), "pos28": round(g["p28"] / i28, 1) if i28 else None,
            "clicks_year": round(g.get("cy", 0)), "clicks_lw": round(g.get("clw", 0)), "clicks_pw": round(g.get("cpw", 0)),
            "sessions": round(ga.get("sessions", 0)), "users": round(ga.get("totalUsers", 0)),
            "views": round(ga.get("screenPageViews", 0)),
            "eng": round(ga["userEngagementDuration"] / ga["sessions"], 1) if ga.get("sessions") else None,
            "conv": round(ga.get("keyEvents", 0)), "sessions_lw": round(ga.get("lw_sessions", 0)),
            "khtn": ld["khtn"] if ld else None, "don_tc": ld["don_tc"] if ld else None, "don_ht": ld["don_ht"] if ld else None,
        })
    published = [r for r in rows if r["url"]]

    # ---- Ranking theo mốc check
    dist = []
    for c in reversed(checks):
        cs = str(c)
        cnt = defaultdict(int)
        for a in arts:
            if cs in a["ranks"] and a["url"] and not (a["pub"] and a["pub"] > c):
                cnt[bucket(a["ranks"][cs])] += 1
        dist.append({"date": c.strftime("%d/%m"), "iso": cs,
                     **{b[0]: cnt[b[0]] for b in RANK_BUCKETS}, NO_RANK: cnt[NO_RANK]})

    def movers(sign):
        lst = []
        for r in rows:
            if r["rank"] is None and r["rank_prev"] is None:
                continue
            a = r["rank_prev"] or 101
            b = r["rank"] or 101
            d = a - b
            if (sign > 0 and d > 0) or (sign < 0 and d < 0):
                lst.append({"kw": r["kw"], "nhom": r["nhom"], "pic": r["pic"], "url": r["url"], "from": r["rank_prev"],
                            "to": r["rank"], "delta": d, "sv": r["sv"]})
        lst.sort(key=lambda x: -abs(x["delta"]))
        return lst[:30]

    near = sorted([{"kw": r["kw"], "nhom": r["nhom"], "pic": r["pic"], "url": r["url"], "rank": r["rank"],
                    "delta": r["rank_delta"], "sv": r["sv"], "clicks28": r["clicks28"], "impr28": r["impr28"]}
                   for r in rows if r["rank"] and 4 <= r["rank"] <= 10],
                  key=lambda x: (x["rank"], -(x["sv"] or 0)))

    # ---- Tiến độ
    prog = defaultdict(lambda: defaultdict(int))
    for a in arts:
        d = a["pub"] or a["deadline"]
        if d:
            prog[iso_week(d)][a["status"]] += 1
    progress = [{"week": wk, "label": week_label(wk), **{s: prog[wk].get(s, 0) for s in STATUSES},
                 "Khác": sum(v for k, v in prog[wk].items() if k not in STATUSES)}
                for wk in sorted(prog) if week_start(wk) <= today + dt.timedelta(days=21)]
    backlog = []
    for r in rows:
        if r["status"] in BACKLOG:
            dl = dt.date.fromisoformat(r["deadline_iso"]) if r["deadline_iso"] else None
            backlog.append({"kw": r["kw"], "nhom": r["nhom"], "pic": r["pic"], "status": r["status"],
                            "deadline": r["deadline"], "overdue": (today - dl).days if dl and dl < today else 0,
                            "docs": r["docs"], "type": r["type"]})
    backlog.sort(key=lambda x: (-x["overdue"], BACKLOG.index(x["status"])))
    status_total = defaultdict(int)
    for a in arts:
        status_total[a["status"]] += 1

    # ---- Nhóm (topic)
    def group_stats(key):
        grp = defaultdict(list)
        for r in rows:
            grp[r[key]].append(r)
        out = []
        for k, lst in grp.items():
            pub = [r for r in lst if r["url"]]
            ranked = [r for r in pub if r["rank"] is not None or r["rank_prev"] is not None or r["rank_hist"]]
            with_rank = [r for r in pub if r["rank"] is not None]
            approved = [r for r in lst if r["status"] in ("Đã duyệt", "Đã sửa")]
            out.append({
                "name": k, "total": len(lst), "published": len(pub), "approved": len(approved),
                "approve_rate": rdiv(len(approved), len(lst)),
                "can_sua": sum(r["status"] == "Cần sửa" for r in lst),
                "pending": sum(r["status"] in BACKLOG for r in lst),
                "clicks28": sum(r["clicks28"] for r in pub), "impr28": sum(r["impr28"] for r in pub),
                "sessions": sum(r["sessions"] for r in pub), "conv": sum(r["conv"] for r in pub),
                "clicks_per": rdiv(sum(r["clicks28"] for r in pub), len(pub), 1),
                "sessions_per": rdiv(sum(r["sessions"] for r in pub), len(pub), 1),
                "top3": sum(1 for r in with_rank if r["rank"] <= 3),
                "top3_rate": rdiv(sum(1 for r in with_rank if r["rank"] <= 3), len(pub)),
                "top10_rate": rdiv(sum(1 for r in with_rank if r["rank"] <= 10), len(pub)),
                "khtn": sum(r["khtn"] or 0 for r in pub),
            })
        out.sort(key=lambda x: -x["total"])
        return out

    # Topic Cluster: độ phủ
    cl = sheets.get(config.SHEET_CLUSTER, [])
    coverage = []
    if cl:
        h = {x.strip(): i for i, x in enumerate(cl[0])}
        kwset = {r["kw"].strip().lower() for r in rows}
        cg = defaultdict(lambda: {"topics": set(), "kws": 0, "covered": 0, "sv": 0, "sv_cov": 0, "topics_cov": set()})
        for r in cl[1:]:
            def gv(c):
                i = h.get(c)
                return r[i].strip() if i is not None and i < len(r) and r[i] else ""
            if not gv("Keyword"):
                continue
            v = cg[gv("Nhóm chủ đề") or "(Trống)"]
            v["topics"].add(gv("Mã topic"))
            v["kws"] += 1
            sv = num_vn(gv("SV VN / tháng")) or 0
            v["sv"] += sv
            if gv("Keyword").lower() in kwset:
                v["covered"] += 1; v["sv_cov"] += sv; v["topics_cov"].add(gv("Mã topic"))
        coverage = sorted([{"name": k, "topics": len(v["topics"]), "topics_cov": len(v["topics_cov"]), "kws": v["kws"],
                            "covered": v["covered"], "sv": v["sv"], "sv_cov": v["sv_cov"],
                            "rate": rdiv(v["covered"], v["kws"])} for k, v in cg.items()], key=lambda x: -x["sv"])

    # ---- GSC: impression cao CTR thấp, truy vấn mới
    pages28 = [{"path": p, **v} for p, v in gp.items() if v["i28"] > 0]
    imp_list = sorted(v["i28"] for v in pages28)
    ctrs = [v["c28"] / v["i28"] for v in pages28 if v["i28"] >= 100]
    low_ctr = []
    art_by_path = {r["url"] and norm_path(r["url"]): r for r in rows if r["url"]}
    if imp_list and ctrs:
        p75 = imp_list[int(len(imp_list) * 0.75)]
        med = statistics.median(ctrs)
        for v in pages28:
            ctr = v["c28"] / v["i28"]
            if v["i28"] >= max(p75, 100) and ctr < med * 0.6:
                a = art_by_path.get(v["path"])
                low_ctr.append({"url": config.SITE_URL + v["path"], "scope": "Của tôi" if v["path"] in my_paths else "Khác", "kw": a["kw"] if a else "", "nhom": a["nhom"] if a else "",
                                "impr": round(v["i28"]), "clicks": round(v["c28"]), "ctr": round(ctr, 4),
                                "pos": round(v["p28"] / v["i28"], 1)})
        low_ctr.sort(key=lambda x: -x["impr"])
        low_ctr_info = {"min_impr": round(max(p75, 100)), "median_ctr": round(med, 4)}
    else:
        low_ctr_info = {"min_impr": 0, "median_ctr": 0}
    prev_q = {q[1].lower() for q in gsc["page_query"].get("previous", [])}
    newq = defaultdict(lambda: {"clicks": 0, "impr": 0, "posw": 0, "pages": set(), "mine": False})
    for page, q, c, i, p in gsc["page_query"].get("recent", []):
        if q.lower() in prev_q:
            continue
        v = newq[q]
        v["clicks"] += c; v["impr"] += i; v["posw"] += p * i; v["pages"].add(page)
        v["mine"] = v["mine"] or norm_path(page) in my_paths
    new_queries = sorted([{"query": q, "clicks": round(v["clicks"]), "impr": round(v["impr"]),
                           "pos": round(v["posw"] / v["impr"], 1) if v["impr"] else None,
                           "page": sorted(v["pages"])[0], "n_pages": len(v["pages"]),
                           "scope": "Của tôi" if v["mine"] else "Khác"}
                          for q, v in newq.items()], key=lambda x: -x["impr"])[:200]

    # ---- KPI tổng quan
    def gaw(wk):
        return next((w for w in ga_weeks if w["week"] == wk), None)
    ga_lw, ga_pw = gaw(last_week), gaw(prev_week)

    def pub_count(wk):
        return sum(1 for a in arts if a["pub"] and iso_week(a["pub"]) == wk)

    def rank_count(chk, hi):
        if not chk:
            return None
        return sum(1 for a in arts if a["ranks"].get(chk) and a["ranks"][chk] <= hi)

    def kpi(label, cur, prev, fmt="int", better="up", note=""):
        return {"label": label, "value": cur, "prev": prev, "fmt": fmt, "better": better, "note": note}

    gsc_note = f"GSC {week_label(gsc_ref['week'])}" if gsc_ref else ""
    ga_note = f"GA4 {week_label(last_week)}"
    chk_note = (f"Check {checks[0].strftime('%d/%m')} so với {checks[1].strftime('%d/%m')}"
                if len(checks) > 1 else "")

    def scope_kpis(scope):
        gs = {w["week"]: w for w in gsc_scoped[scope]}
        gl = {w["week"]: w for w in ga_scoped[scope]}
        if not gs and not gl:
            return []
        g1 = gs.get(gsc_ref["week"]) if gsc_ref else None
        g0 = gs.get(gsc_prev["week"]) if gsc_prev else None
        a1, a0 = gl.get(last_week), gl.get(prev_week)
        val = lambda o, k: o[k] if o else None
        return [
            kpi("Click (Google)", val(g1, "clicks"), val(g0, "clicks"), note=gsc_note),
            kpi("Hiển thị (Google)", val(g1, "impr"), val(g0, "impr"), note=gsc_note),
            kpi("CTR", val(g1, "ctr"), val(g0, "ctr"), fmt="pct", note=gsc_note),
            kpi("Vị trí TB", val(g1, "pos"), val(g0, "pos"), fmt="dec", better="down", note=gsc_note),
            kpi("Phiên (GA4)", val(a1, "sessions"), val(a0, "sessions"), note=ga_note),
            kpi("Chuyển đổi (GA4)", val(a1, "conv"), val(a0, "conv"), note=ga_note),
        ]

    kpis_mine = scope_kpis("mine") + [
        kpi("Bài xuất bản", pub_count(last_week), pub_count(prev_week), note=week_label(last_week)),
        kpi("KW Top 1–3", rank_count(latest_chk, 3), rank_count(prev_chk, 3), note=chk_note),
        kpi("KW Top 10", rank_count(latest_chk, 10), rank_count(prev_chk, 10), note=chk_note),
    ]
    kpi_groups = [g for g in (
        {"id": "mine", "title": "Phần của tôi", "desc": "Chỉ các bài có URL trong sheet Topic – Thanh", "kpis": kpis_mine},
        {"id": "blog", "title": "Toàn blog /tin-tuc/", "desc": "Mọi trang có đường dẫn /tin-tuc/, kể cả bài không thuộc team", "kpis": scope_kpis("blog")},
        {"id": "site", "title": "Toàn site fpt.vn", "desc": "Toàn bộ website, không lọc", "kpis": scope_kpis("site")},
    ) if g["kpis"]]
    kpis = kpis_mine + scope_kpis("blog")

    # Tỷ trọng phần của tôi
    def share(a, b):
        return rdiv(a, b) if a is not None and b else None
    sh = {}
    if gsc_ref:
        m = next((w for w in gsc_scoped["mine"] if w["week"] == gsc_ref["week"]), None)
        b = next((w for w in gsc_scoped["blog"] if w["week"] == gsc_ref["week"]), None)
        s_ = next((w for w in gsc_scoped["site"] if w["week"] == gsc_ref["week"]), None)
        sh["click_blog"] = share(m and m["clicks"], b and b["clicks"])
        sh["click_site"] = share(m and m["clicks"], s_ and s_["clicks"])
    m = next((w for w in ga_scoped["mine"] if w["week"] == last_week), None)
    b = next((w for w in ga_scoped["blog"] if w["week"] == last_week), None)
    s_ = next((w for w in ga_scoped["site"] if w["week"] == last_week), None)
    sh["sess_blog"] = share(m and m["sessions"], b and b["sessions"])
    sh["sess_site"] = share(m and m["sessions"], s_ and s_["sessions"])

    # ---- 3 điểm nổi bật (tự viết)
    hl = []
    def pct(a, b):
        return (a - b) / b if b else None
    cands = []
    for k in kpis_mine:
        if k["value"] is not None and k["prev"]:
            ch = pct(k["value"], k["prev"])
            good = (ch > 0) == (k["better"] == "up")
            cands.append((abs(ch), k, ch, good))
    cands.sort(key=lambda x: -x[0])
    for _, k, ch, good in cands[:1]:
        verb = "tăng" if ch > 0 else "giảm"
        hl.append({"tone": "good" if good else "bad",
                   "text": f"Phần của tôi: {k['label']} {verb} {abs(ch) * 100:.0f}% so với tuần trước ({k['note']})."})
    ups = movers(1)
    new_top3 = [m for m in ups if m["to"] and m["to"] <= 3 and (m["from"] is None or m["from"] > 3)]
    if new_top3:
        names = ", ".join(f"“{m['kw']}”" for m in new_top3[:3])
        hl.append({"tone": "good", "text": f"{len(new_top3)} từ khóa mới vào Top 3 ở lần check gần nhất, ví dụ {names}."})
    elif ups:
        m = ups[0]
        hl.append({"tone": "good", "text": f"“{m['kw']}” tăng mạnh nhất: từ hạng {m['from'] or 'ngoài 100'} lên {m['to']}."})
    best = max(published, key=lambda r: r["clicks_lw"] - r["clicks_pw"], default=None)
    if best and best["clicks_lw"] - best["clicks_pw"] > 0:
        hl.append({"tone": "good", "text": f"Bài tăng click nhiều nhất: “{best['kw']}” (+{best['clicks_lw'] - best['clicks_pw']} click, "
                                           f"{best['clicks_lw']} click trong tuần)."})
    overdue = [b for b in backlog if b["overdue"] > 0]
    if overdue and len(hl) < 3:
        hl.append({"tone": "bad", "text": f"{len(overdue)} bài tồn đã quá deadline (lâu nhất {overdue[0]['overdue']} ngày: “{overdue[0]['kw']}”)."})
    if near and len(hl) < 3:
        hl.append({"tone": "neutral", "text": f"{len(near)} từ khóa đang ở hạng 4–10, có thể đẩy lên Top 3 (xem tab Ranking)."})
    hl = hl[:3]

    # ---- Top 1–3 theo thời gian (đường)
    top_line = [{"date": d["date"], "top3": d["Top 1–3"], "top10": d["Top 1–3"] + d["Top 4–10"]} for d in dist]

    # ---- Leads
    lead_rows = []
    for path, l in lp.items():
        a = art_by_path.get(path)
        lead_rows.append({"url": "https://" + l["url"].replace("https://", "").replace("http://", ""),
                          "kw": a["kw"] if a else "", "nhom": a["nhom"] if a else "(Ngoài danh sách)",
                          "pic": a["pic"] if a else "", "khtn": l["khtn"], "don_tc": l["don_tc"], "don_ht": l["don_ht"],
                          "rate": rdiv(l["don_tc"], l["khtn"]), "sessions": a["sessions"] if a else None})
    lead_rows.sort(key=lambda x: (x["nhom"] != "Internet", -x["khtn"]))
    lead_by_group = defaultdict(lambda: {"khtn": 0, "don_tc": 0, "don_ht": 0, "n": 0})
    for l in lead_rows:
        v = lead_by_group[l["nhom"]]
        v["khtn"] += l["khtn"]; v["don_tc"] += l["don_tc"]; v["don_ht"] += l["don_ht"]; v["n"] += 1
    total_leads_site = next((num_us(r[1]) for r in sheets.get(config.SHEET_LEADS, [])
                             if r and not r[0].strip() and len(r) > 1 and r[1]), None)

    # ---- GA4 top trang theo chuyển đổi
    top_conv = sorted([r for r in published if r["conv"]], key=lambda r: -r["conv"])[:20]

    team_week = iso_week(dt.date.fromisoformat(config.TEAM_START))
    return {
        "meta": {
            "generated": now.strftime("%H:%M, %d/%m/%Y"), "sample": bool(raw.get("sample")),
            "gsc_range": gsc.get("range"), "gsc_recent": gsc.get("recent_range"),
            "last_week": last_week, "last_week_label": week_label(last_week),
            "gsc_ref_label": week_label(gsc_ref["week"]) if gsc_ref else "",
            "checks": [c.strftime("%d/%m/%Y") for c in checks], "team_week": team_week,
            "team_start": config.TEAM_START, "leads_period": leads_period,
            "n_articles": len(rows), "n_published": len(published),
        },
        "kpis": kpis, "kpi_groups": kpi_groups, "share": sh, "highlights": hl, "top_line": top_line,
        "progress": progress, "backlog": backlog, "status_total": dict(status_total), "statuses": STATUSES,
        "rank_dist": dist, "rank_buckets": [b[0] for b in RANK_BUCKETS] + [NO_RANK],
        "movers_up": ups, "movers_down": movers(-1), "near_top": near,
        "groups": group_stats("nhom"), "pics": group_stats("pic"), "coverage": coverage,
        "gsc_weeks": gsc_weeks, "gsc_scoped": gsc_scoped, "ga_scoped": ga_scoped, "low_ctr": low_ctr[:100], "low_ctr_info": low_ctr_info, "new_queries": new_queries,
        "ga_weeks": ga_weeks, "top_conv": [{"kw": r["kw"], "url": r["url"], "nhom": r["nhom"], "conv": r["conv"],
                                            "sessions": r["sessions"], "rate": rdiv(r["conv"], r["sessions"])} for r in top_conv],
        "articles": rows, "leads": lead_rows,
        "lead_groups": sorted([{"name": k, **v} for k, v in lead_by_group.items()], key=lambda x: -x["khtn"]),
        "leads_site_total": total_leads_site,
    }
