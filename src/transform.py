"""Biến dữ liệu thô thành gói dữ liệu cho trang report.

Đơn vị gốc là TUẦN (ISO). Trang web tự cộng dồn sang tháng/năm theo bộ lọc người xem chọn,
nên ở đây chỉ chuẩn bị: danh sách tuần, chuỗi số theo tuần cho 3 phạm vi, và từng bài viết
kèm số liệu theo tuần.
"""
import datetime as dt
import re
import statistics
from collections import defaultdict
from urllib.parse import urlparse

import config

VN_TZ = dt.timezone(dt.timedelta(hours=7))
# Nhãn hiển thị bằng tiếng Anh (giá trị gốc trong sheet là tiếng Việt)
STATUS_EN = {"Đã duyệt": "Approved", "Đã sửa": "Revised", "Đợi duyệt": "In review", "Cần sửa": "Needs fixes", "Đã order": "Assigned"}
STATUSES = ["Approved", "Revised", "In review", "Needs fixes", "Assigned", "No status"]
GROUP_EN = {"Thủ thuật": "Tips & how-to", "Ngoại hạng Anh": "Premier League", "Game": "Gaming", "Hình nền": "Wallpapers",
            "Truyền hình": "TV & streaming", "Thể thao": "Sports", "C1": "Champions League"}
INTENTS = ["What is", "Comparison", "How-to", "Troubleshooting", "Top / review", "Other"]
INTENT_RULES = [  # thứ tự quan trọng: luật đầu tiên khớp sẽ được chọn
    ("Comparison", r"so sánh|\bvs\b|khác nhau|khác gì|nên chọn"),
    ("Troubleshooting", r"lỗi|không (vào|kết nối|nhận|bắt|lên|hoạt động)|chập chờn|\byếu\b|\bchậm\b|nguyên nhân|khắc phục|\bsửa\b|\bbị\b"),
    ("What is", r"là gì|nghĩa là|là sao|định nghĩa|có nghĩa"),
    ("Top / review", r"\btop\b|tốt nhất|nên mua|review|đánh giá|có tốt không|bảng giá|\bgiá\b|loại nào"),
    ("How-to", r"cách|hướng dẫn|làm sao|làm thế nào|cài đặt|\bđổi\b|kiểm tra|thiết lập|kết nối|\blắp\b"),
]


# ---------------------------------------------------------------- tiện ích
def norm_path(u):
    if not u:
        return ""
    u = str(u).strip()
    if not re.match(r"^https?://", u):
        u = ("https://x" + u) if u.startswith("/") else ("https://" + u)
    return urlparse(u).path.lower().rstrip("/")


def num_vn(s):
    """'5.400' -> 5400 ; '12,5' -> 12.5"""
    if s is None:
        return None
    s = str(s).strip().replace(" ", "")
    if not s or s.lower() in ("n/a", "-", "#n/a"):
        return None
    try:
        return float(s.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def num_us(s):
    """'7,915' -> 7915 ; '19%' -> 0.19"""
    if s is None or not str(s).strip():
        return None
    s = str(s).strip()
    pct = s.endswith("%")
    try:
        v = float(s.rstrip("%").replace(",", ""))
    except ValueError:
        return None
    return v / 100 if pct else v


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


def intent_of(kw):
    k = " " + kw.lower() + " "
    for name, rx in INTENT_RULES:
        if re.search(rx, k):
            return name
    return "Other"


# ---------------------------------------------------------------- đọc sheet
def parse_articles(rows):
    header = [h.strip() for h in rows[0]]
    idx = {h: i for i, h in enumerate(header)}

    def g(r, col):
        i = idx.get(col)
        return r[i].strip() if i is not None and i < len(r) and r[i] else ""

    arts = []
    for r in rows[1:]:
        kw = re.sub(r"\s+", " ", g(r, "Keywords"))
        if not kw and not g(r, "Nhóm"):
            continue
        url = g(r, "URL xuất bản")
        arts.append({
            "kw": kw, "nhom": GROUP_EN.get(g(r, "Nhóm"), g(r, "Nhóm")) or "Ungrouped", "nguoi_giao": g(r, "Người giao"), "type": (g(r, "Type") or "").capitalize() or "Unknown",
            "pic": g(r, "PIC") or "Unassigned", "deadline": parse_date(g(r, "Deadline")), "status": STATUS_EN.get(g(r, "Trạng thái"), g(r, "Trạng thái")) or "No status",
            "url": url, "path": norm_path(url) if url else "", "pub": parse_date(g(r, "Ngày xuất bản")),
            "sv": num_vn(g(r, "SV")), "docs": g(r, "Link docs"),
        })
    return arts


def parse_leads(rows):
    hi = next((i for i, r in enumerate(rows) if r and r[0].strip().lower() == "final url"), None)
    if hi is None:
        return [], "", None
    note = rows[0][0] if rows and rows[0] else ""
    period = ""
    m = re.search(r"on or after (\S+) and is before (\S+)", note)
    if m:
        try:
            f = lambda s: dt.datetime.strptime(s, "%m/%d/%Y").strftime("%d/%m/%Y")
            e = dt.datetime.strptime(m.group(2), "%m/%d/%Y") - dt.timedelta(days=1)
            period = f"{f(m.group(1))} – {e.strftime('%d/%m/%Y')}"
        except ValueError:
            period = f"{m.group(1)} – {m.group(2)}"
    head = [h.strip() for h in rows[hi]]
    out, site_total = [], None
    for r in rows[hi + 1:]:
        if not r:
            continue
        d = dict(zip(head, r))
        if not r[0].strip():
            site_total = site_total or num_us(d.get("Total KHTN"))
            continue
        out.append({"url": r[0].strip(), "path": norm_path(r[0]), "khtn": num_us(d.get("Total KHTN")) or 0,
                    "don_tc": num_us(d.get("Đơn Thành Công")) or 0, "don_ht": num_us(d.get("Đơn Hoàn Tất")) or 0})
    return out, period, site_total


# ---------------------------------------------------------------- tính toán chính
def build_report(raw, now=None):
    now = now or dt.datetime.now(VN_TZ)
    today = dt.date.fromisoformat(raw["today"]) if raw.get("today") else now.date()
    sheets, gsc, ga4 = raw["sheets"], raw["gsc"], raw["ga4"]
    arts = parse_articles(sheets[config.SHEET_ARTICLES])
    leads, leads_period, leads_site_total = parse_leads(sheets.get(config.SHEET_LEADS, []))

    # ---- danh sách tuần (tuần thuộc tháng/năm chứa ngày thứ Năm của tuần đó — chuẩn ISO)
    first = dt.date(config.YEAR, 1, 1)
    d = first - dt.timedelta(days=first.weekday())
    weeks, widx = [], {}
    gsc_full_until = today - dt.timedelta(days=config.GSC_LAG_DAYS)
    while d <= today:
        e = d + dt.timedelta(days=6)
        thu = d + dt.timedelta(days=3)
        wk = iso_week(d)
        widx[wk] = len(weeks)
        weeks.append({"w": wk, "s": str(d), "e": str(e), "m": f"{thu.year}-{thu.month:02d}", "y": thu.year,
                      "n": int(wk.split("-W")[1]), "gc": e <= gsc_full_until, "ac": e < today})
        d += dt.timedelta(days=7)
    W = len(weeks)
    # ---- danh sách tháng dương lịch
    months, midx = [], {}
    d = first
    while d <= today:
        nxt = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        e = nxt - dt.timedelta(days=1)
        mk = f"{d.year}-{d.month:02d}"
        midx[mk] = len(months)
        months.append({"m": mk, "s": str(d), "e": str(e), "y": d.year, "gc": e <= gsc_full_until, "ac": e < today})
        d = nxt
    M = len(months)
    my_paths = {a["path"] for a in arts if a["path"]}

    def empty(n):
        return {k: [None] * n for k in ("c", "i", "pw", "s", "u", "v", "eng", "conv")}
    series = {"site": empty(W), "blog": empty(W), "mine": empty(W)}
    mseries = {"site": empty(M), "blog": empty(M), "mine": empty(M)}

    def add(sc, wi, key, val, ser=None):
        if val is None:
            return
        arr = (ser or series)[sc][key]
        arr[wi] = (arr[wi] or 0) + val

    for sc, rows in (("site", gsc.get("site_monthly", [])), ("blog", gsc.get("blog_monthly", []))):
        for mk, c, i, p in rows:
            if mk in midx:
                mi = midx[mk]
                add(sc, mi, "c", c, mseries); add(sc, mi, "i", i, mseries); add(sc, mi, "pw", (p or 0) * i, mseries)
    page_gm = defaultdict(dict)
    for mk, url, c, i, p in gsc.get("page_monthly", []):
        if mk not in midx:
            continue
        path, mi = norm_path(url), midx[mk]
        v = page_gm[path].setdefault(mi, [0, 0, 0])
        v[0] += c; v[1] += i; v[2] += (p or 0) * i
        if path in my_paths:
            add("mine", mi, "c", c, mseries); add("mine", mi, "i", i, mseries); add("mine", mi, "pw", (p or 0) * i, mseries)

    for sc, rows in (("site", gsc.get("site_weekly", [])), ("blog", gsc.get("blog_weekly", []))):
        for wk, c, i, p in rows:
            if wk in widx:
                add(sc, widx[wk], "c", c); add(sc, widx[wk], "i", i); add(sc, widx[wk], "pw", (p or 0) * i)

    # ---- GSC theo trang -> bài viết + phần By Thanh
    page_g = defaultdict(dict)    # path -> {wi: [c,i,pw]}
    for wk, url, c, i, p in gsc.get("page_weekly", []):
        if wk not in widx:
            continue
        path, wi = norm_path(url), widx[wk]
        v = page_g[path].setdefault(wi, [0, 0, 0])
        v[0] += c; v[1] += i; v[2] += (p or 0) * i
        if path in my_paths:
            add("mine", wi, "c", c); add("mine", wi, "i", i); add("mine", wi, "pw", (p or 0) * i)

    # ---- Tổng By Thanh lấy sẵn (chế độ connector): thay cho tổng cộng từ từng trang
    for key, ser, idx in (("mine_weekly", series, widx), ("mine_monthly", mseries, midx)):
        rows = gsc.get(key)
        if rows:
            for k in ("c", "i", "pw"):
                ser["mine"][k] = [None] * len(ser["mine"][k])
            for per, c, i, p in rows:
                if per in idx:
                    add("mine", idx[per], "c", c, ser); add("mine", idx[per], "i", i, ser); add("mine", idx[per], "pw", (p or 0) * i, ser)

    # ---- GA4
    cols = ga4["columns"]
    ci = {c: i for i, c in enumerate(cols)}
    to_wk = lambda y: f"{str(y)[:4]}-W{str(y)[4:]}"
    page_a = defaultdict(dict)    # path -> {wi: [sessions, keyEvents, engagementSec]}
    keys = [("sessions", "s"), ("totalUsers", "u"), ("screenPageViews", "v"), ("userEngagementDuration", "eng"), ("keyEvents", "conv")]
    for r in ga4.get("rows", []):
        wk = to_wk(r[ci["isoYearIsoWeek"]])
        if wk not in widx:
            continue
        wi, path = widx[wk], norm_path(r[ci["landingPage"]])
        for m, k in keys:
            add("blog", wi, k, float(r[ci[m]]))
            if path in my_paths:
                add("mine", wi, k, float(r[ci[m]]))
        v = page_a[path].setdefault(wi, [0, 0, 0])
        v[0] += float(r[ci["sessions"]]); v[1] += float(r[ci["keyEvents"]]); v[2] += float(r[ci["userEngagementDuration"]])
    page_am = defaultdict(dict)
    for r in ga4.get("month_rows", []):
        mk = f"{str(r[0])[:4]}-{str(r[0])[4:6]}"
        if mk not in midx:
            continue
        mi, path = midx[mk], norm_path(r[1])
        vals = dict(zip(cols[2:], r[2:]))
        for m, k in keys:
            add("blog", mi, k, float(vals[m]), mseries)
            if path in my_paths:
                add("mine", mi, k, float(vals[m]), mseries)
        v = page_am[path].setdefault(mi, [0, 0, 0])
        v[0] += float(vals["sessions"]); v[1] += float(vals["keyEvents"]); v[2] += float(vals["userEngagementDuration"])
    for r in ga4.get("site_month_rows", []):
        mk = f"{str(r[0])[:4]}-{str(r[0])[4:6]}"
        if mk in midx:
            for j, (m, k) in enumerate(keys, start=1):
                add("site", midx[mk], k, float(r[j]), mseries)
    if ga4.get("site_rows"):
        sc_cols = {c: i for i, c in enumerate(ga4["site_columns"])}
        for r in ga4["site_rows"]:
            wk = to_wk(r[0])
            if wk in widx:
                for m, k in keys:
                    add("site", widx[wk], k, float(r[sc_cols[m]]))
    for ser in (series, mseries):
        for sc in ser.values():
            for k, arr in sc.items():
                sc[k] = [round(x) if isinstance(x, float) else x for x in arr]

    # ---- Ranking: vị trí GSC của từ khóa (theo tuần) + Ahrefs Rank Tracker
    kw_rank = defaultdict(dict)   # kw -> {wi: [pos, top_path, impr]}
    for wk, kw, top, c, i, p in gsc.get("kw_weekly", []):
        if wk in widx and p:
            k, wi = kw.lower(), widx[wk]
            cur = kw_rank[k].get(wi)
            if not cur or i > cur[2]:
                kw_rank[k][wi] = [p, norm_path(top), i]
    rt = defaultdict(dict)
    for wk, kw, p, url in raw.get("rank_tracker", []):
        if wk in widx and p:
            rt[kw.lower()][widx[wk]] = p

    lp = {l["path"]: l for l in leads if config.PATH_FILTER in l["path"] + "/"}

    # ---- Bài viết
    out_arts = []
    for n, a in enumerate(arts):
        k = a["kw"].lower()
        g = page_g.get(a["path"], {}) if a["path"] else {}
        ga = page_a.get(a["path"], {}) if a["path"] else {}
        gm = page_gm.get(a["path"], {}) if a["path"] else {}
        am = page_am.get(a["path"], {}) if a["path"] else {}
        kr = kw_rank.get(k, {}) if a["url"] else {}
        ld = lp.get(a["path"]) if a["path"] else None
        out_arts.append({
            "id": n, "kw": a["kw"], "nhom": a["nhom"], "pic": a["pic"], "type": a["type"], "status": a["status"],
            "nguoi_giao": a["nguoi_giao"], "url": a["url"], "docs": a["docs"] if a["docs"].startswith("http") else "",
            "deadline": str(a["deadline"]) if a["deadline"] else "", "pub": str(a["pub"]) if a["pub"] else "",
            "sv": a["sv"], "intent": intent_of(a["kw"]),
            "g": {wi: [round(v[0]), round(v[1]), round(v[2])] for wi, v in g.items()},
            "a": {wi: [round(v[0]), round(v[1]), round(v[2])] for wi, v in ga.items()},
            "gm": {mi: [round(v[0]), round(v[1]), round(v[2])] for mi, v in gm.items()},
            "am": {mi: [round(v[0]), round(v[1]), round(v[2])] for mi, v in am.items()},
            "r": {wi: round(v[0], 1) for wi, v in kr.items()},
            "ru": {wi: v[1] for wi, v in kr.items() if v[1] and a["path"] and v[1] != a["path"]},
            "rt": rt.get(k, {}) if a["url"] else {},
            "khtn": ld["khtn"] if ld else None, "don_tc": ld["don_tc"] if ld else None, "don_ht": ld["don_ht"] if ld else None,
        })
    # ---- Làm sạch: cùng một URL xuất hiện nhiều dòng (bài Audit cập nhật lại bài cũ) -> chỉ giữ số liệu ở dòng mới nhất
    by_path = defaultdict(list)
    for a, o in zip(arts, out_arts):
        if a["path"]:
            by_path[a["path"]].append(o)
    for path, lst in by_path.items():
        if len(lst) > 1:
            keep = max(lst, key=lambda o: (o["pub"] or "", o["id"]))
            for o in lst:
                if o is not keep:
                    o.update({"g": {}, "a": {}, "gm": {}, "am": {}, "r": {}, "ru": {}, "rt": {}, "khtn": None, "don_tc": None, "don_ht": None,
                              "dup": keep["kw"]})
    art_by_path = {path: max(lst, key=lambda o: (o["pub"] or "", o["id"])) for path, lst in by_path.items()}

    # ---- 4 tuần GSC gần nhất đủ dữ liệu: CTR thấp (cửa sổ cố định)
    full = [i for i, w in enumerate(weeks) if w["gc"]]
    last4 = set(full[-4:])
    p28 = []
    for path, wd in page_g.items():
        c = sum(v[0] for wi, v in wd.items() if wi in last4)
        i = sum(v[1] for wi, v in wd.items() if wi in last4)
        pw = sum(v[2] for wi, v in wd.items() if wi in last4)
        if i > 0:
            p28.append((path, c, i, pw))
    if not p28 and page_gm:   # chỉ có số theo tháng: dùng tháng gần nhất có dữ liệu
        lm = max(mi for wd in page_gm.values() for mi in wd)
        p28 = [(path, wd[lm][0], wd[lm][1], wd[lm][2]) for path, wd in page_gm.items() if lm in wd and wd[lm][1] > 0]
        last4 = {i for i, w in enumerate(weeks) if w["s"] >= months[lm]["s"] and w["e"] <= months[lm]["e"]}
    low_ctr, low_info = [], {"min_impr": 0, "median_ctr": 0}
    ctrs = [c / i for _, c, i, _ in p28 if i >= 100]
    if p28 and ctrs:
        imps = sorted(i for _, _, i, _ in p28)
        thr, med = max(imps[int(len(imps) * 0.75)], 100), statistics.median(ctrs)
        low_info = {"min_impr": round(thr), "median_ctr": round(med, 4)}
        for path, c, i, pw in p28:
            if i >= thr and c / i < med * 0.6:
                a = art_by_path.get(path)
                low_ctr.append({"url": config.SITE_URL + path, "kw": a["kw"] if a else "", "nhom": a["nhom"] if a else "",
                                "scope": "Mine" if path in my_paths else "Other",
                                "impr": round(i), "clicks": round(c), "ctr": round(c / i, 4), "pos": round(pw / i, 1)})
        low_ctr.sort(key=lambda x: -x["impr"])

    # ---- Truy vấn mới
    q = gsc.get("queries", {})
    prev_q = {x[0].lower() for x in q.get("previous", [])}
    newq = {}
    for qy, top, c, i, p in q.get("recent", []):
        if qy.lower() in prev_q:
            continue
        v = newq.setdefault(qy.lower(), {"query": qy, "clicks": 0, "impr": 0, "pw": 0, "page": top})
        v["clicks"] += c; v["impr"] += i; v["pw"] += (p or 0) * i
    new_queries = []
    for v in sorted(newq.values(), key=lambda x: -x["impr"])[:300]:
        path = norm_path(v["page"])
        new_queries.append({"query": v["query"], "clicks": round(v["clicks"]), "impr": round(v["impr"]),
                            "pos": round(v["pw"] / v["impr"], 1) if v["impr"] else None, "page": v["page"] or "",
                            "scope": "Mine" if path in my_paths else "Other"})

    # ---- Topic Cluster: độ phủ
    coverage = []
    cl = sheets.get(config.SHEET_CLUSTER, [])
    if cl:
        h = {x.strip(): i for i, x in enumerate(cl[0])}
        kwset = {a["kw"].strip().lower() for a in arts}
        cg = defaultdict(lambda: {"topics": set(), "kws": 0, "covered": 0, "sv": 0, "sv_cov": 0, "tcov": set()})
        for r in cl[1:]:
            gv = lambda c: (r[h[c]].strip() if c in h and h[c] < len(r) and r[h[c]] else "")
            if not gv("Keyword"):
                continue
            v = cg[gv("Nhóm chủ đề") or "Ungrouped"]
            v["topics"].add(gv("Mã topic")); v["kws"] += 1
            sv = num_vn(gv("SV VN / tháng")) or 0
            v["sv"] += sv
            if gv("Keyword").lower() in kwset:
                v["covered"] += 1; v["sv_cov"] += sv; v["tcov"].add(gv("Mã topic"))
        coverage = sorted([{"name": k, "topics": len(v["topics"]), "topics_cov": len(v["tcov"]), "kws": v["kws"],
                            "covered": v["covered"], "rate": round(v["covered"] / v["kws"], 4) if v["kws"] else None,
                            "sv": v["sv"], "sv_cov": v["sv_cov"]} for k, v in cg.items()], key=lambda x: -x["sv"])

    # ---- Leads
    lead_rows = []
    for path, l in lp.items():
        if not path.endswith(".html"):   # trang chuyên mục (vd. /tin-tuc/camera), không phải bài viết
            continue
        a = art_by_path.get(path)
        lead_rows.append({"url": "https://" + re.sub(r"^https?://", "", l["url"]), "kw": a["kw"] if a else "",
                          "nhom": a["nhom"] if a else "Not in sheet", "pic": a["pic"] if a else "",
                          "intent": a["intent"] if a else "", "id": a["id"] if a else None,
                          "khtn": l["khtn"], "don_tc": l["don_tc"], "don_ht": l["don_ht"],
                          "rate": round(l["don_tc"] / l["khtn"], 4) if l["khtn"] else None})
    lead_rows.sort(key=lambda x: (x["nhom"] not in config.INTERNET_GROUPS, -x["khtn"]))

    return {
        "meta": {
            "generated": now.strftime("%H:%M, %d/%m/%Y"), "sample": bool(raw.get("sample")),
            "today": str(today), "gsc_end": gsc.get("end"), "team_start": config.TEAM_START, "rank_from": config.RANK_FROM,
            "recent_range": q.get("recent_range"), "leads_period": leads_period, "leads_site_total": leads_site_total,
            "internet_groups": config.INTERNET_GROUPS, "audit_weeks": config.AUDIT_WINDOW_WEEKS,
            "has_rt": bool(raw.get("rank_tracker")),
            "gsc_source": "Ahrefs (dữ liệu GSC)" if config.GSC_SOURCE == "ahrefs" else "Google Search Console",
            "notes": raw.get("notes", []), "art_monthly_only": bool(raw.get("art_monthly_only")),
            "low_window": [weeks[min(last4)]["s"], weeks[max(last4)]["e"]] if last4 else None,
        },
        "weeks": weeks, "months": months, "series": series, "mseries": mseries, "articles": out_arts, "statuses": STATUSES, "intents": INTENTS,
        "low_ctr": low_ctr[:150], "low_info": low_info, "new_queries": new_queries,
        "coverage": coverage, "leads": lead_rows,
    }
